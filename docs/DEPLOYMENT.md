# Browser-only deployment guide

## Cost and installation constraints

Use GitHub Codespaces and Fetch.ai Agentverse mailbox features only within their currently available free allowances. Check the remaining quota before starting or leaving a Codespace running. Do not enable paid billing, paid APIs or paid hosting without explicit approval.

No software needs to be installed on the user's computer. The Python environment and commands run inside the browser-opened Codespace.

## Required configuration

The `.env.example` file documents variable names. Set real values as Codespaces secrets/environment variables or in a private, untracked `.env` file inside the Codespace:

- `NOVA_PROCUREMENT_MANAGER_SEED`
- `NOVA_SUPPLIER_RESEARCH_SEED`
- `NOVA_QUOTATION_ANALYSIS_SEED`
- `NOVA_RFQ_AGENT_SEED`
- `NOVA_NEGOTIATION_AGENT_SEED`
- `NOVA_PURCHASE_ORDER_SEED`
- `NOVA_FOLLOW_UP_SEED`
- `NOVA_INVENTORY_SEED`
- `NOVA_DEMAND_FORECAST_SEED`
- `NOVA_SUPPLIER_RESEARCH_ADDRESS` (used by Manager)
- `NOVA_QUOTATION_ANALYSIS_ADDRESS` (used by Manager)
- `NOVA_RFQ_AGENT_ADDRESS` (used by Manager)
- `NOVA_NEGOTIATION_AGENT_ADDRESS` (used by Manager)
- `NOVA_PURCHASE_ORDER_ADDRESS` (used by Manager)
- `NOVA_FOLLOW_UP_AGENT_ADDRESS` (used by Manager)
- `NOVA_INVENTORY_AGENT_ADDRESS` (used by Manager)
- `NOVA_DEMAND_FORECAST_AGENT_ADDRESS` (used by Manager)
- `NOVA_PROCUREMENT_MANAGER_ADDRESS` (used by all specialist agents and the smoke-test client)

Use a separate private seed for each agent. Never use the example placeholders, commit real seeds, or paste them into chat.

## Browser workflow

1. Open this repository in GitHub Codespaces from the browser.
2. In the Codespaces terminal, create a Python virtual environment and install dependencies from `requirements.txt`. This installs only inside the cloud Codespace, not on the user's device.
3. Set the manager and all specialist seed variables securely, including `NOVA_QUOTATION_ANALYSIS_SEED`, `NOVA_RFQ_AGENT_SEED`, `NOVA_NEGOTIATION_AGENT_SEED`, `NOVA_PURCHASE_ORDER_SEED`, `NOVA_FOLLOW_UP_SEED`, `NOVA_INVENTORY_SEED` and `NOVA_DEMAND_FORECAST_SEED`.
4. Start the Supplier Research agent first with `python -m agents.supplier_research`.
5. Open the Agent Inspector URL printed in the Codespaces terminal. In Agentverse, connect this agent using **Connect → Mailbox** and finish the mailbox setup.
6. Copy its `agent1q...` address into `NOVA_SUPPLIER_RESEARCH_ADDRESS` for the Manager.
7. Start the Procurement Manager with `python -m agents.procurement_manager`.
8. Start the Quotation Analysis agent with `python -m agents.quotation_analysis` and connect it separately using **Connect → Mailbox**.
9. Start the RFQ agent with `python -m agents.rfq_agent` and connect it separately using **Connect → Mailbox**.
10. Start the Negotiation agent with `python -m agents.negotiation_agent` and connect it separately using **Connect → Mailbox**.
11. Start the Purchase Order agent with `python -m agents.purchase_order_agent` and connect it separately using **Connect → Mailbox**.
12. Start the Follow-up agent with `python -m agents.follow_up_agent` and connect it separately using **Connect → Mailbox**.
13. Start the Inventory agent with `python -m agents.inventory_agent` and connect it separately using **Connect → Mailbox**.
14. Start the Demand Forecast agent with `python -m agents.demand_forecast_agent` and connect it separately using **Connect → Mailbox**.
15. Connect the Manager separately using **Connect → Mailbox**. Each agent needs its own mailbox connection.
16. Copy the Manager's `agent1q...` address into `NOVA_PROCUREMENT_MANAGER_ADDRESS` for all specialist agents, then restart them so the address is loaded.
17. Copy the Quotation Analysis address into `NOVA_QUOTATION_ANALYSIS_ADDRESS` for the Manager and restart the Manager.
18. Copy the RFQ Agent address into `NOVA_RFQ_AGENT_ADDRESS` for the Manager and restart the Manager.
19. Copy the Negotiation Agent address into `NOVA_NEGOTIATION_AGENT_ADDRESS` for the Manager and restart the Manager.
20. Copy the Purchase Order Agent address into `NOVA_PURCHASE_ORDER_ADDRESS` for the Manager and restart the Manager.
21. Copy the Follow-up, Inventory and Demand Forecast agent addresses into `NOVA_FOLLOW_UP_AGENT_ADDRESS`, `NOVA_INVENTORY_AGENT_ADDRESS` and `NOVA_DEMAND_FORECAST_AGENT_ADDRESS` for the Manager, then restart the Manager.
22. Set a separate `NOVA_SMOKE_TEST_SEED` and run `python -m agents.smoke_test_client`.
23. Open the smoke-test client's Inspector URL and connect it using **Connect → Mailbox**. The client sends a clearly labelled test request through the Manager and logs the returned status. The expected supplier result is `research_provider_not_configured`; the RFQ result should be `draft_prepared`; the negotiation result should be `draft_prepared`; the PO result must show `approval_required=true` and `release_allowed=false`; follow-up, inventory and forecast should return their respective status messages.

The manager and specialist agents use `mailbox=True`, so they do not require a public `127.0.0.1` endpoint. Agentverse mailbox queues messages while an agent is offline, but the Codespace process must be running to handle them.

## Validation

GitHub Actions runs Python compilation and standard-library unit tests on pushes and pull requests. Review the workflow result before proceeding.

## Current functional boundary

The Supplier Research agent currently acknowledges requests but has no live supplier search provider. Do not treat its response as completed market research. A verified supplier-data/search provider and source-capture process must be integrated before sourcing work is considered complete.
