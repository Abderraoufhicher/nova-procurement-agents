# NOVA Accounting Audit uAgents

This is a separate three-agent Fetch.ai team and does not replace or rename the six procurement agents.

## Roles
- `ledger_auditor`: general-ledger balance and fiscal-period findings.
- `invoice_match_auditor`: supplier-invoice matching and review-age findings.
- `bank_reconciliation_auditor`: statement-balance and unmatched-transaction findings.

Each specialist receives only verified, company-scoped findings from NOVA. It uses ASI:One to explain those findings, returns a structured assessment, and has no direct database or financial write access.

## Runtime
Run `python -m scripts.run_accounting_audit_team` as a separate worker. Configure `NOVA_ACCOUNTING_LEDGER_AUDITOR_SEED`, `NOVA_ACCOUNTING_INVOICE_AUDITOR_SEED`, `NOVA_ACCOUNTING_BANK_AUDITOR_SEED`, and `ASI_ONE_API_KEY` (or `ASI1_API_KEY`) as private environment variables. The agents use Agentverse mailbox networking and log their registered addresses at startup. Copy those addresses into the corresponding `NOVA_ACCOUNTING_*_AUDITOR_ADDRESS` values on the bridge service.

The existing procurement team runner and six procurement identities remain unchanged.
