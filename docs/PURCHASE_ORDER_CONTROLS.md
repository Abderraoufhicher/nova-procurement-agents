# Purchase Order and Accounts Controls

## Required workflow

1. A Purchase Officer creates a Purchase Request (PR).
2. A Purchase Manager reviews and approves the PR, then converts it to the exact PO reference.
3. An Accounts Manager imports the approved PO against its registered supplier and converted PR reference.
4. The PO stores quotation reference, approval reference, mandatory PO date, delivery date/location, payment terms, Incoterms, currency, item codes, specifications, units, quantities, unit prices, line discounts, VAT and shipping/overall discount totals. PR linkage and PO registration occur together in one finance API operation.
5. Goods receipts are recorded by PO item. Duplicate GRN item references and cumulative receipts above the PO quantity are rejected.
6. Supplier invoices are linked to the approved PO and supplier, then matched against PO net unit price, cumulative PO quantity and cumulative received quantity.
7. Invoice approval remains blocked until three-way matching succeeds. Installments and external payment references continue through the Accounts workflow.

## PO lifecycle

- `approved`: approved PO imported into the finance register.
- `partially_received`: at least one GRN exists and one or more PO lines remain outstanding.
- `completed`: every PO line has been fully received.
- `issued` is reserved for a future supplier-issue integration.

Invoice linking accepts approved, issued, partially received and completed POs. Receipt state is derived from all PO lines, not only the most recently received item.

## Revisions

An Accounts Manager may create a numbered PO revision with a mandatory revision reference and note only before any GRN or supplier invoice exists. The prior header and line snapshot is stored in `purchase_order_revisions`, and an event is added to `purchase_order_events`. Once receipt or invoicing starts, direct revision is blocked to protect matching and audit integrity. A post-receipt commercial change must be handled through a separately approved change process; it is not silently applied to the original PO.

## Matching safeguards

- Invoice item codes must be unique within an invoice.
- Invoice unit prices are compared with the PO unit price after line discount and allocated overall PO discount. The overall discount is allocated proportionally before VAT; shipping is taxed at the PO header VAT rate.
- Previously invoiced quantities on the same PO/item are included; rejected, cancelled and void invoices are excluded.
- Cumulative invoiced quantity cannot exceed either ordered quantity or received quantity.
- GRN quantities cannot exceed the ordered quantity and the same GRN reference/item cannot be recorded twice.
- Currency, supplier, invoice subtotal, tax arithmetic and tax rate checks remain in force. Since invoice headers currently support one VAT rate, all PO lines must use the same VAT rate as the PO header, and the invoice VAT rate must match it.

## Important limitations

- PR reference and PO date are mandatory through the finance API and direct finance integration calls. The PR must already be converted to the exact same PO number. The legacy standalone PO header/line API endpoints have been retired to prevent bypassing PR approval.
- PO/GRN records are still entered or imported by authorized staff; procurement-agent and inventory-agent synchronization is not yet automatic.
- A PO revision after any GRN or invoice is intentionally blocked. The application does not yet implement a formal post-receipt change order or credit/debit note workflow.
- The application records payment schedules and external payment references; it does not execute bank transfers.
