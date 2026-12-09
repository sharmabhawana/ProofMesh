"""
ProofMesh — Optional ML Provenance Experiment Router

Exposes dataset compatibility inspection, reproducible Random Forest Regressor training,
run listing, and live inference with PostgreSQL + Neo4j provenance tracking.
Strictly separated from the Google Gemini autonomous agent.
"""

import json
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from auth.db_session import get_db_session
from auth.models import DatasetRecord, MLTrainingRun
from auth.security import get_current_user
from ml_experiment import (
    ML_SEPARATION_NOTICE,
    inspect_csv_ml_compatibility,
    predict_with_model,
    register_ml_provenance_in_neo4j,
    train_random_forest_model,
)

router = APIRouter(prefix="/api/ml", tags=["ML Provenance Experiment"])


class TrainModelRequest(BaseModel):
    dataset_id: str = Field(min_length=1, max_length=64)
    target_column: Optional[str] = Field(default=None, max_length=64)
    feature_columns: Optional[List[str]] = None
    n_estimators: int = Field(default=80, ge=10, le=300)
    max_depth: Optional[int] = Field(default=14, ge=2, le=40)
    test_size: float = Field(default=0.2, ge=0.1, le=0.4)
    random_state: int = Field(default=42)
    model_version: str = Field(default="rf-v1.0", max_length=50)


class PredictModelRequest(BaseModel):
    run_id: str
    features: Dict[str, float]


@router.get("/datasets/{dataset_id}/schema")
def inspect_dataset_for_ml(
    dataset_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Inspect a user-selected dataset to verify tabular CSV eligibility and list numeric target columns."""
    with get_db_session() as session:
        ds = session.query(DatasetRecord).filter(DatasetRecord.dataset_id == dataset_id).first()
        if not ds:
            raise HTTPException(status_code=404, detail="Dataset not found.")
        if ds.user_id != current_user["id"] and current_user["role"] != "admin":
            raise HTTPException(status_code=403, detail="Access denied.")
        ds_dict = ds.to_dict()

    info = inspect_csv_ml_compatibility(ds_dict["storage_path"])
    info["dataset_id"] = ds_dict["dataset_id"]
    info["filename"] = ds_dict["filename"]
    info["is_integrity_compromised"] = ds_dict["is_integrity_compromised"]
    info["verification_status"] = ds_dict["verification_status"]
    return info


@router.post("/train-model", status_code=status.HTTP_201_CREATED)
def train_reproducible_model(
    req: TrainModelRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Train a reproducible RandomForestRegressor on a user-selected verified CSV dataset.
    Records dataset SHA-256, column exclusions, MAE/RMSE/R², PostgreSQL metadata, and Neo4j lineage.
    """
    with get_db_session() as session:
        ds = session.query(DatasetRecord).filter(DatasetRecord.dataset_id == req.dataset_id).first()
        if not ds:
            raise HTTPException(
                status_code=404,
                detail=f"Dataset '{req.dataset_id}' not found. Upload a valid CSV dataset first.",
            )
        if ds.user_id != current_user["id"] and current_user["role"] != "admin":
            raise HTTPException(status_code=403, detail="Access denied.")
        if ds.is_integrity_compromised:
            raise HTTPException(
                status_code=400,
                detail=f"Dataset '{ds.dataset_id}' is flagged integrity-compromised ({ds.verification_status}). Select a verified dataset.",
            )
        ds_dict = ds.to_dict()

    if not ds_dict.get("file_available"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Training dataset file '{ds_dict['filename']}' is no longer available on server storage "
                "(for example after a container restart). Please re-upload it in Provenance Analyzer before training."
            ),
        )

    try:
        run_info = train_random_forest_model(
            csv_path=ds_dict["storage_path"],
            dataset_id=ds_dict["dataset_id"],
            dataset_sha256=ds_dict["sha256_hash"],
            target_column=req.target_column,
            feature_columns=req.feature_columns,
            n_estimators=req.n_estimators,
            max_depth=req.max_depth,
            test_size=req.test_size,
            random_state=req.random_state,
            model_version=req.model_version,
        )
    except FileNotFoundError as err:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(err))
    except Exception as err:
        raise HTTPException(status_code=400, detail=f"ML training failed: {err}")

    run_info["user_id"] = current_user["id"]
    neo_ok, neo_msg = register_ml_provenance_in_neo4j(run_info)

    with get_db_session() as session:
        rec = MLTrainingRun(
            run_id=run_info["run_id"],
            dataset_id=run_info["dataset_id"],
            user_id=current_user["id"],
            model_name=run_info["model_name"],
            model_version=run_info["model_version"],
            dataset_sha256=run_info["dataset_sha256"],
            target_column=run_info["target_column"],
            features_json=json.dumps(run_info["features"]),
            dropped_leakage_columns_json=json.dumps(run_info["dropped_leakage_columns"]),
            preprocessing_notes=run_info["preprocessing_notes"],
            hyperparameters_json=json.dumps(run_info["hyperparameters"]),
            mae=run_info["metrics"]["mae"],
            rmse=run_info["metrics"]["rmse"],
            r2_score=run_info["metrics"]["r2"],
            train_rows=run_info["train_rows"],
            test_rows=run_info["test_rows"],
            sample_predictions_json=json.dumps(run_info["sample_predictions"]),
            artifact_path=run_info["artifact_path"],
            trained_at=run_info["trained_at"],
        )
        session.add(rec)
        session.flush()
        result = rec.to_dict()

    result["neo4j_registered"] = neo_ok
    result["neo4j_message"] = neo_msg
    result["clarification_note"] = ML_SEPARATION_NOTICE
    return result


@router.get("/runs", response_model=List[dict])
def list_ml_training_runs(
    current_user: dict = Depends(get_current_user),
):
    """List reproducible ML training runs accessible to the user."""
    with get_db_session() as session:
        query = session.query(MLTrainingRun)
        if current_user["role"] != "admin":
            query = query.filter(MLTrainingRun.user_id == current_user["id"])
        runs = query.order_by(MLTrainingRun.trained_at.desc()).all()
        out = []
        for r in runs:
            d = r.to_dict()
            d["clarification_note"] = ML_SEPARATION_NOTICE
            out.append(d)
        return out


@router.post("/predict")
def run_model_prediction(
    req: PredictModelRequest,
    current_user: dict = Depends(get_current_user),
):
    """Execute a prediction against a stored Random Forest run and log provenance in Neo4j."""
    with get_db_session() as session:
        run_rec = session.query(MLTrainingRun).filter(MLTrainingRun.run_id == req.run_id).first()
        if not run_rec:
            raise HTTPException(status_code=404, detail="ML training run not found.")
        if run_rec.user_id != current_user["id"] and current_user["role"] != "admin":
            raise HTTPException(status_code=403, detail="Access denied.")
        run_dict = run_rec.to_dict()

    if not run_dict.get("artifact_available"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Trained model artifact is no longer available on server storage. Re-train the model to run live inference.",
        )

    try:
        pred = predict_with_model(run_dict["artifact_path"], req.features)
    except FileNotFoundError as err:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(err))
    except Exception as err:
        raise HTTPException(status_code=400, detail=f"Prediction failed: {err}")

    run_dict["user_id"] = run_rec.user_id
    neo_ok, neo_msg = register_ml_provenance_in_neo4j(run_dict, prediction_info=pred)
    pred["run_id"] = run_dict["run_id"]
    pred["dataset_id"] = run_dict["dataset_id"]
    pred["dataset_sha256"] = run_dict["dataset_sha256"]
    pred["neo4j_registered"] = neo_ok
    pred["neo4j_message"] = neo_msg
    return pred
