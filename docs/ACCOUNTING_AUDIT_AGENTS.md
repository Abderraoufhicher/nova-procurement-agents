# NOVA Accounting Audit Agents (Fetch.ai + ASI:One)

This is a separate four-agent Fetch.ai team. It does not change the existing six-agent procurement roster.

## Roles

- **Accounting Audit Manager** — receives a verified NOVA finding and routes it to the correct specialist.
- **Ledger Auditor** — explains general-ledger balance and fiscal-period findings.
- **Invoice Match Auditor** — explains supplier invoice arithmetic and review-queue findings.
- **Bank Reconciliation Auditor** — explains statement-balance and unmatched-transaction findings.

The specialist agents do not calculate or alter the underlying accounting evidence. NOVA's deterministic, company-scoped audit rules remain the source of truth. The agents return structured explanations and recommended next steps. ASI:One (model identifier: asi1) consolidates those specialist outputs into a concise management summary in Arabic, French or English when ASI_ONE_API_KEY is configured.

## Safety boundaries

- The accounting team is separate from the procurement roster and has its own four Agentverse identities.
- The API bridge authenticates callers with the existing private NOVA_BRIDGE_API_TOKEN, checks company access against NOVA Platform, and sends a second private shared token to the accounting manager.
- Specialist responses always require human review.
- No agent posts or reverses journals, approves invoices, matches bank transactions, releases purchase orders or executes payments.
- Only finding title, rule, severity, concise description, recommendation and source identifiers are sent to the specialist team. Raw invoice files, bank account numbers and full ledger details are not sent to ASI:One.

## Agentverse and Render configuration

Create/register the four uAgents in Agentverse using the same Fetch.ai account and NOVA_AGENT_NETWORK selection as the procurement agents. Set their real mailbox addresses and unique seeds in Render:

- NOVA_ACCOUNTING_AUDIT_MANAGER_SEED
- NOVA_LEDGER_AUDITOR_SEED
- NOVA_INVOICE_MATCH_AUDITOR_SEED
- NOVA_BANK_RECONCILIATION_AUDITOR_SEED
- NOVA_ACCOUNTING_AUDIT_MANAGER_ADDRESS
- NOVA_LEDGER_AUDITOR_ADDRESS
- NOVA_INVOICE_MATCH_AUDITOR_ADDRESS
- NOVA_BANK_RECONCILIATION_AUDITOR_ADDRESS
- NOVA_ACCOUNTING_AGENT_SHARED_TOKEN (private random value, at least 32 characters)

The Render blueprint adds a separate worker named nova-accounting-audit-agents and adds the manager address/shared token plus ASI_ONE_API_KEY to the existing API bridge service. Do not reuse any procurement agent seed for an accounting identity.

## NOVA Platform connection

Set these environment variables on the NOVA API service:

- NOVA_ACCOUNTING_AGENT_BRIDGE_URL: the HTTPS base URL of the existing nova-agents-bridge Render web service.
- NOVA_ACCOUNTING_AGENT_BRIDGE_TOKEN: the same private value configured as NOVA_BRIDGE_API_TOKEN on that bridge.

The bridge's existing NOVA_API_TOKEN must remain a valid NOVA Platform JWT with access to the target company, and NOVA_BRIDGE_API_TOKEN must match NOVA's NOVA_AGENT_BRIDGE_TOKEN for the private event-ingestion path. Never place these values in source control.

When NOVA runs a manual audit or the scheduled audit sweep, it sends a bounded, minimal set of open findings to POST /api/accounting/audit. The bridge routes each finding through the Fetch.ai manager and returns specialist assessments plus the ASI:One management summary. NOVA stores the report with the finding and displays it in the Accounts dashboard. If the external team is unavailable, the deterministic NOVA finding remains visible and unchanged.

## Start and validate

Run: python -m agents.run_accounting_team

The launcher refuses to start if any seed, mailbox address or shared token is missing. It does not start or modify the procurement team.

CI checks the protocol, roster separation, imports, compilation and existing procurement tests. A successful CI run does not prove Agentverse registration or Render secrets are configured; complete the Agentverse and Render steps above before claiming live operation.
