"""
ProofMesh — Optional ML Provenance Experiment Router

Exposes reproducible Random Forest Regressor training, listing, and live inference
with PostgreSQL + Neo4j provenance tracking. Clearly separated from the Gemini agent.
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
    predict_bike_demand,
    register_ml_provenance_in_neo4j,
    train_bike_demand_random_forest,
)

router = APIRouter(prefix="/api/ml", tags=["ML Provenance Experiment"])


class TrainBikeModelRequest(BaseModel):
    dataset_id: Optional[str] = None
    n_estimators: int = Field(default=80, ge=10, le=300)
    max_depth: Optional[int] = Field(default=14, ge=2, le=40)
    test_size: float = Field(default=0.2, ge=0.1, le=0.4)
    random_state: int = Field(default=42)
    model_version: str = Field(default="rf-bike-v1.0", max_length=50)


class PredictBikeRequest(BaseModel):
    run_id: str
    features: Dict[str, float]


@router.post("/train-bike-model", status_code=status.HTTP_201_CREATED)
def train_reproducible_bike_model(
    req: TrainBikeModelRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Train a reproducible RandomForestRegressor on an ingested Bike Sharing dataset
    (defaults to user's latest verified hour.csv). Records dataset SHA-256,
    leakage-prevention rules, MAE/RMSE/R², PostgreSQL metadata, and Neo4j lineage.
    """
    with get_db_session() as session:
        query = session.query(DatasetRecord)
        if current_user["role"] != "admin":
            query = query.filter(DatasetRecord.user_id == current_user["id"])

        if req.dataset_id:
            ds = query.filter(DatasetRecord.dataset_id == req.dataset_id).first()
        else:
            ds = (
                query.filter(DatasetRecord.filename == "hour.csv", DatasetRecord.is_integrity_compromised == False)
                .order_by(DatasetRecord.created_at.desc())
                .first()
            ) or query.order_by(DatasetRecord.created_at.desc()).first()

        if not ds:
            raise HTTPException(
                status_code=404,
                detail="No dataset found for ML training. Import UCI Bike Sharing (hour.csv) first.",
            )
        if ds.is_integrity_compromised:
            raise HTTPException(
                status_code=400,
                detail=f"Dataset '{ds.dataset_id}' is flagged integrity-compromised ({ds.verification_status}). Select a verified dataset.",
            )
        ds_dict = ds.to_dict()

    try:
        run_info = train_bike_demand_random_forest(
            csv_path=ds_dict["storage_path"],
            dataset_id=ds_dict["dataset_id"],
            dataset_sha256=ds_dict["sha256_hash"],
            n_estimators=req.n_estimators,
            max_depth=req.max_depth,
            test_size=req.test_size,
            random_state=req.random_state,
            model_version=req.model_version,
        )
    except Exception as err:
        raise HTTPException(status_code=400, detail=f"ML training failed: {err}")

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
def run_bike_model_prediction(
    req: PredictBikeRequest,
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

    try:
        pred = predict_bike_demand(run_dict["artifact_path"], req.features)
    except Exception as err:
        raise HTTPException(status_code=400, detail=f"Prediction failed: {err}")

    neo_ok, neo_msg = register_ml_provenance_in_neo4j(run_dict, prediction_info=pred)
    pred["run_id"] = run_dict["run_id"]
    pred["dataset_id"] = run_dict["dataset_id"]
    pred["dataset_sha256"] = run_dict["dataset_sha256"]
    pred["neo4j_registered"] = neo_ok
    pred["neo4j_message"] = neo_msg
    return pred
