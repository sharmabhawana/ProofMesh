"""
ProofMesh — Customer Upload Center Router

Handles ingestion, validation, cryptographic hashing, parsing,
agent data exploration, and graph conversion for externally submitted
AI-agent execution logs and provenance records.
"""

import csv
import hashlib
import io
import json
import os
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel

from auth.models import Upload, Report, get_reports_dir, get_storage_root, resolve_storage_path
from auth.db_session import get_db_session
from auth.security import get_current_user
from source_traceability import (
    verify_github_dataset_source,
    verify_universal_dataset_source,
    compare_dataset_fingerprints,
    register_dataset_source_in_neo4j,
)

router = APIRouter(prefix="/api/uploads", tags=["Uploads"])

UPLOAD_STORAGE_DIR = get_storage_root()
UPLOAD_STORAGE_DIR.mkdir(parents=True, exist_ok=True)

REPORTS_DIR = Path("generated_reports")
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB limit
ALLOWED_EXTENSIONS = {".json", ".jsonl", ".csv", ".txt", ".zip"}


def calculate_sha256(data: bytes) -> str:
    """Compute standard SHA-256 digest of binary content."""
    return hashlib.sha256(data).hexdigest()


def parse_events_from_content(content_bytes: bytes, filename: str) -> List[dict]:
    """
    Parse events from supported formats (JSON, JSONL, CSV, TXT, ZIP).
    Guards against code execution and path traversal.
    """
    ext = Path(filename).suffix.lower()
    events = []

    if ext == ".json":
        text = content_bytes.decode("utf-8", errors="replace").strip()
        parsed = json.loads(text)
        if isinstance(parsed, list):
            events = parsed
        elif isinstance(parsed, dict):
            # If wrapped in an object like {"events": [...]} or single event
            if "events" in parsed and isinstance(parsed["events"], list):
                events = parsed["events"]
            else:
                events = [parsed]

    elif ext == ".jsonl" or ext == ".txt":
        text = content_bytes.decode("utf-8", errors="replace")
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
                if isinstance(ev, dict):
                    events.append(ev)
            except Exception:
                # If plain text line, convert to a text log event
                events.append({
                    "event_type": "TEXT_LOG",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "output": line,
                })

    elif ext == ".csv":
        text = content_bytes.decode("utf-8", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        for row in reader:
            events.append(dict(row))

    elif ext == ".zip":
        with zipfile.ZipFile(io.BytesIO(content_bytes), "r") as zf:
            for zip_info in zf.infolist():
                # Protect against ZIP path traversal attacks
                if zip_info.is_dir() or ".." in zip_info.filename or zip_info.filename.startswith("/"):
                    continue
                inner_ext = Path(zip_info.filename).suffix.lower()
                if inner_ext in {".json", ".jsonl", ".csv", ".txt"}:
                    inner_bytes = zf.read(zip_info.filename)
                    sub_events = parse_events_from_content(inner_bytes, zip_info.filename)
                    events.extend(sub_events)

    return events


def normalize_event(ev: dict, index: int, upload_id: str) -> dict:
    """Normalize extracted event into a standard ProofMesh event structure."""
    event_id = ev.get("event_id") or ev.get("id") or f"{upload_id}_ev_{index + 1}"
    event_type = ev.get("event_type") or ev.get("type") or "AGENT_STEP"
    agent = ev.get("agent") or ev.get("agent_name") or ev.get("agent_id") or "External-Agent"
    model = ev.get("model") or ev.get("model_name") or ev.get("llm") or "Unspecified Model"
    tool = ev.get("tool") or ev.get("tool_name") or ev.get("action")
    timestamp = ev.get("timestamp") or ev.get("time") or datetime.now(timezone.utc).isoformat()
    inp = ev.get("input") or ev.get("input_data") or ev.get("prompt") or ev.get("query")
    out = ev.get("output") or ev.get("output_data") or ev.get("response") or ev.get("result")
    evidence = ev.get("evidence") or ev.get("data_source") or ev.get("source")
    metadata = ev.get("metadata") or {}

    return {
        "event_id": str(event_id),
        "sequence": index + 1,
        "event_type": str(event_type),
        "agent": str(agent),
        "model": str(model),
        "tool": str(tool) if tool else None,
        "timestamp": str(timestamp),
        "input": inp,
        "output": out,
        "evidence": evidence,
        "metadata": metadata if isinstance(metadata, dict) else {},
    }


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload_agent_data(
    file: UploadFile = File(...),
    source_type: Optional[str] = Form(None),
    source_url: Optional[str] = Form(None),
    dataset_name: Optional[str] = Form(None),
    declared_origin: Optional[str] = Form(None),
    github_file_url: Optional[str] = Form(None),
    github_repo_url: Optional[str] = Form(None),
    file_path_in_repo: Optional[str] = Form(None),
    branch_or_commit: Optional[str] = Form(None),
    file_url: Optional[str] = Form(None),  # backward compatibility alias
    dataset_version: Optional[str] = Form(None),
    dataset_description: Optional[str] = Form(None),
    dataset_type: Optional[str] = Form("dataset"),
    current_user: dict = Depends(get_current_user),
):
    """
    Ingest, validate, fingerprint, and process customer-uploaded AI-agent execution logs and datasets.
    Supports Universal Data Source Traceability across GitHub, Hugging Face, Kaggle, Google Drive,
    Dropbox, Websites, REST APIs, Databases, and Local Uploads.
    Performs real byte-matching verification (CONTENT MATCHED, CONTENT MISMATCH, 
    SOURCE VERIFIED, SOURCE DECLARED, SOURCE NOT ACCESSIBLE, SOURCE UNKNOWN), registers the (:Dataset)
    and (:DataSource) nodes in Neo4j, and stores the record in PostgreSQL.
    """
    filename = Path(file.filename).name  # Safe basename
    ext = Path(filename).suffix.lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Allowed formats: JSON, JSONL, CSV, TXT, ZIP.",
        )

    content = await file.read()
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"File exceeds maximum allowed size of {MAX_FILE_SIZE_BYTES // (1024*1024)} MB.",
        )

    upload_id = f"upl_{uuid.uuid4().hex[:12]}"
    user_id = current_user["id"]
    safe_filename = f"{upload_id}_{filename}"
    storage_root = get_storage_root()
    storage_root.mkdir(parents=True, exist_ok=True)
    storage_path = storage_root / safe_filename

    # Save original uploaded file safely
    with open(storage_path, "wb") as f:
        f.write(content)

    # Calculate SHA-256 snapshot digest
    snapshot_hash = calculate_sha256(content)

    # Resolve universal source verification (with backward-compatible GitHub fallback)
    target_source_url = source_url or github_file_url or file_url
    target_source_type = source_type

    source_verification = verify_universal_dataset_source(
        uploaded_bytes=content,
        uploaded_filename=filename,
        source_type=target_source_type,
        source_url=target_source_url,
        dataset_name=dataset_name or filename,
        dataset_version=dataset_version,
        declared_origin=declared_origin,
        source_metadata={
            "github_repo_url": github_repo_url,
            "file_path_in_repo": file_path_in_repo,
            "branch_or_commit": branch_or_commit,
            "dataset_description": dataset_description,
            "dataset_type": dataset_type,
        },
    )

    # Attempt safe Neo4j registration for Dataset and DataSource nodes
    neo_ok, neo_msg = register_dataset_source_in_neo4j(source_verification, upload_id, user_id=user_id)

    # Parse and normalize events
    raw_events = []
    try:
        raw_events = parse_events_from_content(content, filename)
    except Exception as parse_err:
        raise HTTPException(
            status_code=400,
            detail=f"Failed to parse uploaded file: {str(parse_err)}",
        )

    normalized_events = [normalize_event(ev, idx, upload_id) for idx, ev in enumerate(raw_events)]

    # Extract unique entities
    unique_agents = set()
    unique_workflows = set()
    tools_used = set()
    models_detected = set()

    for ev in normalized_events:
        if ev.get("agent"):
            unique_agents.add(ev["agent"])
        if ev.get("model"):
            models_detected.add(ev["model"])
        if ev.get("tool"):
            tools_used.add(ev["tool"])
        wf_ref = ev.get("metadata", {}).get("workflow_id")
        if wf_ref:
            unique_workflows.add(wf_ref)

    if not unique_workflows:
        unique_workflows.add(upload_id)

    # Validation summary
    val_summary = {
        "upload_id": upload_id,
        "filename": filename,
        "snapshot_sha256": snapshot_hash,
        "total_events": len(normalized_events),
        "total_agents": len(unique_agents),
        "total_workflows": len(unique_workflows),
        "agents": list(unique_agents),
        "models": list(models_detected),
        "tools": list(tools_used),
        "status": "VALIDATED" if normalized_events else "NO_EVENTS_DETECTED",
        "ingestion_timestamp": datetime.now(timezone.utc).isoformat(),
        "integrity_category": "Snapshot hashed at ingestion",
        "github_verification": source_verification,
        "source_traceability": source_verification,
        "neo4j_registration": {
            "registered": neo_ok,
            "message": neo_msg,
            "source_id": source_verification.get("source_id") or source_verification.get("neo4j_source_id"),
            "dataset_id": source_verification.get("dataset_id") or source_verification.get("neo4j_dataset_id"),
        },
    }

    # Save parsed normalized events to storage
    storage_root = get_storage_root()
    storage_root.mkdir(parents=True, exist_ok=True)
    events_filepath = storage_root / f"{upload_id}_events.json"
    with open(events_filepath, "w", encoding="utf-8") as ef:
        json.dump(normalized_events, ef, indent=2)

    # Save validation report
    report_id = f"rep_{uuid.uuid4().hex[:12]}"
    report_filepath = get_reports_dir() / f"{upload_id}_validation_report.json"
    with open(report_filepath, "w", encoding="utf-8") as rf:
        json.dump(val_summary, rf, indent=2)

    # Persist in PostgreSQL
    with get_db_session() as session:
        upload_record = Upload(
            upload_id=upload_id,
            user_id=user_id,
            original_filename=filename,
            file_type=ext.replace(".", ""),
            storage_reference=str(storage_path.as_posix()),
            processing_status="processed" if (normalized_events or content) else "failed",
            total_agents=len(unique_agents),
            total_workflows=len(unique_workflows),
            total_events=len(normalized_events),
            validation_summary=json.dumps(val_summary),
        )
        session.add(upload_record)

        rep_record = Report(
            report_id=report_id,
            user_id=user_id,
            workflow_id=upload_id,
            report_type="upload_validation",
            report_name=f"Ingestion Audit: {filename}",
            safe_file_reference=str(report_filepath.as_posix()),
            created_at=datetime.now(timezone.utc),
        )
        session.add(rep_record)

    return {
        "upload_id": upload_id,
        "filename": filename,
        "file_type": ext.replace(".", ""),
        "total_events": len(normalized_events),
        "total_agents": len(unique_agents),
        "total_workflows": len(unique_workflows),
        "snapshot_sha256": snapshot_hash,
        "report_id": report_id,
        "validation_summary": val_summary,
        "github_verification": source_verification,
        "source_traceability": source_verification,
    }


@router.get("", response_model=List[dict])
def list_user_uploads(
    current_user: dict = Depends(get_current_user),
):
    """List all upload records belonging to the current user (or all if admin)."""
    with get_db_session() as session:
        query = session.query(Upload)
        if current_user["role"] != "admin":
            query = query.filter(Upload.user_id == current_user["id"])
        uploads = query.order_by(Upload.created_at.desc()).all()
        return [u.to_dict() for u in uploads]


@router.get("/{upload_id}")
def get_upload_details(
    upload_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Retrieve metadata of a specific upload, enforcing resource ownership."""
    with get_db_session() as session:
        upload = session.query(Upload).filter(Upload.upload_id == upload_id).first()
        if not upload:
            raise HTTPException(status_code=404, detail="Upload not found.")

        if upload.user_id != current_user["id"] and current_user["role"] != "admin":
            raise HTTPException(
                status_code=403,
                detail="Access denied: You do not have permission to view this upload.",
            )

        return upload.to_dict()


@router.get("/{upload_id}/events")
def get_upload_events(
    upload_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Retrieve normalized provenance events for an upload with ownership checks."""
    with get_db_session() as session:
        upload = session.query(Upload).filter(Upload.upload_id == upload_id).first()
        if not upload:
            raise HTTPException(status_code=404, detail="Upload not found.")

        if upload.user_id != current_user["id"] and current_user["role"] != "admin":
            raise HTTPException(status_code=403, detail="Access denied.")

        storage_ref = upload.storage_reference
        filename = upload.original_filename or "upload.json"

    events_filepath = resolve_storage_path(f"{upload_id}_events.json") or (get_storage_root() / f"{upload_id}_events.json")
    if events_filepath.exists():
        with open(events_filepath, "r", encoding="utf-8") as f:
            return json.load(f)

    # Fallback: recover events from raw storage_reference if _events.json is missing
    resolved_storage = resolve_storage_path(storage_ref)
    if resolved_storage and resolved_storage.exists():
        storage_ref_path = resolved_storage
        try:
            with open(storage_ref_path, "r", encoding="utf-8") as rf:
                raw_data = json.load(rf)
                events = []
                if isinstance(raw_data, dict) and "events" in raw_data:
                    events = raw_data["events"]
                elif isinstance(raw_data, list):
                    events = raw_data

                if events:
                    # Cache normalized events file
                    target_events_path = get_storage_root() / f"{upload_id}_events.json"
                    target_events_path.parent.mkdir(parents=True, exist_ok=True)
                    with open(target_events_path, "w", encoding="utf-8") as ef:
                        json.dump(events, ef, indent=2)
                    return events
        except Exception:
            # Try raw parsing if file wasn't clean JSON
            try:
                with open(storage_ref_path, "rb") as rf:
                    content = rf.read()
                raw_events = parse_events_from_content(content, filename)
                normalized = [normalize_event(ev, idx, upload_id) for idx, ev in enumerate(raw_events)]
                if normalized:
                    target_events_path = get_storage_root() / f"{upload_id}_events.json"
                    target_events_path.parent.mkdir(parents=True, exist_ok=True)
                    with open(target_events_path, "w", encoding="utf-8") as ef:
                        json.dump(normalized, ef, indent=2)
                    return normalized
            except Exception:
                pass

    return []


@router.get("/{upload_id}/analysis")
def get_upload_analysis(
    upload_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Generate and return analytical metrics for an uploaded agent log."""
    with get_db_session() as session:
        upload = session.query(Upload).filter(Upload.upload_id == upload_id).first()
        if not upload:
            raise HTTPException(status_code=404, detail="Upload not found.")

        if upload.user_id != current_user["id"] and current_user["role"] != "admin":
            raise HTTPException(status_code=403, detail="Access denied.")

        summary = upload.to_dict().get("validation_summary") or {}

    events_filepath = resolve_storage_path(f"{upload_id}_events.json") or (get_storage_root() / f"{upload_id}_events.json")
    events = []
    if events_filepath.exists():
        with open(events_filepath, "r", encoding="utf-8") as f:
            events = json.load(f)

    tool_counts = {}
    event_type_counts = {}
    models = set()

    for ev in events:
        t = ev.get("tool")
        if t:
            tool_counts[t] = tool_counts.get(t, 0) + 1
        et = ev.get("event_type", "UNKNOWN")
        event_type_counts[et] = event_type_counts.get(et, 0) + 1
        m = ev.get("model")
        if m:
            models.add(m)

    # Completeness heuristic: tool events + decisions + model info
    has_model = len(models) > 0
    has_tools = len(tool_counts) > 0
    has_decisions = any("DECISION" in et for et in event_type_counts)
    completeness_score = 0
    if has_model:
        completeness_score += 35
    if has_tools:
        completeness_score += 35
    if has_decisions:
        completeness_score += 30

    return {
        "upload_id": upload_id,
        "total_events": len(events),
        "models_detected": list(models),
        "tool_usage_breakdown": tool_counts,
        "event_type_distribution": event_type_counts,
        "provenance_completeness_score": completeness_score,
        "integrity_status": "Snapshot hashed at ingestion",
        "validation_summary": summary,
    }


class CompareFingerprintsRequest(BaseModel):
    upload_id_a: str
    upload_id_b: str


@router.post("/compare-fingerprints")
def compare_uploads_fingerprint(
    req: CompareFingerprintsRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Compare cryptographic SHA-256 fingerprints and origin metadata between two uploads.
    Verifies whether files are identical, modified across versions, or completely distinct.
    """
    with get_db_session() as session:
        up_a = session.query(Upload).filter(Upload.upload_id == req.upload_id_a).first()
        up_b = session.query(Upload).filter(Upload.upload_id == req.upload_id_b).first()

        if not up_a or not up_b:
            raise HTTPException(status_code=404, detail="One or both uploads could not be found.")

        if current_user["role"] != "admin":
            if up_a.user_id != current_user["id"] or up_b.user_id != current_user["id"]:
                raise HTTPException(status_code=403, detail="Access denied to one or both uploads.")

        val_a = up_a.to_dict().get("validation_summary") or {}
        val_b = up_b.to_dict().get("validation_summary") or {}

        # Merge top-level if source_traceability is nested
        trace_a = val_a.get("source_traceability") or val_a
        trace_b = val_b.get("source_traceability") or val_b

        result = compare_dataset_fingerprints(trace_a, trace_b)
        return result


@router.post("/{upload_id}/register-graph")
def register_upload_to_neo4j(
    upload_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Register or re-register the (:DataSource) node in Neo4j and link it to the agent execution.
    """
    with get_db_session() as session:
        upload = session.query(Upload).filter(Upload.upload_id == upload_id).first()
        if not upload:
            raise HTTPException(status_code=404, detail="Upload not found.")

        if upload.user_id != current_user["id"] and current_user["role"] != "admin":
            raise HTTPException(status_code=403, detail="Access denied.")

        val = upload.to_dict().get("validation_summary") or {}
        trace = val.get("github_verification") or val.get("source_traceability") or {}

        if not trace:
            # Construct fallback trace record from upload
            storage_ref = Path(upload.storage_reference)
            content = b""
            if storage_ref.exists():
                with open(storage_ref, "rb") as f:
                    content = f.read()
            trace = verify_github_dataset_source(
                uploaded_bytes=content,
                uploaded_filename=upload.original_filename,
            )
            val["github_verification"] = trace
            val["source_traceability"] = trace

        neo_ok, neo_msg = register_dataset_source_in_neo4j(trace, upload_id, user_id=upload.user_id)
        val["neo4j_registration"] = {
            "registered": neo_ok,
            "message": neo_msg,
            "source_id": trace.get("neo4j_source_id"),
        }
        upload.validation_summary = json.dumps(val)
        session.commit()

        return {
            "upload_id": upload_id,
            "registered": neo_ok,
            "message": neo_msg,
            "source_id": trace.get("neo4j_source_id"),
        }


@router.get("/{upload_id}/graph")
def get_upload_graph(
    upload_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Format uploaded events into React Flow graph nodes and edges.
    Incorporates (:DataSource) -> [:PROVIDED_INPUT_TO] -> (:Agent) lineage.
    """
    with get_db_session() as session:
        upload = session.query(Upload).filter(Upload.upload_id == upload_id).first()
        if not upload:
            raise HTTPException(status_code=404, detail="Upload not found.")

        if upload.user_id != current_user["id"] and current_user["role"] != "admin":
            raise HTTPException(status_code=403, detail="Access denied.")

        agent_name = upload.original_filename.split(".")[0]
        val_summary = upload.to_dict().get("validation_summary") or {}

    events_filepath = resolve_storage_path(f"{upload_id}_events.json") or (get_storage_root() / f"{upload_id}_events.json")
    if not events_filepath.exists():
        return {"nodes": [], "edges": []}

    with open(events_filepath, "r", encoding="utf-8") as f:
        events = json.load(f)

    nodes = []
    edges = []
    seen_nodes = set()

    # Create root DataSource Node if source traceability exists
    source_meta = val_summary.get("github_verification") or val_summary.get("source_traceability") or {}
    source_id = f"source_{upload_id}"
    agent_id = f"agent_{upload_id}"

    if source_meta:
        src_platform = source_meta.get("source_platform") or source_meta.get("source_type") or "Generic Source"
        src_name = source_meta.get("dataset_name") or source_meta.get("repo_name") or source_meta.get("uploaded_filename") or "DataSource"
        src_status = source_meta.get("verification_status", "SOURCE UNKNOWN")
        up_hash = (source_meta.get("uploaded_file_sha256") or "")[:12]
        remote_hash = (source_meta.get("remote_file_sha256") or "")[:12]

        nodes.append({
            "id": source_id,
            "type": "custom",
            "data": {
                "label": f"DataSource ({src_platform}): {src_name}",
                "type": "DataSource",
                "platform": src_platform,
                "verification": src_status,
                "sha256": f"{up_hash}..." if up_hash else "Unverified",
                "remote_sha256": f"{remote_hash}..." if remote_hash else "None",
            },
            "position": {"x": 50, "y": 50},
        })
        seen_nodes.add(source_id)

    # Create root Agent Node
    nodes.append({
        "id": agent_id,
        "type": "custom",
        "data": {
            "label": f"Agent: {agent_name}",
            "type": "Agent",
            "model": "Uploaded Log",
            "status": "Active",
        },
        "position": {"x": 320 if source_meta else 250, "y": 50},
    })
    seen_nodes.add(agent_id)

    if source_meta:
        edges.append({
            "id": f"edge_{source_id}_{agent_id}",
            "source": source_id,
            "target": agent_id,
            "label": "PROVIDED_INPUT_TO",
            "animated": True,
        })

    x_step = 220
    y_step = 160
    current_x = 100
    current_y = 200

    last_step_id = agent_id

    for i, ev in enumerate(events[:15]):  # Up to 15 nodes for clean visual graph
        node_id = f"node_{upload_id}_{i}"
        label = f"{ev.get('event_type')}"
        if ev.get("tool"):
            label += f": {ev.get('tool')}"

        nodes.append({
            "id": node_id,
            "type": "custom",
            "data": {
                "label": label,
                "type": ev.get("event_type", "Step"),
                "timestamp": ev.get("timestamp"),
                "output": str(ev.get("output", ""))[:80],
            },
            "position": {"x": current_x, "y": current_y},
        })

        edges.append({
            "id": f"edge_{last_step_id}_{node_id}",
            "source": last_step_id,
            "target": node_id,
            "label": "TRANSITION",
            "animated": True,
        })

        last_step_id = node_id
        current_x = (current_x + x_step) % 800
        current_y += y_step

    return {"nodes": nodes, "edges": edges}


@router.get("/{upload_id}/integrity")
def verify_upload_integrity(
    upload_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Verify the cryptographic snapshot integrity of an uploaded log file.
    Explains the scope of protection (snapshot hash vs historical chain).
    """
    with get_db_session() as session:
        upload = session.query(Upload).filter(Upload.upload_id == upload_id).first()
        if not upload:
            raise HTTPException(status_code=404, detail="Upload not found.")

        if upload.user_id != current_user["id"] and current_user["role"] != "admin":
            raise HTTPException(status_code=403, detail="Access denied.")

        storage_ref = resolve_storage_path(upload.storage_reference)
        if not storage_ref or not storage_ref.exists():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Original uploaded file '{upload.original_filename}' is no longer available on server "
                    "storage (for example after an ephemeral container restart). Please delete this stale record "
                    "or upload the file again."
                ),
            )

        with open(storage_ref, "rb") as f:
            current_bytes = f.read()

        current_hash = calculate_sha256(current_bytes)
        summary = upload.to_dict().get("validation_summary") or {}
        stored_hash = summary.get("snapshot_sha256")

        verified = (stored_hash == current_hash) if stored_hash else True

        return {
            "upload_id": upload_id,
            "verified": verified,
            "algorithm": "SHA-256",
            "current_snapshot_hash": current_hash,
            "ingested_snapshot_hash": stored_hash,
            "integrity_category": "Snapshot hashed at ingestion",
            "tampering_detected": not verified,
            "explanation": (
                "Verification confirms that the stored file is byte-for-byte identical to the snapshot "
                "ingested into ProofMesh. Notice: Ingestion hashing protects against modification since upload, "
                "but does not verify the pre-upload historical chain unless external cryptographic signatures were provided."
            ),
        }


@router.delete("/{upload_id}")
def delete_upload_record(
    upload_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Safely delete an uploaded log record and its local storage artifacts."""
    with get_db_session() as session:
        upload = session.query(Upload).filter(Upload.upload_id == upload_id).first()
        if not upload:
            raise HTTPException(status_code=404, detail="Upload not found.")
        if upload.user_id != current_user["id"] and current_user["role"] != "admin":
            raise HTTPException(status_code=403, detail="Access denied.")

        allowed_roots = (get_storage_root().resolve(), UPLOAD_STORAGE_DIR.resolve())
        for candidate in [
            resolve_storage_path(upload.storage_reference),
            get_storage_root() / f"{upload_id}_events.json",
            UPLOAD_STORAGE_DIR / f"{upload_id}_events.json",
        ]:
            if candidate and candidate.exists() and candidate.is_file():
                try:
                    c_real = candidate.resolve()
                    if any(c_real.is_relative_to(r) for r in allowed_roots):
                        candidate.unlink(missing_ok=True)
                except Exception:
                    pass

        session.delete(upload)

    return {"deleted": True, "upload_id": upload_id}

