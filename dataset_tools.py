"""
ProofMesh — Controlled Pandas Dataset Analysis Tool

Provides deterministic, reproducible quantitative analysis over verified
datasets (including UCI Bike Sharing Dataset hour.csv and day.csv) using Pandas.
Ensures Gemini answers dataset questions using computed statistics rather than
model-invented numbers.
"""

import json
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd
from langchain_core.tools import tool

SEASON_LABELS = {
    1: "Season 1 (Springer)",
    2: "Season 2 (Summer)",
    3: "Season 3 (Fall)",
    4: "Season 4 (Winter)",
}

WEATHER_LABELS = {
    1: "Weather 1 (Clear / Few Clouds / Partly Cloudy)",
    2: "Weather 2 (Mist + Cloudy)",
    3: "Weather 3 (Light Snow / Light Rain)",
    4: "Weather 4 (Heavy Rain / Ice Pallets / Thunderstorm)",
}


def compute_dataset_statistics(storage_path: str, question: str = "") -> Dict[str, Any]:
    """
    Compute exact Pandas statistics from a stored dataset file (CSV, JSON, JSONL).
    Returns structured factual metrics tailored to Bike Sharing columns when present,
    plus general tabular diagnostics.
    """
    path = Path(storage_path)
    if not path.exists():
        raise FileNotFoundError(f"Dataset storage file not found at '{storage_path}'.")

    ext = path.suffix.lower()
    if ext == ".csv":
        df = pd.read_csv(path)
    elif ext == ".json":
        raw = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        if isinstance(raw, list):
            df = pd.DataFrame(raw)
        elif isinstance(raw, dict) and isinstance(raw.get("events"), list):
            df = pd.DataFrame(raw["events"])
        else:
            df = pd.DataFrame([raw] if isinstance(raw, dict) else [{"value": raw}])
    elif ext == ".jsonl":
        rows = [json.loads(ln) for ln in path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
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
        "question_context": question,
    }

    bike_cols = {"cnt", "casual", "registered", "season", "weathersit", "temp"}
    if bike_cols.issubset(set(df.columns)):
        total_cnt = int(df["cnt"].sum())
        total_casual = int(df["casual"].sum())
        total_registered = int(df["registered"].sum())
        mean_cnt = round(float(df["cnt"].mean()), 2)

        season_grp = df.groupby("season")["cnt"].agg(["sum", "mean", "count"]).reset_index()
        season_breakdown = [
            {
                "season_code": int(r["season"]),
                "label": SEASON_LABELS.get(int(r["season"]), f"Season {int(r['season'])}"),
                "total_rentals": int(r["sum"]),
                "average_rentals": round(float(r["mean"]), 2),
                "records": int(r["count"]),
            }
            for _, r in season_grp.sort_values("sum", ascending=False).iterrows()
        ]

        weather_grp = df.groupby("weathersit")["cnt"].agg(["sum", "mean", "count"]).reset_index()
        weather_breakdown = [
            {
                "weather_code": int(r["weathersit"]),
                "label": WEATHER_LABELS.get(int(r["weathersit"]), f"Weather {int(r['weathersit'])}"),
                "total_rentals": int(r["sum"]),
                "average_rentals": round(float(r["mean"]), 2),
                "records": int(r["count"]),
            }
            for _, r in weather_grp.sort_values("mean", ascending=False).iterrows()
        ]

        hourly_peak = []
        if "hr" in df.columns:
            hr_grp = df.groupby("hr")["cnt"].agg(["mean", "sum"]).reset_index()
            hourly_peak = [
                {
                    "hour": int(r["hr"]),
                    "average_rentals": round(float(r["mean"]), 2),
                    "total_rentals": int(r["sum"]),
                }
                for _, r in hr_grp.sort_values("mean", ascending=False).head(6).iterrows()
            ]

        temp_corr = round(float(df["temp"].corr(df["cnt"])), 4)
        temp_bins = pd.cut(df["temp"], bins=[0.0, 0.25, 0.5, 0.75, 1.01], include_lowest=True)
        temp_grp = df.groupby(temp_bins, observed=False)["cnt"].agg(["mean", "count"]).reset_index()
        temp_pattern = [
            {
                "normalized_temp_range": str(r["temp"]),
                "average_rentals": round(float(r["mean"]), 2) if pd.notna(r["mean"]) else 0.0,
                "records": int(r["count"]),
            }
            for _, r in temp_grp.iterrows()
        ]

        year_breakdown = []
        if "yr" in df.columns:
            yr_grp = df.groupby("yr")["cnt"].agg(["sum", "mean"]).reset_index()
            year_breakdown = [
                {
                    "year": 2011 if int(r["yr"]) == 0 else 2012,
                    "total_rentals": int(r["sum"]),
                    "average_rentals": round(float(r["mean"]), 2),
                }
                for _, r in yr_grp.iterrows()
            ]

        stats["bike_sharing_analytics"] = {
            "total_rentals": total_cnt,
            "casual_rentals": total_casual,
            "registered_rentals": total_registered,
            "casual_percentage": round(100.0 * total_casual / max(total_cnt, 1), 2),
            "registered_percentage": round(100.0 * total_registered / max(total_cnt, 1), 2),
            "average_rentals_per_record": mean_cnt,
            "date_range": (
                f"{df['dteday'].min()} to {df['dteday'].max()}" if "dteday" in df.columns else None
            ),
            "highest_demand_season": season_breakdown[0] if season_breakdown else None,
            "season_breakdown": season_breakdown,
            "weather_impact": weather_breakdown,
            "peak_hours_top6": hourly_peak,
            "temperature_pearson_correlation": temp_corr,
            "temperature_bands": temp_pattern,
            "year_comparison": year_breakdown,
        }
        stats["summary_text"] = (
            f"Computed over {stats['row_count']} Bike Sharing records: "
            f"total rentals = {total_cnt:,} (registered = {total_registered:,} "
            f"[{stats['bike_sharing_analytics']['registered_percentage']}%], "
            f"casual = {total_casual:,} [{stats['bike_sharing_analytics']['casual_percentage']}%]). "
            f"Highest demand season: {season_breakdown[0]['label']} "
            f"(total {season_breakdown[0]['total_rentals']:,}, avg {season_breakdown[0]['average_rentals']}). "
            f"Temp-vs-rentals Pearson r = {temp_corr}."
        )
    else:
        numeric_cols = df.select_dtypes(include="number").columns.tolist()
        numeric_summary = {}
        for col in numeric_cols[:8]:
            numeric_summary[str(col)] = {
                "mean": round(float(df[col].mean()), 4),
                "min": round(float(df[col].min()), 4),
                "max": round(float(df[col].max()), 4),
                "sum": round(float(df[col].sum()), 4),
            }
        stats["numeric_summary"] = numeric_summary
        stats["summary_text"] = (
            f"Computed Pandas profile over {stats['row_count']} rows x {stats['column_count']} columns "
            f"({', '.join(stats['columns'][:8])})."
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
