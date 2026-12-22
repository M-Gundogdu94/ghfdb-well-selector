"""
optimizer.py - Dual-Approach Spatial Optimization Engine
=========================================================
Implements two distinct spatial optimization paradigms:
1. Approach A (Spatial-Distribution Driven): Farthest-Point Sampling (Max-Min Distance Selection)
   to maximize geographical gap filling across Germany (SVI >= 0.70, Min Distance = 25 km).
2. Approach B (Quality/Value Driven): SVI-Ranked Greedy Selection under 10 km buffer constraint
   (Target Count = 100 Wells).
"""

import logging
from typing import List, Dict, Tuple, Any, Optional
import numpy as np
import pandas as pd
from scipy.spatial import KDTree

from src.config import (
    APPROACH_A_MIN_DISTANCE_M,
    APPROACH_A_MIN_SVI,
    APPROACH_B_MIN_DISTANCE_M,
    TARGET_COUNT,
    ANN_THRESHOLD,
)

logger = logging.getLogger(__name__)


def compute_ann_r_ratio(coords: np.ndarray, area_m2: Optional[float] = None) -> float:
    """
    Computes Clark & Evans (1954) Average Nearest Neighbor (ANN) R-ratio.
    """
    n = len(coords)
    if n < 2:
        return 0.0

    tree = KDTree(coords)
    distances, _ = tree.query(coords, k=2)
    d_obs = np.mean(distances[:, 1])

    if area_m2 is None or area_m2 <= 0:
        min_x, min_y = coords.min(axis=0)
        max_x, max_y = coords.max(axis=0)
        area_m2 = (max_x - min_x) * (max_y - min_y)

    density = n / area_m2
    d_exp = 0.5 / np.sqrt(density)

    if d_exp == 0:
        return 0.0

    return float(d_obs / d_exp)


def compute_study_area(df_ghfdb: pd.DataFrame, df_kwdb: pd.DataFrame) -> float:
    """Computes total study area in m^2 based on combined dataset bounding box."""
    all_x = np.concatenate([df_ghfdb["x_utm"].values, df_kwdb["x_utm"].values])
    all_y = np.concatenate([df_ghfdb["y_utm"].values, df_kwdb["y_utm"].values])
    
    width = all_x.max() - all_x.min()
    height = all_y.max() - all_y.min()
    return float(width * height)


def farthest_point_sampling(
    df_ghfdb: pd.DataFrame,
    df_kwdb_candidates: pd.DataFrame,
    min_distance_m: float = APPROACH_A_MIN_DISTANCE_M,
    min_svi_score: float = APPROACH_A_MIN_SVI,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Approach A: Pure Spatial Distribution Driven Optimization (Farthest-Point Sampling).

    Algorithm (Max-Min Distance Selection):
    1. Filter candidates by min_svi_score (e.g. SVI >= 0.70).
    2. At each iteration, find the candidate well that MAXIMIZES the minimum distance
       to all currently active wells (baseline GHFDB + previously selected wells).
    3. If the maximum distance to any candidate falls below min_distance_m (e.g. 25 km), terminate.
    """
    logger.info(
        f"Starting Approach A (Pure Spatial Gap Filling / Farthest-Point Sampling) | "
        f"Min SVI >= {min_svi_score:.2f} | Min Distance Buffer: {min_distance_m/1000:.1f} km"
    )

    area_m2 = compute_study_area(df_ghfdb, df_kwdb_candidates)
    active_coords = list(zip(df_ghfdb["x_utm"].values, df_ghfdb["y_utm"].values))

    # Filter candidate pool by SVI score threshold
    candidates = df_kwdb_candidates[df_kwdb_candidates["svi_score"] >= min_svi_score].copy()
    logger.info(f"Retained {len(candidates)} candidate wells with SVI >= {min_svi_score:.2f}")

    cand_coords = list(zip(candidates["x_utm"].values, candidates["y_utm"].values))
    cand_indices = candidates.index.tolist()

    selected_df_indices = []
    trajectory = []
    current_coords = list(active_coords)

    step = 0
    current_ann = compute_ann_r_ratio(np.array(current_coords), area_m2)

    while len(cand_coords) > 0:
        tree = KDTree(current_coords)
        # Query minimum distance for each remaining candidate to the active set
        dists, _ = tree.query(cand_coords, k=1)

        # Max-min selection: pick candidate in the largest spatial gap
        max_idx = int(np.argmax(dists))
        max_dist = float(dists[max_idx])

        if max_dist < min_distance_m:
            logger.info(
                f"Termination condition reached: Maximum distance ({max_dist/1000:.1f} km) "
                f"is less than buffer threshold ({min_distance_m/1000:.1f} km)."
            )
            break

        # Select candidate
        orig_idx = cand_indices[max_idx]
        selected_row = candidates.loc[orig_idx]
        selected_df_indices.append(orig_idx)

        selected_pt = cand_coords[max_idx]
        current_coords.append(selected_pt)

        # Remove selected candidate from candidate arrays
        cand_coords.pop(max_idx)
        cand_indices.pop(max_idx)

        step += 1
        current_ann = compute_ann_r_ratio(np.array(current_coords), area_m2)

        trajectory.append({
            "step": step,
            "well_id": selected_row["well_id"],
            "well_name": selected_row["well_name"],
            "svi_score": selected_row["svi_score"],
            "depth_m": selected_row["depth_m"],
            "min_dist_to_nearest_well_m": max_dist,
            "current_ann_r_ratio": current_ann,
            "total_selected_count": step,
        })

    df_selected = candidates.loc[selected_df_indices].copy()
    df_selected["selection_step"] = range(1, len(df_selected) + 1)
    df_trajectory = pd.DataFrame(trajectory)

    logger.info(
        f"Approach A complete: Selected {len(df_selected)} wells filling spatial gaps "
        f"at >= {min_distance_m/1000:.1f} km distance. Final ANN R-ratio: {current_ann:.4f}"
    )

    return df_selected, df_trajectory


def quality_greedy_selection(
    df_ghfdb: pd.DataFrame,
    df_kwdb_candidates: pd.DataFrame,
    min_distance_m: float = APPROACH_B_MIN_DISTANCE_M,
    target_count: int = TARGET_COUNT,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Approach B: Quality/Value Driven Optimization (SVI Rank-Ordered Selection).

    Algorithm:
    1. Sort candidates strictly by SVI score in descending order.
    2. Intersect with active point tree; pick candidate if distance >= min_distance_m (10 km).
    3. Stop when exactly target_count (100) wells are selected.
    """
    logger.info(
        f"Starting Approach B (Quality / Value Driven Greedy Selection) | "
        f"Target Count: {target_count} wells | Min Distance Buffer: {min_distance_m/1000:.1f} km"
    )

    area_m2 = compute_study_area(df_ghfdb, df_kwdb_candidates)
    active_coords = list(zip(df_ghfdb["x_utm"].values, df_ghfdb["y_utm"].values))

    # Sort KWDB candidates by SVI score descending
    candidates = df_kwdb_candidates.sort_values(by="svi_score", ascending=False).copy()

    # Pre-filter candidates within min_distance_m of baseline GHFDB wells
    ghfdb_tree = KDTree(active_coords)
    candidate_coords = list(zip(candidates["x_utm"].values, candidates["y_utm"].values))
    
    close_to_ghfdb = ghfdb_tree.query_ball_point(candidate_coords, r=min_distance_m)
    valid_mask = [len(matches) == 0 for matches in close_to_ghfdb]
    candidates_eligible = candidates[valid_mask].copy()

    active_tree = KDTree(active_coords)
    selected_indices = []
    trajectory = []

    current_ann = compute_ann_r_ratio(np.array(active_coords), area_m2)
    step = 0

    for idx, row in candidates_eligible.iterrows():
        if len(selected_indices) >= target_count:
            logger.info(f"Target count of {target_count} wells reached for Approach B.")
            break

        cand_coord = [row["x_utm"], row["y_utm"]]
        dists, _ = active_tree.query(cand_coord, k=1)

        if dists >= min_distance_m:
            selected_indices.append(idx)
            active_coords.append((row["x_utm"], row["y_utm"]))
            active_tree = KDTree(active_coords)
            current_ann = compute_ann_r_ratio(np.array(active_coords), area_m2)
            step += 1

            trajectory.append({
                "step": step,
                "well_id": row["well_id"],
                "well_name": row["well_name"],
                "svi_score": row["svi_score"],
                "depth_m": row["depth_m"],
                "min_dist_to_nearest_well_m": float(dists),
                "current_ann_r_ratio": current_ann,
                "total_selected_count": step,
            })

    df_selected = candidates_eligible.loc[selected_indices].copy()
    df_selected["selection_step"] = range(1, len(df_selected) + 1)
    df_trajectory = pd.DataFrame(trajectory)

    logger.info(
        f"Approach B complete: Selected {len(df_selected)} top-SVI wells. "
        f"Final ANN R-ratio: {current_ann:.4f}"
    )

    return df_selected, df_trajectory


def run_both_approaches(
    df_ghfdb: pd.DataFrame,
    df_kwdb_candidates: pd.DataFrame,
    min_dist_a: float = APPROACH_A_MIN_DISTANCE_M,
    min_svi_a: float = APPROACH_A_MIN_SVI,
    min_dist_b: float = APPROACH_B_MIN_DISTANCE_M,
    target_count_b: int = TARGET_COUNT,
) -> Dict[str, Any]:
    """
    Executes both Approach A and Approach B and returns a comparison dictionary.
    """
    df_sel_a, df_traj_a = farthest_point_sampling(
        df_ghfdb,
        df_kwdb_candidates,
        min_distance_m=min_dist_a,
        min_svi_score=min_svi_a,
    )
    df_sel_b, df_traj_b = quality_greedy_selection(
        df_ghfdb,
        df_kwdb_candidates,
        min_distance_m=min_dist_b,
        target_count=target_count_b,
    )

    return {
        "approach_a": {"selected": df_sel_a, "trajectory": df_traj_a},
        "approach_b": {"selected": df_sel_b, "trajectory": df_traj_b},
    }
