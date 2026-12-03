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
2. Use the Codespaces terminal to create a virtual environment and install `requirements.txt`; this does not install software on the user's computer.
3. Configure the required seed phrases as Codespaces secrets or environment variables. Never paste real seed phrases into source files or chat.
4. Deploy the agents through Agentverse using its current browser workflow and free allowance.
5. Copy each deployed agent address into the corresponding environment variable.
6. Run the GitHub Actions validation workflow and review its result before continuing.

See [docs/AGENTS.md](docs/AGENTS.md) and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Important current limitation

The Supplier Research agent currently returns an explicit `research_provider_not_configured` status. It does not fabricate supplier names or claim that a live search has happened. A real supplier-data/search provider and source-verification workflow are still required.

## Development status

Phase 1 foundation is in progress. This repository is not yet a production-ready autonomous procurement system.
