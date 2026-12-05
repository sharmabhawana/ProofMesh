"""
ProofMesh — Optional Reproducible ML Prediction Experiment

Demonstrates end-to-end provenance tracking across model training and inference
using a Random Forest Regressor on the UCI Bike Sharing Dataset.

Clarification:
This predictive experiment is strictly separated from the Google Gemini LLM agent.
ProofMesh itself is a provenance & trust verification framework, not an ML model
that needs to be trained; this module shows how dataset SHA-256 hashes bind to
training runs, model versions, evaluation metrics, and predictions.
"""

import hashlib
import math
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

ML_MODELS_DIR = Path("uploads_storage") / "ml_models"
ML_MODELS_DIR.mkdir(parents=True, exist_ok=True)

CANDIDATE_BIKE_FEATURES = [
    "season",
    "yr",
    "mnth",
    "hr",
    "holiday",
    "weekday",
    "workingday",
    "weathersit",
    "temp",
    "atemp",
    "hum",
    "windspeed",
]

LEAKAGE_AND_ID_COLUMNS = ["casual", "registered", "instant", "dteday", "cnt"]

ML_SEPARATION_NOTICE = (
    "This Random Forest Regressor is an optional, reproducible ML provenance demonstration "
    "clearly separated from the Google Gemini AI agent. ProofMesh itself is not a model "
    "that requires training."
)


def train_bike_demand_random_forest(
    csv_path: str,
    dataset_id: str,
    dataset_sha256: Optional[str] = None,
    n_estimators: int = 80,
    max_depth: Optional[int] = 14,
    test_size: float = 0.2,
    random_state: int = 42,
    model_version: str = "rf-bike-v1.0",
) -> Dict[str, Any]:
    """
    Train a reproducible RandomForestRegressor to predict total hourly/daily bike
    rentals ('cnt'), preventing target leakage by dropping 'casual', 'registered',
    'instant', and 'dteday'.
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Training dataset file not found at '{csv_path}'.")

    raw_bytes = path.read_bytes()
    actual_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    if dataset_sha256 and dataset_sha256 != actual_sha256:
        raise ValueError(
            "Dataset file SHA-256 on disk does not match the recorded dataset_sha256. "
            "Refusing to train on modified data without explicit re-ingestion."
        )

    df = pd.read_csv(path)
    if "cnt" not in df.columns:
        raise ValueError("Target column 'cnt' not found in dataset. Select a Bike Sharing CSV (hour.csv or day.csv).")

    features = [col for col in CANDIDATE_BIKE_FEATURES if col in df.columns]
    if len(features) < 5:
        raise ValueError("Insufficient Bike Sharing feature columns present in dataset.")

    dropped_leakage = [col for col in LEAKAGE_AND_ID_COLUMNS if col in df.columns]

    clean_df = df[features + ["cnt"]].dropna().copy()
    if len(clean_df) < 50:
        raise ValueError("Dataset must contain at least 50 clean rows for training/testing split.")

    X = clean_df[features]
    y = clean_df["cnt"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=random_state
    )

    model = RandomForestRegressor(
        n_estimators=n_estimators,
        max_depth=max_depth,
        random_state=random_state,
        n_jobs=-1,
    )
    model.fit(X_train, y_train)
    preds = model.predict(X_test)

    mae = float(mean_absolute_error(y_test, preds))
    rmse = float(math.sqrt(mean_squared_error(y_test, preds)))
    r2 = float(r2_score(y_test, preds))

    run_id = f"mlrun_{uuid.uuid4().hex[:12]}"
    artifact_file = ML_MODELS_DIR / f"{run_id}.joblib"
    joblib.dump({"model": model, "features": features, "target": "cnt"}, artifact_file)

    sample_predictions: List[Dict[str, Any]] = []
    for i in range(min(5, len(X_test))):
        row_dict = {k: float(X_test.iloc[i][k]) for k in features[:6]}
        sample_predictions.append(
            {
                "sample_index": int(X_test.index[i]),
                "input_preview": row_dict,
                "actual_cnt": int(y_test.iloc[i]),
                "predicted_cnt": round(float(preds[i]), 2),
            }
        )

    trained_at = datetime.now(timezone.utc)
    preprocessing_notes = (
        f"Selected {len(features)} non-leaky input features ({', '.join(features)}); "
        f"explicitly dropped target-leakage/identifier columns ({', '.join(dropped_leakage)}) "
        f"because casual + registered = cnt; dropped {len(df) - len(clean_df)} missing-value rows; "
        f"applied reproducible {int((1 - test_size) * 100)}/{int(test_size * 100)} train/test split with random_state={random_state}."
    )

    return {
        "run_id": run_id,
        "dataset_id": dataset_id,
        "model_name": "RandomForestRegressor",
        "model_version": model_version,
        "dataset_sha256": actual_sha256,
        "target_column": "cnt",
        "features": features,
        "dropped_leakage_columns": dropped_leakage,
        "preprocessing_notes": preprocessing_notes,
        "hyperparameters": {
            "n_estimators": n_estimators,
            "max_depth": max_depth,
            "test_size": test_size,
            "random_state": random_state,
        },
        "metrics": {
            "mae": round(mae, 4),
            "rmse": round(rmse, 4),
            "r2": round(r2, 4),
        },
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "sample_predictions": sample_predictions,
        "artifact_path": str(artifact_file.as_posix()),
        "trained_at": trained_at,
        "clarification_note": ML_SEPARATION_NOTICE,
    }


def predict_bike_demand(artifact_path: str, input_features: Dict[str, float]) -> Dict[str, Any]:
    """Run inference using a persisted RandomForestRegressor training artifact."""
    path = Path(artifact_path)
    if not path.exists():
        raise FileNotFoundError(f"Trained model artifact missing at '{artifact_path}'.")

    bundle = joblib.load(path)
    model = bundle["model"]
    features = bundle["features"]

    row = {}
    for col in features:
        if col not in input_features:
            raise ValueError(f"Missing required feature '{col}' for model prediction.")
        row[col] = float(input_features[col])

    X_df = pd.DataFrame([row], columns=features)
    predicted_cnt = float(model.predict(X_df)[0])
    prediction_id = f"pred_{uuid.uuid4().hex[:12]}"

    return {
        "prediction_id": prediction_id,
        "predicted_cnt": round(predicted_cnt, 2),
        "input_features": row,
        "predicted_at": datetime.now(timezone.utc).isoformat(),
        "clarification_note": ML_SEPARATION_NOTICE,
    }


def register_ml_provenance_in_neo4j(
    run_info: Dict[str, Any],
    prediction_info: Optional[Dict[str, Any]] = None,
    neo4j_loader_instance=None,
) -> Tuple[bool, str]:
    """
    Register Dataset -> TrainingRun -> ModelVersion -> Prediction provenance in Neo4j.
    """
    loader = neo4j_loader_instance
    created_loader = loader is None

    try:
        if loader is None:
            from neo4j_loader import Neo4jProvenanceLoader
            loader = Neo4jProvenanceLoader()

        model_version_id = f"{run_info['model_name']}:{run_info['model_version']}:{run_info['run_id']}"
        query = """
        MERGE (d:Dataset {dataset_id: $dataset_id})
        MERGE (tr:TrainingRun {run_id: $run_id})
        SET tr.dataset_sha256 = $dataset_sha256,
            tr.mae = $mae,
            tr.rmse = $rmse,
            tr.r2 = $r2,
            tr.random_state = $random_state,
            tr.trained_at = $trained_at

        MERGE (mv:ModelVersion {model_version_id: $model_version_id})
        SET mv.model_name = $model_name,
            mv.version = $model_version,
            mv.target_column = $target_column

        MERGE (d)-[:TRAINED_MODEL_IN]->(tr)
        MERGE (tr)-[:PRODUCED_VERSION]->(mv)
        """

        with loader.get_session() as session:
            session.run(
                query,
                dataset_id=run_info["dataset_id"],
                run_id=run_info["run_id"],
                dataset_sha256=run_info["dataset_sha256"],
                mae=float(run_info["metrics"]["mae"]),
                rmse=float(run_info["metrics"]["rmse"]),
                r2=float(run_info["metrics"]["r2"]),
                random_state=int(run_info["hyperparameters"].get("random_state", 42)),
                trained_at=str(run_info["trained_at"]),
                model_version_id=model_version_id,
                model_name=run_info["model_name"],
                model_version=run_info["model_version"],
                target_column=run_info.get("target_column", "cnt"),
            )

            samples = [prediction_info] if prediction_info else run_info.get("sample_predictions", [])[:1]
            for idx, pred in enumerate(samples):
                pred_id = pred.get("prediction_id") or f"pred_{run_info['run_id']}_{idx}"
                session.run(
                    """
                    MATCH (mv:ModelVersion {model_version_id: $model_version_id})
                    MERGE (p:Prediction {prediction_id: $pred_id})
                    SET p.predicted_cnt = $predicted_cnt,
                        p.actual_cnt = $actual_cnt,
                        p.timestamp = $ts
                    MERGE (mv)-[:GENERATED_PREDICTION]->(p)
                    """,
                    model_version_id=model_version_id,
                    pred_id=pred_id,
                    predicted_cnt=float(pred.get("predicted_cnt", 0.0)),
                    actual_cnt=pred.get("actual_cnt"),
                    ts=str(pred.get("predicted_at") or run_info["trained_at"]),
                )

        return True, f"ML training provenance '{run_info['run_id']}' registered in Neo4j."
    except Exception as exc:
        return False, f"Neo4j ML registration unavailable: {exc}"
    finally:
        if created_loader and loader is not None:
            try:
                loader.close()
            except Exception:
                pass
