"""
ProofMesh — Comprehensive Verification Suite for Final Implementation

Covers:
1. SSRF URL validation & safe ZIP archive protections
2. Universal Data Provenance Analyzer (Methods A, B, C, status taxonomy)
3. Tampering demonstration on isolated CSV copy (HASH_MISMATCH)
4. Controlled Pandas analytics tool & Dataset-Aware AI Workflow execution
5. Evidence-based Trust Assessment & Dependency-Based Impact Analysis
6. Reproducible Random Forest Regressor & leakage prevention
7. Downloadable PDF and JSON Provenance Manifest generation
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
from ml_experiment import predict_bike_demand, train_bike_demand_random_forest
from security_utils import SecurityValidationError, safe_extract_zip_entries, validate_public_url
from trust_assessment import assess_dataset_trust
from universal_analyzer import (
    IntegrityStatus,
    analyze_dataset_payload,
    compute_sha256,
    create_tampered_copy_from_dataset,
)

client = TestClient(main.app)


def _get_auth_headers():
    username = "final_audit_tester"
    user = find_user_by_username(username)
    if not user:
        create_user(
            username=username,
            email="final_audit_tester@proofmesh.local",
            password_hash=hash_password("TestPass123!"),
            role="user",
            full_name="Final Audit Tester",
        )
        user = find_user_by_username(username)
    token = create_access_token(user["id"], role=user["role"])
    return {"Authorization": f"Bearer {token}"}


def _build_sample_bike_csv(rows: int = 80) -> bytes:
    records = []
    for i in range(rows):
        casual = 10 + (i % 15)
        registered = 40 + (i % 60)
        records.append(
            {
                "instant": i + 1,
                "dteday": f"2011-01-{(i % 28) + 1:02d}",
                "season": (i % 4) + 1,
                "yr": i % 2,
                "mnth": (i % 12) + 1,
                "hr": i % 24,
                "holiday": 0,
                "weekday": i % 7,
                "workingday": 1 if (i % 7) < 5 else 0,
                "weathersit": (i % 3) + 1,
                "temp": round(0.2 + 0.01 * (i % 50), 2),
                "atemp": round(0.22 + 0.01 * (i % 50), 2),
                "hum": round(0.4 + 0.005 * (i % 40), 2),
                "windspeed": 0.15,
                "casual": casual,
                "registered": registered,
                "cnt": casual + registered,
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

    csv_bytes = _build_sample_bike_csv(60)
    expected_sha = compute_sha256(csv_bytes)

    # Experiment A: Missing source -> SOURCE_NOT_PROVIDED
    missing_res = analyze_dataset_payload(
        content_bytes=csv_bytes,
        filename="hour.csv",
        input_method="file_upload",
    )
    assert missing_res["verification_status"] == IntegrityStatus.SOURCE_NOT_PROVIDED
    assert missing_res["sha256_hash"] == expected_sha
    assert missing_res["row_count"] == 60
    assert missing_res["column_count"] == 17

    # Experiment B: Declared metadata without URL -> SOURCE_UNVERIFIED
    declared_res = analyze_dataset_payload(
        content_bytes=csv_bytes,
        filename="hour.csv",
        input_method="file_upload",
        declared_origin="Local UCI Export",
        publisher="UCI ML Repository",
    )
    assert declared_res["verification_status"] == IntegrityStatus.SOURCE_UNVERIFIED

    # Mock DNS resolution to a public IP for offline test sandbox
    monkeypatch.setattr(
        _socket,
        "getaddrinfo",
        lambda host, port, *args, **kwargs: [(_socket.AF_INET, _socket.SOCK_STREAM, 6, "", ("128.195.10.25", 443))],
    )

    # Experiment C: File + URL exact match -> HASH_MATCH
    def mock_fetcher_match(url, max_bytes=25 * 1024 * 1024):
        return csv_bytes, url, "text/csv", {"ETag": "mock-etag"}

    match_res = analyze_dataset_payload(
        content_bytes=csv_bytes,
        filename="hour.csv",
        input_method="file_and_url",
        source_url="https://archive.ics.uci.edu/ml/machine-learning-databases/00275/hour.csv",
        remote_fetcher=mock_fetcher_match,
    )
    assert match_res["verification_status"] == IntegrityStatus.HASH_MATCH
    assert match_res["observed_evidence"]["byte_comparison_performed"] is True

    # Experiment D: File + URL modified bytes -> HASH_MISMATCH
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
    # Original file must remain intact
    assert compute_sha256(Path(match_res["storage_path"]).read_bytes()) == expected_sha


# ------------------------------------------------------------------
# 3. Controlled Pandas Tool & Reproducible ML Experiment
# ------------------------------------------------------------------
def test_controlled_pandas_and_reproducible_random_forest(tmp_path):
    csv_bytes = _build_sample_bike_csv(120)
    csv_file = tmp_path / "hour_sample.csv"
    csv_file.write_bytes(csv_bytes)

    stats = compute_dataset_statistics(str(csv_file), "What is the total number of bike rentals?")
    bike = stats["bike_sharing_analytics"]
    assert bike["total_rentals"] == bike["casual_rentals"] + bike["registered_rentals"]
    assert len(bike["season_breakdown"]) == 4
    assert len(bike["peak_hours_top6"]) == 6

    run1 = train_bike_demand_random_forest(str(csv_file), dataset_id="ds_test_ml", random_state=42, n_estimators=20)
    run2 = train_bike_demand_random_forest(str(csv_file), dataset_id="ds_test_ml", random_state=42, n_estimators=20)
    assert "casual" in run1["dropped_leakage_columns"]
    assert "registered" in run1["dropped_leakage_columns"]
    assert "casual" not in run1["features"]
    assert "registered" not in run1["features"]
    assert run1["metrics"]["mae"] == run2["metrics"]["mae"]
    assert run1["metrics"]["r2"] == run2["metrics"]["r2"]
    assert run1["dataset_sha256"] == compute_sha256(csv_bytes)

    pred = predict_bike_demand(
        run1["artifact_path"],
        {f: 1.0 if f in ("season", "yr", "mnth", "weathersit", "workingday") else 0.5 for f in run1["features"]},
    )
    assert isinstance(pred["predicted_cnt"], float)


# ------------------------------------------------------------------
# 4. End-to-End API Flow: Upload -> Workflow -> Integrity Flag -> Impact -> PDF/JSON Manifest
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
    csv_bytes = _build_sample_bike_csv(90)

    # 1. Upload dataset via Method A
    resp_up = client.post(
        "/api/analyzer/upload-file",
        headers=headers,
        files={"file": ("hour.csv", csv_bytes, "text/csv")},
        data={
            "dataset_name": "UCI Bike Benchmark Test Copy",
            "declared_origin": "https://archive.ics.uci.edu/dataset/275/bike-sharing-dataset",
            "publisher": "UCI Machine Learning Repository",
            "license": "CC BY 4.0",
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
            "workflow_name": "Bike Demand Test Analysis",
            "task_description": "What is the total number of bike rentals and highest season?",
            "dataset_id": dataset_id,
        },
    )
    assert resp_wf.status_code == 201, resp_wf.text
    wf_data = resp_wf.json()
    assert wf_data["dataset_id"] == dataset_id
    assert "dataset_analysis_tool" in wf_data["tools_used"]
    assert wf_data["dataset_hash"] == ds_data["sha256_hash"]

    # 3. Train ML model on uploaded dataset
    resp_ml = client.post(
        "/api/ml/train-bike-model",
        headers=headers,
        json={"dataset_id": dataset_id, "n_estimators": 20},
    )
    assert resp_ml.status_code == 201, resp_ml.text
    ml_data = resp_ml.json()
    assert ml_data["dataset_sha256"] == ds_data["sha256_hash"]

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
            "source_url": "https://archive.ics.uci.edu/dataset/275/bike-sharing-dataset",
            "publisher": "UCI",
            "license": "CC BY 4.0",
            "doi": "10.24432/C5W894",
            "version": "1.0",
            "sha256_hash": "a" * 64,
            "filename": "hour.csv",
            "row_count": 100,
            "column_count": 17,
            "retrieval_timestamp": "2026-01-01T00:00:00Z",
            "observed_evidence": {"byte_comparison_performed": True},
        }
    )
    assert res["evidence_distinctions"]["content_hash_matched"] is True
    assert res["evidence_distinctions"]["source_independently_observed"] is True
    assert res["confidence_index"] >= 80


# ------------------------------------------------------------------
# 5. Public Overview, Google OAuth & Owner-Only ADMIN_EMAIL RBAC
# ------------------------------------------------------------------
def test_public_overview_and_oauth_config_no_secrets():
    r_pub = client.get("/api/public/overview")
    assert r_pub.status_code == 200
    body = r_pub.json()
    assert body["project"] == "ProofMesh"
    assert "Establish Trust" in body["tagline"]
    assert body["benchmark_dataset"]["doi"] == "10.24432/C5W894"
    # Never leak users or passwords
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
    from auth.auth_database import find_user_by_username
    default_admin = find_user_by_username("admin")
    if default_admin:
        non_owner_token = create_access_token(default_admin["id"], role="admin")
        r_blocked = client.get(
            "/api/auth/admin/overview",
            headers={"Authorization": f"Bearer {non_owner_token}"},
        )
        assert r_blocked.status_code == 403

    # 3. Real Google ID token verification flow (mocking Google's public key verifier)
    from google.oauth2 import id_token as google_id_token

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
        json={"credential": "mock.verified.google.id.token.string", "portal": "admin"},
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

