"""
ProofMesh — Universal Data Provenance Analyzer Router

Exposes endpoints for:
- One-click official UCI Bike Sharing Dataset import (hour.csv / day.csv)
- Method A: File upload provenance ingestion (CSV, JSON, JSONL, TXT, ZIP <= 25 MB)
- Method B: SSRF-safe online dataset URL ingestion
- Method C: File upload + online source URL byte-for-byte SHA-256 comparison
- Tampering demonstration on an isolated modified copy of hour.csv
- Controlled integrity-failure simulation / verification event logging
- Dataset listing, details, verification events, and fingerprint comparison
"""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field

from auth.db_session import get_db_session
from auth.models import DatasetRecord, VerificationEventRecord, Workflow
from auth.security import get_current_user
from security_utils import MAX_DOWNLOAD_BYTES
from universal_analyzer import (
    ALLOWED_DATASET_EXTENSIONS,
    CRYPTOGRAPHIC_SCOPE_NOTE,
    UCI_BIKE_SHARING_METADATA,
    IntegrityStatus,
    analyze_dataset_payload,
    compute_sha256,
    create_tampered_copy_from_dataset,
    register_dataset_lifecycle_in_neo4j,
)

router = APIRouter(prefix="/api/analyzer", tags=["Universal Provenance Analyzer"])


class ImportUCIBenchmarkRequest(BaseModel):
    target_file: str = Field(default="hour.csv", pattern="^(hour\\.csv|day\\.csv)$")


class FetchUrlRequest(BaseModel):
    source_url: str = Field(min_length=8, max_length=2000)
    dataset_name: Optional[str] = Field(default=None, max_length=200)
    target_file: Optional[str] = Field(default=None, max_length=150)
    declared_origin: Optional[str] = Field(default=None, max_length=500)
    publisher: Optional[str] = Field(default=None, max_length=200)
    license: Optional[str] = Field(default=None, max_length=200)
    version: Optional[str] = Field(default=None, max_length=64)


class TamperExperimentRequest(BaseModel):
    dataset_id: Optional[str] = None
    row_index: int = Field(default=0, ge=0, le=100000)
    target_column: str = Field(default="cnt", max_length=64)
    delta: int = Field(default=500)


class CompareDatasetsRequest(BaseModel):
    dataset_id_a: str
    dataset_id_b: str


class IntegrityFlagRequest(BaseModel):
    compromised: bool = True
    reason: Optional[str] = Field(
        default="Controlled integrity verification check detected modified or inconsistent dataset content."
    )


def _persist_analysis_result(
    analysis: Dict[str, Any],
    user_id: int,
    event_type: str = "INITIAL_ANALYSIS",
) -> Dict[str, Any]:
    """Persist DatasetRecord + VerificationEventRecord to PostgreSQL and register Neo4j chain."""
    event_id = f"vev_{uuid.uuid4().hex[:12]}"
    neo_ok, neo_msg = register_dataset_lifecycle_in_neo4j(analysis, event_id=event_id)

    with get_db_session() as session:
        rec = DatasetRecord(
            dataset_id=analysis["dataset_id"],
            user_id=user_id,
            dataset_name=analysis["dataset_name"],
            input_method=analysis["input_method"],
            source_url=analysis.get("source_url"),
            source_type=analysis["source_type"],
            source_platform=analysis["source_platform"],
            declared_origin=analysis.get("declared_origin"),
            publisher=analysis.get("publisher"),
            doi=analysis.get("doi"),
            license=analysis.get("license"),
            version=analysis.get("version"),
            retrieval_timestamp=analysis.get("retrieval_timestamp"),
            filename=analysis["filename"],
            file_type=analysis["file_type"],
            file_size=analysis["file_size"],
            sha256_hash=analysis["sha256_hash"],
            reference_sha256=analysis.get("reference_sha256"),
            algorithm=analysis.get("algorithm", "SHA-256"),
            hash_generated_at=analysis.get("hash_generated_at") or datetime.now(timezone.utc),
            comparison_result=analysis["comparison_result"],
            verification_status=analysis["verification_status"],
            is_integrity_compromised=bool(analysis.get("is_integrity_compromised", False)),
            row_count=analysis.get("row_count"),
            column_count=analysis.get("column_count"),
            columns_json=json.dumps(analysis.get("columns", [])),
            declared_metadata_json=json.dumps(analysis.get("declared_metadata", {})),
            observed_evidence_json=json.dumps(analysis.get("observed_evidence", {})),
            storage_path=analysis["storage_path"],
            parent_dataset_id=analysis.get("parent_dataset_id"),
            neo4j_registered=neo_ok,
        )
        session.add(rec)

        ev = VerificationEventRecord(
            event_id=event_id,
            dataset_id=analysis["dataset_id"],
            user_id=user_id,
            event_type=event_type,
            status=analysis["verification_status"],
            computed_sha256=analysis["sha256_hash"],
            reference_sha256=analysis.get("reference_sha256"),
            source_url=analysis.get("source_url"),
            explanation=analysis.get("explanation"),
            details_json=json.dumps(
                {
                    "comparison_result": analysis["comparison_result"],
                    "neo4j_registered": neo_ok,
                    "neo4j_message": neo_msg,
                }
            ),
        )
        session.add(ev)
        session.flush()

        saved = rec.to_dict()
        saved["verification_event_id"] = event_id
        saved["neo4j_message"] = neo_msg
        saved["explanation"] = analysis.get("explanation")
        saved["sample_rows"] = analysis.get("sample_rows", [])
        saved["cryptographic_scope_note"] = CRYPTOGRAPHIC_SCOPE_NOTE
        return saved


@router.get("/uci-metadata")
def get_uci_benchmark_metadata():
    """Return official UCI Bike Sharing Dataset citation and attribution metadata."""
    return {
        "benchmark": UCI_BIKE_SHARING_METADATA,
        "cryptographic_scope_note": CRYPTOGRAPHIC_SCOPE_NOTE,
    }


@router.post("/import-uci-benchmark", status_code=status.HTTP_201_CREATED)
def import_uci_bike_benchmark(
    req: ImportUCIBenchmarkRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    One-click official UCI Bike Sharing Dataset import.
    Downloads from https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip,
    records actual retrieval timestamp, dimensions, SHA-256 hash, Readme attribution,
    persists to PostgreSQL, and registers Neo4j lifecycle graph.
    """
    analysis = analyze_dataset_payload(
        content_bytes=None,
        filename=req.target_file,
        input_method="uci_benchmark",
        source_url=UCI_BIKE_SHARING_METADATA["archive_download_url"],
        dataset_name=f"Bike Sharing Dataset ({req.target_file})",
        declared_origin=UCI_BIKE_SHARING_METADATA["official_page_url"],
        publisher=UCI_BIKE_SHARING_METADATA["repository"],
        license_str=UCI_BIKE_SHARING_METADATA["license"],
        version="UCI Dataset 275",
        doi=UCI_BIKE_SHARING_METADATA["doi"],
        target_file_in_archive=req.target_file,
    )
    if analysis["verification_status"] == IntegrityStatus.SOURCE_UNAVAILABLE:
        raise HTTPException(status_code=502, detail=analysis["explanation"])

    return _persist_analysis_result(analysis, current_user["id"], event_type="UCI_BENCHMARK_IMPORT")


@router.post("/upload-file", status_code=status.HTTP_201_CREATED)
async def analyze_uploaded_file(
    file: UploadFile = File(...),
    dataset_name: Optional[str] = Form(None),
    declared_origin: Optional[str] = Form(None),
    publisher: Optional[str] = Form(None),
    license: Optional[str] = Form(None),
    version: Optional[str] = Form(None),
    target_file: Optional[str] = Form(None),
    current_user: dict = Depends(get_current_user),
):
    """Method A: Upload a local file (CSV, JSON, JSONL, TXT, ZIP up to 25 MB) for provenance analysis."""
    filename = Path(file.filename or "dataset.csv").name
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_DATASET_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Allowed: CSV, JSON, JSONL, TXT, ZIP.",
        )

    content = await file.read()
    if len(content) > MAX_DOWNLOAD_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"File exceeds maximum allowed size of {MAX_DOWNLOAD_BYTES // (1024 * 1024)} MB.",
        )

    try:
        analysis = analyze_dataset_payload(
            content_bytes=content,
            filename=filename,
            input_method="file_upload",
            source_url=None,
            dataset_name=dataset_name,
            declared_origin=declared_origin,
            publisher=publisher,
            license_str=license,
            version=version,
            target_file_in_archive=target_file,
        )
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))

    return _persist_analysis_result(analysis, current_user["id"], event_type="LOCAL_FILE_UPLOAD")


@router.post("/fetch-url", status_code=status.HTTP_201_CREATED)
def analyze_online_url(
    req: FetchUrlRequest,
    current_user: dict = Depends(get_current_user),
):
    """Method B: Fetch an online dataset URL safely (SSRF-validated) and record provenance + SHA-256."""
    try:
        analysis = analyze_dataset_payload(
            content_bytes=None,
            filename=req.target_file,
            input_method="online_url",
            source_url=req.source_url,
            dataset_name=req.dataset_name,
            declared_origin=req.declared_origin,
            publisher=req.publisher,
            license_str=req.license,
            version=req.version,
            target_file_in_archive=req.target_file,
        )
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))

    if analysis["verification_status"] == IntegrityStatus.SOURCE_UNAVAILABLE:
        raise HTTPException(status_code=400, detail=analysis["explanation"])

    return _persist_analysis_result(analysis, current_user["id"], event_type="ONLINE_URL_FETCH")


@router.post("/verify-file-with-url", status_code=status.HTTP_201_CREATED)
async def verify_uploaded_file_with_url(
    file: UploadFile = File(...),
    source_url: str = Form(...),
    dataset_name: Optional[str] = Form(None),
    declared_origin: Optional[str] = Form(None),
    publisher: Optional[str] = Form(None),
    license: Optional[str] = Form(None),
    version: Optional[str] = Form(None),
    target_file: Optional[str] = Form(None),
    current_user: dict = Depends(get_current_user),
):
    """Method C: Upload a file together with its original source URL for SHA-256 byte-for-byte comparison."""
    filename = Path(file.filename or "dataset.csv").name
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_DATASET_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Allowed: CSV, JSON, JSONL, TXT, ZIP.",
        )

    content = await file.read()
    if len(content) > MAX_DOWNLOAD_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"File exceeds maximum allowed size of {MAX_DOWNLOAD_BYTES // (1024 * 1024)} MB.",
        )

    try:
        analysis = analyze_dataset_payload(
            content_bytes=content,
            filename=filename,
            input_method="file_and_url",
            source_url=source_url,
            dataset_name=dataset_name,
            declared_origin=declared_origin,
            publisher=publisher,
            license_str=license,
            version=version,
            target_file_in_archive=target_file,
        )
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err))

    return _persist_analysis_result(analysis, current_user["id"], event_type="FILE_VS_SOURCE_URL_VERIFICATION")


@router.post("/tamper-experiment", status_code=status.HTTP_201_CREATED)
def run_dataset_tamper_experiment(
    req: TamperExperimentRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Create an isolated modified copy of an ingested dataset (default: latest hour.csv),
    alter a value, compute its modified SHA-256, compare against the original reference,
    demonstrate HASH_MISMATCH, and record verification + Neo4j events.
    """
    with get_db_session() as session:
        query = session.query(DatasetRecord)
        if current_user["role"] != "admin":
            query = query.filter(DatasetRecord.user_id == current_user["id"])

        if req.dataset_id:
            target = query.filter(DatasetRecord.dataset_id == req.dataset_id).first()
        else:
            target = (
                query.filter(DatasetRecord.filename == "hour.csv")
                .order_by(DatasetRecord.created_at.desc())
                .first()
            ) or query.order_by(DatasetRecord.created_at.desc()).first()

        if not target:
            raise HTTPException(
                status_code=404,
                detail="No baseline dataset found. Import the UCI Bike Sharing Dataset or upload a dataset first.",
            )

        orig = target.to_dict()

    try:
        tampered = create_tampered_copy_from_dataset(
            original_storage_path=orig["storage_path"],
            original_filename=orig["filename"],
            original_sha256=orig["sha256_hash"],
            original_dataset_id=orig["dataset_id"],
            original_dataset_name=orig["dataset_name"],
            source_url=orig.get("source_url"),
            row_index=req.row_index,
            target_column=req.target_column,
            delta=req.delta,
        )
    except Exception as err:
        raise HTTPException(status_code=400, detail=f"Tampering experiment failed: {err}")

    saved = _persist_analysis_result(tampered, current_user["id"], event_type="TAMPER_EXPERIMENT_MISMATCH")
    saved["original_dataset_id"] = orig["dataset_id"]
    saved["original_sha256"] = orig["sha256_hash"]
    saved["change_description"] = tampered.get("change_description")
    return saved


@router.post("/datasets/{dataset_id}/flag-integrity")
def set_dataset_integrity_state(
    dataset_id: str,
    req: IntegrityFlagRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Controlled verification status update endpoint (Experiment 5: mark a dataset
    as integrity-failed or restored) and record an auditable VerificationEventRecord.
    """
    with get_db_session() as session:
        rec = session.query(DatasetRecord).filter(DatasetRecord.dataset_id == dataset_id).first()
        if not rec:
            raise HTTPException(status_code=404, detail="Dataset not found.")
        if rec.user_id != current_user["id"] and current_user["role"] != "admin":
            raise HTTPException(status_code=403, detail="Access denied.")

        new_status = IntegrityStatus.HASH_MISMATCH if req.compromised else IntegrityStatus.HASH_MATCH
        rec.is_integrity_compromised = bool(req.compromised)
        rec.verification_status = new_status
        rec.comparison_result = new_status

        event_id = f"vev_{uuid.uuid4().hex[:12]}"
        ev = VerificationEventRecord(
            event_id=event_id,
            dataset_id=rec.dataset_id,
            user_id=current_user["id"],
            event_type="CONTROLLED_INTEGRITY_FLAG",
            status=new_status,
            computed_sha256=rec.sha256_hash,
            reference_sha256=rec.reference_sha256 or rec.sha256_hash,
            source_url=rec.source_url,
            explanation=req.reason,
            details_json=json.dumps({"compromised": bool(req.compromised)}),
        )
        session.add(ev)
        session.flush()
        d_dict = rec.to_dict()
        d_dict["explanation"] = req.reason

    neo_ok, neo_msg = register_dataset_lifecycle_in_neo4j(d_dict, event_id=event_id)
    d_dict["neo4j_registered"] = neo_ok
    d_dict["neo4j_message"] = neo_msg
    d_dict["verification_event_id"] = event_id
    return d_dict


@router.get("/datasets", response_model=List[dict])
def list_analyzed_datasets(
    current_user: dict = Depends(get_current_user),
):
    """List analyzed datasets owned by the current user (or all for admin)."""
    with get_db_session() as session:
        query = session.query(DatasetRecord)
        if current_user["role"] != "admin":
            query = query.filter(DatasetRecord.user_id == current_user["id"])
        records = query.order_by(DatasetRecord.created_at.desc()).all()
        return [r.to_dict() for r in records]


@router.get("/datasets/{dataset_id}")
def get_analyzed_dataset_detail(
    dataset_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Retrieve complete provenance, verification events, trust breakdown, and dependent workflows for a dataset."""
    with get_db_session() as session:
        rec = session.query(DatasetRecord).filter(DatasetRecord.dataset_id == dataset_id).first()
        if not rec:
            raise HTTPException(status_code=404, detail="Dataset not found.")
        if rec.user_id != current_user["id"] and current_user["role"] != "admin":
            raise HTTPException(status_code=403, detail="Access denied.")

        dataset_dict = rec.to_dict()
        events = (
            session.query(VerificationEventRecord)
            .filter(VerificationEventRecord.dataset_id == dataset_id)
            .order_by(VerificationEventRecord.created_at.desc())
            .all()
        )
        ev_list = [e.to_dict() for e in events]

        # Find workflows referencing this dataset
        wf_query = session.query(Workflow)
        if current_user["role"] != "admin":
            wf_query = wf_query.filter(Workflow.user_id == current_user["id"])
        dependent_workflows = []
        for wf in wf_query.order_by(Workflow.created_at.desc()).all():
            wf_dict = wf.to_dict()
            summary = wf_dict.get("results_summary")
            if isinstance(summary, dict) and summary.get("dataset_id") == dataset_id:
                dependent_workflows.append(wf_dict)

    from trust_assessment import assess_dataset_trust

    trust_report = assess_dataset_trust(dataset_dict, dependent_workflows=dependent_workflows)
    dataset_dict["verification_events"] = ev_list
    dataset_dict["dependent_workflows"] = dependent_workflows
    dataset_dict["trust_assessment"] = trust_report
    dataset_dict["cryptographic_scope_note"] = CRYPTOGRAPHIC_SCOPE_NOTE
    return dataset_dict


@router.post("/compare")
def compare_two_datasets(
    req: CompareDatasetsRequest,
    current_user: dict = Depends(get_current_user),
):
    """Compare SHA-256 digests and provenance metadata of two analyzed datasets."""
    with get_db_session() as session:
        da = session.query(DatasetRecord).filter(DatasetRecord.dataset_id == req.dataset_id_a).first()
        db = session.query(DatasetRecord).filter(DatasetRecord.dataset_id == req.dataset_id_b).first()
        if not da or not db:
            raise HTTPException(status_code=404, detail="One or both dataset records were not found.")
        if current_user["role"] != "admin":
            if da.user_id != current_user["id"] or db.user_id != current_user["id"]:
                raise HTTPException(status_code=403, detail="Access denied.")
        rec_a = da.to_dict()
        rec_b = db.to_dict()

    is_match = rec_a["sha256_hash"].lower() == rec_b["sha256_hash"].lower()
    return {
        "match": is_match,
        "status": IntegrityStatus.HASH_MATCH if is_match else IntegrityStatus.HASH_MISMATCH,
        "explanation": (
            f"Byte-for-byte SHA-256 equality confirmed between '{rec_a['filename']}' and '{rec_b['filename']}'. {CRYPTOGRAPHIC_SCOPE_NOTE}"
            if is_match
            else f"SHA-256 mismatch detected: '{rec_a['filename']}' ({rec_a['sha256_hash'][:16]}...) != '{rec_b['filename']}' ({rec_b['sha256_hash'][:16]}...)."
        ),
        "dataset_a": {
            "dataset_id": rec_a["dataset_id"],
            "name": rec_a["dataset_name"],
            "filename": rec_a["filename"],
            "sha256": rec_a["sha256_hash"],
            "verification_status": rec_a["verification_status"],
            "row_count": rec_a["row_count"],
        },
        "dataset_b": {
            "dataset_id": rec_b["dataset_id"],
            "name": rec_b["dataset_name"],
            "filename": rec_b["filename"],
            "sha256": rec_b["sha256_hash"],
            "verification_status": rec_b["verification_status"],
            "row_count": rec_b["row_count"],
        },
        "comparison_timestamp": datetime.now(timezone.utc).isoformat(),
    }
