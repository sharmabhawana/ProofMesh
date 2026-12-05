"""
ProofMesh — Universal Data Provenance Analyzer & Cryptographic Integrity Engine

Implements:
- Fixed UCI Bike Sharing Dataset (ID: 275, DOI: 10.24432/C5W894) live import
- Three input methods:
  A. Upload downloaded file (CSV, JSON, JSONL, TXT, ZIP up to 25 MB)
  B. Enter online dataset URL (SSRF-safe retrieval & parsing)
  C. Upload file + original source URL (cryptographic byte comparison)
- Exact integrity status taxonomy:
  HASH_MATCH, HASH_MISMATCH, SOURCE_UNAVAILABLE, SOURCE_NOT_PROVIDED,
  SOURCE_UNVERIFIED, ANALYSIS_FAILED
- Separation between Declared Metadata vs Independently Retrieved Evidence
- Reproducible tampering demonstration on an isolated modified copy of hour.csv
- Neo4j lifecycle registration:
  Source -> Dataset -> DatasetFile -> SHA256Hash -> VerificationEvent
"""

import hashlib
import io
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from security_utils import (
    MAX_DOWNLOAD_BYTES,
    SecurityValidationError,
    safe_extract_zip_entries,
    safe_fetch_url,
    validate_public_url,
)

ANALYZER_STORAGE_DIR = Path("uploads_storage") / "analyzer_datasets"
ANALYZER_STORAGE_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_DATASET_EXTENSIONS = {".csv", ".json", ".jsonl", ".txt", ".zip"}

CRYPTOGRAPHIC_SCOPE_NOTE = (
    "A matching SHA-256 hash establishes byte-for-byte equality against the compared "
    "reference snapshot, not cryptographic publisher identity unless accompanied by a "
    "trusted digital signature."
)

UCI_BIKE_SHARING_METADATA = {
    "dataset_name": "Bike Sharing Dataset",
    "repository": "UCI Machine Learning Repository",
    "official_page_url": "https://archive.ics.uci.edu/dataset/275/bike-sharing-dataset",
    "archive_download_url": "https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip",
    "doi": "10.24432/C5W894",
    "contributor": "Hadi Fanaee-T",
    "license": "Creative Commons Attribution 4.0 International (CC BY 4.0)",
    "citation": (
        "Fanaee-T, H. (2013). Bike Sharing Dataset [Dataset]. "
        "UCI Machine Learning Repository. https://doi.org/10.24432/C5W894"
    ),
    "primary_file": "hour.csv",
    "comparison_file": "day.csv",
    "source_type": "UCI_REPOSITORY",
    "source_platform": "UCI Machine Learning Repository",
}


class IntegrityStatus:
    HASH_MATCH = "HASH_MATCH"
    HASH_MISMATCH = "HASH_MISMATCH"
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
    SOURCE_NOT_PROVIDED = "SOURCE_NOT_PROVIDED"
    SOURCE_UNVERIFIED = "SOURCE_UNVERIFIED"
    ANALYSIS_FAILED = "ANALYSIS_FAILED"


def compute_sha256(data: bytes) -> str:
    """Compute SHA-256 hex digest over exact file bytes."""
    return hashlib.sha256(data).hexdigest()


def extract_dataset_profile(content_bytes: bytes, filename: str) -> Dict[str, Any]:
    """
    Extract real structural metadata (dimensions, columns, record count, sample rows)
    from CSV, JSON, JSONL, or TXT payloads.
    """
    ext = Path(filename).suffix.lower()
    row_count = 0
    columns: List[str] = []
    dtypes: Dict[str, str] = {}
    sample_rows: List[Dict[str, Any]] = []

    if ext == ".csv":
        df = pd.read_csv(io.BytesIO(content_bytes))
        row_count = int(len(df))
        columns = [str(c) for c in df.columns.tolist()]
        dtypes = {str(col): str(dt) for col, dt in df.dtypes.items()}
        sample_rows = json.loads(df.head(5).to_json(orient="records"))

    elif ext == ".json":
        parsed = json.loads(content_bytes.decode("utf-8", errors="replace"))
        if isinstance(parsed, list):
            df = pd.DataFrame(parsed)
        elif isinstance(parsed, dict):
            if "events" in parsed and isinstance(parsed["events"], list):
                df = pd.DataFrame(parsed["events"])
            elif "records" in parsed and isinstance(parsed["records"], list):
                df = pd.DataFrame(parsed["records"])
            else:
                df = pd.DataFrame([parsed])
        else:
            df = pd.DataFrame([{"value": parsed}])
        row_count = int(len(df))
        columns = [str(c) for c in df.columns.tolist()]
        dtypes = {str(col): str(dt) for col, dt in df.dtypes.items()}
        sample_rows = json.loads(df.head(5).to_json(orient="records"))

    elif ext == ".jsonl":
        records = []
        text = content_bytes.decode("utf-8", errors="replace")
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            records.append(obj if isinstance(obj, dict) else {"value": obj})
        df = pd.DataFrame(records)
        row_count = int(len(df))
        columns = [str(c) for c in df.columns.tolist()]
        dtypes = {str(col): str(dt) for col, dt in df.dtypes.items()}
        sample_rows = json.loads(df.head(5).to_json(orient="records"))

    elif ext == ".txt":
        lines = [ln for ln in content_bytes.decode("utf-8", errors="replace").splitlines() if ln.strip()]
        row_count = len(lines)
        columns = ["line_number", "text"]
        dtypes = {"line_number": "int64", "text": "str"}
        sample_rows = [{"line_number": idx + 1, "text": ln[:200]} for idx, ln in enumerate(lines[:5])]

    else:
        raise ValueError(f"Unsupported dataset format '{ext}'. Supported formats: CSV, JSON, JSONL, TXT, ZIP.")

    return {
        "file_type": ext.lstrip("."),
        "file_size": len(content_bytes),
        "row_count": row_count,
        "column_count": len(columns),
        "columns": columns,
        "column_dtypes": dtypes,
        "sample_rows": sample_rows,
    }


def detect_source_platform(url: Optional[str]) -> Tuple[str, str]:
    """Identify repository/platform metadata purely from a validated URL."""
    if not url:
        return "LOCAL_UPLOAD", "Local Upload"
    u = url.lower()
    if "archive.ics.uci.edu" in u:
        return "UCI_REPOSITORY", "UCI Machine Learning Repository"
    if "github.com" in u or "raw.githubusercontent.com" in u:
        return "GITHUB", "GitHub"
    if "huggingface.co" in u:
        return "HUGGINGFACE", "Hugging Face"
    if "kaggle.com" in u:
        return "KAGGLE", "Kaggle"
    return "ONLINE_URL", "Public Web Resource"


def _resolve_uci_zip_target(zip_bytes: bytes, target_file: str = "hour.csv") -> Tuple[bytes, str, Optional[str]]:
    """Safely extract target CSV and optional Readme.txt from a ZIP archive."""
    entries = safe_extract_zip_entries(zip_bytes, allowed_extensions={".csv", ".json", ".jsonl", ".txt"})
    if not entries:
        raise ValueError("ZIP archive contains no supported dataset files (CSV, JSON, JSONL, TXT).")

    readme_text = None
    for name, data in entries.items():
        if Path(name).name.lower() == "readme.txt":
            readme_text = data.decode("utf-8", errors="replace")[:4000]
            break

    # Exact match by basename first
    for name, data in entries.items():
        if Path(name).name.lower() == target_file.lower():
            return data, Path(name).name, readme_text

    # Fallback: first CSV, or first supported entry
    for name, data in entries.items():
        if Path(name).suffix.lower() == ".csv":
            return data, Path(name).name, readme_text

    first_name = next(iter(entries))
    return entries[first_name], Path(first_name).name, readme_text


def _extract_uci_declared_fields(readme_text: Optional[str], url: Optional[str]) -> Dict[str, Any]:
    """Extract attribution metadata when the official UCI Bike Sharing source is referenced."""
    is_uci = bool(url and "archive.ics.uci.edu" in url.lower() and "275" in url.lower())
    if is_uci or (readme_text and "Bike Sharing Dataset" in readme_text):
        return {
            "publisher": UCI_BIKE_SHARING_METADATA["repository"],
            "contributor": UCI_BIKE_SHARING_METADATA["contributor"],
            "doi": UCI_BIKE_SHARING_METADATA["doi"],
            "license": UCI_BIKE_SHARING_METADATA["license"],
            "citation": UCI_BIKE_SHARING_METADATA["citation"],
            "official_page_url": UCI_BIKE_SHARING_METADATA["official_page_url"],
        }
    return {}


def resolve_remote_dataset_bytes(
    source_url: str,
    target_filename: Optional[str] = None,
    fetcher=safe_fetch_url,
) -> Tuple[Optional[bytes], Optional[str], Dict[str, Any], Optional[str]]:
    """
    Fetch dataset bytes from a public URL using SSRF protection.
    Handles direct CSV/JSON/JSONL/TXT responses as well as ZIP archives (e.g., UCI repository).

    Returns (remote_bytes, resolved_filename, observed_meta, error_message).
    """
    try:
        raw_bytes, final_url, content_type, headers = fetcher(
            source_url, max_bytes=MAX_DOWNLOAD_BYTES
        )
    except SecurityValidationError as sec_err:
        return None, None, {"security_rejected": True}, str(sec_err)
    except Exception as exc:
        return None, None, {}, str(exc)

    observed_meta: Dict[str, Any] = {
        "resolved_final_url": final_url,
        "http_content_type": content_type,
        "http_etag": headers.get("ETag"),
        "http_last_modified": headers.get("Last-Modified"),
        "archive_sha256": None,
        "readme_excerpt": None,
    }

    url_lower = final_url.lower()
    is_zip = url_lower.endswith(".zip") or "zip" in content_type.lower() or raw_bytes[:4] == b"PK\x03\x04"

    if is_zip:
        observed_meta["archive_sha256"] = compute_sha256(raw_bytes)
        try:
            target = target_filename or "hour.csv"
            extracted_bytes, resolved_name, readme_text = _resolve_uci_zip_target(raw_bytes, target_file=target)
            observed_meta["readme_excerpt"] = readme_text
            return extracted_bytes, resolved_name, observed_meta, None
        except Exception as z_err:
            return None, None, observed_meta, f"ZIP extraction failed: {z_err}"

    inferred_name = target_filename or Path(final_url.split("?")[0]).name or "remote_dataset.csv"
    return raw_bytes, inferred_name, observed_meta, None


def analyze_dataset_payload(
    content_bytes: Optional[bytes],
    filename: Optional[str],
    input_method: str,
    source_url: Optional[str] = None,
    dataset_name: Optional[str] = None,
    declared_origin: Optional[str] = None,
    publisher: Optional[str] = None,
    license_str: Optional[str] = None,
    version: Optional[str] = None,
    doi: Optional[str] = None,
    target_file_in_archive: Optional[str] = None,
    remote_fetcher=safe_fetch_url,
) -> Dict[str, Any]:
    """
    Unified analysis entry point covering Methods A, B, C and One-Click UCI import.
    Computes SHA-256, extracts structural metadata, separates declared metadata
    from independently retrieved evidence, and classifies verification status accurately.
    """
    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.isoformat()
    dataset_id = f"ds_{uuid.uuid4().hex[:12]}"

    cleaned_url = (source_url or "").strip() or None
    if cleaned_url:
        try:
            cleaned_url = validate_public_url(cleaned_url)
        except SecurityValidationError as sec_err:
            raise ValueError(str(sec_err)) from sec_err

    remote_bytes: Optional[bytes] = None
    remote_sha256: Optional[str] = None
    remote_error: Optional[str] = None
    observed_remote_meta: Dict[str, Any] = {}
    resolved_remote_filename: Optional[str] = None

    if cleaned_url:
        remote_bytes, resolved_remote_filename, observed_remote_meta, remote_error = resolve_remote_dataset_bytes(
            cleaned_url,
            target_filename=target_file_in_archive or filename,
            fetcher=remote_fetcher,
        )
        if remote_bytes is not None:
            remote_sha256 = compute_sha256(remote_bytes)

    # Method B: URL-only mode uses retrieved remote bytes as primary dataset bytes
    active_bytes = content_bytes if content_bytes is not None else remote_bytes
    active_filename = filename or resolved_remote_filename or "dataset.csv"

    if active_bytes is None:
        return {
            "dataset_id": dataset_id,
            "verification_status": IntegrityStatus.SOURCE_UNAVAILABLE,
            "comparison_result": IntegrityStatus.SOURCE_UNAVAILABLE,
            "is_integrity_compromised": False,
            "explanation": f"Unable to retrieve dataset from URL '{cleaned_url}': {remote_error or 'Source unreachable.'}",
            "retrieval_timestamp": now_iso,
            "source_url": cleaned_url,
        }

    # Handle direct ZIP file uploads in Method A/C
    readme_text = observed_remote_meta.get("readme_excerpt")
    if Path(active_filename).suffix.lower() == ".zip":
        active_bytes, active_filename, upload_readme = _resolve_uci_zip_target(
            active_bytes, target_file=target_file_in_archive or "hour.csv"
        )
        if upload_readme and not readme_text:
            readme_text = upload_readme

    if len(active_bytes) > MAX_DOWNLOAD_BYTES:
        raise ValueError(f"Dataset exceeds {MAX_DOWNLOAD_BYTES // (1024 * 1024)} MB safety limit.")

    computed_sha256 = compute_sha256(active_bytes)
    hash_generated_at = datetime.now(timezone.utc)

    # Parse schema & dimensions
    try:
        profile = extract_dataset_profile(active_bytes, active_filename)
    except Exception as parse_err:
        raise ValueError(f"Dataset parsing failed ({IntegrityStatus.ANALYSIS_FAILED}): {parse_err}") from parse_err

    # Persist snapshot to storage
    safe_basename = Path(active_filename).name
    storage_file = ANALYZER_STORAGE_DIR / f"{dataset_id}_{safe_basename}"
    with open(storage_file, "wb") as f:
        f.write(active_bytes)

    # Determine status
    if input_method in ("online_url", "uci_benchmark") and cleaned_url:
        if remote_bytes is not None:
            verification_status = IntegrityStatus.HASH_MATCH
            comparison_result = IntegrityStatus.HASH_MATCH
            explanation = (
                "Dataset downloaded directly from the provided URL and hashed with SHA-256. "
                "Computed hash matches the retrieved remote payload."
            )
        else:
            verification_status = IntegrityStatus.SOURCE_UNAVAILABLE
            comparison_result = IntegrityStatus.SOURCE_UNAVAILABLE
            explanation = f"Remote source unavailable: {remote_error}"
    elif cleaned_url and content_bytes is not None:
        if remote_bytes is not None and remote_sha256:
            if computed_sha256 == remote_sha256:
                verification_status = IntegrityStatus.HASH_MATCH
                comparison_result = IntegrityStatus.HASH_MATCH
                explanation = (
                    f"Uploaded file SHA-256 ({computed_sha256[:16]}...) matches the independently "
                    f"retrieved remote reference ({remote_sha256[:16]}...)."
                )
            else:
                verification_status = IntegrityStatus.HASH_MISMATCH
                comparison_result = IntegrityStatus.HASH_MISMATCH
                explanation = (
                    f"Cryptographic mismatch! Uploaded SHA-256 ({computed_sha256[:16]}...) differs "
                    f"from remote source SHA-256 ({remote_sha256[:16]}...). File bytes were altered or differ."
                )
        else:
            verification_status = IntegrityStatus.SOURCE_UNAVAILABLE
            comparison_result = IntegrityStatus.SOURCE_UNAVAILABLE
            explanation = (
                f"Uploaded file hashed with SHA-256, but remote source could not be retrieved "
                f"for byte comparison ({remote_error or 'unavailable'})."
            )
    elif declared_origin or publisher:
        verification_status = IntegrityStatus.SOURCE_UNVERIFIED
        comparison_result = IntegrityStatus.SOURCE_UNVERIFIED
        explanation = (
            "Dataset hashed with SHA-256 using user-declared attribution metadata only. "
            "No retrievable online URL was verified."
        )
    else:
        verification_status = IntegrityStatus.SOURCE_NOT_PROVIDED
        comparison_result = IntegrityStatus.SOURCE_NOT_PROVIDED
        explanation = (
            "Local file uploaded without a source URL or declared origin. "
            "Content SHA-256 is recorded for snapshot integrity, but origin remains unknown."
        )

    source_type, source_platform = detect_source_platform(cleaned_url)
    uci_fields = _extract_uci_declared_fields(readme_text, cleaned_url)

    final_dataset_name = dataset_name or uci_fields.get("dataset_name") or safe_basename
    if uci_fields and not dataset_name:
        final_dataset_name = f"{UCI_BIKE_SHARING_METADATA['dataset_name']} ({safe_basename})"

    declared_metadata = {
        "dataset_name": final_dataset_name,
        "declared_origin": declared_origin or uci_fields.get("official_page_url"),
        "publisher": publisher or uci_fields.get("publisher") or ("User Upload" if not cleaned_url else source_platform),
        "contributor": uci_fields.get("contributor"),
        "doi": doi or uci_fields.get("doi"),
        "license": license_str or uci_fields.get("license") or "Not Specified",
        "version": version or ("UCI Archive Snapshot" if uci_fields else "v1.0"),
        "user_supplied_source_url": cleaned_url,
        "citation": uci_fields.get("citation"),
        "attribution_origin": "User / Repository Metadata (Declared)",
    }

    observed_evidence = {
        "retrieval_timestamp": now_iso,
        "hash_generated_at": hash_generated_at.isoformat(),
        "algorithm": "SHA-256",
        "computed_sha256": computed_sha256,
        "remote_sha256": remote_sha256,
        "byte_comparison_performed": bool(remote_sha256),
        "resolved_final_url": observed_remote_meta.get("resolved_final_url"),
        "http_content_type": observed_remote_meta.get("http_content_type"),
        "archive_sha256": observed_remote_meta.get("archive_sha256"),
        "http_etag": observed_remote_meta.get("http_etag"),
        "http_last_modified": observed_remote_meta.get("http_last_modified"),
        "readme_excerpt": readme_text[:1000] if readme_text else None,
        "remote_fetch_error": remote_error,
        "cryptographic_scope_note": CRYPTOGRAPHIC_SCOPE_NOTE,
        "trust_evidence_classification": _classify_evidence_level(verification_status, cleaned_url, declared_origin),
    }

    return {
        "dataset_id": dataset_id,
        "dataset_name": final_dataset_name,
        "input_method": input_method,
        "source_url": cleaned_url,
        "source_type": source_type,
        "source_platform": source_platform,
        "declared_origin": declared_metadata["declared_origin"],
        "publisher": declared_metadata["publisher"],
        "doi": declared_metadata["doi"],
        "license": declared_metadata["license"],
        "version": declared_metadata["version"],
        "retrieval_timestamp": now_dt,
        "filename": safe_basename,
        "file_type": profile["file_type"],
        "file_size": profile["file_size"],
        "sha256_hash": computed_sha256,
        "reference_sha256": remote_sha256,
        "algorithm": "SHA-256",
        "hash_generated_at": hash_generated_at,
        "comparison_result": comparison_result,
        "verification_status": verification_status,
        "is_integrity_compromised": verification_status == IntegrityStatus.HASH_MISMATCH,
        "row_count": profile["row_count"],
        "column_count": profile["column_count"],
        "columns": profile["columns"],
        "column_dtypes": profile["column_dtypes"],
        "sample_rows": profile["sample_rows"],
        "declared_metadata": declared_metadata,
        "observed_evidence": observed_evidence,
        "storage_path": str(storage_file.as_posix()),
        "explanation": explanation,
        "cryptographic_scope_note": CRYPTOGRAPHIC_SCOPE_NOTE,
    }


def _classify_evidence_level(status: str, source_url: Optional[str], declared_origin: Optional[str]) -> Dict[str, Any]:
    """Explicitly distinguish identification, declaration, observation, and hash comparison."""
    return {
        "source_identified": bool(source_url or declared_origin),
        "source_declared": bool(declared_origin or source_url),
        "source_independently_observed": status in (IntegrityStatus.HASH_MATCH, IntegrityStatus.HASH_MISMATCH),
        "content_hash_matched": status == IntegrityStatus.HASH_MATCH,
        "content_hash_mismatched": status == IntegrityStatus.HASH_MISMATCH,
        "source_authenticity_unknown": status in (
            IntegrityStatus.SOURCE_NOT_PROVIDED,
            IntegrityStatus.SOURCE_UNVERIFIED,
            IntegrityStatus.SOURCE_UNAVAILABLE,
        ),
    }


def create_tampered_copy_from_dataset(
    original_storage_path: str,
    original_filename: str,
    original_sha256: str,
    original_dataset_id: str,
    original_dataset_name: str,
    source_url: Optional[str] = None,
    row_index: int = 0,
    target_column: str = "cnt",
    delta: int = 500,
) -> Dict[str, Any]:
    """
    Create an isolated modified copy of a dataset (never modifying the original file),
    compute its new SHA-256 digest, compare against the original trusted reference hash,
    and record a HASH_MISMATCH tampering demonstration.
    """
    orig_path = Path(original_storage_path)
    if not orig_path.exists():
        raise FileNotFoundError(f"Original dataset file not found at '{original_storage_path}'.")

    if Path(original_filename).suffix.lower() != ".csv":
        raw = orig_path.read_bytes()
        modified_bytes = raw + b"\n# TAMPERED_DEMONSTRATION_MODIFICATION"
        change_description = "Appended synthetic modification comment to non-CSV dataset copy."
    else:
        df = pd.read_csv(orig_path)
        if df.empty:
            raise ValueError("Dataset CSV is empty; cannot create modified row demonstration.")
        idx = max(0, min(row_index, len(df) - 1))
        col = target_column if target_column in df.columns else df.columns[-1]
        old_val = df.at[idx, col]
        if pd.api.types.is_numeric_dtype(df[col]):
            new_val = int(old_val) + delta if float(old_val).is_integer() else float(old_val) + delta
        else:
            new_val = f"{old_val}_MODIFIED"
        df.at[idx, col] = new_val
        buf = io.StringIO()
        df.to_csv(buf, index=False)
        modified_bytes = buf.getvalue().encode("utf-8")
        change_description = f"Modified row {idx}, column '{col}' from '{old_val}' to '{new_val}'."

    now_dt = datetime.now(timezone.utc)
    tamper_dataset_id = f"ds_tampered_{uuid.uuid4().hex[:10]}"
    tamper_filename = f"tampered_{original_filename}"
    tamper_path = ANALYZER_STORAGE_DIR / f"{tamper_dataset_id}_{tamper_filename}"
    with open(tamper_path, "wb") as f:
        f.write(modified_bytes)

    tamper_sha256 = compute_sha256(modified_bytes)
    profile = extract_dataset_profile(modified_bytes, tamper_filename)
    mismatch = tamper_sha256 != original_sha256
    status = IntegrityStatus.HASH_MISMATCH if mismatch else IntegrityStatus.HASH_MATCH

    return {
        "dataset_id": tamper_dataset_id,
        "parent_dataset_id": original_dataset_id,
        "dataset_name": f"{original_dataset_name} [Modified Copy]",
        "input_method": "tamper_copy",
        "source_url": source_url,
        "source_type": "LOCAL_MODIFIED_COPY",
        "source_platform": "Tamper Demonstration Copy",
        "declared_origin": f"Modified copy derived from {original_dataset_id}",
        "publisher": "Controlled Integrity Experiment",
        "doi": UCI_BIKE_SHARING_METADATA["doi"] if "hour.csv" in original_filename.lower() else None,
        "license": UCI_BIKE_SHARING_METADATA["license"] if "hour.csv" in original_filename.lower() else "Experimental",
        "version": "tampered_v1",
        "retrieval_timestamp": now_dt,
        "filename": tamper_filename,
        "file_type": profile["file_type"],
        "file_size": profile["file_size"],
        "sha256_hash": tamper_sha256,
        "reference_sha256": original_sha256,
        "algorithm": "SHA-256",
        "hash_generated_at": now_dt,
        "comparison_result": status,
        "verification_status": status,
        "is_integrity_compromised": mismatch,
        "row_count": profile["row_count"],
        "column_count": profile["column_count"],
        "columns": profile["columns"],
        "change_description": change_description,
        "declared_metadata": {
            "dataset_name": f"{original_dataset_name} [Modified Copy]",
            "parent_dataset_id": original_dataset_id,
            "change_description": change_description,
        },
        "observed_evidence": {
            "retrieval_timestamp": now_dt.isoformat(),
            "algorithm": "SHA-256",
            "computed_sha256": tamper_sha256,
            "reference_sha256": original_sha256,
            "byte_comparison_performed": True,
            "change_description": change_description,
            "cryptographic_scope_note": CRYPTOGRAPHIC_SCOPE_NOTE,
            "trust_evidence_classification": _classify_evidence_level(status, source_url, original_dataset_id),
        },
        "storage_path": str(tamper_path.as_posix()),
        "explanation": (
            f"Tampering detected ({status}): {change_description} "
            f"Modified SHA-256 ({tamper_sha256[:16]}...) != Reference SHA-256 ({original_sha256[:16]}...)."
        ),
    }


def register_dataset_lifecycle_in_neo4j(
    dataset_info: Dict[str, Any],
    event_id: str,
    neo4j_loader_instance=None,
) -> Tuple[bool, str]:
    """
    Register the full dataset cryptographic provenance chain in Neo4j:
      (:DataSource) <-[:PROVIDED_BY]- (:Dataset) -[:HAS_FILE]-> (:DatasetFile)
      (:DatasetFile) -[:HAS_HASH]-> (:SHA256Hash) -[:VERIFIED_BY]-> (:VerificationEvent)
    If parent_dataset_id exists (tampered/modified copy):
      (:Dataset) -[:DERIVED_FROM]-> (:Dataset)
    Never deletes existing records.
    """
    loader = neo4j_loader_instance
    created_loader = loader is None

    dataset_id = dataset_info["dataset_id"]
    source_id = f"src_{dataset_id}"
    file_id = f"file_{dataset_id}"
    sha256 = dataset_info["sha256_hash"]
    hash_id = f"sha256_{sha256[:16]}"
    now_iso = datetime.now(timezone.utc).isoformat()

    try:
        if loader is None:
            from neo4j_loader import Neo4jProvenanceLoader
            loader = Neo4jProvenanceLoader()

        query = """
        MERGE (s:DataSource {source_id: $source_id})
        SET s.name = $source_platform,
            s.source_type = $source_type,
            s.source_url = $source_url,
            s.publisher = $publisher,
            s.license = $license,
            s.doi = $doi

        MERGE (d:Dataset {dataset_id: $dataset_id})
        SET d.name = $dataset_name,
            d.version = $version,
            d.sha256 = $sha256,
            d.content_sha256 = $sha256,
            d.verification_status = $verification_status,
            d.is_integrity_compromised = $is_compromised,
            d.row_count = $row_count,
            d.column_count = $column_count,
            d.source_url = $source_url,
            d.retrieval_timestamp = $retrieval_ts

        MERGE (f:DatasetFile {file_id: $file_id})
        SET f.filename = $filename,
            f.file_type = $file_type,
            f.file_size = $file_size

        MERGE (h:SHA256Hash {hash_id: $hash_id})
        SET h.digest = $sha256,
            h.algorithm = 'SHA-256',
            h.reference_digest = $reference_sha256

        MERGE (v:VerificationEvent {event_id: $event_id})
        SET v.status = $verification_status,
            v.comparison_result = $comparison_result,
            v.timestamp = $now_iso,
            v.explanation = $explanation

        MERGE (d)-[:PROVIDED_BY]->(s)
        MERGE (d)-[:HAS_FILE]->(f)
        MERGE (f)-[:HAS_HASH]->(h)
        MERGE (h)-[:VERIFIED_BY]->(v)
        MERGE (s)-[:SUPPLIED_DATASET]->(d)
        RETURN d
        """

        with loader.get_session() as session:
            session.run(
                query,
                source_id=source_id,
                source_platform=dataset_info.get("source_platform") or "Local Upload",
                source_type=dataset_info.get("source_type") or "LOCAL_UPLOAD",
                source_url=dataset_info.get("source_url") or "",
                publisher=dataset_info.get("publisher") or "",
                license=dataset_info.get("license") or "",
                doi=dataset_info.get("doi") or "",
                dataset_id=dataset_id,
                dataset_name=dataset_info.get("dataset_name") or dataset_id,
                version=dataset_info.get("version") or "v1.0",
                sha256=sha256,
                verification_status=dataset_info.get("verification_status") or "SOURCE_UNVERIFIED",
                is_compromised=bool(dataset_info.get("is_integrity_compromised", False)),
                row_count=dataset_info.get("row_count") or 0,
                column_count=dataset_info.get("column_count") or 0,
                retrieval_ts=str(dataset_info.get("retrieval_timestamp") or now_iso),
                file_id=file_id,
                filename=dataset_info.get("filename") or "dataset.csv",
                file_type=dataset_info.get("file_type") or "csv",
                file_size=dataset_info.get("file_size") or 0,
                hash_id=hash_id,
                reference_sha256=dataset_info.get("reference_sha256") or "",
                event_id=event_id,
                comparison_result=dataset_info.get("comparison_result") or "",
                now_iso=now_iso,
                explanation=str(dataset_info.get("explanation") or "")[:300],
            )

            parent_id = dataset_info.get("parent_dataset_id")
            if parent_id:
                session.run(
                    """
                    MATCH (child:Dataset {dataset_id: $child_id})
                    MATCH (parent:Dataset {dataset_id: $parent_id})
                    MERGE (child)-[:DERIVED_FROM]->(parent)
                    """,
                    child_id=dataset_id,
                    parent_id=parent_id,
                )

        return True, f"Dataset '{dataset_id}' lifecycle registered in Neo4j."
    except Exception as exc:
        return False, f"Neo4j registration unavailable: {exc}"
    finally:
        if created_loader and loader is not None:
            try:
                loader.close()
            except Exception:
                pass
