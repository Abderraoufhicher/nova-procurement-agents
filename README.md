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
| Procurement Manager agent | Request routing and response relay implemented |
| Supplier Research agent | Request handling implemented; live supplier search provider not connected |
| Shared message models | Implemented |
| Quotation comparison rules | Implemented; same-currency validation and transparent price/lead-time ordering |
| Purchase-order approval guard | Implemented as a reusable validation rule |
| Automated syntax and unit-test workflow | Added; awaiting first GitHub Actions run |

## Planned specialist agents

1. Procurement Manager — coordinates workflow and agent requests.
2. Supplier Research — discovers and verifies suppliers from approved sources.
3. RFQ — prepares request-for-quotation packages.
4. Quotation Analysis — compares price, delivery, validity and payment terms.
5. Negotiation — prepares recommendations; never contacts suppliers autonomously.
6. Purchase Order — prepares drafts; cannot release without human approval.
7. Follow-up — tracks order confirmations and delivery updates.
8. Inventory Management — monitors stock and reorder thresholds.
9. Demand Forecasting — forecasts material requirements from supplied history.

## Repository structure

```text
agents/
  __init__.py
  procurement_manager.py
  procurement_protocol.py
  procurement_rules.py
  supplier_research.py
  quotation_analysis.py
  smoke_test_client.py
docs/
  AGENTS.md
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
5. Exchange the two `agent1q...` addresses through the documented environment variables.
6. Keep the Codespace running while the agents need to process messages; mailbox mode queues messages while disconnected.

See [docs/AGENTS.md](docs/AGENTS.md), [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), and [docs/SECURITY.md](docs/SECURITY.md).

## Important current limitation

The Supplier Research agent currently returns an explicit `research_provider_not_configured` status. It does not fabricate supplier names or claim that a live search has happened. A real supplier-data/search provider and source-verification workflow are still required.

## Development status

Phase 1 foundation is in progress. This repository is not yet a production-ready autonomous procurement system.
