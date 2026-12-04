import unittest

from agents.local_specialists import run_local_specialist
from agents.procurement_protocol import (
    DemandForecastRequest, FollowUpUpdateRequest, InventoryUpdateRequest,
    NegotiationPlanRequest, PurchaseOrderDraftRequest, QuotationAnalysisRequest,
    QuotationLine,
)


class LocalSpecialistTests(unittest.TestCase):
    def test_quotation_analysis_ranks_quotes(self):
        result = run_local_specialist(QuotationAnalysisRequest(
            request_id="Q-1", quantity=10,
            quotations=[
                QuotationLine(supplier_name="B", unit_price=12, currency="AED", delivery_days=4, payment_terms="30 days", quotation_reference="B-1"),
                QuotationLine(supplier_name="A", unit_price=10, currency="AED", delivery_days=7, payment_terms="60 days", quotation_reference="A-1"),
            ],
        ))
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.ranked_quotations[0].supplier_name, "A")

    def test_negotiation_is_a_draft_only(self):
        result = run_local_specialist(NegotiationPlanRequest(
            request_id="N-1", supplier_name="Steel Co", current_unit_price=100,
            target_unit_price=90, currency="AED", quantity=500, delivery_days=30,
            payment_terms="30 days", objectives=[], constraints=[],
        ))
        self.assertEqual(result.status, "draft_prepared")
        self.assertIn("internal review only", result.draft_message)

    def test_po_cannot_be_released(self):
        result = run_local_specialist(PurchaseOrderDraftRequest(
            request_id="PO-1", supplier_name="Steel Co", supplier_address="UAE",
            quotation_reference="QT-1", material="Steel", specification="S355",
            quantity=10, unit="MT", unit_price=1000, currency="AED",
            delivery_location="Dubai", required_delivery_date="",
            payment_terms="30 days", incoterm="DAP", notes="",
        ))
        self.assertTrue(result.approval_required)
        self.assertFalse(result.release_allowed)

    def test_follow_up_validates_status(self):
        result = run_local_specialist(FollowUpUpdateRequest(
            request_id="F-1", po_reference="PO-1", supplier_name="Steel Co",
            update_status="confirmed", promised_delivery_date="", actual_delivery_date="",
            tracking_reference="", notes="",
        ))
        self.assertEqual(result.status, "confirmed")

    def test_inventory_reorder_calculation(self):
        result = run_local_specialist(InventoryUpdateRequest(
            request_id="I-1", item_code="ST-1", material="Steel", location="WH1",
            on_hand=5, minimum_stock=10, reorder_quantity=8, unit="MT",
        ))
        self.assertTrue(result.reorder_required)
        self.assertEqual(result.suggested_reorder_quantity, 8)

    def test_demand_forecast_calculation(self):
        result = run_local_specialist(DemandForecastRequest(
            request_id="D-1", material="Steel", monthly_consumption=[10, 20, 30],
            lead_time_days=30, safety_stock=5, current_stock=10, unit="MT",
        ))
        self.assertEqual(result.average_monthly_consumption, 20)
        self.assertEqual(result.reorder_point, 25)
        self.assertEqual(result.suggested_replenishment, 15)


if __name__ == "__main__":
    unittest.main()
