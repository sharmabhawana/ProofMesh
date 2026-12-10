import json
import shutil
import tempfile
from pathlib import Path

import provenance_integrity as integrity


def test_log_tampering():
    original_log = integrity.LOG_FILE
    original_chain = integrity.CHAIN_FILE

    try:
        # Create an isolated temporary testing directory
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            test_log = temp_path / "provenance_logs.json"
            test_chain = temp_path / "provenance_integrity_chain.json"

            # Copy original files into the temporary directory
            shutil.copy2(original_log, test_log)
            shutil.copy2(original_chain, test_chain)

            # Redirect verification to temporary files
            integrity.LOG_FILE = test_log
            integrity.CHAIN_FILE = test_chain

            # Modify one event in the temporary provenance log
            with test_log.open("r", encoding="utf-8") as file:
                events = json.load(file)

            events[0]["tampering_test"] = (
                "Unauthorized source log modification"
            )

            with test_log.open("w", encoding="utf-8") as file:
                json.dump(events, file, indent=4)

            print("=" * 55)
            print("ProofMesh - Source Log Tampering Test")
            print("=" * 55)

            # Verify the modified log against the original saved chain
            result = integrity.verify_saved_chain()

            if result is False:
                print("\nTampering detected: YES")
                print("Source log tampering test: PASS")
            else:
                print("\nTampering detected: NO")
                print("Source log tampering test: FAIL")
                print(
                    "Check whether verify_saved_chain() "
                    "compares current events with saved events."
                )

    finally:
        # Restore original file paths
        integrity.LOG_FILE = original_log
        integrity.CHAIN_FILE = original_chain

        print("\nOriginal project files were not modified.")


if __name__ == "__main__":
    test_log_tampering()


def test_hash_chain_tampering_matrix(tmp_path):
    """Verify untampered, modified, missing, reordered, and wrong-previous-hash chain detection."""
    import copy

    import provenance_integrity as integrity

    original_log = integrity.LOG_FILE
    original_chain = integrity.CHAIN_FILE
    test_log = tmp_path / "provenance_logs.json"
    test_chain = tmp_path / "provenance_integrity_chain.json"

    events = [
        {"event_id": "evt-1", "workflow_id": "wf-test", "timestamp": "2026-01-01T00:00:00Z", "event_type": "MODEL_DETAILS", "agent": "ProofMesh-Agent", "metadata": {"model": "gemini-3.5-flash-lite", "provider": "Google Gemini"}},
        {"event_id": "evt-2", "workflow_id": "wf-test", "timestamp": "2026-01-01T00:00:01Z", "event_type": "TOOL_START", "agent": "ProofMesh-Agent", "tool": "knowledge_lookup", "metadata": {}},
        {"event_id": "evt-3", "workflow_id": "wf-test", "timestamp": "2026-01-01T00:00:02Z", "event_type": "DECISION", "agent": "ProofMesh-Agent", "output": "ok", "metadata": {"source": "Controlled ProofMesh Knowledge Base"}},
    ]
    test_log.write_text(json.dumps(events, indent=2), encoding="utf-8")

    try:
        integrity.LOG_FILE = test_log
        integrity.CHAIN_FILE = test_chain
        integrity.build_hash_chain()

        # 1. Untampered chain passes
        assert integrity.verify_saved_chain() is True
        chain_data = json.loads(test_chain.read_text(encoding="utf-8"))
        base_records = chain_data["records"]
        head = chain_data["chain_head"]
        assert integrity.verify_chain(copy.deepcopy(base_records), expected_head=head) is True

        # 2. Modified event payload fails
        modified = copy.deepcopy(base_records)
        modified[1]["event"]["tool"] = "tampered_tool"
        assert integrity.verify_chain(modified, expected_head=head) is False

        # 3. Missing record fails (both head removal and interior deletion)
        assert integrity.verify_chain(copy.deepcopy(base_records[:-1]), expected_head=head) is False
        assert integrity.verify_chain(copy.deepcopy(base_records[1:]), expected_head=head) is False

        # 4. Reordered records fail
        reordered = copy.deepcopy(base_records)
        reordered[0], reordered[1] = reordered[1], reordered[0]
        assert integrity.verify_chain(reordered, expected_head=head) is False

        # 5. Incorrect previous_hash fails
        broken_link = copy.deepcopy(base_records)
        broken_link[1]["previous_hash"] = "f" * 64
        assert integrity.verify_chain(broken_link, expected_head=head) is False
    finally:
        integrity.LOG_FILE = original_log
        integrity.CHAIN_FILE = original_chain


def test_trust_and_impact_edge_cases(isolated_db, monkeypatch):
    """Verify trust assessment failure/unknown caps and disconnected graph impact traversal."""
    import impact_analysis
    import trust_assessment

    # 1. Trust heuristic edge cases
    assert trust_assessment.classify_trust(95.0, integrity_valid=False) == "Low"
    assert trust_assessment.classify_trust(85.0, integrity_valid=True) == "High"
    assert trust_assessment.classify_trust(65.0, integrity_valid=True) == "Moderate"

    unknown_ds = trust_assessment.assess_dataset_trust(
        {
            "dataset_id": "ds_unknown",
            "dataset_name": "Local Unverified",
            "verification_status": "SOURCE_NOT_PROVIDED",
            "sha256_hash": "a" * 64,
            "filename": "local.csv",
            "row_count": 5,
            "column_count": 2,
        }
    )
    assert unknown_ds["evidence_distinctions"]["source_authenticity_unknown"] is True
    assert unknown_ds["confidence_index"] <= 69.0

    compromised_ds = trust_assessment.assess_dataset_trust(
        {
            "dataset_id": "ds_bad",
            "dataset_name": "Modified Copy",
            "verification_status": "HASH_MISMATCH",
            "is_integrity_compromised": True,
            "source_url": "https://example.org/data.csv",
        },
        dependent_workflows=[{"workflow_id": "wf-1", "workflow_name": "WF 1"}],
    )
    assert compromised_ds["confidence_index"] <= 35.0
    assert len(compromised_ds["flagged_dependent_workflows"]) == 1

    # Missing provenance -> workspace with no records returns No Data cleanly
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)
    res = client.post(
        "/api/auth/register",
        json={
            "username": "matrix_empty_user",
            "email": "matrix_empty@example.com",
            "password": "StrongPassword123!",
            "full_name": "Matrix Empty",
        },
    )
    assert res.status_code == 201
    uid = res.json()["user_id"]
    empty_trust = trust_assessment.assess_user_trust(uid, is_admin=False)
    assert empty_trust["is_empty"] is True
    assert empty_trust["trust_score"] is None
    assert empty_trust["trust_category"] == "No Data"

    # 2. Disconnected graph traversal returns 0 affected decisions without failing
    nodes = {
        "ds_isolated": {"id": "ds_isolated", "labels": ["DataSource"], "properties": {"source": "Isolated Source", "node_id": "ds_isolated"}},
        "dec_unrelated": {"id": "dec_unrelated", "labels": ["Decision"], "properties": {"decision": "Unrelated output", "node_id": "dec_unrelated"}},
    }
    edges = []
    affected, intermediate, visited_count, paths = impact_analysis.traverse_dependencies("ds_isolated", nodes, edges)
    assert affected == []
    assert intermediate == []
    assert visited_count == 1
    assert paths == []

    # 3. Connected graph traversal traces DataSource -> Tool -> Decision
    connected_nodes = {
        "ds_src": {"id": "ds_src", "labels": ["DataSource"], "properties": {"source": "Trusted KB", "node_id": "ds_src"}},
        "tool_kb": {"id": "tool_kb", "labels": ["Tool"], "properties": {"name": "knowledge_lookup", "node_id": "tool_kb"}},
        "dec_out": {"id": "dec_out", "labels": ["Decision"], "properties": {"decision": "Verified response", "node_id": "dec_out"}},
    }
    connected_edges = [
        {"source": "ds_src", "target": "tool_kb", "type": "RETRIEVED_FROM", "relationship": "RETRIEVED_FROM"},
        {"source": "tool_kb", "target": "dec_out", "type": "INFLUENCED", "relationship": "INFLUENCED"},
    ]
    downstream, affected, visited_count, traversed_edges = impact_analysis.traverse_dependencies("ds_src", connected_nodes, connected_edges)
    assert visited_count == 3
    assert len(traversed_edges) == 2
    assert any(d.get("node_id") == "dec_out" for d in affected)


def test_agent_invalid_input_and_tool_failure_provenance(isolated_db, tmp_path, monkeypatch):
    """Verify empty agent requests fail validation and tool failures record TOOL_ERROR provenance."""
    import pytest
    from fastapi.testclient import TestClient

    import agent_workflow
    import provenance_logger
    from main import app

    with pytest.raises(ValueError):
        agent_workflow.run_workflow("   ")

    # Tool error capture in ProvenanceLogger without mutating production logs
    temp_log = tmp_path / "tool_err_log.json"
    monkeypatch.setattr(provenance_logger, "LOG_FILE", temp_log)
    logger = provenance_logger.ProvenanceLogger(workflow_id="wf-tool-err", user_id=42)
    logger.on_tool_start({"name": "knowledge_lookup"}, "provenance", run_id="run-123")
    logger.on_tool_error(RuntimeError("Simulated tool failure postgres://user:secretpass@db.local:5432/app"), run_id="run-123")
    assert any(ev["event_type"] == "TOOL_ERROR" for ev in logger.events)
    err_ev = next(ev for ev in logger.events if ev["event_type"] == "TOOL_ERROR")
    assert "secretpass" not in str(err_ev["output"])
    assert err_ev["metadata"]["user_id"] == 42

    # Invalid empty workflow execution request via REST API returns HTTP 422
    client = TestClient(app)
    reg = client.post(
        "/api/auth/register",
        json={
            "username": "matrix_wf_user",
            "email": "matrix_wf@example.com",
            "password": "StrongPassword123!",
            "full_name": "Matrix WF",
        },
    )
    assert reg.status_code == 201
    login_res = client.post(
        "/api/auth/login",
        data={"username": "matrix_wf_user", "password": "StrongPassword123!"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    bad_wf = client.post(
        "/api/workflows/run",
        headers={"Authorization": f"Bearer {token}"},
        json={"workflow_name": "Invalid WF", "user_request": "   "},
    )
    assert bad_wf.status_code in (400, 422)