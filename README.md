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
| Audit log | SQLite metadata-only event trail; never stores request payloads or secrets |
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

Detailed steps and required variables are in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). See [docs/WORKSPACE.md](docs/WORKSPACE.md), [docs/AGENTS.md](docs/AGENTS.md), and [docs/SECURITY.md](docs/SECURITY.md).

## Accounts & Finance invoice workflow\n\n- Accounts staff can upload a supplier invoice as PDF or capture one image from a phone (JPG/PNG/WEBP); image uploads are converted to PDF on the server.\n- Required invoice metadata includes supplier, invoice number, PO reference, invoice date, due date, currency and total amount. Duplicate supplier + invoice-number pairs are rejected.\n- Every new invoice enters `pending_review`. The register can be filtered by PO reference and the stored PDF can be downloaded.\n- Invoice files and the SQLite register are stored in the Codespace under `data/accounts/` by default (override with `NOVA_ACCOUNTS_DATA_DIR` and `NOVA_ACCOUNTS_DB_PATH`). This is workspace-local storage, not durable cloud storage or a backup; protect and back it up before business use.\n- OCR is optional and requires Tesseract in Codespaces. PO and GRN evidence is currently entered manually by a manager; direct agent synchronization and durable cloud storage remain future work. The application never executes payments.\n\n## Safety and limitations

- Supplier search is public-web lead discovery, not supplier verification. Validate legal identity, product specifications, MTC/certificates, stock, contact details and delivery independently.
- The bridge is intended to be served from the same private Codespaces origin as the UI. Keep the forwarded port private and use HTTPS.
- The SQLite audit trail stores metadata only and is local to the Codespace; it is not a production backup.
- Purchase orders remain drafts. There is no automated PO release, payment or supplier commitment.
- CI validates installation/imports, compilation and unit tests. It does not prove that the user's Agentverse mailboxes or live Codespace are configured.
- The repository is currently public. Make it private if it will contain operational code or business data. Because earlier history included hard-coded seed phrases, rotate any such seed ever used; changing visibility alone does not invalidate old credentials.

## Current delivery state

The source code for the nine agents, browser workspace, authenticated bridge, supplier lead discovery adapter, environment checker and metadata audit log is committed. The project still needs private Codespaces secrets, mailbox registration, running processes and a real end-to-end smoke test before operational use. Durable business records, user roles and a formal multi-person approval workflow remain future production work. Not production-ready.
