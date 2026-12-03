# NOVA Procurement Workspace

## What this first UI release does

The browser workspace lives at `web/index.html`. It is a static, dependency-free page and can be opened directly from GitHub or served from a Codespace. It provides:

- Request templates for all eight specialist workflows.
- Editable JSON matching the message models in `agents/procurement_protocol.py`.
- JSON syntax validation and a required `request_id` check.
- Copy/download of request JSON.
- A response JSON area for formatting and human review.

## Important boundary

This release is a request composer and response reviewer, **not a live agent console**. It does not send network requests, connect to Agentverse, store credentials, or persist user data. The supplier search provider is still not configured. The interface deliberately does not expose a public endpoint or embed an API token.

## Open in browser

1. Open [web/index.html](../web/index.html) in the repository.
2. Use the GitHub file preview or download/open the file in a browser.
3. Choose a workflow, edit the JSON, and validate it.
4. Copy or download the request JSON. Do not paste seed phrases, API keys, or other secrets into it.
5. Paste an agent response into the review area to format it for inspection.

For a served preview inside Codespaces, open a terminal in the Codespace and run:

```bash
python -m http.server 8000 --directory web
```

Then use the Codespaces Ports panel to open port 8000. This is a static page; it does not require Python packages or local installation on the user's device.

## Next integration milestone

A live console requires a private bridge service running alongside the agents. Before enabling it, implement authentication, strict request-model validation, rate limiting, origin restrictions, timeouts, request correlation, audit logging, and a human approval gate. Store bridge credentials only in Codespaces secrets. Never expose a bridge token in this static HTML or in a public repository. No PO release or supplier commitment may be automated.
