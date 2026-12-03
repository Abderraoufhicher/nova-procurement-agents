# Phase 4 — Administrative workspace

## Roles

- `purchase_officer`: submit purchase requests, review own procurement dashboard and export procurement-scoped Excel data.
- `purchase_manager`: review/approve/reject purchase requests, record PO reference after approval, inspect procurement history and export procurement data.
- `accounts_clerk`: receive invoices, attach evidence, perform three-way matching, view invoice reports and export finance data.
- `accounts_manager`: manage employee roles, supplier/PO master records, invoice approvals and payment schedules; inspect both dashboards and create encrypted backups.
- `procurement_viewer`: read-only procurement dashboard and procurement-only export.

Create staff accounts from the existing Accounts Manager user-management panel. Passwords must be at least 12 characters. An active Accounts Manager cannot disable their own account, and the last active Accounts Manager cannot be demoted or disabled.

## Purchase workflow

1. A Purchase Officer submits a request with department, item, quantity, unit and needed-by date.
2. A Purchase Manager moves it to review and approves or rejects it.
3. A PO reference can be attached only after approval.
4. The approved PO and supplier are imported into the finance master records using the existing approved-PO flow.
5. Accounts receives the invoice PDF/photo, links it to the supplier and PO, records PO/GRN/invoice lines and runs three-way matching.
6. An Accounts Manager approves or rejects the invoice. Approved invoices may be scheduled in installments; payment recording only documents an external payment reference and does not transfer funds.

Purchase request and invoice histories show the actor, timestamp, action and reference. The API audit trail is metadata-only.

## Excel export

The dashboard's **Export all data to Excel** action downloads an XLSX workbook with separate sheets for purchase requests, request history, POs, suppliers, invoices, payments, invoice lines, PO lines, GRN lines, invoice history and audit events. The sheet set is filtered by role: procurement-only users do not receive invoice/payment or accounts-history sheets.

## Alerts

The dashboard generates in-app alerts for overdue purchase requests, overdue invoices, invoices awaiting review, invoice matching exceptions and invoices due within seven days. Alerts refresh when the dashboard is refreshed; no email, SMS or mobile push provider is configured.

## Encrypted backup

1. Generate a new random secret of at least 32 characters and add it to GitHub Codespaces Secrets as `NOVA_BACKUP_ENCRYPTION_KEY`.
2. Restart the Codespace/app so the secret is available to the running process.
3. Sign in as Accounts Manager and select **Create encrypted backup**.
4. Store the downloaded `.novabackup` file in a secure location. Store the encryption secret separately; without it the backup cannot be decrypted.

The archive uses AES-256-GCM and contains an SQLite online snapshot, invoice documents and the audit database. Backups are currently on-demand downloads; scheduled offsite replication and an in-app restore workflow are not implemented. Validate recovery in an isolated environment before production use.

## Tests

The automated suite covers purchase request approval/PO conversion, the request-to-PO-to-invoice three-way-match and payment lifecycle, role protection, Excel sheet scoping and encrypted-backup round-trip integrity.
