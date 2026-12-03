# NOVA Procurement Agent Deployment

## Cost and installation constraints

Run the Python environment inside GitHub Codespaces from the browser. No software is installed on the user's computer. Check the current free Codespaces quota before starting; stop the Codespace when finished. Do not enable paid billing or paid APIs without explicit approval.

## 1. Prepare private secrets

In GitHub, open repository Settings → Secrets and variables → Codespaces. Add these as Codespaces secrets (never commit them):
- Six unique agent seeds: Procurement Manager, Quotation Analysis, Negotiation, Purchase Orders, Supplier Follow-up and Inventory & Demand Forecasting.
- Six Agentverse addresses: manager plus the five specialist processes.
- NOVA_BRIDGE_API_TOKEN: random secret of at least 32 characters.
- NOVA_ACCOUNTS_SESSION_SECRET: independent random secret of at least 32 characters.
- NOVA_ACCOUNTS_BOOTSTRAP_KEY: one-time random key of at least 24 characters for creating the first Accounts Manager. Rotate after bootstrap.

Generate a token inside the Codespace with python -c "import secrets; print(secrets.token_urlsafe(48))", then add that value as a Codespaces secret. Do not commit it or paste it into chat.
Set NOVA_PROCUREMENT_MANAGER_ADDRESS, NOVA_QUOTATION_ANALYSIS_ADDRESS, NOVA_NEGOTIATION_AGENT_ADDRESS, NOVA_PURCHASE_ORDER_ADDRESS, NOVA_FOLLOW_UP_AGENT_ADDRESS and NOVA_INVENTORY_AGENT_ADDRESS after registration.
Do not reuse old seeds from earlier commits. Any seed phrase ever used in source history must be treated as compromised and rotated. Keep the repository private before storing operational configuration or business data.

## 2. Start a Codespace

Open the repository in GitHub Codespaces. In its terminal:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

On Windows PowerShell inside a Codespace, activate with .venv\Scripts\Activate.ps1; the hosted Codespace itself is normally Linux.

Configure the secrets as environment variables in the Codespace, then run:

```bash
python scripts/check_env.py
```

The checker prints missing variable names only; it never reveals secret values.

## 3. Register the six-agent team

Start each specialist in its own Codespaces terminal:

```bash
python -m agents.quotation_analysis
python -m agents.negotiation_agent
python -m agents.purchase_order_agent
python -m agents.follow_up_agent
python -m agents.inventory_agent
```

For each process, open its Agent Inspector URL, choose Connect → Mailbox in Agentverse, complete registration and copy its agent1q... address into the matching Codespaces secret.
The Inventory & Demand Forecasting role is one combined process and one Agentverse address; it handles both stock and forecast message types.

Then start the Procurement Manager:

```bash
python -m agents.procurement_manager
```

Connect the Manager's Inspector using Connect → Mailbox. Copy its address into NOVA_PROCUREMENT_MANAGER_ADDRESS and restart specialist processes if their manager address changed.
Each process must remain active to handle messages. Mailbox can queue messages while an agent is offline, but cannot execute code while the Codespace process is stopped.

## 4. Start the authenticated browser console

Set NOVA_PROCUREMENT_MANAGER_ADDRESS and NOVA_BRIDGE_API_TOKEN in the bridge terminal environment, then run:

```bash
uvicorn agents.api_bridge:app --host 0.0.0.0 --port 8080
```

Open the Codespaces Ports panel and open port 8080 in the browser. Enter the bridge token into the password field. It remains in page memory only and is sent in the Authorization header; it is not saved to browser storage.
The bridge applies bearer authentication, constant-time token comparison, request-size limits, per-IP rate limiting, typed message validation and bounded query timeouts. Keep the forwarded port private and use HTTPS.

## 5. Configure Accounts & Finance

Add NOVA_ACCOUNTS_SESSION_SECRET and NOVA_ACCOUNTS_BOOTSTRAP_KEY as Codespaces secrets. Install OCR runtime inside the Codespace if required:

```bash
sudo apt-get update
sudo apt-get install -y tesseract-ocr tesseract-ocr-eng tesseract-ocr-ara
pip install -r requirements.txt
```

Open Accounts & Finance over the HTTPS forwarded port. On first use, enter the one-time bootstrap key and create the first Accounts Manager. Rotate the bootstrap key after bootstrap. The Manager can create staff accounts with Accounts Clerk, Accounts Manager or read-only Procurement Viewer roles.
OCR output is a draft; staff must verify every extracted value against the source invoice. Accounts staff manually register approved PO headers, PO lines and GRN quantities before three-way matching. Only an Accounts Manager can approve/reject invoices, schedule installments and record an external payment reference. NOVA does not execute bank transfers.

## 6. External supplier communications

Outlook Microsoft Graph and WhatsApp Business Cloud API are configured in NOVA Platform, not in this agent repository. Keep all credentials in the backend secret environment. Microsoft Graph requires the correct Entra application permissions/admin consent and sender mailbox. WhatsApp requires a Meta Business Cloud API number and an approved outbound RFQ template. Do not mark either channel active until a real controlled send test succeeds.

## 7. Validation and limitations

GitHub Actions compiles Python sources and runs unit tests. These checks do not prove that Agentverse mailbox registration, network reachability, agent processes or the live Codespace work. Run the authenticated team-start smoke test after configuration.
The agent bridge is not a replacement for NOVA Platform's durable procurement records. NOVA Platform remains the system of record for requests, suppliers, RFQs, quotations, awards, POs and communications.