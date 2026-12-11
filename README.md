# NOVA Procurement AI Agents

A modular procurement assistant built with Python and Fetch.ai uAgents, with a browser workspace and an authenticated API bridge.

## Project constraints

- Browser-based development and management; no software installation on the user's computer.
- GitHub Codespaces and Agentverse only within available free allowances.
- No paid API, subscription, or deployment service without explicit approval.
- All agent seeds and bridge credentials stay in private Codespaces secrets.
- Human approval is mandatory before purchase orders, supplier commitments, or financial actions.

## Implemented components

| Component | Current status |
|---|---|
| Procurement Manager | Single orchestrator; starts an RFQ team context and routes specialist work at the correct lifecycle stage |
| Quotation Analysis | Compares normalized supplier quotations by commercial and technical fit |
| Negotiation | Prepares counter-offer recommendations; no binding supplier commitments |
| Purchase Orders | Internal PO draft only after human-approved supplier award; release is blocked |
| Supplier Follow-up | Tracks acknowledgements, promised dates and delivery exceptions after PO exists |
| Inventory & Demand Forecasting | One combined uAgent for stock thresholds, replenishment and lead-time demand forecasts |
| RFQ team start API | Authenticated bridge endpoint that starts the six-agent lifecycle using NOVA RFQ/request IDs |
| Legacy supplier discovery and RFQ drafting | Excluded from the active roster and removed from public bridge task routes |
| Accounts & Finance workspace | Existing invoice intake, matching and approval workspace; verified accounting findings are explained by the shared ASI:One agent through the authenticated bridge |
| API bridge | Bearer authentication, constant-time token comparison, request limits, rate limiting, bounded manager timeout and JWT-authenticated event publishing to NOVA Platform |
| Audit log | SQLite metadata-only API trail |
| Configuration checker | Validates six unique agent seeds, six registered addresses, bridge token, platform HTTPS URL and JWT format without printing secrets |
| CI | Installs dependencies, imports the bridge, compiles Python and runs unit tests |

## Repository structure

```text
agents/
  api_bridge.py
  audit_log.py
  procurement_manager.py
  procurement_protocol.py
  procurement_rules.py
  quotation_analysis.py
  negotiation_agent.py
  purchase_order_agent.py
  follow_up_agent.py
  inventory_demand_agent.py
  run_procurement_team.py
  smoke_test_client.py
scripts/
  check_env.py
web/
  index.html
docs/
  AGENTS.md
  DEPLOYMENT.md
  SECURITY.md
  WORKSPACE.md
tests/
  test_procurement_rules.py
  test_agent_configuration.py
  test_workspace.py
.github/workflows/
  validate.yml
.env.example
requirements.txt
README.md
```

## NOVA Platform integration (JWT)

The agent bridge sends signed-in agent results back to the FastAPI platform:

- `NOVA_API_URL=https://nova-api-xpv0.onrender.com`
- `NOVA_API_TOKEN` is a **JWT access token issued by NOVA Platform** (not the bridge token). The JWT user must have an active membership in a procurement company.
- The bridge posts events to `POST /agents/events` with `Authorization: Bearer <NOVA_API_TOKEN>`.
- The platform exposes `GET /procurement/companies` for the smoke test to confirm the JWT user's company access.
- RFQ team start messages carry `company_id` and the original `purchase_request_id`, so persisted events remain traceable to the source request and RFQ.
- Supported persisted event types include request/agent status, received quotations, quotation analysis, PO drafts, purchase orders, negotiation, follow-up, inventory and demand forecast.
- Event keys are unique per company. Repeated delivery of the same event is idempotent; reusing a key with different content is rejected.

The JWT currently follows NOVA Platform's normal access-token expiry (60 minutes by default). Obtain a fresh token through the platform login when it expires and update the Codespaces secret. For longer operational windows, the platform administrator may set `ACCESS_TOKEN_EXPIRE_MINUTES=1440` in Render (the platform enforces a 24-hour maximum). Do not use an employee password or JWT in source code or commit it.

## Run and verify

1. Open this repository in GitHub Codespaces. Copy `.env.example` to `.env` only if using a local Codespace environment file; `.env` is ignored by Git. In a Codespace, prefer Codespaces Secrets for all seeds and tokens.
2. Set all six unique agent seeds, six Agentverse mailbox addresses, `NOVA_BRIDGE_API_TOKEN`, `NOVA_API_URL`, `NOVA_API_TOKEN`, the Accounts workspace secrets and `NOVA_SMOKE_TEST_SEED`. The `NOVA_BRIDGE_API_TOKEN` authenticates browser-to-agent requests; `NOVA_API_TOKEN` authenticates agent-to-platform requests. They are different credentials.
3. Install requirements and validate configuration:
   ```bash
   pip install -r requirements.txt
   python scripts/check_env.py
   ```
4. Register the six approved agents in Agentverse using **Connect → Mailbox** and configure their real addresses in the environment.
5. Start all six agents and the authenticated bridge:
   ```bash
   python -m agents.run_procurement_team
   ```
6. In a second Codespaces terminal, verify the platform JWT, active company membership, `/agents/events` persistence and the six-agent message routes:
   ```bash
   python -m agents.smoke_test_client
   ```
   The smoke test writes one clearly labelled `NOVA-AGENT-SMOKE-TEST` event to the first company accessible to the JWT user. It does not contact suppliers or release a PO.
7. Open forwarded port 8080 and enter `NOVA_BRIDGE_API_TOKEN` in the browser workspace's password field.

The six-agent roster and lifecycle are in [docs/SIX_AGENT_WORKFLOW.md](docs/SIX_AGENT_WORKFLOW.md). Detailed setup notes are in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). See [docs/WORKSPACE.md](docs/WORKSPACE.md), [docs/AGENTS.md](docs/AGENTS.md), and [docs/SECURITY.md](docs/SECURITY.md).

## Accounting AI Audit — shared ASI:One

The Accounts workspace uses the same single ASI:One model (`asi1`) already used by the procurement assistant. Accounting Manager, Ledger Auditor, Invoice Match Auditor and Bank Reconciliation Auditor are scoped specialist roles handled by that shared model; they are not separate uAgents or Agentverse identities. No extra accounting worker, seeds, mailbox addresses or Agentverse registration are required.

See [docs/ACCOUNTING_AUDIT_AGENTS.md](docs/ACCOUNTING_AUDIT_AGENTS.md) for the shared-agent architecture, data flow and safety boundaries.


## Accounts & Finance

- Individual employee login with Accounts Clerk, Accounts Manager and read-only Procurement Viewer roles.
- Upload supplier invoices as PDF or capture phone photos, including iPhone HEIC/HEIF; images are converted into PDF. Duplicate supplier/invoice numbers are rejected.
- Optional Arabic/English OCR extracts up to five pages when Tesseract and language packs are installed in Codespaces. OCR output is a draft for manual verification.
- Three-way matching compares supplier and currency on the approved PO header, invoice lines against PO lines and GRN received quantities, unit prices, and invoice subtotal/VAT/total arithmetic.
- Manager-only approval/rejection, installment scheduling, external payment reference recording, audit history and reports by currency/supplier.
- PO headers/lines and GRN receipts are currently entered manually by an Accounts Manager from approved source documents. Direct synchronization with procurement/inventory agents, durable cloud storage, malware scanning and tax-jurisdiction configuration remain future work.
- No bank transfers or payments are executed by NOVA.

## Safety and limitations

- Supplier discovery is manual through NOVA's category-based supplier directory. The agent repository does not perform supplier research.
- The bridge is intended to be served from the same private Codespaces origin as the UI. Keep the forwarded port private and use HTTPS.
- The SQLite audit trail stores metadata only and is local to the Codespace; it is not a production backup.
- Purchase orders remain drafts. There is no automated PO release, payment or supplier commitment.
- CI validates installation/imports, compilation and unit tests. It does not prove that the user's Agentverse mailboxes or live Codespace are configured.
- The repository is currently public. Make it private if it will contain operational code or business data. Because earlier history included hard-coded seed phrases, rotate any such seed ever used; changing visibility alone does not invalidate old credentials.

## Current delivery state

The approved NOVA operating model is documented in [docs/SIX_AGENT_WORKFLOW.md](docs/SIX_AGENT_WORKFLOW.md). It contains six active procurement agents only. Supplier Research and RFQ Management are excluded; Inventory and Demand Forecasting are combined into one agent. The runtime still requires private seeds, Agentverse mailbox registration, a running bridge and a successful end-to-end smoke test before operational use.


## Phase 4 — Admin workspace and Excel

- Open the Accounts entry point in the browser workspace and sign in with an employee account. The role determines the dashboard: Purchase Officer, Purchase Manager, Accounts Clerk, Accounts Manager or read-only Procurement Viewer.
- Purchase Officers submit purchase requests. Purchase Managers review, approve/reject and may record the PO reference only after approval.
- Accounts roles manage invoice intake, three-way matching, invoice approvals and payment schedules. Purchase-only roles cannot access invoice/payment endpoints or finance workbook sheets.
- The Excel button downloads a workbook with separate sheets. Workbook contents are scoped by role to avoid exposing invoice/payment information to procurement-only users.
- Accounts Managers can create an encrypted backup from the dashboard. Configure `NOVA_BACKUP_ENCRYPTION_KEY` as a Codespaces secret first. The downloaded `.novabackup` file uses AES-256-GCM and contains a SQLite snapshot, invoice documents and audit database. Keep the encryption key separately from the backup file.
- Dashboard alerts are generated for overdue purchase requests, overdue invoices, invoice approval/matching exceptions and invoices due within seven days. These are in-app alerts, not email/SMS push notifications.
- Purchase request history and invoice history preserve business events; the API audit trail records request metadata only.

See [docs/PHASE4.md](docs/PHASE4.md) for setup and limitations.


## Live NOVA Platform company and event link

Before using any of the six task tools, enter the **NOVA_BRIDGE_API_TOKEN** in the workspace and load the company list. The bridge calls the platform's authenticated `GET /procurement/companies` endpoint using the server-side `NOVA_API_TOKEN`; the platform JWT is never sent to the browser. Select the company that owns the purchase request. The workspace adds its `company_id` to the task request automatically.

The bridge validates that the selected company is accessible to the JWT user before contacting an agent. After a successful agent response, it posts an idempotent event to `POST /agents/events` using the same JWT. The response includes `platform_event_status` (`persisted` or `not_confirmed`); do not treat an agent result as durably recorded when the status is not `persisted`.

For direct RFQ-team start requests, include both `company_id` and the original `purchase_request_id` alongside `rfq_id`, `request_number`, `items` and `supplier_names`. The platform event retains the original purchase request and RFQ references.

The agent bridge and the NOVA Platform use two different credentials:
- `NOVA_BRIDGE_API_TOKEN`: random bridge password entered in the browser workspace.
- `NOVA_API_TOKEN`: short-lived JWT access token issued by NOVA Platform for a user with an active procurement company membership. Store it only as a Codespaces secret or private server environment variable; refresh it after expiry. Never paste it into the browser workspace or commit it.

The `/api/platform/companies` route and all task routes require the bridge bearer token. The platform JWT is used only by the bridge server for platform-to-platform calls.


## uAgents network selection

- All six active agents read one shared `NOVA_AGENT_NETWORK` setting through `agents/network_config.py`.
- The default is `testnet`, avoiding an unintended attempt to fund Mainnet Almanac registration during development.
- Allowed values are `testnet` and `mainnet`; invalid values stop agent initialization rather than silently selecting a network.
- Set `NOVA_AGENT_NETWORK=mainnet` only when the organization intentionally chooses Mainnet and has arranged any required Almanac registration funding.
- Changing the setting does not change agent seeds or derived addresses. Verify mailbox/Agentverse connectivity and cross-agent messaging after switching networks; Mainnet and Testnet registrations are not interchangeable.
