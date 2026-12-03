# NOVA Procurement Workspace

The workspace is served by the authenticated API bridge from the same origin.

## Start

In a configured Codespace, run:

```bash
uvicorn agents.api_bridge:app --host 0.0.0.0 --port 8080
```

Open forwarded port 8080. Enter the Codespaces secret `NOVA_BRIDGE_API_TOKEN` in the password field; it is not persisted by the page.

## Workflows

The UI supports supplier discovery, quotation analysis, RFQ preparation, negotiation planning, PO drafting, follow-up, inventory updates and demand forecasting. It validates JSON and sends the typed request to the matching route at `/api/tasks/{workflow}`. The API validates the matching uAgents model and queries the Procurement Manager.

## Security boundary

- Use HTTPS and keep the Codespaces forwarded port private.
- Configure a random bridge token of at least 32 characters as a Codespaces secret.
- The token is sent in an Authorization bearer header and is never written to localStorage/sessionStorage.
- The bridge limits request size, per-IP request rate and manager query time.
- Never place agent seeds or API credentials in the UI.
- PO responses are forced to `approval_required=true` and `release_allowed=false`.

## Supplier data

Public web search results are discovery leads, not verified suppliers. Each result carries a source URL, retrieval timestamp and explicit unverified status. Independently validate the company, certificates/MTC, stock, contacts and delivery before use.

## Current limitations

A successful GitHub Actions run is not a live Agentverse test. The user must configure private seeds, register each agent's mailbox, supply agent addresses and run the Codespace processes. Durable audit logs, user accounts/roles, database-backed procurement history and a formal approval workflow are not yet implemented.


## Audit trail

The API bridge writes metadata-only events to `data/nova_audit.sqlite3` by default (or `NOVA_AUDIT_DB_PATH`). It records timestamp, task, request ID, client IP, outcome, HTTP status and elapsed time. It does not store request payloads, bridge tokens, agent seeds or supplier quotations. The `data/` directory is excluded from Git. Codespaces storage is not a production backup; export/backup and access controls are still required before operational use.
