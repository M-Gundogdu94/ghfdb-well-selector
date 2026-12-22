#!/usr/bin/env python3
"""
verify_synthetic.py - Self-Contained Synthetic Verification Script
===================================================================
Verifies the core SVI scoring (graduated GEWICHT_DEF), UTM 32N projection,
10 km KDTree exclusion buffer, and Approach A / B pool-equivalence logic
on a synthetic 40-well fixture without requiring access-restricted KWDB data.
"""
import math
import numpy as np
from pyproj import Transformer
from scipy.spatial import KDTree

GEWICHT_MAP = {0.2: 0.20, 0.5: 0.40, 0.9: 0.75, 1.0: 1.00}
GEWICHT_DEFAULT = 0.20


def normalize_depth(d: float) -> float:
    if d <= 0:
        return 0.0
    if d < 400.0:
        return 0.40 * (d / 400.0)
    if d >= 5000.0:
        return 1.00
    return 0.40 + 0.60 * ((d - 400.0) / 4600.0)


def normalize_temp_count(n: int) -> float:
    if n <= 0:
        return 0.0
    return float(math.log1p(min(n, 10)) / math.log1p(10))


def compute_svi(depth_m: float, weight: float, temp_count: int, geo_log: bool, dig_log: bool) -> float:
    return (
        0.35 * normalize_depth(depth_m)
        + 0.25 * GEWICHT_MAP.get(round(weight, 1), GEWICHT_DEFAULT)
        + 0.20 * normalize_temp_count(temp_count)
        + 0.12 * float(geo_log)
        + 0.08 * float(dig_log)
    )


def main() -> None:
    rng = np.random.default_rng(2026)
    tf = Transformer.from_crs("EPSG:4326", "EPSG:25832", always_xy=True)

    # Synthetic 10 baseline GHFDB sites + 40 candidate KWDB wells in Germany
    base_lon = rng.uniform(7.0, 13.5, 10)
    base_lat = rng.uniform(48.0, 54.0, 10)
    bx, by = tf.transform(base_lon, base_lat)
    base_xy = np.column_stack([bx, by])

    cand_lon = rng.uniform(6.5, 14.0, 40)
    cand_lat = rng.uniform(47.8, 54.2, 40)
    cx, cy = tf.transform(cand_lon, cand_lat)
    cands = []
    for i in range(40):
        depth = float(rng.uniform(300.0, 5500.0))
        weight = float(rng.choice([0.2, 0.5, 0.9, 1.0], p=[0.2, 0.2, 0.25, 0.35]))
        tc = int(rng.integers(1, 15))
        gl = bool(rng.random() < 0.6)
        dl = bool(rng.random() < 0.7)
        svi = compute_svi(depth, weight, tc, gl, dl)
        cands.append({"id": f"SYN_{i:03d}", "x": cx[i], "y": cy[i], "svi": svi})

    # Verify graduated scoring bounds
    assert abs(compute_svi(5500.0, 1.0, 12, True, True) - 1.0) < 1e-9
    assert abs(compute_svi(400.0, 0.2, 1, False, False) - (0.35 * 0.40 + 0.25 * 0.20 + 0.20 * normalize_temp_count(1))) < 1e-9

    # Shared feasible intersection (SVI >= 0.70 and >= 10 km from baseline)
    base_tree = KDTree(base_xy)
    shared = [c for c in cands if c["svi"] >= 0.70 and base_tree.query([c["x"], c["y"]], k=1)[0] >= 10000.0]

    # Run Approach B on all >=10 km candidates vs shared feasible intersection (K=5)
    def greedy(pool, k=5):
        act = list(map(tuple, base_xy))
        sel = []
        for c in sorted(pool, key=lambda r: r["svi"], reverse=True):
            if len(sel) >= k:
                break
            if KDTree(act).query([c["x"], c["y"]], k=1)[0] >= 10000.0:
                sel.append(c["id"])
                act.append((c["x"], c["y"]))
        return sel

    all_ge10 = [c for c in cands if base_tree.query([c["x"], c["y"]], k=1)[0] >= 10000.0]
    sel_all = greedy(all_ge10, k=5)
    sel_shared = greedy(shared, k=5)
    assert sel_all == sel_shared, f"Pool equivalence failed: {sel_all} != {sel_shared}"
    print(f"Synthetic verification PASSED: {len(shared)} shared feasible candidates, Approach B exact match ({sel_shared}).")


if __name__ == "__main__":
    main()
