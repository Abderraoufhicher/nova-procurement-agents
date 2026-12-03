# NOVA Procurement — Active Agent Roster

## Mission

A coordinated team of exactly six procurement agents. The NOVA Procurement application owns supplier categorisation, purchase requests, approval, RFQ creation, channel selection, message delivery, quotation records and audit history. Agents work on the RFQ lifecycle after the human-controlled application starts the workflow.

## Active six-agent team

1. **Procurement Manager Agent** — the single orchestrator; receives RFQ start events, stores workflow context and routes specialist tasks at the appropriate lifecycle stage.
2. **Quotation Analysis Agent** — compares supplier quotations across price, technical fit, payment terms, delivery terms and lead time.
3. **Negotiation Agent** — creates counter-offer recommendations and draft supplier messages. It never commits terms or sends a binding offer.
4. **Purchase Orders Agent** — prepares an internal PO draft only after a human-approved supplier award. It cannot issue or release a PO.
5. **Supplier Follow-up Agent** — monitors acknowledgement, promised delivery dates, delays and outstanding documents after a PO exists.
6. **Inventory & Demand Forecasting Agent** — one combined uAgent for stock thresholds, replenishment recommendations and lead-time demand forecasts.

## Explicitly excluded

- **No Supplier Research Agent.** Supplier discovery is not AI-driven. Employees create supplier records and manually assign one or more expandable categories in NOVA.
- **No RFQ Management Agent.** RFQ creation, preview, supplier selection and dispatch are application workflows, not agent responsibilities.
- The bridge does not expose the legacy supplier or rfq tasks.
- The old separate inventory and demand-forecast processes are not part of the active roster; run only agents.inventory_demand_agent.

## Lifecycle and activation gates

| Agent | RFQ start state | Activation gate |
|---|---|---|
| Procurement Manager | active | RFQ created in AI-assisted mode |
| Quotation Analysis | waiting_for_quotes | Supplier quotation records exist |
| Negotiation | waiting_for_analysis | Quotation comparison is available |
| Purchase Orders | waiting_for_human_award | A human approves the supplier award |
| Supplier Follow-up | waiting_for_po | Approved PO exists |
| Inventory & Demand Forecasting | waiting_for_stock_data | Stock and consumption history are supplied |

The RFQ ID and original purchase-request number are correlation identifiers. The NOVA database is the system of record. Agents must not connect directly to the production database.

## Human approval and safety

Agents may analyse, recommend, draft and alert. They must never autonomously award suppliers, issue/release purchase orders, approve invoices, commit funds or make payments. A human approval must be recorded before consequential procurement or financial action.

## Runtime

Use six unique private seeds and six registered Agentverse addresses. Configure them through environment secrets. Run python scripts/check_env.py, then python -m agents.run_procurement_team. The script starts the five specialists, Procurement Manager and authenticated API bridge. Do not mark the team operational until a real authenticated RFQ start test succeeds.

See SIX_AGENT_WORKFLOW.md for setup, message flow and runtime status details.
