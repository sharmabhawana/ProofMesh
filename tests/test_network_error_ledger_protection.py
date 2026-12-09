"""
test_network_error_ledger_protection.py
---------------------------------------
Verifies that when an external API encounters a network or DNS failure:
1. The workflow status is recorded as 'failed' with clear diagnostic messaging.
2. The failure does NOT corrupt the provenance ledger or break the SHA-256 hash chain.
3. verify_saved_chain() continues to return PASS (no false tampering alerts).
"""

import socket
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from main import app
from provenance_integrity import verify_saved_chain

client = TestClient(app)

def test_dns_failure_handling_and_ledger_protection(isolated_db, preserve_provenance_ledger):
    # Verify initial integrity status is PASS
    assert verify_saved_chain() is True, "Pre-condition: integrity chain must be valid"

    # Login as admin to get auth header
    res_login = client.post("/api/auth/admin/login", data={"username": "admin", "password": "AdminPass123!"})
    assert res_login.status_code == 200
    token = res_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Simulate a DNS resolution failure ([Errno 11001] getaddrinfo failed) during LLM invocation
    with patch("langchain_google_genai.chat_models.ChatGoogleGenerativeAI.invoke") as mock_invoke:
        mock_invoke.side_effect = socket.gaierror(11001, "getaddrinfo failed")

        res_run = client.post(
            "/api/workflows/run",
            json={
                "workflow_name": "Simulated DNS Outage Test",
                "task_description": "Test how system behaves when generativelanguage.googleapis.com is unreachable",
                "model_name": "gemini-3.5-flash-lite",
            },
            headers=headers,
        )

        assert res_run.status_code == 201
        data = res_run.json()
        assert data["status"] == "failed"
        assert "DNS / Network Resolution Failure" in data["error"]
        assert "generativelanguage.googleapis.com" in data["error"]

    # Verify that the failure did NOT corrupt the provenance ledger
    assert verify_saved_chain() is True, "Post-condition: integrity chain must STILL be valid after network error"

    # Verify via API endpoint as well
    res_integrity = client.get("/api/integrity-status", headers=headers)
    assert res_integrity.status_code == 200
    integ_data = res_integrity.json()
    assert integ_data["status"] == "PASS"
    assert integ_data["tampering_detected"] is False

    print("DNS OUTAGE LEDGER PROTECTION TEST PASSED!")


if __name__ == "__main__":
    test_dns_failure_handling_and_ledger_protection()
