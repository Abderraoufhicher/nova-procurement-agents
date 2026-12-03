# NOVA Procurement AI Agents

A browser-managed, modular procurement assistant built with Python and Fetch.ai uAgents.

## Project constraints

- Browser-based development and management; no software installation on the user's computer.
- Use GitHub Codespaces and Agentverse only within available free allowances.
- No paid API, subscription, or deployment service may be enabled without the user's explicit approval.
- Keep all seed phrases and credentials in deployment environment secrets. Never commit them.
- Human approval is mandatory before purchase orders, supplier commitments, or financial actions.

## Current implementation

| Component | Status |
|---|---|
| Procurement Manager agent | Routes supplier research, RFQ and quotation analysis requests; relays results |
| Supplier Research agent | Secure request handling; live supplier search provider still required |
| Quotation Analysis agent | Implemented; ranks comparable quotes by total price then lead time |
| RFQ agent | Implemented; prepares reviewable RFQ email drafts and checklists |
| Negotiation agent | Implemented; prepares human-reviewed counteroffer drafts from user-supplied targets |
| Purchase Order agent | Implemented; creates drafts only and hard-blocks release pending human approval |
| Follow-up agent | Implemented; records PO status and flags overdue promised dates |
| Inventory agent | Implemented; records stock and calculates reorder review alerts |
| Demand Forecast agent | Implemented; transparent moving-average baseline and reorder-point estimate |
| Shared message models | Supplier research, RFQ and quotation analysis contracts implemented |
| Procurement rules | Currency/quantity validation and human-approval guard implemented |
| Smoke-test client | Added for end-to-end agent routing checks |
| CI validation | Python compilation and unit tests; recent runs successful |

## Planned specialist agents

1. Procurement Manager — coordinates workflow and agent requests.
2. Supplier Research — add verified live supplier discovery and source capture.
4. Purchase Order — prepare drafts; cannot release without human approval.
5. Follow-up — track order confirmations and delivery updates.
6. Inventory Management — monitor stock and reorder thresholds.
7. Demand Forecasting — forecast material requirements from supplied history.

## Repository structure

```text
agents/
  __init__.py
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
docs/
  AGENTS.md
  DEPLOYMENT.md
  SECURITY.md
tests/
  test_procurement_rules.py
.github/workflows/
  validate.yml
.env.example
requirements.txt
README.md
```

## Browser-only setup

1. Open the repository in GitHub Codespaces from the browser.
2. Create the Python environment and install `requirements.txt` inside the Codespace only.
3. Configure separate private agent seeds as environment secrets.
4. Run each agent in Codespaces and connect it to Agentverse using its Inspector link and **Connect → Mailbox**.
5. Exchange the `agent1q...` addresses through the documented environment variables.
6. Keep the Codespace running while agents need to process messages; mailbox mode queues messages while disconnected.

See [docs/AGENTS.md](docs/AGENTS.md), [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), and [docs/SECURITY.md](docs/SECURITY.md).

## Important current limitations

- Supplier Research currently returns `research_provider_not_configured`; it does not fabricate suppliers or claim a live search occurred.
- Supplier Research still needs a live provider. The remaining gaps are real supplier sourcing, full approval interface and external integrations.
- The quotation analysis ranks only on comparable price and delivery time. Payment terms are displayed for human review and are not automatically scored.
- The PO approval guard is a reusable validation function, not yet a complete PO issuance workflow.

## Development status

The core routing, RFQ drafting and quotation-analysis foundation is implemented and CI-tested. The full nine-role procurement system is not yet production-ready.
