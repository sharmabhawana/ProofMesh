"""
Test Stage 3 (AI Workflow Execution) and Stage 4 (Customer Uploads & Reports)
"""

import io
import json
import os
import socket
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from main import app


def _can_resolve_host(hostname: str, port: int = 443, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((hostname, port), timeout=timeout):
            return True
    except OSError:
        return False


def test_stage3_workflow_and_stage4_uploads_offline(
    isolated_db,
    preserve_provenance_ledger,
    monkeypatch,
):
    """
    Deterministic offline end-to-end test for Stage 3 workflow execution (with mocked Gemini)
    and Stage 4 customer uploads, integrity verification, graph generation, and report download.
    """
    monkeypatch.setenv("TESTING", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "mock-offline-gemini-key")
    client = TestClient(app)

    # 1. Register and login as test user to get auth token
    client.post(
        "/api/auth/register",
        json={
            "username": "stage3_test_user",
            "email": "stage3_test@proofmesh.local",
            "password": "UserPass123!",
            "full_name": "Stage 3 Tester",
        },
    )
    r_login = client.post(
        "/api/auth/login",
        data={"username": "stage3_test_user", "password": "UserPass123!"},
    )
    assert r_login.status_code == 200, f"Login failed: {r_login.text}"
    token = r_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Test POST /api/workflows/run with deterministic mocked Gemini response
    mock_ai_reply = AIMessage(
        content="Provenance tracking records data lineage, tool evidence, and cryptographic hashes to reduce agent hallucinations."
    )
    with patch(
        "langchain_google_genai.chat_models.ChatGoogleGenerativeAI.invoke",
        return_value=mock_ai_reply,
    ) as mock_invoke:
        r_run = client.post(
            "/api/workflows/run",
            headers=headers,
            json={
                "workflow_name": "Autonomous Compliance Audit",
                "task_description": "Verify provenance for data source compliance and audit rules.",
                "model_name": "gemini-3.5-flash-lite",
            },
        )
        assert mock_invoke.called

    assert r_run.status_code == 201, f"Workflow execution failed: {r_run.text}"
    wf_data = r_run.json()
    wf_id = wf_data["workflow_id"]
    assert wf_data["status"] == "completed", f"Status not completed: {wf_data}"
    assert "Provenance tracking records data lineage" in wf_data["output"]
    assert wf_data["provenance_events_count"] == 8

    # 3. Test GET /api/workflows
    r_list = client.get("/api/workflows", headers=headers)
    assert r_list.status_code == 200
    wf_list = r_list.json()
    assert any(w["workflow_id"] == wf_id for w in wf_list), "Created workflow not found in list."

    # 4. Test GET /api/workflows/{id}
    r_get = client.get(f"/api/workflows/{wf_id}", headers=headers)
    assert r_get.status_code == 200
    assert r_get.json()["workflow_id"] == wf_id

    # 5. Test POST /api/uploads
    sample_log = [
        {
            "event_id": "test_ev_01",
            "event_type": "TOOL_START",
            "agent": "SecurityAgent-Alpha",
            "model": "gemini-3.6-flash",
            "tool": "cve_scanner",
            "input": "scan target host",
            "timestamp": "2026-11-04T12:00:00Z",
        },
        {
            "event_id": "test_ev_02",
            "event_type": "TOOL_END",
            "agent": "SecurityAgent-Alpha",
            "tool": "cve_scanner",
            "output": "0 vulnerabilities found",
            "timestamp": "2026-11-04T12:00:05Z",
        },
        {
            "event_id": "test_ev_03",
            "event_type": "DECISION",
            "agent": "SecurityAgent-Alpha",
            "output": "Target system approved for deployment",
            "timestamp": "2026-11-04T12:00:08Z",
        },
    ]

    file_bytes = json.dumps(sample_log).encode("utf-8")
    r_upload = client.post(
        "/api/uploads",
        headers=headers,
        files={"file": ("agent_security_audit.json", io.BytesIO(file_bytes), "application/json")},
    )
    assert r_upload.status_code == 201, f"Upload failed: {r_upload.text}"
    upl_data = r_upload.json()
    upl_id = upl_data["upload_id"]
    assert upl_data["total_events"] == 3

    # 6. Test GET /api/uploads/{id}/events
    r_ev = client.get(f"/api/uploads/{upl_id}/events", headers=headers)
    assert r_ev.status_code == 200
    events = r_ev.json()
    assert len(events) == 3

    # 7. Test GET /api/uploads/{id}/integrity
    r_integ = client.get(f"/api/uploads/{upl_id}/integrity", headers=headers)
    assert r_integ.status_code == 200
    assert r_integ.json()["verified"] is True

    # 8. Test GET /api/uploads/{id}/graph
    r_graph = client.get(f"/api/uploads/{upl_id}/graph", headers=headers)
    assert r_graph.status_code == 200
    graph = r_graph.json()
    assert len(graph["nodes"]) > 0

    # 9. Test GET /api/reports and download
    r_rep = client.get("/api/reports", headers=headers)
    assert r_rep.status_code == 200
    reports = r_rep.json()
    assert len(reports) >= 2  # Workflow report + upload validation report
    rep_id = reports[0]["report_id"]

    r_dl = client.get(f"/api/reports/{rep_id}/download", headers=headers)
    assert r_dl.status_code == 200
    assert len(r_dl.content) > 0


def test_stage3_workflow_dns_error_handling(
    isolated_db,
    preserve_provenance_ledger,
    monkeypatch,
):
    """Verify workflow error handling when external Gemini endpoint is unreachable."""
    monkeypatch.setenv("TESTING", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "mock-offline-gemini-key")
    client = TestClient(app)

    r_login = client.post(
        "/api/auth/login",
        data={"username": "admin", "password": "AdminPass123!"},
    )
    assert r_login.status_code == 200
    headers = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

    with patch(
        "langchain_google_genai.chat_models.ChatGoogleGenerativeAI.invoke",
        side_effect=socket.gaierror(11001, "getaddrinfo failed"),
    ):
        r_run = client.post(
            "/api/workflows/run",
            headers=headers,
            json={
                "workflow_name": "Offline DNS Diagnostic Audit",
                "task_description": "Verify error classification when Gemini endpoint DNS resolution fails.",
                "model_name": "gemini-3.5-flash-lite",
            },
        )

    assert r_run.status_code == 201
    wf_data = r_run.json()
    assert wf_data["status"] == "failed"
    assert "DNS / Network Resolution Failure" in (wf_data.get("error") or "")


@pytest.mark.integration
def test_stage3_live_gemini_workflow(isolated_db, preserve_provenance_ledger):
    """
    Live Gemini API integration test for Stage 3 workflow execution.
    Skipped automatically when GEMINI_API_KEY or external network access is unavailable.
    """
    if not os.getenv("GEMINI_API_KEY", "").strip():
        pytest.skip("GEMINI_API_KEY is not configured for live Gemini integration testing.")
    if not _can_resolve_host("generativelanguage.googleapis.com", 443):
        pytest.skip("External network access to generativelanguage.googleapis.com is unavailable.")

    client = TestClient(app)
    r_login = client.post(
        "/api/auth/login",
        data={"username": "admin", "password": "AdminPass123!"},
    )
    assert r_login.status_code == 200
    headers = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

    r_run = client.post(
        "/api/workflows/run",
        headers=headers,
        json={
            "workflow_name": "Live Gemini Stage 3 Verification",
            "task_description": "Verify provenance for data source compliance and audit rules.",
            "model_name": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        },
    )
    assert r_run.status_code == 201, f"Workflow execution failed: {r_run.text}"
    wf_data = r_run.json()
    assert wf_data["status"] == "completed", f"Live Gemini workflow failed: {wf_data}"
    assert wf_data["provenance_events_count"] == 8


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from conftest import isolated_sqlite_database

    os.environ["TESTING"] = "true"
    with tempfile.TemporaryDirectory() as tmp_dir:
        with isolated_sqlite_database(Path(tmp_dir) / "stage3_stage4.db"):
            sys.exit(pytest.main([__file__, "-v"]))
