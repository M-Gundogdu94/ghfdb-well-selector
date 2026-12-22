"""
evaluator.py - Spatial & Quality Evaluation Engine
===================================================
Calculates spatial coverage gains, ANN R-ratio improvements, SVI score statistics,
and generates side-by-side comparison tables between Approach A and Approach B.
"""

import logging
from typing import Dict, Any, Tuple
import numpy as np
import pandas as pd

from src.config import HEX_CELL_SIZE_M
from src.optimizer import compute_ann_r_ratio, compute_study_area

logger = logging.getLogger(__name__)


def compute_grid_coverage(
    df_points: pd.DataFrame,
    grid_size_m: float = HEX_CELL_SIZE_M,
    bounds: Tuple[float, float, float, float] = None,
) -> Tuple[int, float, set]:
    """
    Computes spatial grid coverage (% of grid cells containing at least 1 well).

    Parameters
    ----------
    df_points : pd.DataFrame
        DataFrame with 'x_utm' and 'y_utm'.
    grid_size_m : float
        Grid cell size in meters (e.g., 20,000 m = 20 km).
    bounds : Tuple[float, float, float, float], optional
        (min_x, max_x, min_y, max_y) bounding box.

    Returns
    -------
    Tuple[int, float, set]
        - occupied_cells_count
        - coverage_percentage (if bounds supplied)
        - occupied_cell_indices (set of cell coordinate tuples)
    """
    if df_points.empty:
        return 0, 0.0, set()

    x = df_points["x_utm"].values
    y = df_points["y_utm"].values

    if bounds is None:
        min_x, max_x = x.min(), x.max()
        min_y, max_y = y.min(), y.max()
    else:
        min_x, max_x, min_y, max_y = bounds

    # Index cells
    col_idx = np.floor((x - min_x) / grid_size_m).astype(int)
    row_idx = np.floor((y - min_y) / grid_size_m).astype(int)

    cell_set = set(zip(col_idx, row_idx))

    total_cols = int(np.ceil((max_x - min_x) / grid_size_m))
    total_rows = int(np.ceil((max_y - min_y) / grid_size_m))
    total_possible_cells = max(1, total_cols * total_rows)

    occupied_count = len(cell_set)
    coverage_pct = (occupied_count / total_possible_cells) * 100.0

    return occupied_count, coverage_pct, cell_set


def evaluate_augmentation(
    df_ghfdb: pd.DataFrame,
    df_selected: pd.DataFrame,
    grid_size_m: float = HEX_CELL_SIZE_M,
) -> Dict[str, Any]:
    """
    Evaluates dataset metrics before and after augmentation with selected wells.

    Parameters
    ----------
    df_ghfdb : pd.DataFrame
        Baseline GHFDB wells.
    df_selected : pd.DataFrame
        Selected KWDB wells.
    grid_size_m : float
        Grid cell size for coverage calculation.

    Returns
    -------
    Dict[str, Any]
        Dictionary of baseline, augmented, and delta metrics.
    """
    area_m2 = compute_study_area(df_ghfdb, df_selected)

    # Coordinates arrays
    ghfdb_coords = df_ghfdb[["x_utm", "y_utm"]].values
    combined_df = pd.concat([df_ghfdb, df_selected], ignore_index=True)
    combined_coords = combined_df[["x_utm", "y_utm"]].values

    # Bounding box for consistent grid coverage comparison
    all_x = combined_df["x_utm"].values
    all_y = combined_df["y_utm"].values
    bounds = (all_x.min(), all_x.max(), all_y.min(), all_y.max())

    # ANN R-Ratios
    ann_baseline = compute_ann_r_ratio(ghfdb_coords, area_m2)
    ann_augmented = compute_ann_r_ratio(combined_coords, area_m2)

    # Grid Coverage
    cells_base, cov_pct_base, set_base = compute_grid_coverage(df_ghfdb, grid_size_m, bounds)
    cells_aug, cov_pct_aug, set_aug = compute_grid_coverage(combined_df, grid_size_m, bounds)
    new_cells_gained = len(set_aug - set_base)

    # Depth Statistics
    depth_base_mean = float(df_ghfdb["depth_m"].mean()) if "depth_m" in df_ghfdb else np.nan
    depth_selected_mean = float(df_selected["depth_m"].mean()) if "depth_m" in df_selected else np.nan

    # SVI Statistics
    svi_mean = float(df_selected["svi_score"].mean()) if "svi_score" in df_selected else np.nan
    svi_min = float(df_selected["svi_score"].min()) if "svi_score" in df_selected else np.nan
    svi_max = float(df_selected["svi_score"].max()) if "svi_score" in df_selected else np.nan

    return {
        "selected_count": len(df_selected),
        "ann_baseline": ann_baseline,
        "ann_augmented": ann_augmented,
        "ann_delta": ann_augmented - ann_baseline,
        "grid_cells_baseline": cells_base,
        "grid_cells_augmented": cells_aug,
        "new_cells_gained": new_cells_gained,
        "grid_coverage_pct_baseline": cov_pct_base,
        "grid_coverage_pct_augmented": cov_pct_aug,
        "grid_coverage_pct_delta": cov_pct_aug - cov_pct_base,
        "selected_svi_mean": svi_mean,
        "selected_svi_min": svi_min,
        "selected_svi_max": svi_max,
        "selected_depth_mean_m": depth_selected_mean,
    }


def compare_approaches(
    df_ghfdb: pd.DataFrame,
    df_sel_a: pd.DataFrame,
    df_sel_b: pd.DataFrame,
    grid_size_m: float = HEX_CELL_SIZE_M,
) -> pd.DataFrame:
    """
    Generates a formal side-by-side comparison DataFrame between Approach A and Approach B.
    """
    eval_a = evaluate_augmentation(df_ghfdb, df_sel_a, grid_size_m)
    eval_b = evaluate_augmentation(df_ghfdb, df_sel_b, grid_size_m)

    # Overlap metrics
    set_a = set(df_sel_a["well_id"].astype(str))
    set_b = set(df_sel_b["well_id"].astype(str))
    common_count = len(set_a.intersection(set_b))
    only_a_count = len(set_a - set_b)
    only_b_count = len(set_b - set_a)

    comparison_data = [
        {"Metric": "Optimization Paradigm", "Approach A (Pure Spatial Distribution)": "Max-Min Farthest Point Sampling", "Approach B (Quality Value First)": "SVI-Ranked Greedy Selection"},
        {"Metric": "Selection Constraints", "Approach A (Pure Spatial Distribution)": "SVI >= 0.70, Min Dist = 10 km", "Approach B (Quality Value First)": "Min Dist = 10 km, Count = 100 Wells"},
        {"Metric": "Selected KWDB Wells Count", "Approach A (Pure Spatial Distribution)": f"{eval_a['selected_count']}", "Approach B (Quality Value First)": f"{eval_b['selected_count']}"},
        {"Metric": "Common Wells in Both Approaches", "Approach A (Pure Spatial Distribution)": f"{common_count}", "Approach B (Quality Value First)": f"{common_count}"},
        {"Metric": "Unique Wells to Approach", "Approach A (Pure Spatial Distribution)": f"{only_a_count}", "Approach B (Quality Value First)": f"{only_b_count}"},
        {"Metric": "Mean SVI Score of Selected Wells", "Approach A (Pure Spatial Distribution)": f"{eval_a['selected_svi_mean']:.3f}", "Approach B (Quality Value First)": f"{eval_b['selected_svi_mean']:.3f}"},
        {"Metric": "Median SVI Score", "Approach A (Pure Spatial Distribution)": f"{df_sel_a['svi_score'].median():.3f}", "Approach B (Quality Value First)": f"{df_sel_b['svi_score'].median():.3f}"},
        {"Metric": "Min SVI Score", "Approach A (Pure Spatial Distribution)": f"{eval_a['selected_svi_min']:.3f}", "Approach B (Quality Value First)": f"{eval_b['selected_svi_min']:.3f}"},
        {"Metric": "Max SVI Score", "Approach A (Pure Spatial Distribution)": f"{eval_a['selected_svi_max']:.3f}", "Approach B (Quality Value First)": f"{eval_b['selected_svi_max']:.3f}"},
        {"Metric": "Mean Depth (m)", "Approach A (Pure Spatial Distribution)": f"{eval_a['selected_depth_mean_m']:.1f}", "Approach B (Quality Value First)": f"{eval_b['selected_depth_mean_m']:.1f}"},
        {"Metric": "Median Depth (m)", "Approach A (Pure Spatial Distribution)": f"{df_sel_a['depth_m'].median():.1f}", "Approach B (Quality Value First)": f"{df_sel_b['depth_m'].median():.1f}"},
        {"Metric": "Deep Wells Ratio (> 4000m)", "Approach A (Pure Spatial Distribution)": f"{(df_sel_a['depth_m'] >= 4000).mean()*100:.1f}%", "Approach B (Quality Value First)": f"{(df_sel_b['depth_m'] >= 4000).mean()*100:.1f}%"},
        {"Metric": "High Weight Method (1.0) Ratio", "Approach A (Pure Spatial Distribution)": f"{(df_sel_a['weight_factor'] == 1.0).mean()*100:.1f}%", "Approach B (Quality Value First)": f"{(df_sel_b['weight_factor'] == 1.0).mean()*100:.1f}%"},
        {"Metric": "Digital Log Availability Ratio", "Approach A (Pure Spatial Distribution)": f"{df_sel_a['dig_log'].mean()*100:.1f}%", "Approach B (Quality Value First)": f"{df_sel_b['dig_log'].mean()*100:.1f}%"},
        {"Metric": "Geology Log Availability Ratio", "Approach A (Pure Spatial Distribution)": f"{df_sel_a['geo_log'].mean()*100:.1f}%", "Approach B (Quality Value First)": f"{df_sel_b['geo_log'].mean()*100:.1f}%"},
        {"Metric": "Baseline ANN R-Ratio (GHFDB)", "Approach A (Pure Spatial Distribution)": f"{eval_a['ann_baseline']:.4f}", "Approach B (Quality Value First)": f"{eval_b['ann_baseline']:.4f}"},
        {"Metric": "Augmented ANN R-Ratio", "Approach A (Pure Spatial Distribution)": f"{eval_a['ann_augmented']:.4f}", "Approach B (Quality Value First)": f"{eval_b['ann_augmented']:.4f}"},
        {"Metric": "ANN R-Ratio Delta", "Approach A (Pure Spatial Distribution)": f"+{eval_a['ann_delta']:.4f}", "Approach B (Quality Value First)": f"+{eval_b['ann_delta']:.4f}"},
        {"Metric": "Grid Cells Occupied (20 km)", "Approach A (Pure Spatial Distribution)": f"{eval_a['grid_cells_baseline']} -> {eval_a['grid_cells_augmented']}", "Approach B (Quality Value First)": f"{eval_b['grid_cells_baseline']} -> {eval_b['grid_cells_augmented']}"},
        {"Metric": "Newly Covered Grid Cells", "Approach A (Pure Spatial Distribution)": f"{eval_a['new_cells_gained']}", "Approach B (Quality Value First)": f"{eval_b['new_cells_gained']}"},
    ]

    df_comp = pd.DataFrame(comparison_data)
    return df_comp
