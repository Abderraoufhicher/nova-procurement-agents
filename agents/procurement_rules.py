"""Pure-Python procurement rules; no external service or paid API required."""

from __future__ import annotations

import math
from typing import Any


class ProcurementValidationError(ValueError):
    """Raised when procurement input is incomplete or unsafe."""


def compare_quotations(quotations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rank comparable quotations by total price, then lead time.

    Every quote must cover the same quantity and currency. Payment terms are
    retained for human review and are not converted into an arbitrary score.
    """
    if not quotations:
        raise ProcurementValidationError("At least one quotation is required.")

    normalized: list[dict[str, Any]] = []
    currencies: set[str] = set()
    quantities: set[float] = set()

    for index, quote in enumerate(quotations, start=1):
        try:
            supplier = str(quote["supplier_name"]).strip()
            currency = str(quote["currency"]).strip().upper()
            unit_price = float(quote["unit_price"])
            quantity = float(quote["quantity"])
            delivery_days = int(quote["delivery_days"])
            payment_terms = str(quote.get("payment_terms", "Not provided")).strip()
            reference = str(quote.get("quotation_reference", "")).strip()
        except (KeyError, TypeError, ValueError) as exc:
            raise ProcurementValidationError(
                f"Quotation {index} is missing a valid required field: {exc}."
            ) from exc

        if not supplier or not currency:
            raise ProcurementValidationError(
                f"Quotation {index}: supplier and currency are required."
            )
        if (
            not math.isfinite(unit_price)
            or not math.isfinite(quantity)
            or unit_price < 0
            or quantity <= 0
            or delivery_days < 0
        ):
            raise ProcurementValidationError(
                f"Quotation {index}: price, quantity or delivery time is invalid."
            )

        currencies.add(currency)
        quantities.add(quantity)
        normalized.append({
            "supplier_name": supplier,
            "currency": currency,
            "unit_price": unit_price,
            "quantity": quantity,
            "total_price": round(unit_price * quantity, 2),
            "delivery_days": delivery_days,
            "payment_terms": payment_terms,
            "quotation_reference": reference,
        })

    if len(currencies) != 1:
        raise ProcurementValidationError(
            "Quotations use different currencies; convert them using an approved rate before comparison."
        )
    if len(quantities) != 1:
        raise ProcurementValidationError(
            "Quotations cover different quantities; normalize quantities before comparison."
        )

    return sorted(
        normalized,
        key=lambda item: (
            item["total_price"],
            item["delivery_days"],
            item["supplier_name"].casefold(),
        ),
    )


def authorize_purchase_order(
    *, approved_by: str | None, approval_reference: str | None
) -> bool:
    """Validate that a named human approver and traceable reference exist."""
    if not approved_by or not approved_by.strip():
        raise ProcurementValidationError(
            "Human approval is required before releasing a purchase order."
        )
    if not approval_reference or not approval_reference.strip():
        raise ProcurementValidationError(
            "An approval reference is required for auditability."
        )
    return True
