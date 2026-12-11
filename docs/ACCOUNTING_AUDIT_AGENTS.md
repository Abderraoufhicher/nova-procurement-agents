# NOVA Accounting Audit uAgents

This is a dedicated four-agent Fetch.ai team. It is separate from, and does not replace, the six existing procurement agents.

## Specialist roles

- `ledger_auditor`: posted general-ledger balance and fiscal-period findings.
- `invoice_match_auditor`: supplier invoice total and review-aging findings.
- `bank_reconciliation_auditor`: statement-balance and unmatched-bank-transaction findings.
- `tax_auditor`: supplier invoice tax-total consistency findings.

Each uAgent receives only NOVA's verified findings for its own role. It uses ASI:One to explain the supplied evidence, returns structured assessments and caveats, and has no database or financial write access. NOVA's deterministic findings remain authoritative.

## Run

Start the team as a separate worker:

```bash
python -m scripts.run_accounting_audit_team
```

Configure these private environment variables:

- `NOVA_ACCOUNTING_LEDGER_AUDITOR_SEED`
- `NOVA_ACCOUNTING_INVOICE_AUDITOR_SEED`
- `NOVA_ACCOUNTING_BANK_AUDITOR_SEED`
- `NOVA_ACCOUNTING_TAX_AUDITOR_SEED`
- `ASI_ONE_API_KEY` (or `ASI1_API_KEY`)
- `NOVA_ACCOUNTING_AUDIT_SHARED_TOKEN` (at least 32 random characters)

Use four distinct seeds. The agents use the same validated `NOVA_AGENT_NETWORK` setting as the existing NOVA uAgents (testnet by default) and Agentverse mailbox networking. The runner starts one isolated process per role; each agent logs its registered address at startup.

Copy the registered addresses into the authenticated bridge service:

- `NOVA_ACCOUNTING_LEDGER_AUDITOR_ADDRESS`
- `NOVA_ACCOUNTING_INVOICE_AUDITOR_ADDRESS`
- `NOVA_ACCOUNTING_BANK_AUDITOR_ADDRESS`
- `NOVA_ACCOUNTING_TAX_AUDITOR_ADDRESS`

The bridge service must also have the same `NOVA_ACCOUNTING_AUDIT_SHARED_TOKEN`, its existing `NOVA_BRIDGE_API_TOKEN`, and a valid NOVA service JWT in `NOVA_API_TOKEN`. NOVA calls the bridge endpoint `POST /api/accounting/audit/assess` with `NOVA_ACCOUNTING_AUDIT_BRIDGE_TOKEN` matching `NOVA_BRIDGE_API_TOKEN`.

The bridge verifies the caller, verifies that the NOVA service JWT can access the company, and signs each uAgent message with HMAC-SHA256. The shared secret is never sent inside the message. Each agent verifies the signature before requesting ASI:One. The bridge sends only compact finding evidence; raw invoice files, bank account numbers and full ledger details are not sent to ASI:One.

The existing procurement agent runner and six procurement identities are unchanged. Do not reuse their seeds for accounting agents.


For the bridge-to-NOVA platform lookup, set `NOVA_AGENT_BRIDGE_TOKEN` on the NOVA API to the same private value as `NOVA_BRIDGE_API_TOKEN` on the bridge. The NOVA API's `NOVA_ACCOUNTING_AUDIT_BRIDGE_TOKEN` must also match the bridge's `NOVA_BRIDGE_API_TOKEN` so NOVA can call the authenticated accounting assessment endpoint.