# NOVA Procurement Agent Workspace

The workspace is served by the authenticated API bridge from the same origin.

## Start

In a configured Codespace, run:

```bash
uvicorn agents.api_bridge:app --host 0.0.0.0 --port 8080
```

Open forwarded port 8080. Enter the Codespaces secret NOVA_BRIDGE_API_TOKEN in the password field; it is not persisted by the page.

## Workflows

The specialist tools cover quotation analysis, negotiation planning, PO drafting, supplier follow-up, inventory review and demand forecasting. Inventory and demand forecasting are two task types handled by one combined agent. RFQ creation and supplier categorization belong to NOVA Platform, not to a separate agent. The API validates each typed request and routes it through the Procurement Manager.
The authenticated /api/rfq-team/start endpoint starts the manager-led lifecycle and returns the six logical agent states. Each status is tied to its real dependency and is not displayed as completed until the corresponding specialist has source data and returns a result. Specialists remain in a waiting state until the required source data exists; the system must not invent missing quotes, inventory or PO information.

## Security boundary

- Use HTTPS and keep the Codespaces forwarded port private.
- Configure a random bridge token of at least 32 characters as a Codespaces secret.
- The token is sent in an Authorization bearer header and is never written to localStorage/sessionStorage.
- The bridge limits request size, per-IP request rate and manager query time.
- Never place agent seeds or API credentials in the UI.
- PO responses are forced to approval_required=true and release_allowed=false.

## Current limitations

A successful GitHub Actions run is not a live Agentverse test. The user must configure private seeds, register each agent's mailbox, supply agent addresses and run the Codespace processes. NOVA Platform remains the system of record for supplier directory, purchase request approval, RFQ dispatch and communications logs.