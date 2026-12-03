# NOVA Procurement Agent Team

## Mission

Coordinate approved procurement requests and RFQs through one human-supervised team. Supplier records and categories are maintained manually in NOVA Platform; agents do not search for or invent suppliers.

## The six requested agent roles

1. **Procurement Manager** — team orchestrator; accepts an RFQ workflow, exposes task states, routes specialist requests and enforces human approval boundaries.
2. **Quotation Analysis** — compares received supplier quotations using comparable quantity and currency; reports price, delivery, validity and payment terms for review.
3. **Negotiation** — prepares counteroffer plans and supplier message drafts; never sends a commitment.
4. **Purchase Orders** — prepares an internal PO draft from a human-approved supplier award; release remains blocked.
5. **Supplier Follow-up** — tracks supplier acknowledgement, promised delivery, actual delivery and outstanding documents after an approved PO exists.
6. **Inventory & Demand Forecasting** — one combined agent that maintains supplied stock snapshots, calculates reorder alerts and prepares transparent forecasts from supplied consumption history.

Inventory and demand forecasting use two typed message contracts handled by the same agent process and the same Agentverse address.

## Operating rules

- No Supplier Research Agent and no RFQ Management Agent are part of the team. Supplier directory and RFQ authoring/dispatch are normal NOVA Platform workflows.
- The Procurement Manager is the only coordinator. Specialist tasks remain waiting until required business data exists; the system must not fabricate quotes, stock, consumption or delivery data.
- RFQ dispatch is performed by NOVA Platform only after an explicit human action.
- Human approval is mandatory before supplier award, PO release, supplier commitment, invoice approval, fund commitment or payment.
- Credentials and agent seeds stay in private Codespaces secrets, never in Git or browser storage.
- No paid API, subscription or deployment service without explicit approval.

## Implemented foundation

- Typed uAgents message models for quotation analysis, negotiation, PO drafting, follow-up, inventory and demand forecasting.
- Authenticated /api/rfq-team/start endpoint and Procurement Manager team-start query.
- Dependency-aware states: quotation analysis waits for quotes; negotiation waits for analysis; PO drafting waits for human award; follow-up waits for an approved PO; inventory/forecasting waits for source stock and consumption data.
- Quotation comparison with mixed-currency, mixed-quantity and non-finite-value rejection.
- Negotiation drafts explicitly marked for internal review.
- PO agent always returns approval_required=true and release_allowed=false.
- Combined inventory/forecasting agent with transparent reorder and average-consumption calculations.
- Bearer-authenticated API bridge, constant-time token comparison, request-size limits, rate limiting and bounded manager timeouts.
- Metadata-only audit log and automated tests.

## Current limitations

- Agentverse addresses, unique private seeds and the bridge token must be configured before live agent calls.
- Specialist tasks are not run until their required business inputs are available.
- Live Agentverse/Codespaces end-to-end connectivity has not been proven by CI alone.
- Supplier messaging (Outlook and WhatsApp Business) is configured in NOVA Platform, not by these agents; external account permissions and message templates must be configured separately.

## Acceptance criteria

- Exactly six logical agent roles are presented to the user.
- Requests carry stable IDs and can be traced to the source purchase request/RFQ.
- No agent can award a supplier, release a PO, approve an invoice or execute a payment.
- Tests pass and no secret values are committed.