import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from agents import api_bridge


class ApiBridgeTests(unittest.TestCase):
    def setUp(self):
        api_bridge._hits.clear()
        self.settings = patch.multiple(
            api_bridge,
            API_TOKEN="N" * 48,
            MANAGER_ADDRESS="agent1" + "a" * 60,
            RATE_LIMIT=30,
        )
        self.settings.start()
        self.client = TestClient(api_bridge.app)

    def tearDown(self):
        self.client.close()
        self.settings.stop()
        api_bridge._hits.clear()

    def headers(self, token="N" * 48):
        return {"Authorization": f"Bearer {token}"}

    def test_health_is_available_without_exposing_configuration(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "status": "ok", "service": "nova-procurement-bridge"
        })

    def test_missing_and_invalid_bearer_tokens_are_rejected(self):
        missing = self.client.post("/api/tasks/quotes", json={},)
        invalid = self.client.post(
            "/api/tasks/quotes", json={}, headers=self.headers("wrong-token")
        )
        self.assertEqual(missing.status_code, 401)
        self.assertEqual(invalid.status_code, 401)

    def test_bridge_fails_closed_without_secret_configuration(self):
        with patch.object(api_bridge, "API_TOKEN", ""):
            response = self.client.post(
                "/api/tasks/quotes", json={}, headers=self.headers()
            )
        self.assertEqual(response.status_code, 503)

    def test_unknown_task_and_invalid_payload_are_rejected_before_agent_query(self):
        unknown = self.client.post(
            "/api/tasks/not-a-task", json={}, headers=self.headers()
        )
        invalid = self.client.post(
            "/api/tasks/quotes",
            json={"request_id": "REQ-1"},
            headers=self.headers(),
        )
        self.assertEqual(unknown.status_code, 404)
        self.assertEqual(invalid.status_code, 422)

    def test_request_size_limit_is_enforced(self):
        response = self.client.post(
            "/api/tasks/quotes",
            content=b"x" * (api_bridge.MAX_BODY_BYTES + 1),
            headers={**self.headers(), "Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 413)


if __name__ == "__main__":
    unittest.main()
