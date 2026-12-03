import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class WorkspaceTests(unittest.TestCase):
    def test_workspace_has_all_eight_workflow_templates(self):
        page = (ROOT / "web" / "index.html").read_text()
        for workflow_id in [
            "supplier", "quotes", "rfq", "negotiation",
            "po", "followup", "inventory", "forecast",
        ]:
            with self.subTest(workflow_id=workflow_id):
                self.assertIn('id:"' + workflow_id + '"', page)

    def test_workspace_does_not_send_network_requests_or_embed_secrets(self):
        page = (ROOT / "web" / "index.html").read_text()
        for forbidden in ["fetch(", "XMLHttpRequest", "WebSocket", "Bearer ", "NOVA_.*_SEED"]:
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, page)

    def test_workspace_warns_that_it_is_not_live_and_po_requires_approval(self):
        page = (ROOT / "web" / "index.html").read_text()
        self.assertIn("لا ترسل رسائل", page)
        self.assertIn("موافقة بشرية", page)


if __name__ == "__main__":
    unittest.main()
