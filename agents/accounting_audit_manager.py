"""Fetch.ai coordinator for NOVA's independent accounting audit agents."""
from __future__ import annotations

import hmac
import os
from uagents import Agent, Context
from agents.network_config import AGENT_NETWORK
from agents.accounting_audit_protocol import AccountingAuditTask, AccountingAuditAssessment

SEED = os.getenv("NOVA_ACCOUNTING_AUDIT_MANAGER_SEED", "").strip()
BRIDGE_TOKEN = os.getenv("NOVA_ACCOUNTING_AGENT_SHARED_TOKEN", "").strip()
ROUTES = {
    "ledger_auditor": os.getenv("NOVA_LEDGER_AUDITOR_ADDRESS", "").strip(),
    "invoice_match_auditor": os.getenv("NOVA_INVOICE_MATCH_AUDITOR_ADDRESS", "").strip(),
    "bank_reconciliation_auditor": os.getenv("NOVA_BANK_RECONCILIATION_AUDITOR_ADDRESS", "").strip(),
}
if not SEED:
    raise RuntimeError("Set NOVA_ACCOUNTING_AUDIT_MANAGER_SEED.")
if len(BRIDGE_TOKEN) < 32:
    raise RuntimeError("Set NOVA_ACCOUNTING_AGENT_SHARED_TOKEN to a private value of at least 32 characters.")

accounting_manager = Agent(
    name="nova_accounting_audit_manager",
    seed=SEED,
    port=int(os.getenv("NOVA_ACCOUNTING_AUDIT_MANAGER_PORT", "8011")),
    mailbox=True,
    network=AGENT_NETWORK,
)

@accounting_manager.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("NOVA Accounting Audit Manager started")
    ctx.logger.info("Agent address: %s", accounting_manager.address)
    ctx.logger.info("Configured specialists: %s/3", sum(bool(value) for value in ROUTES.values()))

@accounting_manager.on_message(model=AccountingAuditTask)
async def route_audit_task(ctx: Context, sender: str, msg: AccountingAuditTask):
    if not hmac.compare_digest(msg.bridge_token, BRIDGE_TOKEN):
        ctx.logger.warning("Rejected accounting audit task with invalid bridge authentication.")
        await ctx.send(sender, AccountingAuditAssessment(
            request_id=msg.request_id, finding_id=msg.finding_id,
            agent_key=msg.agent_key, status="rejected",
            summary="The accounting audit task could not be authenticated.",
            next_action="Contact the NOVA platform administrator.", confidence=0.0,
        ))
        return
    destination = ROUTES.get(msg.agent_key)
    if not destination:
        await ctx.send(sender, AccountingAuditAssessment(
            request_id=msg.request_id, finding_id=msg.finding_id,
            agent_key=msg.agent_key, status="route_not_configured",
            summary="The requested accounting specialist is not configured.",
            next_action="Configure the specialist Agentverse mailbox address.", confidence=0.0,
        ))
        return
    key = "accounting_audit:" + msg.request_id
    if ctx.storage.has(key):
        await ctx.send(sender, AccountingAuditAssessment(
            request_id=msg.request_id, finding_id=msg.finding_id,
            agent_key=msg.agent_key, status="duplicate_request",
            summary="This audit request is already being processed.",
            next_action="Refresh the NOVA audit report before retrying.", confidence=0.0,
        ))
        return
    ctx.storage.set(key, sender)
    await ctx.send(destination, msg)
    ctx.logger.info("Routed accounting finding %s to %s", msg.finding_id, msg.agent_key)

@accounting_manager.on_message(model=AccountingAuditAssessment)
async def return_assessment(ctx: Context, sender: str, msg: AccountingAuditAssessment):
    expected = ROUTES.get(msg.agent_key)
    if not expected or sender != expected:
        ctx.logger.warning("Ignored accounting assessment from an untrusted specialist.")
        return
    key = "accounting_audit:" + msg.request_id
    if not ctx.storage.has(key):
        ctx.logger.warning("No requester is waiting for accounting assessment %s", msg.request_id)
        return
    requester = ctx.storage.get(key)
    ctx.storage.remove(key)
    await ctx.send(requester, msg)

if __name__ == "__main__":
    accounting_manager.run()
