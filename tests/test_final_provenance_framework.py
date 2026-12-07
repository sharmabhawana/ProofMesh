"""
ProofMesh — Comprehensive Verification Suite

Covers:
1. SSRF URL validation & safe ZIP archive protections
2. Universal Data Provenance Analyzer (Methods A, B, C, status taxonomy)
3. Ephemeral missing-file detection (409 Conflict), re-upload recovery & cleanup
4. Tampering demonstration on isolated CSV copy (HASH_MISMATCH)
5. Controlled generic Pandas analytics & Dataset-Aware AI Workflow execution
6. Optional generic Random Forest Regressor, compatibility checks & unsuitable dataset rejection
7. Evidence-based Trust Assessment, BFS Impact Analysis & PDF/JSON Provenance Manifest
8. Strict Public Overview privacy & Normal User vs Owner ADMIN_EMAIL RBAC
"""

import io
import json
import zipfile
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import main
from auth.auth_database import create_user, find_user_by_username
from auth.security import create_access_token, hash_password
from dataset_tools import compute_dataset_statistics
from ml_experiment import (
    inspect_csv_ml_compatibility,
    predict_with_model,
    train_random_forest_model,
)
from security_utils import SecurityValidationError, safe_extract_zip_entries, validate_public_url
from trust_assessment import assess_dataset_trust
from universal_analyzer import (
    IntegrityStatus,
    analyze_dataset_payload,
    compute_sha256,
    create_tampered_copy_from_dataset,
)

client = TestClient(main.app)


def _get_auth_headers(username: str = "final_audit_tester", email: str = "final_audit_tester@proofmesh.local"):
    user = find_user_by_username(username)
    if not user:
        create_user(
            username=username,
            email=email,
            password_hash=hash_password("TestPass123!"),
            role="user",
            full_name="Final Audit Tester",
        )
        user = find_user_by_username(username)
    token = create_access_token(user["id"], role=user["role"])
    return {"Authorization": f"Bearer {token}"}


def _build_generic_tabular_csv(rows: int = 80) -> bytes:
    records = []
    regions = ["North", "South", "East", "West"]
    for i in range(rows):
        units = 10 + (i % 25)
        unit_price = round(12.5 + 0.5 * (i % 10), 2)
        marketing_spend = round(100.0 + 3.2 * i, 2)
        revenue = round(units * unit_price + 0.4 * marketing_spend, 2)
        records.append(
            {
                "id": i + 1,
                "region": regions[i % 4],
                "units": units,
                "unit_price": unit_price,
                "marketing_spend": marketing_spend,
                "revenue": revenue,
            }
        )
    df = pd.DataFrame(records)
    return df.to_csv(index=False).encode("utf-8")


# ------------------------------------------------------------------
# 1. Security: SSRF & Safe ZIP Protections
# ------------------------------------------------------------------
def test_ssrf_blocks_private_loopback_and_metadata_urls():
    blocked = [
        "file:///etc/passwd",
        "ftp://example.com/file.csv",
        "http://localhost:8000/health",
        "http://127.0.0.1:8000/api/health",
        "http://169.254.169.254/latest/meta-data/",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://10.0.0.5/dataset.csv",
        "http://192.168.1.10/data.csv",
        "https://user:secret@example.com/data.csv",
    ]
    for url in blocked:
        with pytest.raises(SecurityValidationError):
            validate_public_url(url)


def test_safe_zip_rejects_path_traversal():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("../../evil.csv", "a,b\n1,2\n")
    with pytest.raises(SecurityValidationError):
        safe_extract_zip_entries(buf.getvalue())


# ------------------------------------------------------------------
# 2. Universal Provenance Analyzer & Tampering Experiment
# ------------------------------------------------------------------
def test_universal_analyzer_statuses_and_tamper_detection(monkeypatch):
    import socket as _socket

    csv_bytes = _build_generic_tabular_csv(60)
    expected_sha = compute_sha256(csv_bytes)

    # Method A without metadata -> SOURCE_NOT_PROVIDED
    missing_res = analyze_dataset_payload(
        content_bytes=csv_bytes,
        filename="sales_metrics.csv",
        input_method="file_upload",
    )
    assert missing_res["verification_status"] == IntegrityStatus.SOURCE_NOT_PROVIDED
    assert missing_res["sha256_hash"] == expected_sha
    assert missing_res["row_count"] == 60
    assert missing_res["column_count"] == 6

    # Method A with declared metadata without URL -> SOURCE_UNVERIFIED
    declared_res = analyze_dataset_payload(
        content_bytes=csv_bytes,
        filename="sales_metrics.csv",
        input_method="file_upload",
        declared_origin="Internal Data Export",
        publisher="Operations Analytics Team",
    )
    assert declared_res["verification_status"] == IntegrityStatus.SOURCE_UNVERIFIED

    # Mock DNS resolution to a public IP for offline test sandbox
    monkeypatch.setattr(
        _socket,
        "getaddrinfo",
        lambda host, port, *args, **kwargs: [(_socket.AF_INET, _socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
    )

    # Method C: File + URL exact match -> HASH_MATCH
    def mock_fetcher_match(url, max_bytes=25 * 1024 * 1024):
        return csv_bytes, url, "text/csv", {"ETag": "mock-etag"}

    match_res = analyze_dataset_payload(
        content_bytes=csv_bytes,
        filename="sales_metrics.csv",
        input_method="file_and_url",
        source_url="https://example.com/datasets/sales_metrics.csv",
        remote_fetcher=mock_fetcher_match,
    )
    assert match_res["verification_status"] == IntegrityStatus.HASH_MATCH
    assert match_res["observed_evidence"]["byte_comparison_performed"] is True

    # Isolated Tamper Experiment -> HASH_MISMATCH while original stays intact
    tampered = create_tampered_copy_from_dataset(
        original_storage_path=match_res["storage_path"],
        original_filename=match_res["filename"],
        original_sha256=match_res["sha256_hash"],
        original_dataset_id=match_res["dataset_id"],
        original_dataset_name=match_res["dataset_name"],
        source_url=match_res["source_url"],
    )
    assert tampered["verification_status"] == IntegrityStatus.HASH_MISMATCH
    assert tampered["is_integrity_compromised"] is True
    assert tampered["sha256_hash"] != expected_sha
    assert compute_sha256(Path(match_res["storage_path"]).read_bytes()) == expected_sha


# ------------------------------------------------------------------
# 3. Generic Controlled Pandas Tool & Reproducible Tabular ML
# ------------------------------------------------------------------
def test_generic_pandas_and_reproducible_random_forest(tmp_path):
    csv_bytes = _build_generic_tabular_csv(120)
    csv_file = tmp_path / "sales_sample.csv"
    csv_file.write_bytes(csv_bytes)

    stats = compute_dataset_statistics(str(csv_file), "Summarize revenue and top correlations.")
    assert stats["row_count"] == 120
    assert stats["column_count"] == 6
    assert "revenue" in stats["numeric_summary"]
    assert "region" in stats["categorical_top_values"]
    assert len(stats["top_correlations"]) >= 1

    compat = inspect_csv_ml_compatibility(str(csv_file))
    assert compat["compatible"] is True
    assert "revenue" in compat["numeric_columns"]

    run1 = train_random_forest_model(
        str(csv_file),
        dataset_id="ds_test_ml",
        target_column="revenue",
        random_state=42,
        n_estimators=20,
    )
    run2 = train_random_forest_model(
        str(csv_file),
        dataset_id="ds_test_ml",
        target_column="revenue",
        random_state=42,
        n_estimators=20,
    )
    assert "id" not in run1["features"]
    assert "revenue" not in run1["features"]
    assert run1["metrics"]["mae"] == run2["metrics"]["mae"]
    assert run1["metrics"]["r2"] == run2["metrics"]["r2"]
    assert run1["dataset_sha256"] == compute_sha256(csv_bytes)

    pred = predict_with_model(
        run1["artifact_path"],
        {f: 10.0 for f in run1["features"]},
    )
    assert pred["target_column"] == "revenue"
    assert isinstance(pred["predicted_value"], float)

    # Unsuitable small dataset (< 30 rows) is rejected cleanly
    small_csv = tmp_path / "tiny.csv"
    small_csv.write_text("a,b\n1,2\n3,4\n", encoding="utf-8")
    tiny_compat = inspect_csv_ml_compatibility(str(small_csv))
    assert tiny_compat["compatible"] is False
    with pytest.raises(ValueError, match="at least 30"):
        train_random_forest_model(str(small_csv), dataset_id="ds_tiny")


# ------------------------------------------------------------------
# 4. Missing File Recovery (409), Re-upload & Safe Deletion
# ------------------------------------------------------------------
def test_missing_file_recovery_reupload_and_delete():
    headers = _get_auth_headers()
    csv_bytes = _build_generic_tabular_csv(60)

    up = client.post(
        "/api/analyzer/upload-file",
        headers=headers,
        files={"file": ("sales_recovery.csv", csv_bytes, "text/csv")},
        data={"dataset_name": "Recovery Test Dataset"},
    )
    assert up.status_code == 201, up.text
    ds = up.json()
    ds_id = ds["dataset_id"]
    assert ds["file_available"] is True

    # Simulate ephemeral container restart wiping local storage file
    Path(ds["storage_path"]).unlink(missing_ok=True)

    list_resp = client.get("/api/analyzer/datasets", headers=headers)
    matched = [row for row in list_resp.json() if row["dataset_id"] == ds_id][0]
    assert matched["file_available"] is False

    # Training and workflow on missing file must return clean 409 Conflict (never silent substitution)
    ml_missing = client.post("/api/ml/train-model", headers=headers, json={"dataset_id": ds_id})
    assert ml_missing.status_code == 409

    wf_missing = client.post(
        "/api/workflows/run",
        headers=headers,
        json={
            "workflow_name": "Missing File Test",
            "task_description": "Analyze revenue metrics.",
            "dataset_id": ds_id,
        },
    )
    assert wf_missing.status_code == 409

    # Re-upload exact same file restores file_available=True cleanly
    reup = client.post(
        f"/api/analyzer/datasets/{ds_id}/reupload",
        headers=headers,
        files={"file": ("sales_recovery.csv", csv_bytes, "text/csv")},
    )
    assert reup.status_code == 200, reup.text
    assert reup.json()["file_available"] is True
    assert reup.json()["reupload_matched_original"] is True

    # Delete cleans up record
    del_resp = client.delete(f"/api/analyzer/datasets/{ds_id}", headers=headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True


# ------------------------------------------------------------------
# 5. End-to-End Flow: Upload -> Workflow -> ML -> Integrity -> Impact -> Manifest
# ------------------------------------------------------------------
def test_end_to_end_dataset_workflow_impact_and_manifest(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    log_path = Path("provenance_logs.json")
    chain_path = Path("provenance_integrity_chain.json")
    log_backup = log_path.read_text(encoding="utf-8") if log_path.exists() else None
    chain_backup = chain_path.read_text(encoding="utf-8") if chain_path.exists() else None

    try:
        _run_end_to_end_assertions()
    finally:
        if log_backup is not None:
            log_path.write_text(log_backup, encoding="utf-8")
        if chain_backup is not None:
            chain_path.write_text(chain_backup, encoding="utf-8")


def _run_end_to_end_assertions():
    headers = _get_auth_headers()
    csv_bytes = _build_generic_tabular_csv(90)

    # 1. Upload generic dataset
    resp_up = client.post(
        "/api/analyzer/upload-file",
        headers=headers,
        files={"file": ("quarterly_sales.csv", csv_bytes, "text/csv")},
        data={
            "dataset_name": "Quarterly Sales Sample",
            "declared_origin": "https://example.org/data/quarterly_sales.csv",
            "publisher": "Analytics Dept",
            "license": "MIT",
        },
    )
    assert resp_up.status_code == 201, resp_up.text
    ds_data = resp_up.json()
    dataset_id = ds_data["dataset_id"]
    assert ds_data["row_count"] == 90

    # 2. Run dataset-aware workflow using controlled Pandas tool
    resp_wf = client.post(
        "/api/workflows/run",
        headers=headers,
        json={
            "workflow_name": "Sales Summary Audit",
            "task_description": "Summarize revenue totals and numeric correlations in this dataset.",
            "dataset_id": dataset_id,
        },
    )
    assert resp_wf.status_code == 201, resp_wf.text
    wf_data = resp_wf.json()
    assert wf_data["dataset_id"] == dataset_id
    assert "dataset_analysis_tool" in wf_data["tools_used"]
    assert wf_data["dataset_hash"] == ds_data["sha256_hash"]

    # 3. Inspect schema and train ML model on selected column
    schema_resp = client.get(f"/api/ml/datasets/{dataset_id}/schema", headers=headers)
    assert schema_resp.status_code == 200
    assert schema_resp.json()["compatible"] is True

    resp_ml = client.post(
        "/api/ml/train-model",
        headers=headers,
        json={"dataset_id": dataset_id, "target_column": "revenue", "n_estimators": 20},
    )
    assert resp_ml.status_code == 201, resp_ml.text
    ml_data = resp_ml.json()
    assert ml_data["dataset_sha256"] == ds_data["sha256_hash"]
    assert ml_data["target_column"] == "revenue"

    # 4. Controlled integrity flag -> HASH_MISMATCH
    resp_flag = client.post(
        f"/api/analyzer/datasets/{dataset_id}/flag-integrity",
        headers=headers,
        json={"compromised": True, "reason": "Test controlled integrity mismatch"},
    )
    assert resp_flag.status_code == 200, resp_flag.text
    assert resp_flag.json()["verification_status"] == "HASH_MISMATCH"

    # 5. Trust assessment drops & flags workflow
    resp_detail = client.get(f"/api/analyzer/datasets/{dataset_id}", headers=headers)
    assert resp_detail.status_code == 200
    trust_info = resp_detail.json()["trust_assessment"]
    assert trust_info["evidence_distinctions"]["content_hash_mismatched"] is True
    assert trust_info["confidence_index"] <= 35.0
    assert len(trust_info["flagged_dependent_workflows"]) >= 1

    # 6. Dependency-based impact analysis identifies dependent decision
    resp_impact = client.get(
        f"/api/impact-analysis?node_type=Dataset&node_id={dataset_id}&check_integrity=true",
        headers=headers,
    )
    assert resp_impact.status_code == 200, resp_impact.text
    imp = resp_impact.json()
    assert imp["affected_decision_count"] >= 1
    assert any(d["status"] == "INTEGRITY_REVIEW_REQUIRED" for d in imp["affected_decisions"])

    # 7. Generate PDF & JSON Provenance Manifests and download both
    resp_man = client.post(
        "/api/reports/provenance-manifest",
        headers=headers,
        json={"dataset_id": dataset_id, "format": "both"},
    )
    assert resp_man.status_code == 201, resp_man.text
    reps = resp_man.json()["generated_reports"]
    assert len(reps) == 2
    for r in reps:
        dl = client.get(f"/api/reports/{r['report_id']}/download", headers=headers)
        assert dl.status_code == 200
        if r["report_type"] == "provenance_manifest_pdf":
            assert dl.content.startswith(b"%PDF")
        else:
            parsed = json.loads(dl.content.decode("utf-8"))
            assert parsed["cryptographic_integrity"]["sha256"] == ds_data["sha256_hash"]


def test_trust_distinction_flags():
    res = assess_dataset_trust(
        {
            "dataset_id": "ds_x",
            "dataset_name": "Sample",
            "verification_status": "HASH_MATCH",
            "is_integrity_compromised": False,
            "source_url": "https://example.org/datasets/sample.csv",
            "publisher": "Research Lab",
            "license": "CC BY 4.0",
            "doi": "10.1234/example",
            "version": "1.0",
            "sha256_hash": "a" * 64,
            "filename": "sample.csv",
            "row_count": 100,
            "column_count": 6,
            "retrieval_timestamp": "2026-01-01T00:00:00Z",
            "observed_evidence": {"byte_comparison_performed": True},
        }
    )
    assert res["evidence_distinctions"]["content_hash_matched"] is True
    assert res["evidence_distinctions"]["source_independently_observed"] is True
    assert res["confidence_index"] >= 80


# ------------------------------------------------------------------
# 6. Public Overview Privacy, Google OAuth & Owner-Only ADMIN_EMAIL RBAC
# ------------------------------------------------------------------
def test_public_overview_no_telemetry_or_secrets():
    r_pub = client.get("/api/public/overview")
    assert r_pub.status_code == 200
    body = r_pub.json()
    assert body["project"] == "ProofMesh"
    assert "Establish Trust" in body["tagline"]
    # Never leak internal telemetry, fixed benchmark telemetry, users, or passwords
    assert "benchmark_dataset" not in body
    assert "sample_telemetry" not in body
    assert "users" not in body
    assert "password" not in json.dumps(body).lower()

    r_oauth = client.get("/api/auth/oauth/config")
    assert r_oauth.status_code == 200
    assert "google_enabled" in r_oauth.json()


def test_google_oauth_verification_and_owner_admin_email(monkeypatch):
    monkeypatch.setenv("TESTING", "true")
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
    monkeypatch.setenv("ADMIN_EMAIL", "owner_admin_test@proofmesh.local")

    # 1. Standard user cannot access admin overview
    user_headers = _get_auth_headers()
    r_user_admin = client.get("/api/auth/admin/overview", headers=user_headers)
    assert r_user_admin.status_code == 403

    # 2. Existing non-owner 'admin' user is blocked when ADMIN_EMAIL is explicitly configured
    default_admin = find_user_by_username("admin")
    if default_admin:
        non_owner_token = create_access_token(default_admin["id"], role="admin")
        r_blocked = client.get(
            "/api/auth/admin/overview",
            headers={"Authorization": f"Bearer {non_owner_token}"},
        )
        assert r_blocked.status_code == 403

    # 3. Unified Google OAuth login grants standard 'user' to non-owner email and 'admin' ONLY to ADMIN_EMAIL
    from google.oauth2 import id_token as google_id_token

    monkeypatch.setattr(
        google_id_token,
        "verify_oauth2_token",
        lambda token, req, aud: {
            "iss": "https://accounts.google.com",
            "aud": aud,
            "email": "ordinary_google_user@proofmesh.local",
            "email_verified": True,
            "name": "Regular User",
            "sub": "google-sub-regular-456",
        },
    )
    r_reg = client.post(
        "/api/auth/google",
        json={"credential": "mock.verified.regular.token", "portal": "unified"},
    )
    assert r_reg.status_code == 200, r_reg.text
    assert r_reg.json()["user"]["role"] == "user"

    monkeypatch.setattr(
        google_id_token,
        "verify_oauth2_token",
        lambda token, req, aud: {
            "iss": "https://accounts.google.com",
            "aud": aud,
            "email": "owner_admin_test@proofmesh.local",
            "email_verified": True,
            "name": "Project Owner",
            "sub": "google-sub-owner-123",
        },
    )

    r_google = client.post(
        "/api/auth/google",
        json={"credential": "mock.verified.google.id.token.string", "portal": "unified"},
    )
    assert r_google.status_code == 200, r_google.text
    owner_data = r_google.json()
    assert owner_data["user"]["role"] == "admin"
    assert owner_data["user"]["email"] == "owner_admin_test@proofmesh.local"

    # 4. Authorized owner can access Admin Overview & real DB telemetry
    owner_headers = {"Authorization": f"Bearer {owner_data['access_token']}"}
    r_ov = client.get("/api/auth/admin/overview", headers=owner_headers)
    assert r_ov.status_code == 200, r_ov.text
    ov = r_ov.json()
    assert ov["users"]["total"] >= 1
    assert "system_health" in ov
    assert "audit_logs" in ov

    # 5. Logout revokes owner token cleanly
    r_out = client.post("/api/auth/logout", headers=owner_headers)
    assert r_out.status_code == 200
    assert client.get("/api/auth/admin/overview", headers=owner_headers).status_code == 401
