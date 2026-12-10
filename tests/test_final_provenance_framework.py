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
import time
import zipfile
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import main
from auth.auth_database import create_user, find_user_by_username, initialize_database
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
    ts_g = int(time.time() * 1000)
    reg_email = f"ordinary_google_user_{ts_g}@proofmesh.local"
    owner_email = f"owner_admin_test_{ts_g}@proofmesh.local"
    monkeypatch.setenv("ADMIN_EMAIL", owner_email)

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
            "email": reg_email,
            "email_verified": True,
            "name": "Regular User",
            "sub": f"google-sub-regular-{ts_g}",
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
            "email": owner_email,
            "email_verified": True,
            "name": "Project Owner",
            "sub": f"google-sub-owner-{ts_g}",
        },
    )

    r_google = client.post(
        "/api/auth/google",
        json={"credential": "mock.verified.google.id.token.string", "portal": "unified"},
    )
    assert r_google.status_code == 200, r_google.text
    owner_data = r_google.json()
    assert owner_data["user"]["role"] == "admin"
    assert owner_data["user"]["email"] == owner_email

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


def test_complete_email_and_remember_me_auth_journeys(monkeypatch):
    import time
    import jwt as pyjwt
    from auth.auth_database import create_password_reset_token
    from auth.security import resolve_jwt_secret

    monkeypatch.setenv("TESTING", "true")
    ts = int(time.time() * 1000)
    uname = f"auth_journey_{ts}"
    uemail = f"{uname}@proofmesh.local"
    pw1 = "StrongPass@123!"
    pw2 = "UpdatedPass@456!"

    # 1. Weak passwords rejected (Pydantic 422 < 8 chars and 400 complexity check >= 8 chars)
    r_short = client.post(
        "/api/auth/register",
        json={"username": uname, "email": uemail, "password": "weak", "full_name": "Journey User"},
    )
    assert r_short.status_code == 422
    r_weak = client.post(
        "/api/auth/register",
        json={"username": uname, "email": uemail, "password": "weakpassword", "full_name": "Journey User"},
    )
    assert r_weak.status_code == 400

    # 2. Valid registration succeeds
    r_ok = client.post(
        "/api/auth/register",
        json={"username": uname, "email": uemail, "password": pw1, "full_name": "Journey User"},
    )
    assert r_ok.status_code == 201, r_ok.text
    uid = r_ok.json()["user_id"]

    # 3. Duplicate username and duplicate email rejected cleanly (no duplicate accounts)
    r_dup_u = client.post(
        "/api/auth/register",
        json={"username": uname, "email": f"other_{ts}@proofmesh.local", "password": pw1, "full_name": "Dup U"},
    )
    assert r_dup_u.status_code == 409
    r_dup_e = client.post(
        "/api/auth/register",
        json={"username": f"other_{ts}", "email": uemail, "password": pw1, "full_name": "Dup E"},
    )
    assert r_dup_e.status_code == 409

    # 4. Sign in using username with remember_me=False (60-minute JWT)
    r_login_u = client.post(
        "/api/auth/login",
        data={"username": uname, "password": pw1, "remember_me": "false"},
    )
    assert r_login_u.status_code == 200
    d_short = r_login_u.json()
    assert d_short["remember_me"] is False
    assert d_short["expires_in_minutes"] == 60

    # 5. Sign in using email with remember_me=True (7-day JWT)
    r_login_e = client.post(
        "/api/auth/login",
        data={"username": uemail, "password": pw1, "remember_me": "true"},
    )
    assert r_login_e.status_code == 200
    d_long = r_login_e.json()
    assert d_long["remember_me"] is True
    assert d_long["expires_in_minutes"] == 10080

    secret = resolve_jwt_secret()
    dec_short = pyjwt.decode(d_short["access_token"], secret, algorithms=["HS256"])
    dec_long = pyjwt.decode(d_long["access_token"], secret, algorithms=["HS256"])
    assert dec_long["exp"] > dec_short["exp"] + 3600

    # 6. Forgot password + invalid/expired/valid reset token + login with new password
    r_fp = client.post("/api/auth/forgot-password", json={"email": uemail})
    assert r_fp.status_code == 200

    r_bad_tok = client.post(
        "/api/auth/reset-password",
        json={"token": "invalid-reset-token-value-12345", "new_password": pw2},
    )
    assert r_bad_tok.status_code == 400

    exp_tok = create_password_reset_token(uid, role_scope="user", expires_minutes=-5)
    r_exp = client.post(
        "/api/auth/reset-password",
        json={"token": exp_tok, "new_password": pw2},
    )
    assert r_exp.status_code == 400

    valid_tok = create_password_reset_token(uid, role_scope="user", expires_minutes=15)
    r_rst = client.post(
        "/api/auth/reset-password",
        json={"token": valid_tok, "new_password": pw2},
    )
    assert r_rst.status_code == 200

    # Old password fails, new password succeeds, and logout revokes token
    assert client.post("/api/auth/login", data={"username": uemail, "password": pw1}).status_code == 401
    r_new_login = client.post("/api/auth/login", data={"username": uemail, "password": pw2})
    assert r_new_login.status_code == 200
    new_hdrs = {"Authorization": f"Bearer {r_new_login.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=new_hdrs).status_code == 200
    assert client.post("/api/auth/logout", headers=new_hdrs).status_code == 200
    assert client.get("/api/auth/me", headers=new_hdrs).status_code == 401


def test_google_oauth_account_linking_scenarios_abc(monkeypatch):
    from google.oauth2 import id_token as google_id_token

    initialize_database()
    local_client = TestClient(main.app)
    ts = int(time.time() * 1000)
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_ID", "proofmesh-test-client.apps.googleusercontent.com")

    claims_box = {}

    def fake_verify_oauth2_token(credential, request_obj, audience):
        return claims_box["claims"]

    monkeypatch.setattr(google_id_token, "verify_oauth2_token", fake_verify_oauth2_token)

    # Scenario A: Brand new user signs in with Google -> creates google-backed user & empty workspace
    sub_a = f"google-sub-{ts}-a"
    email_a = f"guser_a_{ts}@gmail.com"
    claims_box["claims"] = {
        "iss": "https://accounts.google.com",
        "aud": "proofmesh-test-client.apps.googleusercontent.com",
        "email_verified": True,
        "email": email_a,
        "sub": sub_a,
        "name": "Google User A",
    }
    r_a = local_client.post(
        "/api/auth/google",
        json={"credential": "x" * 32, "portal": "unified", "remember_me": True},
    )
    assert r_a.status_code == 200, r_a.text
    d_a = r_a.json()
    assert d_a["user"]["email"] == email_a
    assert d_a["user"]["auth_provider"] == "google"
    assert d_a["user"]["google_linked"] is True

    # New Google user must have a completely isolated empty workspace
    g_hdrs = {"Authorization": f"Bearer {d_a['access_token']}"}
    assert local_client.get("/api/workflow-graph", headers=g_hdrs).json()["total_nodes"] == 0

    # Scenario B: Existing Google user returns with same `sub`
    r_b = local_client.post(
        "/api/auth/google",
        json={"credential": "y" * 32, "portal": "unified", "remember_me": False},
    )
    assert r_b.status_code == 200, r_b.text
    assert r_b.json()["user"]["id"] == d_a["user"]["id"]

    # Scenario C: Existing Email/Password user must confirm password before linking Google `sub`
    pw_c = "LinkVerify#2026"
    email_c = f"existing_c_{ts}@proofmesh.local"
    r_reg = local_client.post(
        "/api/auth/register",
        json={
            "username": f"existing_c_{ts}",
            "email": email_c,
            "password": pw_c,
            "full_name": "Existing User C",
        },
    )
    assert r_reg.status_code == 201, r_reg.text

    sub_c = f"google-sub-{ts}-c"
    claims_box["claims"] = {
        "iss": "accounts.google.com",
        "aud": "proofmesh-test-client.apps.googleusercontent.com",
        "email_verified": True,
        "email": email_c,
        "sub": sub_c,
        "name": "Existing User C",
    }

    # Without password -> 409 linking_required (never silent takeover)
    r_need_link = local_client.post(
        "/api/auth/google",
        json={"credential": "z" * 32, "portal": "unified", "remember_me": True},
    )
    assert r_need_link.status_code == 409
    assert r_need_link.json()["detail"]["linking_required"] is True

    # Wrong password -> 401
    r_wrong_pw = local_client.post(
        "/api/auth/google",
        json={"credential": "z" * 32, "portal": "unified", "remember_me": True, "link_password": "WrongPassword!99"},
    )
    assert r_wrong_pw.status_code == 401

    # Valid password -> verifies ownership & binds `google_sub`
    r_linked = local_client.post(
        "/api/auth/google",
        json={"credential": "z" * 32, "portal": "unified", "remember_me": True, "link_password": pw_c},
    )
    assert r_linked.status_code == 200, r_linked.text
    assert r_linked.json()["user"]["google_linked"] is True

    # Mismatched Google sub for same email -> blocked cleanly
    claims_box["claims"]["sub"] = f"google-sub-{ts}-hijack"
    r_diff_sub = local_client.post(
        "/api/auth/google",
        json={"credential": "z" * 32, "portal": "unified", "remember_me": True, "link_password": pw_c},
    )
    assert r_diff_sub.status_code == 409


def test_strict_multi_user_data_and_graph_isolation(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    log_path = Path("provenance_logs.json")
    chain_path = Path("provenance_integrity_chain.json")
    log_backup = log_path.read_text(encoding="utf-8") if log_path.exists() else None
    chain_backup = chain_path.read_text(encoding="utf-8") if chain_path.exists() else None

    try:
        initialize_database()
        local_client = TestClient(main.app)
        ts = int(time.time() * 1000)

        # Unauthenticated access to telemetry/graph/impact endpoints is blocked
        assert local_client.get("/api/workflow-graph").status_code == 401
        assert local_client.get("/api/integrity-status").status_code == 401
        assert local_client.get("/api/trust-score").status_code == 401
        assert local_client.get("/api/impact-analysis?node_type=Dataset&node_id=any").status_code == 401

        # Register and sign in User A and User B via real registration & login endpoints
        def reg_and_login(uname, mail):
            pw = "IsoTest#2026!"
            r_r = local_client.post(
                "/api/auth/register",
                json={"username": uname, "email": mail, "password": pw, "full_name": uname},
            )
            assert r_r.status_code == 201, r_r.text
            r_l = local_client.post(
                "/api/auth/login",
                data={"username": mail, "password": pw, "remember_me": "false"},
            )
            assert r_l.status_code == 200, r_l.text
            return {"Authorization": f"Bearer {r_l.json()['access_token']}"}

        hdrs_a = reg_and_login(f"iso_a_{ts}", f"iso_a_{ts}@proofmesh.local")
        hdrs_b = reg_and_login(f"iso_b_{ts}", f"iso_b_{ts}@proofmesh.local")

        # Helper check: freshly created user B must see a completely empty workspace
        def assert_empty_workspace(hdrs):
            g = local_client.get("/api/workflow-graph", headers=hdrs).json()
            assert g["total_nodes"] == 0
            assert g["nodes"] == []
            assert g["is_empty"] is True

            integ = local_client.get("/api/integrity-status", headers=hdrs).json()
            assert integ["status"] == "NO_DATA"
            assert integ["record_count"] == 0
            assert integ["is_empty"] is True

            tr = local_client.get("/api/trust-score", headers=hdrs).json()
            assert tr["trust_score"] is None
            assert tr["trust_category"] == "No Data"
            assert tr["is_empty"] is True

            assert local_client.get("/api/workflows", headers=hdrs).json() == []
            assert local_client.get("/api/workflows/ledger/events", headers=hdrs).json() == []
            assert local_client.get("/api/analyzer/datasets", headers=hdrs).json() == []
            assert local_client.get("/api/ml/runs", headers=hdrs).json() == []
            assert local_client.get("/api/reports", headers=hdrs).json() == []

        assert_empty_workspace(hdrs_a)
        assert_empty_workspace(hdrs_b)

        # User A uploads a dataset, runs workflow, and generates a report
        rows = [{"x": i, "y": i * 2.5} for i in range(40)]
        csv_buf = io.StringIO()
        pd.DataFrame(rows).to_csv(csv_buf, index=False)

        up_a = local_client.post(
            "/api/analyzer/upload-file",
            headers=hdrs_a,
            files={"file": ("iso_a.csv", csv_buf.getvalue().encode("utf-8"), "text/csv")},
            data={"dataset_name": "Isolation A Dataset"},
        )
        assert up_a.status_code == 201, up_a.text
        ds_a_id = up_a.json()["dataset_id"]

        wf_a = local_client.post(
            "/api/workflows/run",
            headers=hdrs_a,
            json={
                "workflow_name": "User A Audit Workflow",
                "task_description": "Summarize User A numeric statistics.",
                "dataset_id": ds_a_id,
            },
        )
        assert wf_a.status_code == 201, wf_a.text
        wf_a_id = wf_a.json()["workflow_id"]
        rep_a_id = wf_a.json()["report_id"]

        # User A also creates an Upload Center record and trains an ML run
        agent_events = [
            {
                "event_id": f"ev_a_{ts}",
                "timestamp": "2026-01-01T00:00:00Z",
                "agent": "AgentA",
                "event_type": "DECISION",
                "output": "Approved",
            }
        ]
        upl_a = local_client.post(
            "/api/uploads",
            headers=hdrs_a,
            files={"file": ("agent_a.json", json.dumps(agent_events).encode("utf-8"), "application/json")},
        )
        assert upl_a.status_code == 201, upl_a.text
        up_a_id = upl_a.json()["upload_id"]

        ml_a = local_client.post(
            "/api/ml/train-model",
            headers=hdrs_a,
            json={"dataset_id": ds_a_id, "target_column": "y", "n_estimators": 10},
        )
        assert ml_a.status_code == 201, ml_a.text
        run_a_id = ml_a.json()["run_id"]

        # User A sees their own graph, trust, integrity, and ledger events
        g_a = local_client.get("/api/workflow-graph", headers=hdrs_a).json()
        assert g_a["total_nodes"] > 0
        assert g_a["is_empty"] is False
        tr_a = local_client.get("/api/trust-score", headers=hdrs_a).json()
        assert tr_a["trust_score"] is not None
        assert len(local_client.get("/api/workflows/ledger/events", headers=hdrs_a).json()) > 0
        assert any(u["upload_id"] == up_a_id for u in local_client.get("/api/uploads", headers=hdrs_a).json())

        # User B STILL sees a completely empty workspace and is denied EVERY User A resource ID (read/modify/reupload/delete/ML/report/upload/admin)
        assert_empty_workspace(hdrs_b)
        assert local_client.get("/api/uploads", headers=hdrs_b).json() == []
        assert local_client.get(f"/api/analyzer/datasets/{ds_a_id}", headers=hdrs_b).status_code == 403
        assert local_client.delete(f"/api/analyzer/datasets/{ds_a_id}", headers=hdrs_b).status_code == 403
        assert (
            local_client.post(
                f"/api/analyzer/datasets/{ds_a_id}/flag-integrity",
                headers=hdrs_b,
                json={"compromised": True, "reason": "Unauthorized attempt"},
            ).status_code
            == 403
        )
        assert (
            local_client.post(
                f"/api/analyzer/datasets/{ds_a_id}/reupload",
                headers=hdrs_b,
                files={"file": ("hijack.csv", csv_buf.getvalue().encode("utf-8"), "text/csv")},
            ).status_code
            == 403
        )
        assert local_client.get(f"/api/ml/datasets/{ds_a_id}/schema", headers=hdrs_b).status_code == 403
        assert (
            local_client.post(
                "/api/ml/train-model",
                headers=hdrs_b,
                json={"dataset_id": ds_a_id, "target_column": "y", "n_estimators": 10},
            ).status_code
            == 403
        )
        assert (
            local_client.post(
                "/api/ml/predict",
                headers=hdrs_b,
                json={"run_id": run_a_id, "features": {"x": 5}},
            ).status_code
            == 403
        )
        assert local_client.get(f"/api/uploads/{up_a_id}", headers=hdrs_b).status_code == 403
        assert local_client.get(f"/api/uploads/{up_a_id}/events", headers=hdrs_b).status_code == 403
        assert local_client.get(f"/api/uploads/{up_a_id}/analysis", headers=hdrs_b).status_code == 403
        assert local_client.get(f"/api/uploads/{up_a_id}/graph", headers=hdrs_b).status_code == 403
        assert local_client.get(f"/api/uploads/{up_a_id}/integrity", headers=hdrs_b).status_code == 403
        assert local_client.post(f"/api/uploads/{up_a_id}/register-graph", headers=hdrs_b).status_code == 403
        assert local_client.delete(f"/api/uploads/{up_a_id}", headers=hdrs_b).status_code == 403
        assert local_client.get(f"/api/workflows/{wf_a_id}", headers=hdrs_b).status_code == 403
        assert local_client.get(f"/api/reports/{rep_a_id}/download", headers=hdrs_b).status_code == 403
        assert (
            local_client.post(
                "/api/reports/provenance-manifest",
                headers=hdrs_b,
                json={"dataset_id": ds_a_id, "format": "json"},
            ).status_code
            == 404
        )
        assert (
            local_client.get(
                f"/api/impact-analysis?node_type=Dataset&node_id={ds_a_id}",
                headers=hdrs_b,
            ).status_code
            == 400
        )
        # Normal users cannot access admin endpoints
        assert local_client.get("/api/auth/admin/users", headers=hdrs_b).status_code == 403
        assert local_client.get("/api/auth/admin/overview", headers=hdrs_b).status_code == 403

        # Bidirectional check: User B uploads own dataset; User A cannot read, compare, or delete User B's dataset
        up_b = local_client.post(
            "/api/analyzer/upload-file",
            headers=hdrs_b,
            files={"file": ("iso_b.csv", csv_buf.getvalue().encode("utf-8"), "text/csv")},
            data={"dataset_name": "Isolation B Dataset"},
        )
        assert up_b.status_code == 201, up_b.text
        ds_b_id = up_b.json()["dataset_id"]

        assert local_client.get(f"/api/analyzer/datasets/{ds_b_id}", headers=hdrs_a).status_code == 403
        assert local_client.delete(f"/api/analyzer/datasets/{ds_b_id}", headers=hdrs_a).status_code == 403
        assert (
            local_client.post(
                "/api/analyzer/compare",
                headers=hdrs_a,
                json={"dataset_id_a": ds_a_id, "dataset_id_b": ds_b_id},
            ).status_code
            == 403
        )
        a_dataset_ids = {d["dataset_id"] for d in local_client.get("/api/analyzer/datasets", headers=hdrs_a).json()}
        assert ds_a_id in a_dataset_ids and ds_b_id not in a_dataset_ids
    finally:
        if log_backup is not None:
            log_path.write_text(log_backup, encoding="utf-8")
        if chain_backup is not None:
            chain_path.write_text(chain_backup, encoding="utf-8")


def test_neo4j_simulated_isolation_and_oauth_security_boundaries(monkeypatch):
    from datetime import datetime, timedelta, timezone
    import jwt as pyjwt
    from google.oauth2 import id_token as google_id_token
    from auth.security import resolve_jwt_secret
    from impact_analysis import load_graph

    initialize_database()
    local_client = TestClient(main.app)
    ts = int(time.time() * 1000)

    # 1. Expired JWT session rejected with HTTP 401
    u_a = f"neo_a_{ts}"
    u_b = f"neo_b_{ts}"
    hdrs_a = _get_auth_headers(u_a, f"{u_a}@proofmesh.local")
    hdrs_b = _get_auth_headers(u_b, f"{u_b}@proofmesh.local")
    user_a = find_user_by_username(u_a)
    user_b = find_user_by_username(u_b)

    expired_tok = pyjwt.encode(
        {
            "sub": str(user_a["id"]),
            "jti": f"exp_{ts}",
            "iat": datetime.now(timezone.utc) - timedelta(hours=2),
            "exp": datetime.now(timezone.utc) - timedelta(minutes=10),
            "role": "user",
        },
        resolve_jwt_secret(),
        algorithm="HS256",
    )
    assert local_client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_tok}"}).status_code == 401

    # 2. Simulated Neo4j driver with Legacy Unowned Nodes + User A + User B nodes
    csv_buf = io.StringIO()
    pd.DataFrame([{"x": 1, "y": 2}, {"x": 2, "y": 4}]).to_csv(csv_buf, index=False)
    up_a = local_client.post(
        "/api/analyzer/upload-file",
        headers=hdrs_a,
        files={"file": ("neo_a.csv", csv_buf.getvalue().encode("utf-8"), "text/csv")},
        data={"dataset_name": "Neo A"},
    )
    assert up_a.status_code == 201
    ds_a_id = up_a.json()["dataset_id"]

    class _FakeNeoSession:
        def __init__(self, uid_a, uid_b, ds_a):
            self.uid_a = uid_a
            self.uid_b = uid_b
            self.ds_a = ds_a

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def run(self, cypher):
            if "MATCH (a)-[r]->(b)" in cypher:
                return [
                    {
                        "source_element": "legacy_ds",
                        "source_labels": ["Dataset"],
                        "source_properties": {"dataset_id": "legacy_global_ds", "name": "Legacy Global"},
                        "relationship": "USED_IN_WORKFLOW",
                        "target_element": "legacy_wf",
                        "target_labels": ["Workflow"],
                        "target_properties": {"workflow_id": "legacy_global_wf", "name": "Legacy WF"},
                    },
                    {
                        "source_element": "node_ds_a",
                        "source_labels": ["Dataset"],
                        "source_properties": {"dataset_id": self.ds_a, "name": "Neo A", "user_id": self.uid_a},
                        "relationship": "INVOKED_TOOL",
                        "target_element": "node_shared_tool",
                        "target_labels": ["Tool"],
                        "target_properties": {"tool_id": "dataset_analysis_tool", "name": "dataset_analysis_tool"},
                    },
                    {
                        "source_element": "node_ds_b",
                        "source_labels": ["Dataset"],
                        "source_properties": {"dataset_id": "ds_b_owned", "name": "Neo B", "user_id": self.uid_b},
                        "relationship": "INVOKED_TOOL",
                        "target_element": "node_shared_tool",
                        "target_labels": ["Tool"],
                        "target_properties": {"tool_id": "dataset_analysis_tool", "name": "dataset_analysis_tool"},
                    },
                ]
            return [
                {
                    "node_id": "legacy_ds",
                    "labels": ["Dataset"],
                    "properties": {"dataset_id": "legacy_global_ds", "name": "Legacy Global"},
                },
                {
                    "node_id": "node_ds_a",
                    "labels": ["Dataset"],
                    "properties": {"dataset_id": self.ds_a, "name": "Neo A", "user_id": self.uid_a},
                },
                {
                    "node_id": "node_ds_b",
                    "labels": ["Dataset"],
                    "properties": {"dataset_id": "ds_b_owned", "name": "Neo B", "user_id": self.uid_b},
                },
            ]

    class _FakeNeoDriver:
        def __init__(self, uid_a, uid_b, ds_a):
            self.uid_a = uid_a
            self.uid_b = uid_b
            self.ds_a = ds_a

        def session(self, **kwargs):
            return _FakeNeoSession(self.uid_a, self.uid_b, self.ds_a)

    fake_driver = _FakeNeoDriver(user_a["id"], user_b["id"], ds_a_id)

    # Empty User B receives ZERO nodes even when Neo4j has legacy + User A data
    nodes_b_empty, edges_b_empty = load_graph(fake_driver, user_id=user_b["id"], is_admin=False)
    assert nodes_b_empty == {} and edges_b_empty == []

    # User A receives ONLY User A's node (+ direct shared Tool), NEVER legacy or User B's nodes
    nodes_a, edges_a = load_graph(fake_driver, user_id=user_a["id"], is_admin=False)
    assert "node_ds_a" in nodes_a
    assert "legacy_ds" not in nodes_a
    assert "node_ds_b" not in nodes_a
    assert all(e["source"] != "node_ds_b" and e["target"] != "legacy_wf" for e in edges_a)

    # 3. Google OAuth misconfiguration & token claim validation boundaries
    monkeypatch.delenv("GOOGLE_OAUTH_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    assert local_client.get("/api/auth/oauth/config").json()["google_enabled"] is False
    assert (
        local_client.post(
            "/api/auth/google",
            json={"credential": "k" * 32, "portal": "unified"},
        ).status_code
        == 503
    )

    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_ID", "proofmesh-audit.apps.googleusercontent.com")
    # Unverified email -> 403
    monkeypatch.setattr(
        google_id_token,
        "verify_oauth2_token",
        lambda tok, req, aud: {
            "iss": "https://accounts.google.com",
            "aud": aud,
            "email": f"unverified_{ts}@gmail.com",
            "email_verified": False,
            "sub": f"sub_unv_{ts}",
        },
    )
    assert local_client.post("/api/auth/google", json={"credential": "k" * 32}).status_code == 403

    # Invalid issuer -> 401
    monkeypatch.setattr(
        google_id_token,
        "verify_oauth2_token",
        lambda tok, req, aud: {
            "iss": "https://evil-issuer.example",
            "aud": aud,
            "email": f"iss_{ts}@gmail.com",
            "email_verified": True,
            "sub": f"sub_iss_{ts}",
        },
    )
    assert local_client.post("/api/auth/google", json={"credential": "k" * 32}).status_code == 401

    # Missing sub -> 400
    monkeypatch.setattr(
        google_id_token,
        "verify_oauth2_token",
        lambda tok, req, aud: {
            "iss": "https://accounts.google.com",
            "aud": aud,
            "email": f"nosub_{ts}@gmail.com",
            "email_verified": True,
        },
    )
    assert local_client.post("/api/auth/google", json={"credential": "k" * 32}).status_code == 400


def test_admin_security_fail_closed_and_storage_persistence(tmp_path, monkeypatch):
    import jwt as pyjwt
    from auth.security import resolve_jwt_secret

    initialize_database()
    local_client = TestClient(main.app)
    ts = int(time.time() * 1000)

    # 1. Privilege-escalation fields in registration are ignored -> always 'user'
    esc_uname = f"esc_{ts}"
    esc_email = f"{esc_uname}@proofmesh.local"
    esc_pw = "Escalate#2026!"
    r_esc = local_client.post(
        "/api/auth/register",
        json={
            "username": esc_uname,
            "email": esc_email,
            "password": esc_pw,
            "full_name": "Attempt Escalation",
            "role": "admin",
            "is_admin": True,
            "is_superuser": True,
        },
    )
    assert r_esc.status_code == 201, r_esc.text
    assert r_esc.json()["role"] == "user"

    r_l = local_client.post("/api/auth/login", data={"username": esc_email, "password": esc_pw})
    assert r_l.status_code == 200
    assert r_l.json()["user"]["role"] == "user"
    esc_hdrs = {"Authorization": f"Bearer {r_l.json()['access_token']}"}
    assert local_client.get("/api/auth/admin/overview", headers=esc_hdrs).status_code == 403
    assert local_client.get("/api/auth/admin/users", headers=esc_hdrs).status_code == 403

    # 2. Forged JWT with role='admin' signed with wrong key is rejected (401)
    forged = pyjwt.encode(
        {"sub": str(r_l.json()["user"]["id"]), "role": "admin", "jti": f"forged_{ts}"},
        "wrong-attacker-secret-key",
        algorithm="HS256",
    )
    assert local_client.get("/api/auth/admin/overview", headers={"Authorization": f"Bearer {forged}"}).status_code == 401

    # 3. Fail closed in production if ADMIN_EMAIL is unset (even for seeded default 'admin')
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("ADMIN_EMAIL", raising=False)
    r_prod_adm = local_client.post(
        "/api/auth/admin/login",
        data={"username": "admin", "password": "AdminPass123!"},
    )
    assert r_prod_adm.status_code == 403

    r_prod_unified = local_client.post(
        "/api/auth/login",
        data={"username": "admin", "password": "AdminPass123!"},
    )
    assert r_prod_unified.status_code == 200
    assert r_prod_unified.json()["user"]["role"] == "user"
    r_prod_ov = local_client.get(
        "/api/auth/admin/overview",
        headers={"Authorization": f"Bearer {r_prod_unified.json()['access_token']}"},
    )
    assert r_prod_ov.status_code == 403
    assert "ADMIN_EMAIL" in r_prod_ov.json()["detail"]

    # When ADMIN_EMAIL matches owner email in production, access succeeds cleanly
    monkeypatch.setenv("ADMIN_EMAIL", "admin@proofmesh.local")
    r_owner = local_client.post(
        "/api/auth/admin/login",
        data={"username": "admin", "password": "AdminPass123!"},
    )
    assert r_owner.status_code == 200
    assert r_owner.json()["user"]["role"] == "admin"
    assert (
        local_client.get(
            "/api/auth/admin/overview",
            headers={"Authorization": f"Bearer {r_owner.json()['access_token']}"},
        ).status_code
        == 200
    )

    # 4. PROOFMESH_STORAGE_DIR persistence across analyzer, uploads, ML, reports, reupload & delete
    monkeypatch.setenv("ENVIRONMENT", "development")
    disk_dir = (tmp_path / "render_disk").resolve()
    monkeypatch.setenv("PROOFMESH_STORAGE_DIR", str(disk_dir))

    rows = [{"x": i, "y": float(i * 3)} for i in range(30)]
    csv_buf = io.StringIO()
    pd.DataFrame(rows).to_csv(csv_buf, index=False)
    raw_csv = csv_buf.getvalue().encode("utf-8")

    up_ds = local_client.post(
        "/api/analyzer/upload-file",
        headers=esc_hdrs,
        files={"file": ("persist_test.csv", raw_csv, "text/csv")},
        data={"dataset_name": "Persistent Storage DS"},
    )
    assert up_ds.status_code == 201, up_ds.text
    ds_info = up_ds.json()
    ds_id = ds_info["dataset_id"]
    stored_ds_path = Path(ds_info["storage_path"]).resolve()
    assert stored_ds_path.exists()
    assert stored_ds_path.is_relative_to(disk_dir)

    # Train ML model -> artifact lands in PROOFMESH_STORAGE_DIR/ml_models
    ml_res = local_client.post(
        "/api/ml/train-model",
        headers=esc_hdrs,
        json={"dataset_id": ds_id, "target_column": "y", "n_estimators": 10},
    )
    assert ml_res.status_code == 201, ml_res.text
    ml_artifact = Path(ml_res.json()["artifact_path"]).resolve()
    assert ml_artifact.exists()
    assert ml_artifact.is_relative_to(disk_dir / "ml_models")

    # Generate PDF + JSON manifest -> saved in PROOFMESH_STORAGE_DIR/generated_reports & downloadable
    rep_res = local_client.post(
        "/api/reports/provenance-manifest",
        headers=esc_hdrs,
        json={"dataset_id": ds_id, "format": "both"},
    )
    assert rep_res.status_code == 201, rep_res.text
    for rep in rep_res.json()["generated_reports"]:
        rep_path = Path(rep["safe_file_reference"]).resolve()
        assert rep_path.exists()
        assert rep_path.is_relative_to(disk_dir / "generated_reports")
        dl = local_client.get(f"/api/reports/{rep['report_id']}/download", headers=esc_hdrs)
        assert dl.status_code == 200

    # Incorrect reupload -> flags HASH_MISMATCH; clean deletion removes artifact from disk
    bad_re = local_client.post(
        f"/api/analyzer/datasets/{ds_id}/reupload",
        headers=esc_hdrs,
        files={"file": ("persist_test.csv", b"x,y\n1,9999\n", "text/csv")},
    )
    assert bad_re.status_code == 200
    assert bad_re.json()["verification_status"] == "HASH_MISMATCH"
    assert bad_re.json()["reupload_matched_original"] is False

    del_res = local_client.delete(f"/api/analyzer/datasets/{ds_id}", headers=esc_hdrs)
    assert del_res.status_code == 200
    assert not stored_ds_path.exists()


def test_legacy_google_only_login_and_account_security(monkeypatch):
    from google.oauth2 import id_token as google_id_token
    from auth.auth_database import create_user, find_user_by_email
    from auth.email_service import get_last_dispatched_reset

    initialize_database()
    local_client = TestClient(main.app)
    ts = int(time.time() * 1000)
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_ID", "proofmesh-test-client.apps.googleusercontent.com")

    # Simulate legacy pre-migration Google-only user row (oauth placeholder, google_sub=None, provider='email')
    legacy_email = f"legacy_g_{ts}@gmail.com"
    legacy_uid = create_user(
        username=f"legacy_g_{ts}",
        email=legacy_email,
        password_hash="oauth:google:legacydeadbeef1234567890",
        role="user",
        full_name="Legacy Google User",
        google_sub=None,
        auth_provider="email",
    )
    initialize_database()
    migrated = find_user_by_email(legacy_email)
    assert migrated is not None
    assert migrated["has_password"] is False
    assert migrated["auth_provider"] == "google"

    sub_legacy = f"google-sub-legacy-{ts}"
    monkeypatch.setattr(
        google_id_token,
        "verify_oauth2_token",
        lambda credential, req, aud: {
            "iss": "https://accounts.google.com",
            "aud": "proofmesh-test-client.apps.googleusercontent.com",
            "email_verified": True,
            "email": legacy_email,
            "sub": sub_legacy,
            "name": "Legacy Google User",
        },
    )

    # Defect 1 regression check: Google-only user signs in directly WITHOUT 409 password prompt
    r_login = local_client.post(
        "/api/auth/google",
        json={"credential": "g" * 32, "portal": "unified", "remember_me": True},
    )
    assert r_login.status_code == 200, r_login.text
    d_login = r_login.json()
    assert d_login["user"]["id"] == legacy_uid
    assert d_login["user"]["has_password"] is False
    assert d_login["user"]["google_linked"] is True
    assert d_login["user"]["auth_provider"] == "google"
    token1 = d_login["access_token"]
    hdrs1 = {"Authorization": f"Bearer {token1}"}

    # Email password login must fail generically (no user enumeration)
    r_pw_fail = local_client.post(
        "/api/auth/login",
        data={"username": legacy_email, "password": "AnyPassword!123"},
    )
    assert r_pw_fail.status_code == 401
    assert "Incorrect username/email or password" in r_pw_fail.json()["detail"]

    # Forgot password for Google-only account returns generic 200 & dispatches Google notice email
    r_fp = local_client.post("/api/auth/forgot-password", json={"email": legacy_email})
    assert r_fp.status_code == 200
    dispatched = get_last_dispatched_reset()
    assert dispatched is not None
    assert dispatched["recipient"] == legacy_email
    assert dispatched.get("account_type") == "google_only_notice"

    # Cannot unlink Google while it is the only working login method
    r_unlink_fail = local_client.post("/api/auth/me/unlink-google", headers=hdrs1)
    assert r_unlink_fail.status_code == 400

    # Set initial ProofMesh password -> transitions to google_and_email
    r_set_pw = local_client.post(
        "/api/auth/me/set-password",
        headers=hdrs1,
        json={"new_password": "AddedPass#2026!", "confirm_password": "AddedPass#2026!"},
    )
    assert r_set_pw.status_code == 200, r_set_pw.text
    assert r_set_pw.json()["user"]["has_password"] is True
    assert r_set_pw.json()["user"]["auth_provider"] == "google_and_email"

    # Change password invalidates older sessions and returns a fresh valid token
    r_chg = local_client.post(
        "/api/auth/me/change-password",
        headers=hdrs1,
        json={
            "current_password": "AddedPass#2026!",
            "new_password": "RotatedPass#2026!",
            "confirm_password": "RotatedPass#2026!",
        },
    )
    assert r_chg.status_code == 200, r_chg.text
    assert local_client.get("/api/auth/me", headers=hdrs1).status_code == 401
    hdrs2 = {"Authorization": f"Bearer {r_chg.json()['access_token']}"}
    assert local_client.get("/api/auth/me", headers=hdrs2).status_code == 200

    # Now unlink Google works safely, then re-link via /me/link-google, then logout-all
    r_unlink_ok = local_client.post("/api/auth/me/unlink-google", headers=hdrs2)
    assert r_unlink_ok.status_code == 200
    assert r_unlink_ok.json()["user"]["auth_provider"] == "email"
    assert r_unlink_ok.json()["user"]["google_linked"] is False

    r_relink = local_client.post(
        "/api/auth/me/link-google",
        headers=hdrs2,
        json={"credential": "r" * 32},
    )
    assert r_relink.status_code == 200
    assert r_relink.json()["user"]["auth_provider"] == "google_and_email"
    assert r_relink.json()["user"]["google_linked"] is True

    assert local_client.post("/api/auth/logout-all", headers=hdrs2).status_code == 200
    assert local_client.get("/api/auth/me", headers=hdrs2).status_code == 401


def test_google_oauth_access_token_and_account_switching(monkeypatch):
    import json as _json
    import urllib.request as _urllib_req

    initialize_database()
    local_client = TestClient(main.app)
    ts = int(time.time() * 1000)
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_ID", "proofmesh-test-client.apps.googleusercontent.com")

    mock_state = {
        "aud": "proofmesh-test-client.apps.googleusercontent.com",
        "expires_in": "3600",
        "sub": f"oauth-acc-1-{ts}",
        "email": f"switcher1_{ts}@gmail.com",
        "email_verified": True,
        "name": "Switcher One",
    }

    class _FakeResp:
        def __init__(self, payload: dict):
            self._raw = _json.dumps(payload).encode("utf-8")

        def read(self):
            return self._raw

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(req, timeout=8):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if "oauth2.googleapis.com/tokeninfo" in url:
            return _FakeResp({"aud": mock_state["aud"], "expires_in": mock_state["expires_in"]})
        if "googleapis.com/oauth2/v3/userinfo" in url:
            return _FakeResp({
                "sub": mock_state["sub"],
                "email": mock_state["email"],
                "email_verified": mock_state["email_verified"],
                "name": mock_state["name"],
            })
        raise AssertionError(f"Unexpected URL opened during mocked OAuth test: {url}")

    monkeypatch.setattr(_urllib_req, "urlopen", fake_urlopen)

    r1 = local_client.post(
        "/api/auth/google",
        json={"access_token": "ya29." + "a" * 30, "portal": "unified", "remember_me": True},
    )
    assert r1.status_code == 200, r1.text
    assert r1.json()["user"]["auth_provider"] == "google"

    # Switch to a different Google account -> creates separate user cleanly
    mock_state["sub"] = f"oauth-acc-2-{ts}"
    mock_state["email"] = f"switcher2_{ts}@gmail.com"
    mock_state["name"] = "Switcher Two"
    r2 = local_client.post(
        "/api/auth/google",
        json={"access_token": "ya29." + "b" * 30, "portal": "unified", "remember_me": True},
    )
    assert r2.status_code == 200, r2.text
    assert r2.json()["user"]["id"] != r1.json()["user"]["id"]

    # Audience mismatch is rejected strictly
    mock_state["aud"] = "wrong-client.apps.googleusercontent.com"
    r_bad_aud = local_client.post(
        "/api/auth/google",
        json={"access_token": "ya29." + "c" * 30, "portal": "unified", "remember_me": True},
    )
    assert r_bad_aud.status_code == 401


def test_honest_neo4j_status_and_failed_workflow_event_preservation(monkeypatch):
    from unittest.mock import patch
    from provenance_integrity import verify_saved_chain

    log_path = Path("provenance_logs.json")
    chain_path = Path("provenance_integrity_chain.json")
    log_backup = log_path.read_text(encoding="utf-8") if log_path.exists() else None
    chain_backup = chain_path.read_text(encoding="utf-8") if chain_path.exists() else None

    try:
        initialize_database()
        local_client = TestClient(main.app)
        ts = int(time.time() * 1000)

        pw = "PipeTest#2026!"
        mail = f"pipe_{ts}@proofmesh.local"
        assert local_client.post(
            "/api/auth/register",
            json={"username": f"pipe_{ts}", "email": mail, "password": pw, "full_name": "Pipeline User"},
        ).status_code == 201
        tok = local_client.post("/api/auth/login", data={"username": mail, "password": pw}).json()["access_token"]
        hdrs = {"Authorization": f"Bearer {tok}"}

        # 1. Offline mode (no Gemini key, no Neo4j password): explicit honest metadata
        monkeypatch.setenv("GEMINI_API_KEY", "")
        monkeypatch.setenv("NEO4J_PASSWORD", "")
        monkeypatch.setattr(main, "NEO4J_PASSWORD", None)

        r_off = local_client.post(
            "/api/workflows/run",
            headers=hdrs,
            json={
                "workflow_name": "Offline Check Workflow",
                "task_description": "Verify offline execution mode and Neo4j status reporting.",
            },
        )
        assert r_off.status_code == 201, r_off.text
        d_off = r_off.json()
        assert d_off["status"] == "completed"
        assert d_off["execution_mode"] == "offline_tool_fallback"
        assert d_off["neo4j_synced"] is False
        assert "offline" in d_off["neo4j_status"].lower()

        g_off = local_client.get("/api/workflow-graph", headers=hdrs).json()
        assert g_off["neo4j_synced"] is False
        assert g_off["source"] == "local_storage_offline"

        # 2. Failed Gemini call preserves diagnostic error AND WORKFLOW_FAILED event without breaking SHA-256 chain
        monkeypatch.setenv("GEMINI_API_KEY", "fake-key-for-timeout-test")
        with patch("langchain_google_genai.chat_models.ChatGoogleGenerativeAI.invoke") as mock_invoke:
            mock_invoke.side_effect = TimeoutError("Gemini upstream request timed out after 45s")
            r_fail = local_client.post(
                "/api/workflows/run",
                headers=hdrs,
                json={
                    "workflow_name": "Timeout Diagnostic Run",
                    "task_description": "Trigger simulated timeout to verify failure provenance.",
                    "model_name": "gemini-3.5-flash-lite",
                },
            )
        assert r_fail.status_code == 201, r_fail.text
        d_fail = r_fail.json()
        assert d_fail["status"] == "failed"
        assert "Timeout" in d_fail["error"]
        ev_types = [ev.get("event_type") for ev in d_fail["provenance_events"]]
        assert "WORKFLOW_FAILED" in ev_types
        assert verify_saved_chain() is True

        # 3. Direct import + mocked driver check for Neo4jProvenanceLoader (catches missing typing imports immediately)
        from unittest.mock import MagicMock
        import neo4j_loader
        loader_inst = object.__new__(neo4j_loader.Neo4jProvenanceLoader)
        loader_inst.uri = "neo4j+s://example.databases.neo4j.io"
        loader_inst.username = "neo4j"
        loader_inst.password = "mock"
        loader_inst.database = "proofmesh"
        mock_driver = MagicMock()
        mock_sess = MagicMock()
        mock_driver.session.return_value.__enter__.return_value = mock_sess
        loader_inst.driver = mock_driver
        loader_inst.link_dataset_workflow_decision(
            dataset_id="ds_mock",
            workflow_id="wf_mock",
            workflow_name="Mock WF",
            tool_id="dataset_analysis_tool",
            evidence_summary="ok",
            decision_summary="ok",
            owner_user_id=99,
            model_name="gemini-3.5-flash-lite",
        )
        assert mock_sess.run.called
    finally:
        if log_backup is not None:
            log_path.write_text(log_backup, encoding="utf-8")
        if chain_backup is not None:
            chain_path.write_text(chain_backup, encoding="utf-8")
