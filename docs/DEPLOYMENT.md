# Browser-only deployment guide

## Accounts and cost controls

Use GitHub Codespaces and Fetch.ai Agentverse only within their currently available free allowances. Check the account's remaining quota before starting or leaving a workspace running. Do not activate paid billing, paid APIs or paid hosting without explicit approval.

## Required configuration

The example file `.env.example` documents the variable names. Set actual values only in the deployment platform's secret/environment-variable settings:

- `NOVA_PROCUREMENT_MANAGER_SEED`
- `NOVA_SUPPLIER_RESEARCH_SEED`
- `NOVA_SUPPLIER_RESEARCH_ADDRESS` (manager)
- `NOVA_PROCUREMENT_MANAGER_ADDRESS` (supplier agent)

Generate separate, strong private seed phrases for each agent using the platform's secure identity workflow. Never use the example placeholders. Never commit real values.

## Deploy order

1. Open the repository in GitHub Codespaces using the browser.
2. Create a Python virtual environment in Codespaces and install dependencies from `requirements.txt`.
3. Configure the Supplier Research agent's seed and manager address in its deployment settings.
4. Deploy Supplier Research in Agentverse and record its public agent address.
5. Configure the Manager's seed and Supplier Research address.
6. Deploy Procurement Manager and record its address.
7. Update Supplier Research's manager address with the Manager address if its deployment settings require a redeploy.
8. Send a test request using the agent's supported Agentverse test interface. Confirm the response is `research_provider_not_configured` until a real provider is integrated.

Agentverse UI labels and deployment steps may change; follow the currently displayed Agentverse instructions. Do not assume that a local `127.0.0.1` endpoint is reachable from a hosted agent.

## Validation

GitHub Actions runs Python compilation and the standard-library unit tests on pushes and pull requests. Review the workflow result before deploying.

## Current functional boundary

The current Supplier Research agent deliberately does not claim to search the live web. A verified supplier research provider must be selected and integrated before supplier discovery is treated as complete.
