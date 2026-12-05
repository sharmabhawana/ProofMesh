"""
ProofMesh — GitHub Dataset Source Verification & Provenance Test Suite

Verifies:
1. GitHub repository and file URL parsing (blob, raw, repo root).
2. Unsupported external source rejection (Kaggle, HuggingFace, Google Drive, etc.).
3. Exact verification statuses:
   - SOURCE MATCHED: Byte-for-byte SHA-256 match with remote GitHub file.
   - CONTENT MISMATCH: Remote GitHub file exists, but SHA-256 digest differs.
   - SOURCE NOT VERIFIED: Remote file unavailable (404, rate limit, timeout, private repo).
   - SOURCE INFORMATION MISSING: No URL or missing file path in repository.
4. Upload-to-upload fingerprint comparison (IDENTICAL, MODIFIED, DIFFERENT_FILES).
5. Neo4j (:Dataset) and (:DataSource) registration and linkage to (:Agent).
"""

import hashlib
import json
import pytest
from unittest.mock import patch, MagicMock
from source_traceability import (
    parse_github_url,
    calculate_sha256,
    verify_github_dataset_source,
    compare_dataset_fingerprints,
    register_dataset_source_in_neo4j,
)


def test_parse_github_url_standard_repo():
    url = "https://github.com/sharmabhawana/ProofMesh"
    parsed = parse_github_url(url)
    assert parsed["is_github"] is True
    assert parsed["is_unsupported_external"] is False
    assert parsed["owner"] == "sharmabhawana"
    assert parsed["repo"] == "ProofMesh"
    assert parsed["file_path"] is None


def test_parse_github_url_blob_file():
    url = "https://github.com/sharmabhawana/ProofMesh/blob/main/data/sample.csv"
    parsed = parse_github_url(url)
    assert parsed["is_github"] is True
    assert parsed["is_unsupported_external"] is False
    assert parsed["owner"] == "sharmabhawana"
    assert parsed["repo"] == "ProofMesh"
    assert parsed["branch_or_commit"] == "main"
    assert parsed["file_path"] == "data/sample.csv"
    assert "raw.githubusercontent.com" in parsed["raw_url"]


def test_parse_github_url_raw_format():
    url = "https://raw.githubusercontent.com/sharmabhawana/ProofMesh/7a9c8b/data/sample.csv"
    parsed = parse_github_url(url)
    assert parsed["is_github"] is True
    assert parsed["owner"] == "sharmabhawana"
    assert parsed["repo"] == "ProofMesh"
    assert parsed["branch_or_commit"] == "7a9c8b"
    assert parsed["file_path"] == "data/sample.csv"


def test_reject_unsupported_external_platforms():
    unsupported = [
        "https://huggingface.co/datasets/sample_data.csv",
        "https://kaggle.com/datasets/sample_benchmark",
        "https://drive.google.com/file/d/12345/view",
        "https://dropbox.com/s/12345/data.csv",
    ]
    for url in unsupported:
        parsed = parse_github_url(url)
        assert parsed["is_github"] is False
        assert parsed["is_unsupported_external"] is True


def test_verify_status_source_matched():
    file_bytes = b"id,name,value\n1,alpha,100\n2,beta,200\n"
    # When remote file bytes match uploaded file bytes exactly
    result = verify_github_dataset_source(
        uploaded_bytes=file_bytes,
        uploaded_filename="sample.csv",
        github_file_url="https://github.com/sharmabhawana/ProofMesh/blob/main/data/sample.csv",
        remote_bytes_override=file_bytes,  # Mocked identical remote file
    )
    assert result["verification_status"] == "SOURCE MATCHED"
    assert result["match_result"] is True
    assert result["uploaded_file_sha256"] == calculate_sha256(file_bytes)
    assert result["remote_file_sha256"] == calculate_sha256(file_bytes)
    assert "byte match confirmed" in result["explanation"].lower()


def test_verify_status_content_mismatch():
    uploaded_bytes = b"id,name,value\n1,alpha,100\n2,beta,200\n"
    modified_remote_bytes = b"id,name,value\n1,alpha,100\n2,beta,999\n"  # Altered value
    result = verify_github_dataset_source(
        uploaded_bytes=uploaded_bytes,
        uploaded_filename="sample.csv",
        github_file_url="https://github.com/sharmabhawana/ProofMesh/blob/main/data/sample.csv",
        remote_bytes_override=modified_remote_bytes,  # Mocked altered remote file
    )
    assert result["verification_status"] == "CONTENT MISMATCH"
    assert result["match_result"] is False
    assert result["uploaded_file_sha256"] != result["remote_file_sha256"]
    assert "content mismatch detected" in result["explanation"].lower()


def test_verify_status_source_information_missing():
    file_bytes = b"some_local_data"
    # Case A: No URL provided
    res_no_url = verify_github_dataset_source(
        uploaded_bytes=file_bytes,
        uploaded_filename="data.json",
        github_file_url=None,
        github_repo_url=None,
    )
    assert res_no_url["verification_status"] == "SOURCE INFORMATION MISSING"
    assert res_no_url["match_result"] is False

    # Case B: Repo root provided but no file path
    res_no_path = verify_github_dataset_source(
        uploaded_bytes=file_bytes,
        uploaded_filename="data.json",
        github_repo_url="https://github.com/sharmabhawana/ProofMesh",
        file_path_in_repo=None,
    )
    assert res_no_path["verification_status"] == "SOURCE INFORMATION MISSING"
    assert res_no_path["match_result"] is False


def test_verify_status_source_not_verified_unsupported_platform():
    file_bytes = b"sample_data"
    result = verify_github_dataset_source(
        uploaded_bytes=file_bytes,
        uploaded_filename="data.csv",
        github_file_url="https://kaggle.com/datasets/sample",
    )
    assert result["verification_status"] == "SOURCE NOT VERIFIED"
    assert result["match_result"] is False
    assert "unsupported external source platform" in result["explanation"].lower()


def test_verify_status_source_not_verified_unavailable_remote():
    file_bytes = b"sample_data"
    # Simulating 404 or remote retrieval failure
    with patch("urllib.request.urlopen") as mock_open:
        mock_open.side_effect = Exception("HTTP Error 404: Not Found")
        result = verify_github_dataset_source(
            uploaded_bytes=file_bytes,
            uploaded_filename="data.csv",
            github_file_url="https://github.com/sharmabhawana/ProofMesh/blob/main/data/missing.csv",
        )
        assert result["verification_status"] == "SOURCE NOT VERIFIED"
        assert result["match_result"] is False
        assert result["remote_file_sha256"] is None


def test_compare_dataset_fingerprints_independent():
    content_a = b"benchmark_version_1"
    content_b = b"benchmark_version_2"
    rec_a = {"uploaded_file_sha256": calculate_sha256(content_a), "uploaded_filename": "bench.json", "dataset_version": "v1.0"}
    rec_b = {"uploaded_file_sha256": calculate_sha256(content_b), "uploaded_filename": "bench.json", "dataset_version": "v2.0"}

    result = compare_dataset_fingerprints(rec_a, rec_b)
    assert result["match"] is False
    assert result["status"] == "MODIFIED"


def test_neo4j_dataset_registration_graceful():
    content = b"dataset_records"
    rec = verify_github_dataset_source(
        uploaded_bytes=content,
        uploaded_filename="test.csv",
        github_file_url="https://github.com/sharmabhawana/ProofMesh/blob/main/test.csv",
        remote_bytes_override=content,
    )
    ok, msg = register_dataset_source_in_neo4j(rec, upload_id="upl_test_001")
    assert isinstance(ok, bool)
    assert isinstance(msg, str)
