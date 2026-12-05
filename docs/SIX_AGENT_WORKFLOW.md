# NOVA Procurement — Six-Agent Operating Model

NOVA uses one coordinated procurement team. The Procurement Manager Agent is the orchestrator; the other five agents are specialists. The roster is intentionally fixed:

1. **Procurement Manager Agent** — opens the RFQ workflow, coordinates tasks and enforces lifecycle gates.
2. **Quotation Analysis Agent** — compares supplier quotations for commercial and technical fit.
3. **Negotiation Agent** — compares the current offer with supplied, verified historical prices for matching currency/material/specification/unit; reports the number and date/source of records and derives a benchmark only when comparable records exist. It prepares counter-offer recommendations and draft messages; it cannot commit terms.
4. **Purchase Orders Agent** — prepares a draft PO only after a human-approved supplier award; it cannot issue or release the PO.
5. **Supplier Follow-up Agent** — monitors supplier confirmations and delivery progress after a PO exists.
6. **Inventory & Demand Forecasting Agent** — one combined specialist for stock thresholds, replenishment signals and lead-time demand forecasts.

## Explicit exclusions

- Supplier Research Agent is not part of the roster. Supplier discovery is a manually maintained, category-based supplier directory inside NOVA.
- RFQ Management Agent is not part of the roster. RFQ creation, supplier selection, preview and sending are controlled by the NOVA Procurement application.
- The old supplier and rfq task routes are removed from the authenticated bridge. Legacy source files may remain in Git history but must not be launched or advertised as active agents.
- Inventory and demand forecasting run as one uAgent process (agents.inventory_demand_agent), not two separate agents.

## Coordinated RFQ lifecycle

The Procurement Manager accepts an RFQ start event with the NOVA RFQ ID, purchase-request number, requested items and selected suppliers. It records the workflow context and returns six agent states:

| Agent | Initial state | Activation point |
|---|---|---|
| Procurement Manager | active | RFQ creation |
| Quotation Analysis | waiting_for_quotes | Supplier quotations are recorded |
| Negotiation | waiting_for_analysis | Comparison is available |
| Purchase Orders | waiting_for_human_award | Human approves the supplier award |
| Supplier Follow-up | waiting_for_po | Approved PO exists |
| Inventory & Demand Forecasting | waiting_for_stock_data | Stock and consumption history are available |

The manager is the sole coordinator. The NOVA database remains the system of record; agents do not connect directly to it. Historical price records must be retrieved from NOVA's purchase-order and quotation history by the authenticated platform/bridge and passed into negotiation requests. The agent filters for comparable currency, material, specification and unit, and explicitly reports when no comparable history is available; it must never invent past prices. This protocol capability does not itself create the database retrieval integration. Use the RFQ ID and purchase-request number as correlation identifiers in every event.

## Human approval boundaries

Agents may analyse, recommend, draft and alert. They must never autonomously award a supplier, issue/release a purchase order, approve an invoice, commit funds or make a payment. A person must review and approve each consequential action. Negotiation outputs are proposals only.

## Local setup

1. Add six unique private seeds and six Agentverse addresses from .env.example to the local environment or Codespaces secrets.
2. Configure NOVA_BRIDGE_API_TOKEN, the Accounts session secrets, and the bridge settings.
3. Install dependencies and run python scripts/check_env.py.
4. Start all six agents and the authenticated bridge with:

   ```bash
   python -m agents.run_procurement_team
   ```

5. Keep the bridge private; configure NOVA backend with its base URL and bearer token. Never put agent seeds or bridge tokens in the frontend or repository.

The combined inventory/demand specialist is NOVA_INVENTORY_DEMAND_AGENT_ADDRESS. The manager uses that same address for both inventory and forecast message types.

## Operational status

CI can validate imports, compilation and tests, but it cannot prove that private seeds, Agentverse mailboxes, Codespaces processes or the end-to-end NOVA-to-agent connection are configured. A successful /health response is not proof that the six-agent team is connected. Perform a real authenticated RFQ-team start test before marking the runtime operational.
