# NOVA Accounting Audit uAgents

This is a separate three-agent Fetch.ai team and does not replace or rename the six procurement agents.

## Roles
- `ledger_auditor`: general-ledger balance and fiscal-period findings.
- `invoice_match_auditor`: supplier-invoice matching and review-age findings.
- `bank_reconciliation_auditor`: statement-balance and unmatched-transaction findings.

Each specialist receives only verified, company-scoped findings from NOVA. It uses ASI:One to explain those findings, returns a structured assessment, and has no direct database or financial write access.

## Runtime
Run `python -m scripts.run_accounting_audit_team` as a separate worker. Configure `NOVA_ACCOUNTING_LEDGER_AUDITOR_SEED`, `NOVA_ACCOUNTING_INVOICE_AUDITOR_SEED`, `NOVA_ACCOUNTING_BANK_AUDITOR_SEED`, and `ASI_ONE_API_KEY` (or `ASI1_API_KEY`) and `NOVA_ACCOUNTING_AUDIT_SHARED_TOKEN` (32+ random characters) as private environment variables. Set the same shared token on the NOVA API bridge and each agent process. The bridge bearer token is separate and must match `NOVA_BRIDGE_API_TOKEN` on the bridge and `NOVA_ACCOUNTING_AUDIT_BRIDGE_TOKEN` on NOVA. The agents use Agentverse mailbox networking and log their registered addresses at startup. Copy those addresses into the corresponding `NOVA_ACCOUNTING_*_AUDITOR_ADDRESS` values on the bridge service.

The existing procurement team runner and six procurement identities remain unchanged.
