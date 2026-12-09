"""
ProofMesh — Report Management Router

Handles retrieval, generation, and safe download of analytical reports
for workflows, integrity audits, trust assessments, and impact analyses.
Enforces resource ownership and prevents file path traversal.
"""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from auth.models import (
    DatasetRecord,
    MLTrainingRun,
    Report,
    VerificationEventRecord,
    Workflow,
    get_reports_dir,
    get_storage_root,
    resolve_storage_path,
)
from auth.db_session import get_db_session
from auth.security import get_current_user
from impact_analysis import analyze
from report_generator import (
    build_provenance_manifest_payload,
    write_json_manifest,
    write_pdf_manifest,
)
from trust_assessment import assess_dataset_trust, assess_user_trust

router = APIRouter(prefix="/api/reports", tags=["Reports"])


def _get_allowed_report_roots() -> list[Path]:
    return [
        get_reports_dir().resolve(),
        (get_storage_root() / "generated_reports").resolve(),
        Path("generated_reports").resolve(),
        Path("trust_reports").resolve(),
        Path("impact_reports").resolve(),
    ]


@router.get("", response_model=List[dict])
def list_reports(
    current_user: dict = Depends(get_current_user),
):
    """List analytical reports accessible to the user (all reports for admin)."""
    with get_db_session() as session:
        query = session.query(Report)
        if current_user["role"] != "admin":
            query = query.filter(Report.user_id == current_user["id"])
        reports = query.order_by(Report.created_at.desc()).all()
        return [r.to_dict() for r in reports]


@router.get("/{report_id}/download")
def download_report(
    report_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Safely download a report file.
    Enforces user ownership, administrator override, and directory traversal protection.
    """
    with get_db_session() as session:
        rep = session.query(Report).filter(Report.report_id == report_id).first()
        if not rep:
            raise HTTPException(status_code=404, detail="Report not found.")

        # Ownership check
        if rep.user_id != current_user["id"] and current_user["role"] != "admin":
            raise HTTPException(
                status_code=403,
                detail="Access denied: You do not own this report.",
            )

        resolved_ref = resolve_storage_path(rep.safe_file_reference, subdir="generated_reports")
        file_path = resolved_ref.resolve()

        # Path traversal guard: verify file resides within allowed directories
        is_safe = any(file_path.is_relative_to(root) for root in _get_allowed_report_roots())
        if not is_safe:
            raise HTTPException(
                status_code=403,
                detail="Invalid report storage reference.",
            )

        # Fallback recreation: if report file is missing on ephemeral container storage, reconstruct from database
        if not file_path.exists() or not file_path.is_file():
            report_data = {
                "report_id": rep.report_id,
                "report_name": rep.report_name,
                "report_type": rep.report_type,
                "workflow_id": rep.workflow_id,
                "user_id": rep.user_id,
                "created_at": str(rep.created_at) if rep.created_at else "",
                "generated_by": "ProofMesh Autonomous Audit Engine",
            }
            if rep.workflow_id:
                wf = session.query(Workflow).filter(Workflow.workflow_id == rep.workflow_id).first()
                if wf:
                    report_data["workflow"] = wf.to_dict()

            file_path.parent.mkdir(parents=True, exist_ok=True)
            with open(file_path, "w", encoding="utf-8") as rf:
                json.dump(report_data, rf, indent=2)

        media_type = "application/pdf" if file_path.suffix.lower() == ".pdf" else "application/json"
        return FileResponse(
            path=str(file_path),
            filename=file_path.name,
            media_type=media_type,
        )


class GenerateManifestRequest(BaseModel):
    dataset_id: Optional[str] = None
    format: str = "both"  # "both" | "pdf" | "json"


@router.post("/provenance-manifest", status_code=status.HTTP_201_CREATED)
def generate_provenance_manifest(
    req: GenerateManifestRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Generate downloadable JSON and/or PDF Provenance Manifest reports
    incorporating dataset attribution, SHA-256 verification, workflows,
    ML training provenance, evidence-based trust, and impact analysis.
    """
    user_id = current_user["id"]
    with get_db_session() as session:
        ds_query = session.query(DatasetRecord)
        if current_user["role"] != "admin":
            ds_query = ds_query.filter(DatasetRecord.user_id == user_id)

        ds_rec = (
            ds_query.filter(DatasetRecord.dataset_id == req.dataset_id).first()
            if req.dataset_id
            else ds_query.order_by(DatasetRecord.created_at.desc()).first()
        )

        if req.dataset_id and not ds_rec:
            raise HTTPException(status_code=404, detail="Dataset not found for manifest generation.")

        ds_dict = ds_rec.to_dict() if ds_rec else None
        target_ds_id = ds_dict["dataset_id"] if ds_dict else None

        events = []
        if target_ds_id:
            ev_query = session.query(VerificationEventRecord).filter(
                VerificationEventRecord.dataset_id == target_ds_id
            )
            if current_user["role"] != "admin":
                ev_query = ev_query.filter(VerificationEventRecord.user_id == user_id)
            ev_recs = ev_query.order_by(VerificationEventRecord.created_at.desc()).all()
            events = [e.to_dict() for e in ev_recs]

        wf_query = session.query(Workflow)
        if current_user["role"] != "admin":
            wf_query = wf_query.filter(Workflow.user_id == user_id)
        all_wfs = [w.to_dict() for w in wf_query.order_by(Workflow.created_at.desc()).all()]
        if target_ds_id:
            related_wfs = [
                w for w in all_wfs
                if isinstance(w.get("results_summary"), dict)
                and w["results_summary"].get("dataset_id") == target_ds_id
            ]
        else:
            related_wfs = all_wfs[:10]

        ml_runs = []
        if target_ds_id:
            ml_query = session.query(MLTrainingRun).filter(MLTrainingRun.dataset_id == target_ds_id)
            if current_user["role"] != "admin":
                ml_query = ml_query.filter(MLTrainingRun.user_id == user_id)
            ml_recs = ml_query.order_by(MLTrainingRun.trained_at.desc()).all()
            ml_runs = [r.to_dict() for r in ml_recs]

    if ds_dict:
        trust_rep = assess_dataset_trust(ds_dict, dependent_workflows=related_wfs)
        try:
            impact_rep = analyze(driver=None, node_type="Dataset", node_id=ds_dict["dataset_id"])
        except Exception:
            impact_rep = None
    else:
        try:
            trust_rep = assess_user_trust(
                user_id=user_id,
                is_admin=(current_user.get("role") == "admin"),
            )
        except Exception:
            trust_rep = None
        impact_rep = None

    manifest = build_provenance_manifest_payload(
        dataset_dict=ds_dict,
        verification_events=events,
        workflows=related_wfs,
        ml_runs=ml_runs,
        trust_report=trust_rep,
        impact_report=impact_rep,
    )

    reports_dir = get_reports_dir()
    slug = target_ds_id or f"system_{uuid.uuid4().hex[:8]}"
    created_reports = []
    now_dt = datetime.now(timezone.utc)
    fmt = req.format.lower().strip()

    with get_db_session() as session:
        if fmt in ("both", "json"):
            json_id = f"rep_{uuid.uuid4().hex[:12]}"
            json_path = reports_dir / f"manifest_{slug}_{json_id}.json"
            write_json_manifest(manifest, json_path)
            r_json = Report(
                report_id=json_id,
                user_id=user_id,
                workflow_id=target_ds_id,
                report_type="provenance_manifest_json",
                report_name=f"Provenance Manifest JSON: {(ds_dict or {}).get('dataset_name', 'System Ledger')}",
                safe_file_reference=str(json_path.as_posix()),
                created_at=now_dt,
            )
            session.add(r_json)
            session.flush()
            created_reports.append(r_json.to_dict())

        if fmt in ("both", "pdf"):
            pdf_id = f"rep_{uuid.uuid4().hex[:12]}"
            pdf_path = reports_dir / f"manifest_{slug}_{pdf_id}.pdf"
            write_pdf_manifest(manifest, pdf_path)
            r_pdf = Report(
                report_id=pdf_id,
                user_id=user_id,
                workflow_id=target_ds_id,
                report_type="provenance_manifest_pdf",
                report_name=f"Provenance Manifest PDF: {(ds_dict or {}).get('dataset_name', 'System Ledger')}",
                safe_file_reference=str(pdf_path.as_posix()),
                created_at=now_dt,
            )
            session.add(r_pdf)
            session.flush()
            created_reports.append(r_pdf.to_dict())

    return {
        "generated_reports": created_reports,
        "manifest_preview": manifest,
    }

