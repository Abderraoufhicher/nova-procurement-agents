# Browser-only deployment guide

## Cost and installation constraints

Use GitHub Codespaces and Fetch.ai Agentverse mailbox features only within their currently available free allowances. Check the remaining quota before starting or leaving a Codespace running. Do not enable paid billing, paid APIs or paid hosting without explicit approval.

No software needs to be installed on the user's computer. The Python environment and commands run inside the browser-opened Codespace.

## Required configuration

The `.env.example` file documents variable names. Set real values as Codespaces secrets/environment variables or in a private, untracked `.env` file inside the Codespace. Use a separate private seed for each agent. Never use the example placeholders, commit real seeds, or paste them into chat.

Configure the manager and specialist seed variables listed in `.env.example`, all specialist agent addresses used by the Manager, and `NOVA_PROCUREMENT_MANAGER_ADDRESS` for all specialist agents and the smoke-test client.

## Static workspace preview

The browser request composer is in `web/index.html`. To preview it in a Codespace:

```bash
python -m http.server 8000 --directory web
```

Open the Ports panel and preview port 8000. This is a static, dependency-free interface. It prepares JSON for all eight workflows, validates syntax, and formats pasted responses. It does not send requests to Agentverse and does not contain credentials.

## Agent startup workflow

1. Open this repository in GitHub Codespaces from the browser.
2. In the Codespaces terminal, create a Python virtual environment and install dependencies from `requirements.txt`. This installs only inside the cloud Codespace, not on the user's device.
3. Set the manager and all specialist seed variables securely as Codespaces secrets.
4. Start the Supplier Research agent first with `python -m agents.supplier_research`.
5. Open the Agent Inspector URL printed in the Codespaces terminal. In Agentverse, connect this agent using **Connect → Mailbox** and finish the mailbox setup.
6. Copy its `agent1q...` address into `NOVA_SUPPLIER_RESEARCH_ADDRESS` for the Manager.
7. Start each remaining specialist agent and connect each separately using **Connect → Mailbox**.
8. Connect the Manager separately using **Connect → Mailbox**.
9. Copy the Manager's `agent1q...` address into `NOVA_PROCUREMENT_MANAGER_ADDRESS` for all specialist agents, then restart them so the address is loaded.
10. Set all specialist agent addresses for the Manager and restart the Manager.
11. Set a separate `NOVA_SMOKE_TEST_SEED` and run `python -m agents.smoke_test_client`. Connect the smoke-test client's Inspector using **Connect → Mailbox**.

The manager and specialist agents use `mailbox=True`, so they do not require a public `127.0.0.1` endpoint. Agentverse mailbox queues messages while an agent is offline, but the Codespace process must be running to handle them.

## Security requirements before live browser messaging

Do not connect the public static page directly to an agent endpoint. A live console requires a private bridge service with authentication, strict message-model validation, rate limiting, origin restrictions, timeouts, request correlation, audit logging, and an explicit human approval gate. Keep all bridge credentials in Codespaces secrets; never embed a token in `web/index.html`.

## Validation

GitHub Actions runs Python compilation and standard-library unit tests on pushes and pull requests. Review the workflow result before proceeding. These checks do not replace live Agentverse end-to-end tests.

## Current functional boundary

The Supplier Research agent currently has no live supplier search provider. Do not treat its response as completed market research. A verified supplier-data/search provider and source-capture process must be integrated before sourcing work is considered complete.
