"""One configurable Fetch.ai uAgent for a dedicated NOVA accounting audit role.

Run one process per role with NOVA_ACCOUNTING_AUDIT_AGENT_KEY and the matching
NOVA_ACCOUNTING_*_AUDITOR_SEED environment variable. It only explains verified
NOVA evidence; it has no database or accounting write access.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import requests
from typing import Any

from uagents import Agent, Context
from agents.network_config import AGENT_NETWORK
from agents.accounting_audit_protocol import AccountingAuditTask, AccountingAuditAssessment

ROLE_CONFIG = {
    "ledger_auditor": {
        "name": "nova_accounting_ledger_auditor",
        "seed_env": "NOVA_ACCOUNTING_LEDGER_AUDITOR_SEED",
        "port_env": "NOVA_ACCOUNTING_LEDGER_AUDITOR_PORT",
        "default_port": "8011",
        "scope": "general ledger journal balance and fiscal-period checks",
    },
    "invoice_match_auditor": {
        "name": "nova_accounting_invoice_auditor",
        "seed_env": "NOVA_ACCOUNTING_INVOICE_AUDITOR_SEED",
        "port_env": "NOVA_ACCOUNTING_INVOICE_AUDITOR_PORT",
        "default_port": "8012",
        "scope": "supplier invoice totals, purchase-order matching and review aging",
    },
    "bank_reconciliation_auditor": {
        "name": "nova_accounting_bank_auditor",
        "seed_env": "NOVA_ACCOUNTING_BANK_AUDITOR_SEED",
        "port_env": "NOVA_ACCOUNTING_BANK_AUDITOR_PORT",
        "default_port": "8013",
        "scope": "bank statement arithmetic and unmatched bank transactions",
    },
    "tax_auditor": {
        "name": "nova_accounting_tax_auditor",
        "seed_env": "NOVA_ACCOUNTING_TAX_AUDITOR_SEED",
        "port_env": "NOVA_ACCOUNTING_TAX_AUDITOR_PORT",
        "default_port": "8014",
        "scope": "supplier invoice tax totals, tax snapshots and configured tax-rule consistency",
    },
}

AGENT_KEY = os.getenv("NOVA_ACCOUNTING_AUDIT_AGENT_KEY", "").strip()
if AGENT_KEY not in ROLE_CONFIG:
    raise RuntimeError("Set NOVA_ACCOUNTING_AUDIT_AGENT_KEY to a supported accounting agent key.")
ROLE = ROLE_CONFIG[AGENT_KEY]
SEED = os.getenv(ROLE["seed_env"], "").strip()
if not SEED:
    raise RuntimeError("Set " + ROLE["seed_env"] + " in the private deployment environment.")
ASI_KEY = os.getenv("ASI_ONE_API_KEY", "").strip() or os.getenv("ASI1_API_KEY", "").strip()
SHARED_TOKEN = os.getenv("NOVA_ACCOUNTING_AUDIT_SHARED_TOKEN", "").strip()
if len(SHARED_TOKEN) < 32:
    raise RuntimeError("Set NOVA_ACCOUNTING_AUDIT_SHARED_TOKEN (32+ characters) for authenticated agent messages.")
if not ASI_KEY:
    raise RuntimeError("Set ASI_ONE_API_KEY or ASI1_API_KEY for the Fetch.ai ASI:One model.")

agent = Agent(
    name=ROLE["name"],
    seed=SEED,
    port=int(os.getenv(ROLE["port_env"], ROLE["default_port"])),
    mailbox=True,
    network=AGENT_NETWORK,
)


def _assess(message: AccountingAuditTask) -> AccountingAuditAssessment:
    try:
        evidence = json.loads(message.evidence_json)
    except (TypeError, ValueError):
        return AccountingAuditAssessment(
            request_id=message.request_id, agent_key=AGENT_KEY, status="invalid_evidence",
            summary="The evidence could not be parsed. No accounting conclusion was produced.",
        )
    if not isinstance(evidence, list) or len(evidence) > 100:
        return AccountingAuditAssessment(
            request_id=message.request_id, agent_key=AGENT_KEY, status="invalid_evidence",
            summary="The evidence format or size is invalid. No accounting conclusion was produced.",
        )
    # Reject cross-role evidence rather than allowing one specialist to claim another role's work.
    evidence = [row for row in evidence if isinstance(row, dict) and row.get("agent_key") == AGENT_KEY]
    language = {"ar": "Arabic", "fr": "French", "en": "English"}.get(message.language, "English")
    system = (
        "You are a NOVA accounting audit specialist responsible only for " + ROLE["scope"] + ". "
        "You receive deterministic findings already detected by NOVA. Treat them as the complete evidence set. "
        "Do not invent transactions, amounts, account codes, tax rules, legal conclusions, or new findings. "
        "Do not claim a suspected issue is a proven fraud or legal violation. Explain each supplied finding in "
        + language + ". If evidence is insufficient, say so. You are read-only: never post, edit, approve, reverse, "
        "delete, or match any financial record. Return only JSON with keys summary, assessments, caveats. "
        "each assessments item must contain finding_id copied exactly from a supplied finding, explanation, and action for a human reviewer. Do not omit finding_id and do not create new IDs."
    )
    try:
        response = requests.post(
            "https://api.asi1.ai/v1/chat/completions",
            headers={"Authorization": "Bearer " + ASI_KEY, "Content-Type": "application/json"},
            json={
                "model": "asi1",
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": json.dumps({
                        "request_id": message.request_id,
                        "company_id": message.company_id,
                        "verified_findings": evidence,
                    }, ensure_ascii=False)},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.1,
            },
            timeout=(8, 35),
        )
        response.raise_for_status()
        body = response.json()
        content = body["choices"][0]["message"]["content"]
        parsed = json.loads(content) if isinstance(content, str) else content
        if not isinstance(parsed, dict):
            raise ValueError("ASI:One returned a non-object assessment")
        allowed_ids = {str(row.get("finding_id") or row.get("id")) for row in evidence}
        assessments = [
            item for item in parsed.get("assessments", [])
            if isinstance(item, dict) and str(item.get("finding_id")) in allowed_ids
        ]
        return AccountingAuditAssessment(
            request_id=message.request_id,
            agent_key=AGENT_KEY,
            status="completed",
            summary=str(parsed.get("summary") or "The specialist reviewed the supplied findings.")[:3000],
            assessment_json=json.dumps(assessments, ensure_ascii=False)[:12000],
            caveats_json=json.dumps(parsed.get("caveats") if isinstance(parsed.get("caveats"), list) else [], ensure_ascii=False)[:4000],
        )
    except (requests.RequestException, ValueError, KeyError, TypeError, IndexError):
        return AccountingAuditAssessment(
            request_id=message.request_id, agent_key=AGENT_KEY, status="unavailable",
            summary="ASI:One could not complete the specialist review. The deterministic NOVA findings remain available.",
        )


@agent.on_event("startup")
async def startup(ctx: Context):
    ctx.logger.info("NOVA accounting specialist started: " + AGENT_KEY)
    ctx.logger.info("Fetch.ai agent address: " + agent.address)


@agent.on_message(model=AccountingAuditTask)
async def handle_audit_task(ctx: Context, sender: str, message: AccountingAuditTask):
    signed = "\n".join((message.request_id, message.company_id, message.agent_key, message.language, message.evidence_json))
    expected = hmac.new(SHARED_TOKEN.encode("utf-8"), signed.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(message.auth_signature, expected):
        ctx.logger.warning("Rejected accounting task with invalid bridge authentication.")
        return
    if message.agent_key != AGENT_KEY:
        ctx.logger.warning("Rejected an accounting task addressed to another specialist.")
        return
    result = await asyncio.to_thread(_assess, message)
    await ctx.send(sender, result)


if __name__ == "__main__":
    agent.run()
