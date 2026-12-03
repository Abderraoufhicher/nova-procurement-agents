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
| Procurement Manager agent | Routes all eight specialist request types and relays results |
| Supplier Research agent | Secure request handling; live supplier search provider still required |
| Quotation Analysis agent | Implemented; ranks comparable quotes by total price then lead time |
| RFQ agent | Implemented; prepares reviewable RFQ email drafts and checklists |
| Negotiation agent | Implemented; prepares human-reviewed counteroffer drafts from user-supplied targets |
| Purchase Order agent | Implemented; creates drafts only and hard-blocks release pending human approval |
| Follow-up agent | Implemented; records PO status and flags overdue promised dates |
| Inventory agent | Implemented; records stock and calculates reorder review alerts |
| Demand Forecast agent | Implemented; transparent moving-average baseline and reorder-point estimate |
| Shared message models | Contracts for all specialist workflows implemented |
| Procurement rules | Currency/quantity validation and human-approval guard implemented |
| Smoke-test client | Added for end-to-end agent routing checks |
| Browser workspace | Connected to authenticated API bridge with bearer token and response review |
| CI validation | Python compilation and unit tests; latest checked run #78 succeeded |

## Remaining integration work

- Connect a verified supplier discovery provider and capture source URLs and retrieval timestamps.
- Build and secure a private bridge between the browser workspace and the Procurement Manager.
- Complete authorized human approval workflow and audit trail for purchase orders.
- Add external integrations only after selecting a free/approved provider and defining access controls.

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

The static workspace can be previewed in Codespaces without installing anything on the user's device. See [docs/WORKSPACE.md](docs/WORKSPACE.md), [docs/AGENTS.md](docs/AGENTS.md), [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), and [docs/SECURITY.md](docs/SECURITY.md).

## Important current limitations

- Supplier Research uses optional no-key public web discovery through DuckDuckGo. Results are leads only, explicitly unverified, and include source URLs and retrieval timestamps.
- The browser workspace submits validated requests through `agents/api_bridge.py`; the bridge requires a 32+ character bearer token and calls the Manager query interface. Live end-to-end operation still requires Codespaces secrets and Agentverse mailbox registration.
- The quotation analysis ranks only on comparable price and delivery time. Payment terms are displayed for human review and are not automatically scored.
- The PO approval guard is a reusable validation function, not yet a complete PO issuance workflow.
- The repository is currently public. Review repository visibility and rotate any seed that may have been used in earlier commits.

## Development status

The nine-agent code foundation and static browser workspace are implemented. CI checks compile Python and run unit tests; this is not an end-to-end Agentverse test. Agentverse runtime validation, secret configuration, persistent audit storage, and full PO approval workflow remain. The system is not production-ready. The system is not production-ready.
