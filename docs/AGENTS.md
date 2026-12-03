# NOVA Procurement AI Agents

## Mission

Build a modular procurement assistant that supports sourcing, RFQs, quotation evaluation, negotiation preparation, purchase-order drafting, delivery follow-up, inventory control and demand forecasting.

## Non-negotiable operating constraints

- Browser-only development and management; do not require installation on the user's computer.
- Prefer GitHub Codespaces and Fetch.ai Agentverse free allowances.
- No paid API, subscription, paid hosting, or paid deployment without explicit user approval.
- Credentials and agent seed phrases must be stored as environment secrets, never in Git.
- Human approval is required before any purchase order is released, supplier commitment is made, or financial decision is executed.
- Never invent supplier records, quotations, certifications, delivery promises, or market prices. Record sources and timestamps for external facts.

## Specialist agents

1. **Procurement Manager** — receives procurement tasks, routes them to specialist agents, and returns results.
2. **Supplier Research** — searches approved sources and verifies company identity, products, contact details and evidence.
3. **RFQ** — prepares structured RFQ documents from approved material specifications and quantities.
4. **Quotation Analysis** — compares quotations using comparable quantities and currencies; reports price, delivery, validity and payment terms separately.
5. **Negotiation** — prepares negotiation plans and supplier messages for human review; does not send commitments.
6. **Purchase Order** — creates PO drafts and checks them against approved quotations; release remains blocked until human approval is recorded.
7. **Follow-up** — tracks acknowledgements, promised dates, delivery status and outstanding documents.
8. **Inventory Management** — monitors stock balances, consumption, minimum stock and reorder points from supplied data.
9. **Demand Forecasting** — estimates future material demand from historical consumption and known project requirements.

## Implemented foundation

- Shared uAgents message models for supplier research and quotation analysis.
- Procurement Manager routing and response relay for supplier research, RFQ and quotation analysis.
- Supplier Research request handler with safe explicit response when no live provider is configured.
- Quotation Analysis agent with same-currency and same-quantity validation, transparent price/lead-time ranking, and separate display of payment terms.
- RFQ agent that prepares an email draft and review checklist without sending it to suppliers.
- Negotiation agent that prepares counteroffer drafts from a user-supplied target and never contacts suppliers.
- Purchase Order agent that prepares internal drafts only; it always returns `approval_required=true` and `release_allowed=false`.
- Follow-up agent that records PO status and flags missed promised delivery dates.
- Inventory agent that stores stock snapshots and calculates reorder review alerts without placing orders.
- Demand Forecast agent that computes a transparent average-consumption baseline and suggested reorder point.
- Pure-Python quotation comparison rules with mixed-currency, mixed-quantity and non-finite-value rejection.
- Purchase-order approval validation requiring an approver and audit reference.
- Dependency-free unit tests and GitHub Actions validation workflow.

## Current limitations

- Supplier Research has no live search/data provider yet.
- Supplier Research still lacks a live provider; the full nine-role workflow still requires end-to-end integration, tests and a user interface.
- No ERP, email, WhatsApp, accounting, inventory database, or supplier portal integration is connected.
- Agent addresses and private seeds must be configured after deployment.
- Do not use this foundation for real purchase commitments until integration, tests, access controls and human approval workflows are complete.

## Acceptance criteria

- Every specialist agent has a documented input/output contract.
- Requests carry unique IDs and can be traced end-to-end.
- External supplier facts include a source and retrieval timestamp.
- Currency, quantity, units and delivery terms are normalized before comparison.
- PO release is impossible without recorded human approval.
- Tests pass and deployment secrets are not present in repository history.
