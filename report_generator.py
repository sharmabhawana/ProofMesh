"""
ProofMesh — PDF & JSON Provenance Manifest Generator

Generates downloadable JSON manifests and formatted PDF reports (using ReportLab)
capturing dataset attribution, DOI, license, citation, SHA-256 verification,
provenance events, AI workflows, ML training runs, trust assessment,
dependency impact analysis, and explicit cryptographic limitations.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from universal_analyzer import CRYPTOGRAPHIC_SCOPE_NOTE, UCI_BIKE_SHARING_METADATA


def _esc(val: Any) -> str:
    """Escape XML-reserved characters cleanly for ReportLab Paragraphs."""
    s = str(val if val is not None else "N/A")
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_provenance_manifest_payload(
    dataset_dict: Optional[Dict[str, Any]],
    verification_events: List[Dict[str, Any]],
    workflows: List[Dict[str, Any]],
    ml_runs: List[Dict[str, Any]],
    trust_report: Optional[Dict[str, Any]],
    impact_report: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Assemble the canonical JSON Provenance Manifest with all required Section 13 sections."""
    now_iso = datetime.now(timezone.utc).isoformat()
    ds = dataset_dict or {}
    is_uci = bool(
        (ds.get("doi") == UCI_BIKE_SHARING_METADATA["doi"])
        or ("hour.csv" in str(ds.get("filename", "")).lower())
        or ("day.csv" in str(ds.get("filename", "")).lower())
    )
    citation = (
        (ds.get("declared_metadata") or {}).get("citation")
        or (UCI_BIKE_SHARING_METADATA["citation"] if is_uci else f"Dataset '{ds.get('dataset_name', 'ProofMesh Artifact')}'; SHA-256: {ds.get('sha256_hash', 'N/A')}")
    )

    return {
        "project_name": "ProofMesh: Cryptographically Verifiable Provenance and Trust Framework for Autonomous AI Agents",
        "report_generation_timestamp": now_iso,
        "dataset": {
            "dataset_id": ds.get("dataset_id"),
            "dataset_name": ds.get("dataset_name") or "ProofMesh System Ledger",
            "official_source": ds.get("source_url") or ds.get("declared_origin") or "N/A",
            "source_platform": ds.get("source_platform"),
            "publisher": ds.get("publisher"),
            "doi": ds.get("doi"),
            "license": ds.get("license"),
            "version": ds.get("version"),
            "citation": citation,
            "retrieval_timestamp": ds.get("retrieval_timestamp"),
        },
        "file_metadata": {
            "filename": ds.get("filename"),
            "file_type": ds.get("file_type"),
            "file_size_bytes": ds.get("file_size"),
            "row_count": ds.get("row_count"),
            "column_count": ds.get("column_count"),
            "columns": ds.get("columns", []),
        },
        "cryptographic_integrity": {
            "algorithm": ds.get("algorithm", "SHA-256"),
            "sha256": ds.get("sha256_hash"),
            "reference_sha256": ds.get("reference_sha256"),
            "hash_generated_at": ds.get("hash_generated_at"),
            "source_comparison": ds.get("comparison_result"),
            "verification_status": ds.get("verification_status"),
            "is_integrity_compromised": ds.get("is_integrity_compromised", False),
            "scope_disclaimer": CRYPTOGRAPHIC_SCOPE_NOTE,
        },
        "provenance_history": verification_events,
        "ai_workflow_details": [
            {
                "workflow_id": wf.get("workflow_id"),
                "workflow_name": wf.get("workflow_name"),
                "status": wf.get("status"),
                "started_at": wf.get("started_at"),
                "completed_at": wf.get("completed_at"),
                "execution_duration": wf.get("execution_duration"),
                "evidence_references": (wf.get("results_summary") or {}).get("evidence")
                if isinstance(wf.get("results_summary"), dict)
                else None,
                "tools_used": (wf.get("results_summary") or {}).get("tools_used")
                if isinstance(wf.get("results_summary"), dict)
                else [],
                "model_name": (wf.get("results_summary") or {}).get("model_name")
                if isinstance(wf.get("results_summary"), dict)
                else None,
                "agent_output": (wf.get("results_summary") or {}).get("output")
                if isinstance(wf.get("results_summary"), dict)
                else wf.get("results_summary"),
            }
            for wf in workflows
        ],
        "ml_training_provenance": ml_runs,
        "trust_assessment": trust_report,
        "impact_analysis": impact_report,
        "limitations": [
            CRYPTOGRAPHIC_SCOPE_NOTE,
            "Trust scores are deterministic evidence-based heuristics, not objective probabilities of factual accuracy.",
            "Dependency impact analysis highlights downstream decisions whose supporting data integrity requires review; it does not assert those decisions are automatically wrong.",
            "Declared metadata (user-provided publisher or license strings) is strictly separated from independently retrieved evidence.",
        ],
    }


def write_json_manifest(manifest: Dict[str, Any], output_path: Path) -> Path:
    """Persist JSON Provenance Manifest cleanly to disk."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False, default=str)
    return output_path


def write_pdf_manifest(manifest: Dict[str, Any], output_path: Path) -> Path:
    """Render a structured, academic-ready PDF Provenance Manifest using ReportLab."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=40,
        rightMargin=40,
        topMargin=42,
        bottomMargin=42,
        title="ProofMesh Provenance Manifest",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "PMTitle",
        parent=styles["Heading1"],
        fontSize=15,
        leading=19,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "PMH2",
        parent=styles["Heading2"],
        fontSize=11.5,
        leading=15,
        textColor=colors.HexColor("#1e3a8a"),
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "PMBody",
        parent=styles["BodyText"],
        fontSize=9,
        leading=12.5,
        textColor=colors.HexColor("#1f2937"),
    )
    mono_style = ParagraphStyle(
        "PMMono",
        parent=styles["BodyText"],
        fontName="Courier",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#111827"),
    )

    def kv_table(rows: List[List[str]]) -> Table:
        tbl_rows = [
            [Paragraph(f"<b>{_esc(k)}</b>", body_style), Paragraph(_esc(v), body_style)]
            for k, v in rows
        ]
        t = Table(tbl_rows, colWidths=[150, 360])
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f5f9")),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        return t

    story: List[Any] = []
    story.append(Paragraph("ProofMesh — Verifiable Provenance Manifest Report", title_style))
    story.append(Paragraph(_esc(manifest["project_name"]), body_style))
    story.append(Paragraph(f"<b>Generated At:</b> {_esc(manifest['report_generation_timestamp'])}", body_style))
    story.append(Spacer(1, 10))

    ds = manifest.get("dataset", {})
    fm = manifest.get("file_metadata", {})
    ci = manifest.get("cryptographic_integrity", {})

    story.append(Paragraph("1. Dataset Attribution & Source Metadata", h2_style))
    story.append(
        kv_table(
            [
                ["Dataset ID", ds.get("dataset_id")],
                ["Dataset Name", ds.get("dataset_name")],
                ["Official Source", ds.get("official_source")],
                ["Source Platform", ds.get("source_platform")],
                ["Publisher", ds.get("publisher")],
                ["DOI", ds.get("doi")],
                ["License", ds.get("license")],
                ["Version", ds.get("version")],
                ["Retrieval Timestamp", ds.get("retrieval_timestamp")],
                ["Citation", ds.get("citation")],
            ]
        )
    )

    story.append(Paragraph("2. File Metadata & Schema Profile", h2_style))
    cols_preview = ", ".join((fm.get("columns") or [])[:20]) or "N/A"
    story.append(
        kv_table(
            [
                ["Filename", fm.get("filename")],
                ["File Type", fm.get("file_type")],
                ["File Size (Bytes)", fm.get("file_size_bytes")],
                ["Dimensions (Rows x Cols)", f"{fm.get('row_count')} x {fm.get('column_count')}"],
                ["Columns", cols_preview],
            ]
        )
    )

    story.append(Paragraph("3. Cryptographic Integrity & Comparison", h2_style))
    story.append(
        kv_table(
            [
                ["Algorithm", ci.get("algorithm")],
                ["Computed SHA-256", ci.get("sha256")],
                ["Reference SHA-256", ci.get("reference_sha256") or "Not Compared / Local Upload"],
                ["Hash Generated At", ci.get("hash_generated_at")],
                ["Comparison Result", ci.get("source_comparison")],
                ["Verification Status", ci.get("verification_status")],
                ["Integrity Compromised", ci.get("is_integrity_compromised")],
            ]
        )
    )
    story.append(Spacer(1, 4))
    story.append(Paragraph(f"<i>Scope Note: {_esc(ci.get('scope_disclaimer'))}</i>", mono_style))

    story.append(Paragraph("4. Verification & Provenance History", h2_style))
    events = manifest.get("provenance_history") or []
    if events:
        ev_rows = [[ev.get("event_type"), f"{ev.get('status')} | SHA: {(ev.get('computed_sha256') or '')[:14]}... | {ev.get('explanation', '')[:120]}"] for ev in events[:12]]
        story.append(kv_table(ev_rows))
    else:
        story.append(Paragraph("No verification history events recorded.", body_style))

    story.append(Paragraph("5. Dependent AI Workflows & Evidence", h2_style))
    wfs = manifest.get("ai_workflow_details") or []
    if wfs:
        wf_rows = [
            [
                f"{wf.get('workflow_name')} ({wf.get('workflow_id')})",
                f"Status: {wf.get('status')} | Model: {wf.get('model_name')} | Tools: {', '.join(wf.get('tools_used') or [])}\n"
                f"Evidence: {str(wf.get('evidence_references') or '')[:180]}\n"
                f"Output: {str(wf.get('agent_output') or '')[:220]}",
            ]
            for wf in wfs[:8]
        ]
        story.append(kv_table(wf_rows))
    else:
        story.append(Paragraph("No AI workflows linked to this dataset yet.", body_style))

    ml_runs = manifest.get("ml_training_provenance") or []
    if ml_runs:
        story.append(Paragraph("6. Optional Reproducible ML Training Provenance", h2_style))
        ml_rows = [
            [
                f"{r.get('model_name')} ({r.get('model_version')})",
                f"Run ID: {r.get('run_id')} | Dataset SHA-256: {(r.get('dataset_sha256') or '')[:16]}...\n"
                f"MAE: {r.get('metrics', {}).get('mae')} | RMSE: {r.get('metrics', {}).get('rmse')} | R2: {r.get('metrics', {}).get('r2')}",
            ]
            for r in ml_runs[:5]
        ]
        story.append(kv_table(ml_rows))

    story.append(Paragraph("7. Evidence-Based Trust Assessment", h2_style))
    ta = manifest.get("trust_assessment") or {}
    if ta:
        story.append(
            kv_table(
                [
                    ["Confidence Index", f"{ta.get('confidence_index', ta.get('trust_score', 'N/A'))} / 100"],
                    ["Trust Category", ta.get("trust_category")],
                    ["Formula", ta.get("formula") or ta.get("methodology_note")],
                    ["Distinctions", json.dumps(ta.get("evidence_distinctions", {}))],
                ]
            )
        )
    else:
        story.append(Paragraph("Trust assessment summary unavailable.", body_style))

    story.append(Paragraph("8. Dependency-Based Impact Analysis", h2_style))
    ia = manifest.get("impact_analysis") or {}
    if ia:
        story.append(
            kv_table(
                [
                    ["Nodes Visited", ia.get("nodes_visited")],
                    ["Affected Decisions", ia.get("affected_decision_count")],
                    [
                        "Decision Statuses",
                        ", ".join(
                            f"{d.get('name')} [{d.get('status')}]"
                            for d in (ia.get("affected_decisions") or [])[:5]
                        )
                        or "None",
                    ],
                ]
            )
        )
    else:
        story.append(Paragraph("No impact analysis recorded.", body_style))

    story.append(Paragraph("9. Academic & Cryptographic Limitations", h2_style))
    for lim in manifest.get("limitations") or []:
        story.append(Paragraph(f"- {_esc(lim)}", body_style))

    doc.build(story)
    return output_path
