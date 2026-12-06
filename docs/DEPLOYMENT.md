# NOVA browser and agent deployment

## Cost and installation constraints

Run the Python environment inside GitHub Codespaces from the browser. No software is installed on the user's computer. Check the current free Codespaces quota before starting; stop the Codespace when finished. Do not enable paid billing or paid APIs without explicit approval.

## 1. Prepare private secrets

In GitHub, open repository **Settings → Secrets and variables → Codespaces**. Add these as Codespaces secrets (never commit them):

- Six unique agent seeds listed in `.env.example`, plus the separate smoke-test client seed.
- `NOVA_BRIDGE_API_TOKEN`: a random secret of at least 32 characters for browser-to-agent authentication.
- `NOVA_API_URL=https://nova-api-xpv0.onrender.com`.
- `NOVA_API_TOKEN`: a JWT access token issued by NOVA Platform login for a user with active procurement-company membership. It is separate from `NOVA_BRIDGE_API_TOKEN` and is used for `POST /agents/events`.
- The JWT expires after 60 minutes by default; refresh it and update the Codespaces secret when it expires. The platform supports `ACCESS_TOKEN_EXPIRE_MINUTES=1440` for a 24-hour maximum.
- `NOVA_ACCOUNTS_SESSION_SECRET`: an independent random secret of at least 32 characters used to sign staff sessions.
- `NOVA_ACCOUNTS_BOOTSTRAP_KEY`: a one-time random key of at least 24 characters for creating the first Accounts Manager. Rotate it after bootstrap; the endpoint refuses any second bootstrap.

Generate a token inside the Codespace with `python -c "import secrets; print(secrets.token_urlsafe(48))"`, then add that value as a Codespaces secret. Do not commit it or paste it into chat.
- Set `NOVA_PROCUREMENT_MANAGER_ADDRESS` and all eight specialist address variables after the corresponding agents have been started and their addresses copied from their Inspector logs.

Do not reuse old seeds from earlier commits. Since earlier source history contained hard-coded seed phrases, treat any such phrase that was ever used as compromised and generate a new seed. Keep the repository Private before storing operational configuration or business data.

## 2. Start a Codespace

Open the repository in GitHub Codespaces. In its terminal:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

On Windows PowerShell inside a Codespace, activate with `.venv\\Scripts\\Activate.ps1`; the hosted Codespace itself is normally Linux.

Add the secrets as environment variables in the Codespace terminal session or configure them through Codespaces secrets. Do not paste secret values into chat or repository files.

Before starting the agents, run the secret-safe configuration check after all variables are configured:

```bash
python scripts/check_env.py
```

It prints only missing variable names and never reveals secret values.

## 3. Register the six active agents

Register the five specialists first, each in its own terminal. For each process, copy its Agent Inspector address and complete **Connect → Mailbox** in Agentverse. Put each registered address in its corresponding environment variable.

Commands:

```bash
python -m agents.quotation_analysis
python -m agents.negotiation_agent
python -m agents.purchase_order_agent
python -m agents.follow_up_agent
python -m agents.inventory_demand_agent
```

The last process is the single combined Inventory & Demand Forecasting agent. Do not start the removed supplier_research, rfq_agent, inventory_agent or demand_forecast_agent modules.

After the five specialist addresses are configured, start the Procurement Manager:

```bash
python -m agents.procurement_manager
```

Register the Manager with **Connect → Mailbox** and set its address in NOVA_PROCUREMENT_MANAGER_ADDRESS. Keep all six processes running. The authenticated bridge is started with:

```bash
uvicorn agents.api_bridge:app --host 0.0.0.0 --port 8080
```

For a preconfigured local environment, `python -m agents.run_procurement_team` loads `.env`, validates the environment and starts the six processes and bridge together. Do not run it while individual agent processes are already active.

In a second terminal, run `python -m agents.smoke_test_client`. It verifies JWT access to `GET /procurement/companies`, writes one labelled `NOVA-AGENT-SMOKE-TEST` event to `POST /agents/events`, then sends non-commercial test messages to the six agents. It does not contact suppliers or issue a PO.


## 4. Configure Accounts & Finance

Add `NOVA_ACCOUNTS_SESSION_SECRET` and `NOVA_ACCOUNTS_BOOTSTRAP_KEY` as Codespaces secrets. Install the OCR runtime inside the Codespace (not on the user's device):

```bash
sudo apt-get update
sudo apt-get install -y tesseract-ocr tesseract-ocr-eng tesseract-ocr-ara
pip install -r requirements.txt
```

Open Accounts & Finance over the HTTPS forwarded port. On first use, enter the one-time bootstrap key and create the first Accounts Manager account. Rotate the bootstrap key to a fresh random value after bootstrap; the bootstrap endpoint will refuse to run once a user exists. The Manager can create staff accounts with Accounts Clerk, Accounts Manager, or read-only Procurement Viewer roles. Passwords must be at least 12 characters. Sessions use signed HttpOnly, Secure, SameSite=Strict cookies and expire after eight hours.

OCR extracts up to five pages in Arabic and English when Tesseract and its language packs are installed. OCR text is a draft; staff must verify every extracted value against the source invoice.

For three-way reconciliation, an Accounts Manager registers the approved PO header, PO lines and GRN quantities from source documents. Accounts staff enter invoice lines and run the match. Checks include supplier, currency, item code, PO quantity, received quantity, unit price and VAT/total arithmetic. Evidence entry is manual; direct synchronization with procurement and inventory agents is not yet active.

Only an Accounts Manager can approve/reject invoices, schedule installments and record an external payment reference. Recording payment is a ledger action only; no bank transfer is initiated.

## 5. Start the authenticated browser console

Set `NOVA_PROCUREMENT_MANAGER_ADDRESS` and `NOVA_BRIDGE_API_TOKEN` in the bridge terminal environment, then run:

```bash
uvicorn agents.api_bridge:app --host 0.0.0.0 --port 8080
```

Open the Codespaces **Ports** panel and open port 8080 in the browser. The bridge serves both the static workspace and the API from the same origin. In the page, enter the bridge token into the password field and select **إرسال إلى الوكيل**. The token is held only in page memory and sent in the Authorization header; it is not saved to browser storage.

The bridge applies bearer authentication, constant-time token comparison, request-size limits, basic per-IP rate limiting, typed message validation and bounded query timeouts. Keep the forwarded port private to the owner. Use HTTPS. Do not publish this port or share the token.

## 6. Supplier discovery

The Supplier Research agent uses the no-key `ddgs` public search package. It returns source links and retrieval timestamps. Search hits are explicitly marked `unverified_search_lead`; company identity, location, product compliance, MTC, stock, business contacts and delivery must be independently checked before onboarding a supplier. Search results are not endorsements or verified supplier records.

Supplier discovery is managed manually in NOVA's supplier directory; no supplier research agent or public discovery switch is used.

## 7. Purchase-order safety

The Purchase Order workflow creates drafts only. The Manager forcibly sets `approval_required=true` and `release_allowed=false` on every PO response. No supplier email, PO release, payment or financial commitment is sent by this system.

## 8. Validation and limitations

GitHub Actions compiles the Python sources and runs unit tests. These checks do not prove that Agentverse mailbox registration, network reachability, all agent processes, or the live search provider work in the user's Codespace. Run the smoke-test client after setting its own seed and connecting it to Agentverse.

The current repository is not production-ready: durable cloud storage/backups, malware scanning, tax jurisdiction configuration, direct PO/GRN synchronization, formal multi-person approval and live end-to-end deployment checks remain to be completed.


## uAgents network and Almanac registration

All six NOVA agents use the shared `NOVA_AGENT_NETWORK` setting. It defaults to `testnet` and is validated at startup; only `testnet` and `mainnet` are accepted. Keep the setting identical for the entire team. Testnet is intended for development and avoids funding a Mainnet Almanac registration. Do not switch an existing production team to a different network without planning the corresponding Agentverse mailbox/address configuration and end-to-end messaging checks. Mainnet should be selected only after an explicit operational decision and confirmation of any required registration funding.
