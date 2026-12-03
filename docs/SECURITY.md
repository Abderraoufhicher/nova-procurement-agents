# Security and credential handling

## Repository visibility

The repository is currently visible as a public repository in the GitHub repository metadata checked during this review. Treat all content in its Git history as public.

## Previously committed agent seeds

Earlier versions of the agent files contained fixed seed strings in source code. Even though the current versions require environment variables, the old strings remain in Git history unless history is rewritten.

- Do not reuse any seed phrase that appeared in an earlier commit.
- If an agent was ever deployed using one of those old seed phrases, retire that agent identity and create a new one with a fresh private seed.
- Store new seeds only in Codespaces secrets or the runtime's secret settings.
- Never put actual seed phrases in this repository, an issue, a commit message, or a chat message.

## Human approval

No code in this project may send a purchase order, make a supplier commitment, or execute a payment without explicit human approval and an audit reference.

## Visibility

If the repository was intended to remain private, change its visibility in GitHub repository Settings. The current connected GitHub tools do not provide a repository-visibility change operation, so this review has not changed that setting.


## Browser bridge

- The FastAPI bridge requires `NOVA_BRIDGE_API_TOKEN` with at least 32 characters and compares it in constant time.
- Keep the Codespaces forwarded port private and use HTTPS. The workspace and API are served from the same origin.
- The UI keeps the bearer token only in page memory and sends it in the Authorization header. It does not save the token in browser storage.
- The bridge enforces a request-size limit, a basic per-IP rate limit, typed request validation and a bounded manager timeout.
- The local SQLite audit trail stores request metadata only (task, request ID, client IP, outcome, status and elapsed time). It does not store request bodies, quotation details, bridge tokens or agent seeds. Protect and back up this file appropriately before operational use.

## Supplier discovery

Public search results are unverified leads, not supplier approvals. Verify company identity, business license, product standards, MTC/certificates, current stock, payment terms, delivery and references independently.

## Production status

The Accounts module now has individual staff accounts and role checks, but the system still lacks durable cloud audit storage, database encryption at rest, malware scanning, formal multi-approver workflows and direct PO/GRN synchronization. Keep it private and supervised; it is not production-ready.


## Accounts invoice handling

- Invoice upload and download endpoints require an individual Accounts staff session. The shared bearer token is used only for the procurement agent bridge.
- Uploaded files are restricted to PDF/JPG/PNG/WEBP/HEIC/HEIF and 10 MB; image files are converted to PDF. The upload endpoint validates PDF signatures and rejects duplicate supplier/invoice-number pairs.
- Invoice PDFs and metadata are stored locally in the Codespace (`data/accounts/`). Do not treat this as durable accounting storage; back up files and database and restrict Codespaces access.
- Optional OCR extracts Arabic/English text when Tesseract is installed; extracted text is untrusted and must be checked. The application does not scan files for malware or implement jurisdiction-specific tax filing. It never executes payments.


## Accounts & Finance authentication and controls

- Accounts staff authenticate with individual accounts, not the shared procurement bridge token. Passwords are salted PBKDF2-HMAC-SHA256 hashes; signed sessions use `NOVA_ACCOUNTS_SESSION_SECRET`, HttpOnly/Secure/SameSite=Strict cookies and an eight-hour expiry.
- The first manager is created only while the user table is empty and only with `NOVA_ACCOUNTS_BOOTSTRAP_KEY`. Rotate the bootstrap secret after first use; the bootstrap endpoint then remains closed. Manager-only actions include user creation, PO evidence registration, invoice approval/rejection, payment scheduling and payment recording.
- Accounts Clerks can upload invoices and enter invoice lines/run matching. Procurement Viewers have read-only access.
- Three-way matching checks PO header supplier/currency, item code, PO quantity, GRN received quantity, unit price, invoice subtotal/tax/total arithmetic. It relies on source records manually entered by a manager until direct PO/GRN synchronization is built.
- OCR requires the Tesseract binary plus Arabic and English language packs in Codespaces. Extracted text is untrusted draft text and never automatically approves or posts an invoice.
- Payment schedules are accounting records only. Recording an external payment requires a reference and does not call a bank or execute a transfer.
- Local SQLite records and PDF files still require backups and access controls at the Codespaces level. This is not a certified accounting package or tax filing system.


## Phase 4 roles, exports and encrypted backups

- The employee session cookie is scoped to the whole same-origin workspace so it can authenticate both Accounts and Administration routes. Keep HTTPS enabled.
- Procurement-only roles are denied invoice, supplier-finance, payment and Accounts report endpoints. Their Excel workbook excludes invoices, payments and invoice histories.
- API request auditing records method, route, status and authenticated employee metadata only; it does not capture request bodies, passwords, tokens, uploaded file contents or invoice amounts.
- Backup archives are encrypted with AES-256-GCM using a key derived from `NOVA_BACKUP_ENCRYPTION_KEY`. Use a newly generated random secret with at least 32 characters. Store it only in Codespaces Secrets and keep it separate from downloaded backup files.
- Backups are created on demand and downloaded by an Accounts Manager. This implementation does not yet provide scheduled offsite replication or a one-click restore workflow. Test recovery in a separate environment before relying on backups for disaster recovery.
