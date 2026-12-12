# NOVA Accounting AI Audit — shared ASI:One agent

The Accounts department uses the **same single ASI:One intelligence agent** already used by the NOVA procurement assistant. No additional Agentverse identities, uAgents processes, mailbox addresses, seeds, or separate Render worker are required for accounting.

## Shared agent and specialist roles

The shared ASI:One agent serves both domains through separate, explicitly scoped prompts:

- **Procurement support:** existing procurement planning and specialist workflow.
- **Accounting Audit Manager:** coordinates explanations and management summaries for verified NOVA accounting findings.
- **Ledger Auditor role:** explains journal-balance, ledger-integrity and fiscal-period findings.
- **Invoice Match Auditor role:** explains supplier-invoice arithmetic, tax totals and review-queue findings.
- **Bank Reconciliation Auditor role:** explains statement-balance differences and unmatched bank transactions.
- **Tax Auditor role:** explains verified tax-rate, tax-total and tax-period findings.

The four specialist roles and the Accounting Audit Manager are logical responsibilities handled by the one ASI:One model. The manager's management summary is returned separately and stored by NOVA as the fifth report. None of these roles is separately registered or independently running as a network agent.

## Data flow

1. NOVA runs its deterministic, company-scoped accounting checks. NOVA remains the source of truth for findings and severity.
2. The authenticated NOVA API bridge validates the selected company against the central platform.
3. The bridge sends only bounded finding metadata to the existing ASI:One agent using model `asi1`.
4. The response is validated against the submitted finding IDs and specialist-role keys, then returned to NOVA for storage and display in the Accounts dashboard.
5. If ASI:One is unavailable or returns incomplete results, NOVA's deterministic findings remain available; the report is marked partial or the bridge returns a controlled error.

## Required configuration

Only the existing bridge configuration is needed:

- `ASI_ONE_API_KEY` (or the already-supported legacy `ASI1_API_KEY`) on the existing `nova-agents-bridge` Render service.
- Existing NOVA bridge authentication and platform company-access credentials.
- NOVA API service variables `NOVA_ACCOUNTING_AGENT_BRIDGE_URL` and `NOVA_ACCOUNTING_AGENT_BRIDGE_TOKEN`, configured privately as documented by NOVA.

Do **not** create an accounting-specific Render worker or configure accounting Agentverse seeds, addresses, or shared tokens. The existing procurement uAgents deployment remains unchanged.

## Safety boundaries

- The AI receives only finding IDs, rule codes, severity, concise descriptions, recommendations and limited source identifiers.
- Raw invoice files, bank account numbers and full ledger details are not sent to ASI:One.
- ASI:One explains verified evidence; it must not invent facts or calculate a replacement for NOVA's deterministic controls.
- The model cannot post or reverse journals, approve invoices, reconcile transactions, alter records, release purchase orders, or execute payments.
- Every recommendation requires human review and authorized action inside NOVA.
