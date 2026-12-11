"""Fetch.ai bank specialist; explains verified NOVA audit findings only."""
from __future__ import annotations

import hmac
import os
from uagents import Agent, Context
from agents.network_config import AGENT_NETWORK
from agents.accounting_audit_protocol import AccountingAuditTask, AccountingAuditAssessment

SEED = os.getenv("NOVA_BANK_RECONCILIATION_AUDITOR_SEED", "").strip()
BRIDGE_TOKEN = os.getenv("NOVA_ACCOUNTING_AGENT_SHARED_TOKEN", "").strip()
MANAGER_ADDRESS = os.getenv("NOVA_ACCOUNTING_AUDIT_MANAGER_ADDRESS", "").strip()
AGENT_KEY = "bank_reconciliation_auditor"
if not SEED:
    raise RuntimeError("Set NOVA_BANK_RECONCILIATION_AUDITOR_SEED.")
if not MANAGER_ADDRESS:
    raise RuntimeError("Set NOVA_ACCOUNTING_AUDIT_MANAGER_ADDRESS.")
if len(BRIDGE_TOKEN) < 32:
    raise RuntimeError("Set NOVA_ACCOUNTING_AGENT_SHARED_TOKEN.")

agent = Agent(
    name="nova_bank_reconciliation_auditor",
    seed=SEED,
    port=int(os.getenv("NOVA_BANK_RECONCILIATION_AUDITOR_PORT", "8014")),
    mailbox=True,
    network=AGENT_NETWORK,
)

@agent.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("Bank audit specialist started")
    ctx.logger.info("Agent address: %s", agent.address)

@agent.on_message(model=AccountingAuditTask)
async def assess_finding(ctx: Context, sender: str, msg: AccountingAuditTask):
    if sender != MANAGER_ADDRESS or msg.agent_key != AGENT_KEY or not hmac.compare_digest(msg.bridge_token, BRIDGE_TOKEN):
        ctx.logger.warning("Rejected untrusted accounting audit request.")
        return
    if not msg.finding_id.strip() or not msg.rule_code.strip() or not msg.description.strip():
        response = AccountingAuditAssessment(
            request_id=msg.request_id, finding_id=msg.finding_id,
            agent_key=AGENT_KEY, status="invalid_finding",
            summary="The NOVA audit finding is missing required evidence fields.",
            next_action="Refresh the finding from NOVA and review its source record.",
            confidence=0.0,
        )
    else:
        response = AccountingAuditAssessment(
            request_id=msg.request_id, finding_id=msg.finding_id,
            agent_key=AGENT_KEY, status="review_ready",
            summary=(
                f"{msg.title}. NOVA's deterministic rule {msg.rule_code} detected this "
                f"{msg.severity} issue in {msg.source_type} {msg.source_id}. "
                f"{msg.description}"
            ),
            next_action=(
                f"{msg.recommendation} The finding is advisory: verify the source document "
                "and complete any correction through NOVA's normal approval workflow."
            ),
            confidence=0.95,
            human_review_required=True,
        )
    await ctx.send(sender, response)
    ctx.logger.info("Prepared audit explanation for finding %s", msg.finding_id)

if __name__ == "__main__":
    agent.run()
