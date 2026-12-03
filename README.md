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
| Procurement Manager | Routes eight specialist request types; native message handlers and synchronous query handlers |
| Supplier Research | Optional no-key DDGS public search; results carry source URL/time and are explicitly unverified |
| Quotation Analysis | Compares normalized quotations by comparable total price and delivery time |
| RFQ | Prepares RFQ drafts and checklists; does not email suppliers |
| Negotiation | Prepares counteroffer drafts; does not contact suppliers |
| Purchase Order | Draft only; Manager forces `approval_required=true` and `release_allowed=false` |
| Follow-up | Tracks PO updates and overdue promised dates |
| Inventory | Reorder review alerts and suggested quantities |
| Demand Forecast | Transparent moving-average and reorder-point baseline |
| Browser workspace | Eight procurement workflow forms plus Accounts & Finance invoice intake, JSON validation, bearer-authenticated submission and response review |
| Accounts & Finance | Individual staff login and roles, PDF/photo upload (including iPhone HEIC/HEIF), optional Arabic/English OCR, invoice/PO/GRN three-way matching, approval workflow, installment schedule, external payment recording and financial reports |
| API bridge | Same-origin FastAPI app, bearer auth, constant-time token comparison, request limits, rate limit and bounded manager timeout |
| Audit log | SQLite metadata-only API trail plus invoice and purchase-request event histories |
| Phase 4 admin workspace | Separate procurement/accounts dashboards, purchase-request approvals, employee role management, overdue and invoice alerts |
| Excel exports | Role-scoped multi-sheet XLSX exports for purchase requests, POs, suppliers, invoices, payments, GRN/PO/invoice lines and audit histories |
| Encrypted backups | On-demand AES-256-GCM encrypted archive of the SQLite database, invoice documents and audit database |
| Configuration checker | Validates required unique seeds, Agentverse addresses and bridge token without printing secret values |
| CI | Installs dependencies, imports the bridge, compiles Python and runs unit tests |

## Repository structure

```text
agents/
  api_bridge.py
  audit_log.py
  procurement_manager.py
  procurement_protocol.py
  procurement_rules.py
  supplier_research.py
  quotation_analysis.py
  rfq_agent.py
  negotiation_agent.py
  purchase_order_agent.py
  follow_up_agent.py
  inventory_agent.py
  demand_forecast_agent.py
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

## Browser-only deployment

1. Open this repository in GitHub Codespaces.
2. Add all private seeds, Agentverse addresses and `NOVA_BRIDGE_API_TOKEN` as Codespaces secrets.
3. Install requirements inside the Codespace, then run `python scripts/check_env.py`.
4. Start each specialist, register it in Agentverse using **Connect → Mailbox**, and set its address for the Manager.
5. Start the Manager and then the bridge:
   ```bash
   uvicorn agents.api_bridge:app --host 0.0.0.0 --port 8080
   ```
6. Open forwarded port 8080 and enter the bridge token in the page's password field.

The six-agent roster and lifecycle are in [docs/SIX_AGENT_WORKFLOW.md](docs/SIX_AGENT_WORKFLOW.md). Detailed setup notes are in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). See [docs/WORKSPACE.md](docs/WORKSPACE.md), [docs/AGENTS.md](docs/AGENTS.md), and [docs/SECURITY.md](docs/SECURITY.md).

## Accounts & Finance

- Individual employee login with Accounts Clerk, Accounts Manager and read-only Procurement Viewer roles.
- Upload supplier invoices as PDF or capture phone photos, including iPhone HEIC/HEIF; images are converted into PDF. Duplicate supplier/invoice numbers are rejected.
- Optional Arabic/English OCR extracts up to five pages when Tesseract and language packs are installed in Codespaces. OCR output is a draft for manual verification.
- Three-way matching compares supplier and currency on the approved PO header, invoice lines against PO lines and GRN received quantities, unit prices, and invoice subtotal/VAT/total arithmetic.
- Manager-only approval/rejection, installment scheduling, external payment reference recording, audit history and reports by currency/supplier.
- PO headers/lines and GRN receipts are currently entered manually by an Accounts Manager from approved source documents. Direct synchronization with procurement/inventory agents, durable cloud storage, malware scanning and tax-jurisdiction configuration remain future work.
- No bank transfers or payments are executed by NOVA.

## Safety and limitations

- Supplier search is public-web lead discovery, not supplier verification. Validate legal identity, product specifications, MTC/certificates, stock, contact details and delivery independently.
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
