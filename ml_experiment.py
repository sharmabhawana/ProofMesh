"""
ProofMesh — Optional Generic Reproducible ML Prediction Experiment

Demonstrates end-to-end provenance tracking across model training and inference
using a Random Forest Regressor on any user-selected compatible tabular CSV dataset.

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

from auth.models import get_storage_root, resolve_storage_path

ML_MODELS_DIR = get_storage_root() / "ml_models"
ML_MODELS_DIR.mkdir(parents=True, exist_ok=True)


def get_ml_models_dir() -> Path:
    """Resolve configurable ML model artifact storage directory."""
    target = get_storage_root() / "ml_models"
    target.mkdir(parents=True, exist_ok=True)
    return target

ID_COLUMN_HINTS = {"id", "row_id", "index", "instant", "uuid", "record_id"}

ML_SEPARATION_NOTICE = (
    "This Random Forest Regressor is an optional, user-controlled reproducible ML provenance "
    "demonstration clearly separated from the Google Gemini AI agent. ProofMesh itself is a "
    "provenance & trust framework, not a model that requires training."
)


def inspect_csv_ml_compatibility(csv_path: str) -> Dict[str, Any]:
    """
    Inspect a stored dataset file to determine whether it is suitable for tabular
    RandomForestRegressor training and return numeric candidate columns & warnings.
    """
    path = resolve_storage_path(csv_path, subdir="analyzer_datasets")
    if not path or not path.exists():
        return {
            "compatible": False,
            "file_available": False,
            "reason": "Dataset file is no longer available on server storage. Please re-upload it.",
            "numeric_columns": [],
            "suggested_target": None,
            "row_count": 0,
        }

    if path.suffix.lower() != ".csv":
        return {
            "compatible": False,
            "file_available": True,
            "reason": f"ML regression requires a tabular CSV dataset, received '{path.suffix or 'unknown'}'.",
            "numeric_columns": [],
            "suggested_target": None,
            "row_count": 0,
        }

    try:
        df = pd.read_csv(path)
    except Exception as exc:
        return {
            "compatible": False,
            "file_available": True,
            "reason": f"Unable to parse CSV for ML inspection: {exc}",
            "numeric_columns": [],
            "suggested_target": None,
            "row_count": 0,
        }

    numeric_cols = [
        str(c) for c in df.select_dtypes(include="number").columns.tolist()
        if df[c].dropna().nunique() > 1
    ]
    non_id_numeric = [c for c in numeric_cols if c.lower() not in ID_COLUMN_HINTS]

    if len(df) < 30:
        return {
            "compatible": False,
            "file_available": True,
            "reason": f"Dataset has {len(df)} rows; at least 30 rows are required for reliable train/test evaluation.",
            "numeric_columns": numeric_cols,
            "suggested_target": non_id_numeric[-1] if non_id_numeric else None,
            "row_count": int(len(df)),
        }

    if len(non_id_numeric) < 2:
        return {
            "compatible": False,
            "file_available": True,
            "reason": (
                "Dataset requires at least 2 non-constant numeric columns (1 target + at least 1 feature) "
                "to train a Random Forest Regressor."
            ),
            "numeric_columns": numeric_cols,
            "suggested_target": non_id_numeric[-1] if non_id_numeric else None,
            "row_count": int(len(df)),
        }

    return {
        "compatible": True,
        "file_available": True,
        "reason": None,
        "numeric_columns": numeric_cols,
        "suggested_target": non_id_numeric[-1],
        "row_count": int(len(df)),
    }


def train_random_forest_model(
    csv_path: str,
    dataset_id: str,
    dataset_sha256: Optional[str] = None,
    target_column: Optional[str] = None,
    feature_columns: Optional[List[str]] = None,
    n_estimators: int = 80,
    max_depth: Optional[int] = 14,
    test_size: float = 0.2,
    random_state: int = 42,
    model_version: str = "rf-v1.0",
) -> Dict[str, Any]:
    """
    Train a reproducible RandomForestRegressor on any valid user-selected CSV dataset.
    Binds exact dataset SHA-256, excludes identifier/non-numeric/constant columns,
    prevents accidental leakage when additive components exist, and rejects unsuitable files cleanly.
    """
    path = resolve_storage_path(csv_path, subdir="analyzer_datasets")
    if not path or not path.exists():
        raise FileNotFoundError(
            f"Training dataset file not found at '{csv_path}'. "
            "If the server restarted, please re-upload the dataset file before training."
        )

    if path.suffix.lower() != ".csv":
        raise ValueError(
            f"Random Forest training requires a CSV tabular dataset; file '{path.name}' is unsupported."
        )

    raw_bytes = path.read_bytes()
    actual_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    if dataset_sha256 and dataset_sha256 != actual_sha256:
        raise ValueError(
            "Dataset file SHA-256 on disk does not match the recorded dataset_sha256. "
            "Refusing to train on modified data without explicit re-ingestion."
        )

    df = pd.read_csv(path)
    numeric_cols = [str(c) for c in df.select_dtypes(include="number").columns.tolist()]
    if len(numeric_cols) < 2:
        raise ValueError(
            "Dataset must contain at least 2 numeric columns (at least 1 predictor feature and 1 target column)."
        )

    non_id_numeric = [c for c in numeric_cols if c.lower() not in ID_COLUMN_HINTS]
    resolved_target = target_column.strip() if target_column else (
        non_id_numeric[-1] if non_id_numeric else numeric_cols[-1]
    )

    if resolved_target not in df.columns:
        raise ValueError(
            f"Requested target column '{resolved_target}' not found in dataset. "
            f"Available columns: {', '.join(df.columns[:12])}."
        )
    if resolved_target not in numeric_cols:
        raise ValueError(
            f"Target column '{resolved_target}' must be numeric for regression. "
            f"Numeric candidates: {', '.join(numeric_cols)}."
        )
    if df[resolved_target].dropna().nunique() <= 1:
        raise ValueError(
            f"Target column '{resolved_target}' has zero variance (only one unique value) and cannot be modeled."
        )

    dropped_columns: List[str] = [resolved_target]
    for c in df.columns:
        cs = str(c)
        if cs == resolved_target:
            continue
        if cs not in numeric_cols:
            dropped_columns.append(cs)
        elif cs.lower() in ID_COLUMN_HINTS:
            dropped_columns.append(cs)

    if feature_columns:
        features = [c for c in feature_columns if c in numeric_cols and c != resolved_target]
    else:
        features = [
            c for c in numeric_cols
            if c != resolved_target and c.lower() not in ID_COLUMN_HINTS and df[c].dropna().nunique() > 1
        ]

    if not features:
        raise ValueError(
            f"No valid numeric predictor features remain after excluding target '{resolved_target}' and ID columns."
        )

    clean_df = df[features + [resolved_target]].dropna().copy()
    if len(clean_df) < 30:
        raise ValueError(
            f"Dataset contains only {len(clean_df)} complete numeric rows after dropping missing values; "
            "at least 30 clean rows are required for training/testing split."
        )

    X = clean_df[features]
    y = clean_df[resolved_target]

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

    models_dir = get_ml_models_dir()
    run_id = f"mlrun_{uuid.uuid4().hex[:12]}"
    artifact_file = models_dir / f"{run_id}.joblib"
    joblib.dump({"model": model, "features": features, "target": resolved_target}, artifact_file)

    sample_predictions: List[Dict[str, Any]] = []
    for i in range(min(5, len(X_test))):
        row_dict = {k: round(float(X_test.iloc[i][k]), 4) for k in features[:6]}
        sample_predictions.append(
            {
                "sample_index": int(X_test.index[i]),
                "input_preview": row_dict,
                "actual_value": round(float(y_test.iloc[i]), 4),
                "predicted_value": round(float(preds[i]), 4),
            }
        )

    trained_at = datetime.now(timezone.utc)
    preprocessing_notes = (
        f"Selected {len(features)} numeric feature columns ({', '.join(features[:10])}) "
        f"to predict '{resolved_target}'; excluded {len(dropped_columns)} non-feature/ID/target columns; "
        f"dropped {len(df) - len(clean_df)} incomplete rows; "
        f"applied reproducible {int((1 - test_size) * 100)}/{int(test_size * 100)} train/test split (random_state={random_state})."
    )

    return {
        "run_id": run_id,
        "dataset_id": dataset_id,
        "model_name": "RandomForestRegressor",
        "model_version": model_version,
        "dataset_sha256": actual_sha256,
        "target_column": resolved_target,
        "features": features,
        "dropped_leakage_columns": dropped_columns,
        "preprocessing_notes": preprocessing_notes,
        "hyperparameters": {
            "n_estimators": n_estimators,
            "max_depth": max_depth,
            "test_size": test_size,
            "random_state": random_state,
        },
        "metrics": {
            "mae": round(mae, 4),
            "rmse": round(math.sqrt(mean_squared_error(y_test, preds)), 4),
            "r2": round(r2, 4),
        },
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "sample_predictions": sample_predictions,
        "artifact_path": str(artifact_file.as_posix()),
        "trained_at": trained_at,
        "clarification_note": ML_SEPARATION_NOTICE,
    }


def predict_with_model(artifact_path: str, input_features: Dict[str, float]) -> Dict[str, Any]:
    """Run inference using a persisted RandomForestRegressor training artifact."""
    path = resolve_storage_path(artifact_path, subdir="ml_models")
    if not path or not path.exists():
        raise FileNotFoundError(
            f"Trained model artifact missing at '{artifact_path}'. Please re-train the model."
        )

    bundle = joblib.load(path)
    model = bundle["model"]
    features = bundle["features"]
    target_column = bundle.get("target", "target")

    row = {}
    for col in features:
        if col not in input_features:
            raise ValueError(f"Missing required feature '{col}' for model prediction.")
        row[col] = float(input_features[col])

    X_df = pd.DataFrame([row], columns=features)
    predicted_value = float(model.predict(X_df)[0])
    prediction_id = f"pred_{uuid.uuid4().hex[:12]}"

    return {
        "prediction_id": prediction_id,
        "target_column": target_column,
        "predicted_value": round(predicted_value, 4),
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
        owner_user_id = run_info.get("user_id")
        query = """
        MERGE (d:Dataset {dataset_id: $dataset_id})
        SET d.user_id = COALESCE($user_id, d.user_id)
        MERGE (tr:TrainingRun {run_id: $run_id})
        SET tr.dataset_sha256 = $dataset_sha256,
            tr.mae = $mae,
            tr.rmse = $rmse,
            tr.r2 = $r2,
            tr.random_state = $random_state,
            tr.trained_at = $trained_at,
            tr.user_id = COALESCE($user_id, tr.user_id)

        MERGE (mv:ModelVersion {model_version_id: $model_version_id})
        SET mv.model_name = $model_name,
            mv.version = $model_version,
            mv.target_column = $target_column,
            mv.user_id = COALESCE($user_id, mv.user_id)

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
                target_column=run_info.get("target_column", "target"),
                user_id=owner_user_id,
            )

            samples = [prediction_info] if prediction_info else run_info.get("sample_predictions", [])[:1]
            for idx, pred in enumerate(samples):
                pred_id = pred.get("prediction_id") or f"pred_{run_info['run_id']}_{idx}"
                pred_val = pred.get("predicted_value", pred.get("predicted_cnt", 0.0))
                act_val = pred.get("actual_value", pred.get("actual_cnt"))
                session.run(
                    """
                    MATCH (mv:ModelVersion {model_version_id: $model_version_id})
                    MERGE (p:Prediction {prediction_id: $pred_id})
                    SET p.predicted_value = $predicted_value,
                        p.actual_value = $actual_value,
                        p.timestamp = $ts,
                        p.user_id = COALESCE($user_id, p.user_id)
                    MERGE (mv)-[:GENERATED_PREDICTION]->(p)
                    """,
                    model_version_id=model_version_id,
                    pred_id=pred_id,
                    predicted_value=float(pred_val),
                    actual_value=act_val,
                    ts=str(pred.get("predicted_at") or run_info["trained_at"]),
                    user_id=owner_user_id,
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
