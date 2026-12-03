import unittest

from agents.procurement_rules import (
    ProcurementValidationError,
    authorize_purchase_order,
    compare_quotations,
)


class QuotationComparisonTests(unittest.TestCase):
    def test_ranks_by_total_price_then_delivery(self):
        result = compare_quotations([
            {"supplier_name": "B", "unit_price": 12, "quantity": 10, "currency": "AED", "delivery_days": 4},
            {"supplier_name": "A", "unit_price": 10, "quantity": 10, "currency": "AED", "delivery_days": 7},
            {"supplier_name": "C", "unit_price": 10, "quantity": 10, "currency": "AED", "delivery_days": 3},
        ])
        self.assertEqual([row["supplier_name"] for row in result], ["C", "A", "B"])
        self.assertEqual(result[0]["total_price"], 100.0)

    def test_rejects_mixed_currencies(self):
        with self.assertRaises(ProcurementValidationError):
            compare_quotations([
                {"supplier_name": "A", "unit_price": 1, "quantity": 1, "currency": "AED", "delivery_days": 1},
                {"supplier_name": "B", "unit_price": 1, "quantity": 1, "currency": "USD", "delivery_days": 1},
            ])

    def test_rejects_empty_quotes(self):
        with self.assertRaises(ProcurementValidationError):
            compare_quotations([])

    def test_rejects_different_quantities(self):
        with self.assertRaises(ProcurementValidationError):
            compare_quotations([
                {"supplier_name": "A", "unit_price": 5, "quantity": 10, "currency": "AED", "delivery_days": 2},
                {"supplier_name": "B", "unit_price": 5, "quantity": 20, "currency": "AED", "delivery_days": 2},
            ])

    def test_rejects_non_finite_prices(self):
        with self.assertRaises(ProcurementValidationError):
            compare_quotations([
                {"supplier_name": "A", "unit_price": float("nan"), "quantity": 10, "currency": "AED", "delivery_days": 2},
            ])


class PurchaseApprovalTests(unittest.TestCase):
    def test_requires_approver_and_reference(self):
        with self.assertRaises(ProcurementValidationError):
            authorize_purchase_order(approved_by=None, approval_reference="APR-001")
        with self.assertRaises(ProcurementValidationError):
            authorize_purchase_order(approved_by="Manager", approval_reference=None)

    def test_accepts_auditable_human_approval(self):
        self.assertTrue(authorize_purchase_order(approved_by="Manager", approval_reference="APR-001"))


if __name__ == "__main__":
    unittest.main()
