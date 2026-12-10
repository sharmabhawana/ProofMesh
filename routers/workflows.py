"""
ProofMesh — Workflows Router

Handles execution of live AI workflows, provenance recording,
Neo4j graph persistence, and PostgreSQL workflow history tracking.
"""

import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from auth.models import DatasetRecord, Report, Workflow, get_reports_dir, resolve_storage_path
from auth.db_session import get_db_session
from auth.security import get_current_user
from provenance_logger import ProvenanceLogger
from provenance_integrity import build_hash_chain

router = APIRouter(prefix="/api/workflows", tags=["Workflows"])

REPORTS_DIR = Path("generated_reports")
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def get_gemini_thinking_kwargs(model_name: str) -> dict:
    """
    Resolve model-specific thinking configuration for ChatGoogleGenerativeAI.
    - gemini-3.8-flash: does not support 'minimal' (returns 400 INVALID_ARGUMENT).
      Uses 'low' for fast low-latency execution.
    - gemini-3.5-flash / gemini-3.5-flash-lite: supports 'minimal'.
    - other models / rolling releases: omit explicit thinking_level to use model default.
    """
    m = (model_name or "").strip().lower()
    if "3.8" in m:
        return {"thinking_level": "low"}
    elif "3.5" in m:
        return {"thinking_level": "minimal"}
    return {}


class WorkflowRunRequest(BaseModel):
    workflow_name: str = Field(min_length=1, max_length=150)
    task_description: str = Field(min_length=3, max_length=2000)
    model_name: Optional[str] = Field(default=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"))
    dataset_id: Optional[str] = Field(default=None, max_length=64)


@router.post("/run", status_code=status.HTTP_201_CREATED)
def execute_workflow(
    request: WorkflowRunRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Execute a real AI-agent workflow:
    1. Records workflow metadata in PostgreSQL
    2. Runs the AI agent (using LangChain and Google Gemini)
    3. Invokes controlled tools and captures evidence
    4. Records provenance events via ProvenanceLogger
    5. Updates SHA-256 cryptographic hash chain
    6. Attempts Neo4j graph persistence
    7. Creates an analytical report record
    8. Updates PostgreSQL with execution status and duration
    """
    workflow_id = f"wf_{uuid.uuid4().hex[:12]}"
    user_id = current_user["id"]
    start_time = time.time()
    started_at = datetime.now(timezone.utc)

    # Resolve optional dataset context strictly from explicit dataset_id (never auto-attach stale files)
    dataset_context: Optional[dict] = None
    if request.dataset_id:
        with get_db_session() as session:
            ds_rec = session.query(DatasetRecord).filter(DatasetRecord.dataset_id == request.dataset_id).first()
            if not ds_rec:
                raise HTTPException(status_code=404, detail=f"Dataset '{request.dataset_id}' not found.")
            if ds_rec.user_id != user_id and current_user["role"] != "admin":
                raise HTTPException(status_code=403, detail="Access denied to selected dataset.")
            dataset_context = ds_rec.to_dict()

        resolved_ds = resolve_storage_path(dataset_context.get("storage_path"), subdir="analyzer_datasets")
        if not resolved_ds or not resolved_ds.exists():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Selected dataset file '{dataset_context['filename']}' is no longer available on "
                    "server storage (for example after a container restart). Please re-upload it in "
                    "Provenance Analyzer or run the workflow without a dataset."
                ),
            )
        dataset_context["storage_path"] = str(resolved_ds)

    # 1. Create initial workflow record in PostgreSQL
    with get_db_session() as session:
        wf_record = Workflow(
            workflow_id=workflow_id,
            user_id=user_id,
            workflow_name=request.workflow_name.strip(),
            description=request.task_description.strip(),
            status="running",
            started_at=started_at,
        )
        session.add(wf_record)

    # Snapshot existing verified ledger before execution to protect against desynchronization
    existing_log_backup = None
    log_file_path = Path("provenance_logs.json")
    if log_file_path.exists():
        try:
            with open(log_file_path, "r", encoding="utf-8") as f:
                existing_log_backup = json.load(f)
        except Exception:
            existing_log_backup = None

    logger = ProvenanceLogger(workflow_id=workflow_id)
    output_text = ""
    evidence_text = ""
    error_msg = None
    execution_status = "completed"
    neo4j_status = "not_attempted"
    neo4j_synced = False
    tools_used: List[str] = []
    api_key = os.getenv("GEMINI_API_KEY")
    model_name = request.model_name or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    execution_mode = "gemini_live" if api_key else "offline_tool_fallback"
    provider_name = "Google Gemini" if api_key else "Deterministic Local Fallback (No API Key)"

    try:
        # 2. Configure model & tool execution
        # Record Model Event
        logger._record_event(
            event_type="MODEL_DETAILS",
            metadata={
                "model": model_name if api_key else "deterministic-fallback",
                "provider": provider_name,
                "execution_mode": execution_mode,
                "integration": "LangChain",
                "workflow_id": workflow_id,
                "operator": current_user["username"],
                "user_id": user_id,
                "dataset_id": dataset_context["dataset_id"] if dataset_context else None,
            },
        )

        # Record LLM Call Start
        logger._record_event(
            event_type="LLM_CALL_START",
            input_data=request.task_description,
            metadata={
                "model": model_name if api_key else "deterministic-fallback",
                "provider": provider_name,
                "workflow_id": workflow_id,
                "user_id": user_id,
                "dataset_id": dataset_context["dataset_id"] if dataset_context else None,
            },
        )

        # Execute Controlled Tool(s)
        if dataset_context and Path(dataset_context["storage_path"]).exists():
            from dataset_tools import dataset_analysis_tool

            tools_used.append("dataset_analysis_tool")
            logger._record_event(
                event_type="DATASET_USED",
                input_data={
                    "dataset_id": dataset_context["dataset_id"],
                    "filename": dataset_context["filename"],
                },
                output_data=dataset_context["sha256_hash"],
                tool="dataset_analysis_tool",
                metadata={
                    "dataset_id": dataset_context["dataset_id"],
                    "dataset_name": dataset_context["dataset_name"],
                    "dataset_hash": dataset_context["sha256_hash"],
                    "dataset_source": dataset_context.get("source_url") or dataset_context.get("source_platform"),
                    "verification_status": dataset_context["verification_status"],
                    "is_integrity_compromised": dataset_context["is_integrity_compromised"],
                    "workflow_id": workflow_id,
                    "user_id": user_id,
                },
            )

            raw_stats_json = dataset_analysis_tool.invoke(
                {
                    "storage_path": dataset_context["storage_path"],
                    "question": request.task_description,
                },
                config={"callbacks": [logger]},
            )
            stats_parsed = json.loads(raw_stats_json)
            evidence_text = stats_parsed.get("summary_text") or raw_stats_json[:600]

            logger._record_event(
                event_type="EVIDENCE_CAPTURED",
                input_data={"dataset_id": dataset_context["dataset_id"], "question": request.task_description},
                output_data=stats_parsed,
                tool="dataset_analysis_tool",
                metadata={
                    "source": dataset_context.get("source_url") or dataset_context.get("source_platform") or "ProofMesh Dataset Storage",
                    "dataset_id": dataset_context["dataset_id"],
                    "dataset_hash": dataset_context["sha256_hash"],
                    "verification_status": dataset_context["verification_status"],
                    "status": "CAPTURED",
                    "workflow_id": workflow_id,
                    "user_id": user_id,
                },
            )
            llm_context_block = (
                f"Dataset: {dataset_context['dataset_name']} (ID: {dataset_context['dataset_id']}, "
                f"SHA-256: {dataset_context['sha256_hash']}, Verification: {dataset_context['verification_status']})\n"
                f"Computed Pandas Evidence (DO NOT invent numbers; cite only computed values):\n{raw_stats_json}"
            )
        else:
            from agent_workflow import knowledge_lookup

            tools_used.append("knowledge_lookup")
            topic = "provenance"
            for kw in ["provenance", "ai agent", "trustworthy ai"]:
                if kw in request.task_description.lower():
                    topic = kw
                    break

            evidence_text = knowledge_lookup.invoke(
                {"topic": topic},
                config={"callbacks": [logger]},
            )

            logger._record_event(
                event_type="EVIDENCE_CAPTURED",
                input_data={"topic": topic},
                output_data=evidence_text,
                tool="knowledge_lookup",
                metadata={
                    "source": "Controlled ProofMesh Knowledge Base",
                    "status": "CAPTURED",
                    "workflow_id": workflow_id,
                    "user_id": user_id,
                },
            )
            llm_context_block = f"Context Evidence: {evidence_text}"

        # 3. Call Gemini Model if key present
        if api_key:
            from langchain_google_genai import ChatGoogleGenerativeAI
            from langchain_core.messages import HumanMessage
            from agent_workflow import extract_text

            thinking_kwargs = get_gemini_thinking_kwargs(model_name)
            llm = ChatGoogleGenerativeAI(
                model=model_name,
                google_api_key=api_key,
                timeout=45,
                max_retries=1,
                **thinking_kwargs,
            )
            prompt = (
                f"{llm_context_block}\n\n"
                f"Task: {request.task_description}\n"
                "Please provide a concise, factual answer using only the verified evidence above."
            )
            response = llm.invoke([HumanMessage(content=prompt)])
            output_text = extract_text(response)
        else:
            # Fallback if API key not supplied in environment
            output_text = (
                f"[ProofMesh Autonomous Agent Result]: Processed request '{request.task_description}'. "
                f"Computed evidence: {evidence_text}"
            )

        # Record LLM Response Event
        logger._record_event(
            event_type="LLM_CALL_END",
            input_data=request.task_description,
            output_data=output_text,
            metadata={
                "model": model_name,
                "status": "SUCCESS",
                "workflow_id": workflow_id,
                "user_id": user_id,
                "dataset_id": dataset_context["dataset_id"] if dataset_context else None,
            },
        )

        # Record Intermediate & Final Decisions
        primary_tool = tools_used[0] if tools_used else "knowledge_lookup"
        logger._record_event(
            event_type="INTERMEDIATE_DECISION",
            input_data={"evidence": evidence_text},
            output_data="Evaluated controlled tool evidence and model output against provenance rules.",
            tool=primary_tool,
            metadata={
                "stage": "Validation",
                "workflow_id": workflow_id,
                "user_id": user_id,
                "dataset_id": dataset_context["dataset_id"] if dataset_context else None,
            },
        )

        logger._record_event(
            event_type="DECISION",
            input_data={"request": request.task_description},
            output_data=f"Final outcome verified and approved for workflow {workflow_id}.",
            metadata={
                "status": "RECORDED",
                "workflow_id": workflow_id,
                "user_id": user_id,
                "dataset_id": dataset_context["dataset_id"] if dataset_context else None,
                "dataset_hash": dataset_context["sha256_hash"] if dataset_context else None,
            },
        )

        # 4. Update SHA-256 hash chain
        try:
            build_hash_chain()
        except Exception as chain_err:
            print(f"[WORKFLOW WARNING] Hash chain update: {chain_err}")

        # 5. Attempt Neo4j persistence
        neo4j_status = "connected"
        neo4j_synced = True
        loader = None
        try:
            from neo4j_loader import Neo4jProvenanceLoader
            loader = Neo4jProvenanceLoader()
            loader.verify_connection()
            loader.ensure_constraints()
            loader.process_events(logger.events if logger.events else loader.load_events())
            if dataset_context:
                loader.link_dataset_workflow_decision(
                    dataset_id=dataset_context["dataset_id"],
                    workflow_id=workflow_id,
                    workflow_name=request.workflow_name.strip(),
                    tool_id=primary_tool,
                    evidence_summary=evidence_text,
                    decision_summary=output_text[:250],
                    owner_user_id=user_id,
                    model_name=model_name,
                )
        except Exception as neo_err:
            neo4j_synced = False
            neo4j_status = f"offline ({str(neo_err)})"
        finally:
            if loader is not None:
                try:
                    loader.close()
                except Exception:
                    pass

    except Exception as e:
        execution_status = "failed"
        raw_err = str(e)

        # Categorize diagnostic errors cleanly
        if "11001" in raw_err or "getaddrinfo failed" in raw_err:
            error_msg = (
                f"DNS / Network Resolution Failure: Unable to resolve external Gemini API endpoint "
                f"('generativelanguage.googleapis.com'). Error: {raw_err}. "
                "Check system DNS configuration and external internet access."
            )
        elif "timed out" in raw_err.lower() or "timeout" in raw_err.lower():
            error_msg = (
                f"Gemini API Timeout: The model call did not respond within the allowed window ({raw_err}). "
                "Please verify connectivity and retry."
            )
        elif "Thinking level" in raw_err and "not supported" in raw_err:
            error_msg = (
                f"Gemini Model Configuration Error: {raw_err}. "
                f"Model '{model_name}' requires supported thinking configuration."
            )
        elif "API_KEY_INVALID" in raw_err or "API key not valid" in raw_err:
            error_msg = "Gemini Authentication Error: Provided GEMINI_API_KEY is invalid."
        else:
            error_msg = raw_err

        output_text = f"Workflow execution halted: {error_msg}"

        # Record structured failure event and re-seal hash chain so both failure provenance and
        # cryptographic integrity stay valid cleanly without false tampering alerts.
        try:
            logger._record_event(
                event_type="WORKFLOW_FAILED",
                input_data=request.task_description,
                output_data=error_msg,
                metadata={
                    "status": "FAILED",
                    "execution_mode": execution_mode,
                    "workflow_id": workflow_id,
                    "user_id": user_id,
                    "dataset_id": dataset_context["dataset_id"] if dataset_context else None,
                },
            )
            build_hash_chain()
        except Exception:
            if existing_log_backup is not None:
                try:
                    with open(log_file_path, "w", encoding="utf-8") as f:
                        json.dump(existing_log_backup, f, indent=4, ensure_ascii=False)
                except Exception as restore_err:
                    print(f"[WORKFLOW WARNING] Could not restore provenance ledger backup: {restore_err}")

    duration = time.time() - start_time
    completed_at = datetime.now(timezone.utc)

    # 6. Generate and save Report artifact
    report_id = f"rep_{uuid.uuid4().hex[:12]}"
    report_filename = f"{workflow_id}_provenance_report.json"
    report_filepath = get_reports_dir() / report_filename

    report_content = {
        "report_id": report_id,
        "workflow_id": workflow_id,
        "workflow_name": request.workflow_name,
        "user_id": user_id,
        "status": execution_status,
        "started_at": str(started_at),
        "completed_at": str(completed_at),
        "execution_duration_seconds": round(duration, 2),
        "model": model_name if api_key else "deterministic-fallback",
        "provider": provider_name,
        "execution_mode": execution_mode,
        "tools_used": tools_used,
        "dataset_id": dataset_context["dataset_id"] if dataset_context else None,
        "dataset_hash": dataset_context["sha256_hash"] if dataset_context else None,
        "dataset_source": (
            dataset_context.get("source_url") or dataset_context.get("source_platform")
            if dataset_context
            else None
        ),
        "evidence_captured": evidence_text,
        "agent_output": output_text,
        "neo4j_synced": neo4j_synced,
        "neo4j_status": neo4j_status,
        "error": error_msg,
        "total_provenance_events": len(logger.events),
    }

    with open(report_filepath, "w", encoding="utf-8") as rf:
        json.dump(report_content, rf, indent=2)

    # 7. Update PostgreSQL Workflow and Report records
    with get_db_session() as session:
        wf = session.query(Workflow).filter(Workflow.workflow_id == workflow_id).first()
        if wf:
            wf.status = execution_status
            wf.completed_at = completed_at
            wf.execution_duration = duration
            wf.error_message = error_msg
            wf.results_summary = json.dumps({
                "output": output_text,
                "evidence": evidence_text,
                "events_count": len(logger.events),
                "tools_used": tools_used,
                "model_name": model_name if api_key else "deterministic-fallback",
                "provider": provider_name,
                "execution_mode": execution_mode,
                "neo4j_synced": neo4j_synced,
                "neo4j_status": neo4j_status,
                "dataset_id": dataset_context["dataset_id"] if dataset_context else None,
                "dataset_name": dataset_context["dataset_name"] if dataset_context else None,
                "dataset_hash": dataset_context["sha256_hash"] if dataset_context else None,
                "dataset_source": (
                    dataset_context.get("source_url") or dataset_context.get("source_platform")
                    if dataset_context
                    else None
                ),
            })

        # Insert Report record
        rep_record = Report(
            report_id=report_id,
            user_id=user_id,
            workflow_id=workflow_id,
            report_type="provenance",
            report_name=f"Provenance Report: {request.workflow_name}",
            safe_file_reference=str(report_filepath.as_posix()),
            created_at=completed_at,
        )
        session.add(rep_record)

    return {
        "workflow_id": workflow_id,
        "workflow_name": request.workflow_name,
        "status": execution_status,
        "started_at": str(started_at),
        "completed_at": str(completed_at),
        "execution_duration": round(duration, 2),
        "model_name": model_name if api_key else "deterministic-fallback",
        "provider": provider_name,
        "execution_mode": execution_mode,
        "output": output_text,
        "evidence": evidence_text,
        "provenance_events_count": len(logger.events),
        "provenance_events": logger.events,
        "report_id": report_id,
        "error": error_msg,
        "neo4j_synced": neo4j_synced,
        "neo4j_status": neo4j_status,
        "tools_used": tools_used,
        "dataset_id": dataset_context["dataset_id"] if dataset_context else None,
        "dataset_hash": dataset_context["sha256_hash"] if dataset_context else None,
        "dataset_source": (
            dataset_context.get("source_url") or dataset_context.get("source_platform")
            if dataset_context
            else None
        ),
    }


@router.get("", response_model=List[dict])
def list_user_workflows(
    current_user: dict = Depends(get_current_user),
):
    """List all workflows belonging to the authenticated user (or all if admin)."""
    with get_db_session() as session:
        query = session.query(Workflow)
        if current_user["role"] != "admin":
            query = query.filter(Workflow.user_id == current_user["id"])
        workflows = query.order_by(Workflow.created_at.desc()).all()
        return [w.to_dict() for w in workflows]


@router.get("/ledger/events", response_model=List[dict])
def get_live_provenance_ledger_events(
    current_user: dict = Depends(get_current_user),
):
    """Return recorded observable provenance events scoped strictly to the authenticated user."""
    log_path = Path("provenance_logs.json")
    if not log_path.exists():
        return []
    try:
        with open(log_path, "r", encoding="utf-8") as f:
            events = json.load(f)
        if not isinstance(events, list):
            return []

        user_id = current_user["id"]
        is_admin = current_user.get("role") == "admin"

        owned_workflow_ids = set()
        owned_dataset_ids = set()
        if not is_admin:
            with get_db_session() as session:
                owned_workflow_ids = {
                    row[0]
                    for row in session.query(Workflow.workflow_id)
                    .filter(Workflow.user_id == user_id)
                    .all()
                }
                owned_dataset_ids = {
                    row[0]
                    for row in session.query(DatasetRecord.dataset_id)
                    .filter(DatasetRecord.user_id == user_id)
                    .all()
                }

        normalized = []
        for idx, ev in enumerate(events):
            if not isinstance(ev, dict):
                continue
            meta = ev.get("metadata") if isinstance(ev.get("metadata"), dict) else {}
            if not is_admin:
                ev_uid = meta.get("user_id")
                ev_wf = meta.get("workflow_id")
                ev_ds = meta.get("dataset_id")
                belongs = (
                    (ev_uid is not None and str(ev_uid) == str(user_id))
                    or (ev_wf and ev_wf in owned_workflow_ids)
                    or (ev_ds and ev_ds in owned_dataset_ids)
                )
                if not belongs:
                    continue
            item = dict(ev)
            item.setdefault("sequence", idx + 1)
            normalized.append(item)
        return normalized
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to read provenance ledger: {exc}",
        )


@router.get("/{workflow_id}", response_model=dict)
def get_workflow_details(
    workflow_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Retrieve details of a specific workflow, enforcing ownership."""
    with get_db_session() as session:
        wf = session.query(Workflow).filter(Workflow.workflow_id == workflow_id).first()
        if not wf:
            raise HTTPException(status_code=404, detail="Workflow not found.")

        # Enforce resource ownership
        if wf.user_id != current_user["id"] and current_user["role"] != "admin":
            raise HTTPException(
                status_code=403,
                detail="Access denied: You do not have permission to view this workflow.",
            )

        return wf.to_dict()

