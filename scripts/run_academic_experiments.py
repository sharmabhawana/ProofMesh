"""
ProofMesh — Reproducible Academic Experiments (Experiments 1–6)

Executes real experiments against the live UCI Bike Sharing Dataset
(DOI: 10.24432/C5W894), local/configured PostgreSQL, Neo4j AuraDB (if reachable),
Google Gemini (if GEMINI_API_KEY is configured), Controlled Pandas Tool,
Random Forest Regressor, and Dependency-Based Impact Analysis.

Writes actual measured results to docs/EXPERIMENT_RESULTS.json without
fabricating any metrics, hashes, or outcomes.
"""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from dotenv import load_dotenv

load_dotenv(BASE_DIR / ".env")

from auth.auth_database import find_user_by_username, initialize_database
from dataset_tools import compute_dataset_statistics
from impact_analysis import analyze
from ml_experiment import register_ml_provenance_in_neo4j, train_bike_demand_random_forest
from report_generator import build_provenance_manifest_payload, write_json_manifest, write_pdf_manifest
from routers.provenance_analyzer import _persist_analysis_result
from routers.workflows import WorkflowRunRequest, execute_workflow
from trust_assessment import assess_dataset_trust
from universal_analyzer import (
    UCI_BIKE_SHARING_METADATA,
    analyze_dataset_payload,
    create_tampered_copy_from_dataset,
)


def main():
    # Preserve baseline tracked ledger files while running experiments
    log_path = BASE_DIR / "provenance_logs.json"
    chain_path = BASE_DIR / "provenance_integrity_chain.json"
    log_backup = log_path.read_text(encoding="utf-8") if log_path.exists() else None
    chain_backup = chain_path.read_text(encoding="utf-8") if chain_path.exists() else None

    try:
        _run_all_experiments()
    finally:
        if log_backup is not None:
            log_path.write_text(log_backup, encoding="utf-8")
        if chain_backup is not None:
            chain_path.write_text(chain_backup, encoding="utf-8")


def _run_all_experiments():
    initialize_database()
    admin = find_user_by_username("admin")
    if not admin:
        raise RuntimeError("Admin user not initialized.")
    current_user = admin.to_dict()

    results = {
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "benchmark": UCI_BIKE_SHARING_METADATA,
        "experiments": {},
    }

    print("=== Experiment 1: Import Official UCI Bike Sharing Dataset (hour.csv & day.csv) ===")
    hour_analysis = analyze_dataset_payload(
        content_bytes=None,
        filename="hour.csv",
        input_method="uci_benchmark",
        source_url=UCI_BIKE_SHARING_METADATA["archive_download_url"],
        dataset_name="Bike Sharing Dataset (hour.csv)",
        declared_origin=UCI_BIKE_SHARING_METADATA["official_page_url"],
        publisher=UCI_BIKE_SHARING_METADATA["repository"],
        license_str=UCI_BIKE_SHARING_METADATA["license"],
        version="UCI Dataset 275",
        doi=UCI_BIKE_SHARING_METADATA["doi"],
        target_file_in_archive="hour.csv",
    )
    hour_saved = _persist_analysis_result(hour_analysis, current_user["id"], event_type="EXPERIMENT_1_UCI_HOUR")

    day_analysis = analyze_dataset_payload(
        content_bytes=None,
        filename="day.csv",
        input_method="uci_benchmark",
        source_url=UCI_BIKE_SHARING_METADATA["archive_download_url"],
        dataset_name="Bike Sharing Dataset (day.csv)",
        declared_origin=UCI_BIKE_SHARING_METADATA["official_page_url"],
        publisher=UCI_BIKE_SHARING_METADATA["repository"],
        license_str=UCI_BIKE_SHARING_METADATA["license"],
        version="UCI Dataset 275",
        doi=UCI_BIKE_SHARING_METADATA["doi"],
        target_file_in_archive="day.csv",
    )
    day_saved = _persist_analysis_result(day_analysis, current_user["id"], event_type="EXPERIMENT_1_UCI_DAY")

    results["experiments"]["exp1_original_uci_dataset"] = {
        "hour_csv": {
            "dataset_id": hour_saved["dataset_id"],
            "file_size_bytes": hour_saved["file_size"],
            "rows": hour_saved["row_count"],
            "columns": hour_saved["column_count"],
            "sha256": hour_saved["sha256_hash"],
            "retrieval_timestamp": hour_saved["retrieval_timestamp"],
            "verification_status": hour_saved["verification_status"],
            "neo4j_registered": hour_saved["neo4j_registered"],
        },
        "day_csv": {
            "dataset_id": day_saved["dataset_id"],
            "file_size_bytes": day_saved["file_size"],
            "rows": day_saved["row_count"],
            "columns": day_saved["column_count"],
            "sha256": day_saved["sha256_hash"],
            "verification_status": day_saved["verification_status"],
        },
    }

    print("=== Experiment 2: Modified Copy & SHA-256 Tampering Detection ===")
    tamper_analysis = create_tampered_copy_from_dataset(
        original_storage_path=hour_saved["storage_path"],
        original_filename=hour_saved["filename"],
        original_sha256=hour_saved["sha256_hash"],
        original_dataset_id=hour_saved["dataset_id"],
        original_dataset_name=hour_saved["dataset_name"],
        source_url=hour_saved.get("source_url"),
        row_index=0,
        target_column="cnt",
        delta=500,
    )
    tamper_saved = _persist_analysis_result(tamper_analysis, current_user["id"], event_type="EXPERIMENT_2_TAMPER")
    results["experiments"]["exp2_modified_dataset"] = {
        "tampered_dataset_id": tamper_saved["dataset_id"],
        "original_sha256": hour_saved["sha256_hash"],
        "modified_sha256": tamper_saved["sha256_hash"],
        "verification_status": tamper_saved["verification_status"],
        "is_integrity_compromised": tamper_saved["is_integrity_compromised"],
        "change_description": tamper_analysis.get("change_description"),
    }

    print("=== Experiment 3: Upload Without Source Information ===")
    raw_hour = Path(hour_saved["storage_path"]).read_bytes()
    missing_src = analyze_dataset_payload(
        content_bytes=raw_hour,
        filename="unattributed_hour_copy.csv",
        input_method="file_upload",
    )
    missing_saved = _persist_analysis_result(missing_src, current_user["id"], event_type="EXPERIMENT_3_NO_SOURCE")
    results["experiments"]["exp3_missing_source"] = {
        "dataset_id": missing_saved["dataset_id"],
        "sha256": missing_saved["sha256_hash"],
        "verification_status": missing_saved["verification_status"],
        "explanation": missing_saved["explanation"],
    }

    print("=== Experiment 4: AI Agent Execution on Official Dataset ===")
    pandas_stats = compute_dataset_statistics(hour_saved["storage_path"], "Bike Sharing full telemetry")
    wf_resp = execute_workflow(
        WorkflowRunRequest(
            workflow_name="UCI Bike Sharing Provenance Audit",
            task_description=(
                "What is the total number of bike rentals, which season has the highest demand, "
                "how does weather affect rentals, and how do casual vs registered users and peak hours compare?"
            ),
            dataset_id=hour_saved["dataset_id"],
        ),
        current_user=current_user,
    )
    results["experiments"]["exp4_ai_agent_execution"] = {
        "workflow_id": wf_resp["workflow_id"],
        "status": wf_resp["status"],
        "execution_duration_seconds": wf_resp["execution_duration"],
        "dataset_id": wf_resp["dataset_id"],
        "dataset_hash": wf_resp["dataset_hash"],
        "tools_used": wf_resp["tools_used"],
        "provenance_events_count": wf_resp["provenance_events_count"],
        "neo4j_status": wf_resp["neo4j_status"],
        "computed_bike_stats": pandas_stats.get("bike_sharing_analytics"),
        "agent_output_preview": str(wf_resp["output"])[:500],
    }

    print("=== Experiment 5: Dependency-Based Impact Analysis ===")
    from auth.db_session import get_db_session
    from auth.models import DatasetRecord

    with get_db_session() as s:
        rec = s.query(DatasetRecord).filter(DatasetRecord.dataset_id == hour_saved["dataset_id"]).first()
        rec.is_integrity_compromised = True
        rec.verification_status = "HASH_MISMATCH"

    impact_rep = analyze(
        driver=None,
        node_type="Dataset",
        node_id=hour_saved["dataset_id"],
        unreliable=False,
        check_integrity=True,
    )
    trust_compromised = assess_dataset_trust(
        {**hour_saved, "is_integrity_compromised": True, "verification_status": "HASH_MISMATCH"},
        dependent_workflows=[{"workflow_id": wf_resp["workflow_id"], "workflow_name": wf_resp["workflow_name"]}],
    )

    # Restore clean HASH_MATCH state on hour_saved after recording impact snapshot
    with get_db_session() as s:
        rec = s.query(DatasetRecord).filter(DatasetRecord.dataset_id == hour_saved["dataset_id"]).first()
        rec.is_integrity_compromised = False
        rec.verification_status = "HASH_MATCH"

    results["experiments"]["exp5_impact_analysis"] = {
        "target_dataset_id": hour_saved["dataset_id"],
        "nodes_visited": impact_rep["nodes_visited"],
        "affected_decision_count": impact_rep["affected_decision_count"],
        "affected_decisions": impact_rep["affected_decisions"],
        "compromised_trust_index": trust_compromised["confidence_index"],
        "compromised_trust_category": trust_compromised["trust_category"],
        "flagged_workflows": trust_compromised["flagged_dependent_workflows"],
    }

    print("=== Experiment 6: Reproducible Random Forest Regressor ===")
    ml_run = train_bike_demand_random_forest(
        csv_path=hour_saved["storage_path"],
        dataset_id=hour_saved["dataset_id"],
        dataset_sha256=hour_saved["sha256_hash"],
        n_estimators=80,
        max_depth=14,
        random_state=42,
    )
    ml_neo_ok, ml_neo_msg = register_ml_provenance_in_neo4j(ml_run)
    results["experiments"]["exp6_reproducible_ml"] = {
        "run_id": ml_run["run_id"],
        "dataset_id": ml_run["dataset_id"],
        "dataset_sha256": ml_run["dataset_sha256"],
        "model_name": ml_run["model_name"],
        "model_version": ml_run["model_version"],
        "features": ml_run["features"],
        "dropped_leakage_columns": ml_run["dropped_leakage_columns"],
        "hyperparameters": ml_run["hyperparameters"],
        "train_rows": ml_run["train_rows"],
        "test_rows": ml_run["test_rows"],
        "metrics": ml_run["metrics"],
        "neo4j_registered": ml_neo_ok,
        "neo4j_message": ml_neo_msg,
    }

    # Generate sample PDF + JSON manifest cleanly
    manifest = build_provenance_manifest_payload(
        dataset_dict=hour_saved,
        verification_events=[],
        workflows=[
            {
                "workflow_id": wf_resp["workflow_id"],
                "workflow_name": wf_resp["workflow_name"],
                "status": wf_resp["status"],
                "results_summary": {
                    "tools_used": wf_resp["tools_used"],
                    "model_name": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
                    "evidence": wf_resp["evidence"],
                    "output": wf_resp["output"],
                },
            }
        ],
        ml_runs=[ml_run],
        trust_report=assess_dataset_trust(hour_saved),
        impact_report=impact_rep,
    )
    json_out = write_json_manifest(manifest, BASE_DIR / "generated_reports" / "uci_bike_manifest_latest.json")
    pdf_out = write_pdf_manifest(manifest, BASE_DIR / "generated_reports" / "uci_bike_manifest_latest.pdf")
    results["manifest_artifacts"] = {
        "json_path": str(json_out.relative_to(BASE_DIR).as_posix()),
        "pdf_path": str(pdf_out.relative_to(BASE_DIR).as_posix()),
        "pdf_size_bytes": pdf_out.stat().st_size,
    }

    out_file = BASE_DIR / "docs" / "EXPERIMENT_RESULTS.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    print(f"\nAll 6 experiments completed. Saved real measured output to {out_file}")


if __name__ == "__main__":
    main()
