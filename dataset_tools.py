"""
ProofMesh — Controlled Pandas Dataset Analysis Tool

Provides deterministic, reproducible quantitative analysis over arbitrary user-provided
datasets (CSV, JSON, JSONL, TXT) using Pandas.
Ensures Gemini answers dataset questions using computed statistics rather than
model-invented numbers.
"""

import json
from typing import Any, Dict, List

import pandas as pd
from langchain_core.tools import tool

from auth.models import resolve_storage_path


def compute_dataset_statistics(storage_path: str, question: str = "") -> Dict[str, Any]:
    """
    Compute exact Pandas statistics from any stored dataset file (CSV, JSON, JSONL, TXT).
    Returns structured tabular diagnostics: dimensions, missing values, numeric summaries,
    top correlations, and dominant categorical distributions.
    """
    path = resolve_storage_path(storage_path, subdir="analyzer_datasets")
    if not path or not path.exists():
        raise FileNotFoundError(
            f"Dataset storage file not found at '{storage_path}'. Please re-upload the dataset."
        )

    ext = path.suffix.lower()
    if ext == ".csv":
        df = pd.read_csv(path)
    elif ext == ".json":
        raw = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        if isinstance(raw, list):
            df = pd.DataFrame(raw)
        elif isinstance(raw, dict) and isinstance(raw.get("events"), list):
            df = pd.DataFrame(raw["events"])
        elif isinstance(raw, dict) and isinstance(raw.get("records"), list):
            df = pd.DataFrame(raw["records"])
        else:
            df = pd.DataFrame([raw] if isinstance(raw, dict) else [{"value": raw}])
    elif ext == ".jsonl":
        rows = [
            json.loads(ln)
            for ln in path.read_text(encoding="utf-8", errors="replace").splitlines()
            if ln.strip()
        ]
        df = pd.DataFrame(rows)
    else:
        lines = [ln for ln in path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
        return {
            "row_count": len(lines),
            "column_count": 2,
            "columns": ["line_number", "text"],
            "summary_text": f"Text dataset with {len(lines)} non-empty lines.",
        }

    stats: Dict[str, Any] = {
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "columns": [str(c) for c in df.columns.tolist()],
        "missing_values": {str(c): int(df[c].isna().sum()) for c in df.columns},
        "total_missing_cells": int(df.isna().sum().sum()),
        "question_context": question,
    }

    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    numeric_summary: Dict[str, Any] = {}
    for col in numeric_cols[:12]:
        series = df[col].dropna()
        if series.empty:
            continue
        numeric_summary[str(col)] = {
            "count": int(len(series)),
            "mean": round(float(series.mean()), 4),
            "std": round(float(series.std()), 4) if len(series) > 1 else 0.0,
            "min": round(float(series.min()), 4),
            "median": round(float(series.median()), 4),
            "max": round(float(series.max()), 4),
            "sum": round(float(series.sum()), 4),
        }
    stats["numeric_summary"] = numeric_summary

    categorical_cols = [c for c in df.columns if c not in numeric_cols]
    categorical_summary: Dict[str, List[Dict[str, Any]]] = {}
    for col in categorical_cols[:6]:
        vc = df[col].dropna().astype(str).value_counts().head(5)
        categorical_summary[str(col)] = [
            {"value": str(val), "count": int(cnt)} for val, cnt in vc.items()
        ]
    stats["categorical_top_values"] = categorical_summary

    # Compute top pairwise Pearson correlations across non-constant numeric columns
    valid_corr_cols = [c for c in numeric_cols[:10] if df[c].nunique(dropna=True) > 1]
    top_correlations: List[Dict[str, Any]] = []
    if len(valid_corr_cols) >= 2:
        corr_matrix = df[valid_corr_cols].corr()
        for i in range(len(valid_corr_cols)):
            for j in range(i + 1, len(valid_corr_cols)):
                c1, c2 = valid_corr_cols[i], valid_corr_cols[j]
                val = corr_matrix.loc[c1, c2]
                if pd.notna(val):
                    top_correlations.append(
                        {
                            "column_a": str(c1),
                            "column_b": str(c2),
                            "pearson_r": round(float(val), 4),
                        }
                    )
        top_correlations.sort(key=lambda item: abs(item["pearson_r"]), reverse=True)
    stats["top_correlations"] = top_correlations[:6]

    highlights: List[str] = []
    for col_name, metrics in list(numeric_summary.items())[:3]:
        highlights.append(f"{col_name}: mean={metrics['mean']}, sum={metrics['sum']}, min={metrics['min']}, max={metrics['max']}")
    if top_correlations:
        strongest = top_correlations[0]
        highlights.append(
            f"strongest correlation: {strongest['column_a']} vs {strongest['column_b']} (r={strongest['pearson_r']})"
        )

    stats["summary_text"] = (
        f"Computed Pandas profile over {stats['row_count']} rows x {stats['column_count']} columns "
        f"(missing cells: {stats['total_missing_cells']}). "
        + ("; ".join(highlights) if highlights else f"Columns: {', '.join(stats['columns'][:8])}.")
    )
    return stats


@tool
def dataset_analysis_tool(storage_path: str, question: str = "") -> str:
    """
    Controlled ProofMesh Pandas analysis tool.
    Reads the verified dataset from storage_path and returns deterministic JSON statistics
    for the user's question without inventing any numerical values.
    """
    result = compute_dataset_statistics(storage_path=storage_path, question=question)
    return json.dumps(result, ensure_ascii=False)
