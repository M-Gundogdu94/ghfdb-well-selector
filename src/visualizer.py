"""
visualizer.py - Mapping, Plotting, and Export Engine
=====================================================
Generates publication-ready figures, maps, GeoJSON layers, and Excel reports.
"""

import logging
from pathlib import Path
from typing import Dict, Any, Optional
import json
import numpy as np
import pandas as pd

from src.config import OUTPUTS_DIR, OUTPUTS_FIGURES_DIR, CRS_LATLON

logger = logging.getLogger(__name__)

# Configure matplotlib to non-interactive backend for headless execution
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def export_to_excel(
    df_ghfdb: pd.DataFrame,
    df_kwdb_all: pd.DataFrame,
    df_sel_a: pd.DataFrame,
    df_sel_b: pd.DataFrame,
    df_comparison: pd.DataFrame,
    filepath: Optional[Path] = None,
):
    """
    Exports clean, multi-tab Excel spreadsheet containing selection results and metrics.
    """
    path = filepath or (OUTPUTS_DIR / "selected_wells_final.xlsx")
    logger.info(f"Exporting multi-sheet Excel workbook to {path}...")

    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        df_comparison.to_excel(writer, sheet_name="Approach Comparison", index=False)
        df_sel_b.to_excel(writer, sheet_name="Selected Wells (Approach B)", index=False)
        df_sel_a.to_excel(writer, sheet_name="Selected Wells (Approach A)", index=False)
        df_kwdb_all.to_excel(writer, sheet_name="All Scored KWDB Wells", index=False)
        df_ghfdb.to_excel(writer, sheet_name="Baseline GHFDB DE", index=False)

    logger.info(f"Excel report saved successfully to {path}")

    # Export separate dedicated Excel files for Approach A and Approach B
    path_a = OUTPUTS_DIR / "selected_wells_approach_A.xlsx"
    path_b = OUTPUTS_DIR / "selected_wells_approach_B.xlsx"

    df_sel_a.to_excel(path_a, index=False)
    logger.info(f"Dedicated Approach A Excel saved to {path_a}")

    df_sel_b.to_excel(path_b, index=False)
    logger.info(f"Dedicated Approach B Excel saved to {path_b}")


def export_to_geojson(df_selected: pd.DataFrame, filepath: Optional[Path] = None, filename: str = "selected_wells.geojson"):
    """
    Exports selected wells to a standard GeoJSON file for GIS software (QGIS / ArcGIS).
    """
    path = filepath or (OUTPUTS_DIR / filename)
    logger.info(f"Exporting GeoJSON to {path}...")

    features = []
    for _, row in df_selected.iterrows():
        feature = {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [float(row["longitude"]), float(row["latitude"])],
            },
            "properties": {
                "well_id": str(row["well_id"]),
                "well_name": str(row["well_name"]),
                "project_name": str(row.get("project_name", "")),
                "depth_m": float(row["depth_m"]),
                "svi_score": float(row["svi_score"]),
                "weight_factor": float(row["weight_factor"]),
                "temp_count": int(row["temp_count"]),
                "max_temp_c": float(row["max_temp_c"]) if pd.notna(row["max_temp_c"]) else None,
                "geo_log": bool(row["geo_log"]),
                "dig_log": bool(row["dig_log"]),
            },
        }
        features.append(feature)

    geojson_doc = {
        "type": "FeatureCollection",
        "name": f"Selected_KWDB_Wells_{filename.replace('.geojson', '')}",
        "crs": {
            "type": "name",
            "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"},
        },
        "features": features,
    }

    with open(path, "w", encoding="utf-8") as f:
        json.dump(geojson_doc, f, indent=2, ensure_ascii=False)

    logger.info(f"GeoJSON saved successfully to {path}")


def export_ghfdb_to_geojson(df_ghfdb: pd.DataFrame, filepath: Optional[Path] = None):
    """
    Exports baseline GHFDB Germany wells to a GeoJSON layer for GIS software (QGIS / ArcGIS).
    """
    path = filepath or (OUTPUTS_DIR / "ghfdb_baseline_wells.geojson")
    logger.info(f"Exporting baseline GHFDB GeoJSON to {path}...")

    features = []
    for _, row in df_ghfdb.iterrows():
        feature = {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [float(row["longitude"]), float(row["latitude"])],
            },
            "properties": {
                "ghfdb_id": str(row["ghfdb_id"]),
                "well_name": str(row.get("well_name", "")),
                "u_score_raw": str(row.get("u_score_raw", "")),
                "m_score_raw": str(row.get("m_score_raw", "")),
                "u_score_num": float(row.get("u_score_num", 0.0)),
                "m_score_num": float(row.get("m_score_num", 0.0)),
                "ghfdb_quality": float(row.get("ghfdb_quality", 0.0)),
                "country": str(row.get("country", "Germany")),
            },
        }
        features.append(feature)

    geojson_doc = {
        "type": "FeatureCollection",
        "name": "GHFDB_Baseline_Wells_Germany",
        "crs": {
            "type": "name",
            "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"},
        },
        "features": features,
    }

    with open(path, "w", encoding="utf-8") as f:
        json.dump(geojson_doc, f, indent=2, ensure_ascii=False)

    logger.info(f"Baseline GHFDB GeoJSON saved successfully to {path}")


def plot_svi_distribution(df_kwdb_scored: pd.DataFrame, df_selected: pd.DataFrame, filepath: Optional[Path] = None):
    """Generates SVI score distribution histogram comparing all candidate wells vs selected wells."""
    path = filepath or (OUTPUTS_FIGURES_DIR / "svi_distribution.png")
    logger.info(f"Generating SVI distribution figure: {path}")

    fig, ax = plt.subplots(figsize=(8, 5), dpi=300)

    ax.hist(
        df_kwdb_scored["svi_score"].values,
        bins=30,
        alpha=0.6,
        color="#3498db",
        edgecolor="black",
        label=f"All KWDB Candidate Wells (N={len(df_kwdb_scored)})",
    )
    ax.hist(
        df_selected["svi_score"].values,
        bins=20,
        alpha=0.8,
        color="#e74c3c",
        edgecolor="black",
        label=f"Selected Wells (N={len(df_selected)})",
    )

    ax.set_title("Scientific Value Index (SVI) Score Distribution", fontsize=12, fontweight="bold")
    ax.set_xlabel("SVI Score", fontsize=10)
    ax.set_ylabel("Well Count", fontsize=10)
    ax.grid(True, linestyle="--", alpha=0.5)
    ax.legend(frameon=True, facecolor="white", loc="upper left")

    plt.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)
    logger.info("SVI distribution figure saved.")


def plot_optimization_trajectory(df_traj_a: pd.DataFrame, df_traj_b: pd.DataFrame, filepath: Optional[Path] = None):
    """Generates dual-panel plot showing SVI scores and ANN R-ratio trajectory over selection steps."""
    path = filepath or (OUTPUTS_FIGURES_DIR / "optimization_trajectory.png")
    logger.info(f"Generating optimization trajectory figure: {path}")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5), dpi=300)

    # Panel 1: SVI vs Step
    ax1.plot(df_traj_b["step"].values, df_traj_b["svi_score"].values, color="#2980b9", linewidth=2, label="Approach B (Count=100)")
    if not df_traj_a.empty:
        ax1.plot(df_traj_a["step"].values, df_traj_a["svi_score"].values, color="#e67e22", linestyle="--", label="Approach A (ANN>=0.85)")
    ax1.set_title("Selected Well SVI Score per Iteration", fontsize=11, fontweight="bold")
    ax1.set_xlabel("Selection Step", fontsize=9)
    ax1.set_ylabel("SVI Score", fontsize=9)
    ax1.grid(True, linestyle="--", alpha=0.5)
    ax1.legend()

    # Panel 2: ANN R-Ratio vs Step
    ax2.plot(df_traj_b["step"].values, df_traj_b["current_ann_r_ratio"].values, color="#27ae60", linewidth=2, label="Approach B (Count=100)")
    if not df_traj_a.empty:
        ax2.plot(df_traj_a["step"].values, df_traj_a["current_ann_r_ratio"].values, color="#8e44ad", linestyle="--", label="Approach A (ANN>=0.85)")
    ax2.axhline(0.85, color="red", linestyle=":", label="Target ANN Threshold (0.85)")
    ax2.set_title("Global Spatial ANN R-Ratio Trajectory", fontsize=11, fontweight="bold")
    ax2.set_xlabel("Selection Step", fontsize=9)
    ax2.set_ylabel("ANN R-Ratio (Dispersion)", fontsize=9)
    ax2.grid(True, linestyle="--", alpha=0.5)
    ax2.legend()

    plt.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)
    logger.info("Optimization trajectory figure saved.")


def plot_selected_wells_map(
    df_ghfdb: pd.DataFrame,
    df_kwdb_candidates: pd.DataFrame,
    df_sel_a: pd.DataFrame,
    df_sel_b: pd.DataFrame,
    filepath: Optional[Path] = None,
):
    """Generates dual-approach spatial scatter map highlighting common vs unique wells."""
    path = filepath or (OUTPUTS_FIGURES_DIR / "selected_wells_map.png")
    logger.info(f"Generating spatial map figure: {path}")

    set_a = set(df_sel_a["well_id"].astype(str))
    set_b = set(df_sel_b["well_id"].astype(str))

    common_ids = set_a.intersection(set_b)
    only_a_ids = set_a - set_b
    only_b_ids = set_b - set_a

    df_common = df_sel_a[df_sel_a["well_id"].astype(str).isin(common_ids)]
    df_only_a = df_sel_a[df_sel_a["well_id"].astype(str).isin(only_a_ids)]
    df_only_b = df_sel_b[df_sel_b["well_id"].astype(str).isin(only_b_ids)]

    fig, ax = plt.subplots(figsize=(9, 11), dpi=300)

    # Baseline GHFDB Wells
    ax.scatter(
        df_ghfdb["longitude"].values,
        df_ghfdb["latitude"].values,
        c="#bdc3c7",
        s=12,
        alpha=0.5,
        marker="o",
        label=f"Baseline GHFDB DE Wells (N={len(df_ghfdb)})",
    )

    # Unique to Approach A (Pure Spatial Distribution)
    ax.scatter(
        df_only_a["longitude"].values,
        df_only_a["latitude"].values,
        c="#e67e22",
        s=35,
        alpha=0.8,
        marker="^",
        edgecolor="black",
        linewidth=0.5,
        zorder=4,
        label=f"Unique to Approach A (N={len(df_only_a)})",
    )

    # Unique to Approach B (Quality Greedy)
    ax.scatter(
        df_only_b["longitude"].values,
        df_only_b["latitude"].values,
        c="#3498db",
        s=35,
        alpha=0.8,
        marker="s",
        edgecolor="black",
        linewidth=0.5,
        zorder=4,
        label=f"Unique to Approach B (N={len(df_only_b)})",
    )

    # Common Wells in Both Approaches
    ax.scatter(
        df_common["longitude"].values,
        df_common["latitude"].values,
        c="#2ecc71",
        s=65,
        alpha=0.9,
        marker="*",
        edgecolor="black",
        linewidth=0.8,
        zorder=5,
        label=f"Common to Both Approaches (N={len(df_common)})",
    )

    ax.set_title("Geothermal Well Selection: Approach A vs Approach B in Germany", fontsize=12, fontweight="bold")
    ax.set_xlabel("Longitude (°E)", fontsize=10)
    ax.set_ylabel("Latitude (°N)", fontsize=10)
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend(frameon=True, facecolor="white", loc="lower right", fontsize=8)

    plt.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)
    logger.info("Spatial map figure saved.")


def plot_statistical_breakdown(
    df_sel_a: pd.DataFrame,
    df_sel_b: pd.DataFrame,
    filepath: Optional[Path] = None,
):
    """Generates 4-panel publication statistical breakdown dashboard comparing Approach A and B."""
    path = filepath or (OUTPUTS_FIGURES_DIR / "statistical_breakdown_charts.png")
    logger.info(f"Generating statistical breakdown dashboard figure: {path}")

    fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(13, 10), dpi=300)

    # Panel 1: Well Count & Overlap Breakdown Bar Chart
    set_a = set(df_sel_a["well_id"].astype(str))
    set_b = set(df_sel_b["well_id"].astype(str))
    common_cnt = len(set_a.intersection(set_b))
    only_a_cnt = len(set_a - set_b)
    only_b_cnt = len(set_b - set_a)

    categories = ["Common in Both", "Unique Approach A", "Unique Approach B"]
    counts = [common_cnt, only_a_cnt, only_b_cnt]
    colors = ["#2ecc71", "#e67e22", "#3498db"]

    bars = ax1.bar(categories, counts, color=colors, edgecolor="black", width=0.55)
    for bar in bars:
        height = bar.get_height()
        ax1.annotate(f"{height}", xy=(bar.get_x() + bar.get_width() / 2, height),
                    xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontweight="bold")

    ax1.set_title("A) Selection Overlap & Uniqueness", fontsize=11, fontweight="bold")
    ax1.set_ylabel("Well Count", fontsize=9)
    ax1.set_ylim(0, max(counts) * 1.15)
    ax1.grid(True, axis="y", linestyle="--", alpha=0.5)

    # Panel 2: Average SVI Component Sub-scores Grouped Bar Chart
    sub_cols = ["norm_depth", "norm_gewicht", "norm_temp_count", "geo_log_score", "dig_log_score"]
    sub_labels = ["Depth", "Method", "Temp Count", "Geo Log", "Dig Log"]
    
    means_a = [df_sel_a[col].mean() for col in sub_cols]
    means_b = [df_sel_b[col].mean() for col in sub_cols]

    x = np.arange(len(sub_labels))
    width = 0.35

    ax2.bar(x - width/2, means_a, width, label=f"Approach A ({len(df_sel_a)})", color="#e67e22", edgecolor="black")
    ax2.bar(x + width/2, means_b, width, label=f"Approach B ({len(df_sel_b)})", color="#3498db", edgecolor="black")

    ax2.set_title("B) Mean SVI Sub-score Components", fontsize=11, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(sub_labels, fontsize=9)
    ax2.set_ylabel("Normalized Sub-score (0-1)", fontsize=9)
    ax2.set_ylim(0, 1.15)
    ax2.grid(True, axis="y", linestyle="--", alpha=0.5)
    ax2.legend()

    # Panel 3: Borehole Depth Distribution Boxplots
    depth_data = [df_sel_a["depth_m"].values, df_sel_b["depth_m"].values]
    bp = ax3.boxplot(depth_data, patch_artist=True, labels=[f"Approach A ({len(df_sel_a)})", f"Approach B ({len(df_sel_b)})"])
    
    bp["boxes"][0].set_facecolor("#e67e22")
    bp["boxes"][1].set_facecolor("#3498db")
    for box in bp["boxes"]:
        box.set_alpha(0.7)

    ax3.set_title("C) Borehole Depth Distribution (m)", fontsize=11, fontweight="bold")
    ax3.set_ylabel("Depth (meters)", fontsize=9)
    ax3.grid(True, axis="y", linestyle="--", alpha=0.5)

    # Panel 4: Quality Method Weight (1.0 vs 0.9 vs 0.5 vs 0.2) Percentage Breakdown
    w_a = [(df_sel_a["weight_factor"].round(1) == w).mean() * 100 for w in [1.0, 0.9, 0.5, 0.2]]
    w_b = [(df_sel_b["weight_factor"].round(1) == w).mean() * 100 for w in [1.0, 0.9, 0.5, 0.2]]

    x_w = np.arange(4)
    w_labels = ["High (1.0)", "Interm. (0.9)", "Mod.-Low (0.5)", "Low (0.2)"]

    ax4.bar(x_w - width/2, w_a, width, label=f"Approach A ({len(df_sel_a)})", color="#e67e22", edgecolor="black")
    ax4.bar(x_w + width/2, w_b, width, label=f"Approach B ({len(df_sel_b)})", color="#3498db", edgecolor="black")

    ax4.set_title("D) Methodological Quality (GEWICHT_DEF) Ratio", fontsize=11, fontweight="bold")
    ax4.set_xticks(x_w)
    ax4.set_xticklabels(w_labels, fontsize=9)
    ax4.set_ylabel("Percentage (%)", fontsize=9)
    ax4.set_ylim(0, 115)
    ax4.grid(True, axis="y", linestyle="--", alpha=0.5)
    ax4.legend()

    plt.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)
    logger.info("Statistical breakdown dashboard figure saved.")
