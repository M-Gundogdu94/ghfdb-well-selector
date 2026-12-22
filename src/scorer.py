"""
scorer.py - Scientific Value Index (SVI) & Quality Score Engine
================================================================
Computes SVI scores for KWDB wells and Quality scores for baseline GHFDB wells.
"""

import logging
import numpy as np
import pandas as pd

from src.config import (
    W_DEPTH,
    W_GEWICHT,
    W_TEMP_COUNT,
    W_GEO_LOG,
    W_DIG_LOG,
    DEPTH_MIN_M,
    DEPTH_MAX_M,
    TEMP_COUNT_CAP,
    GEWICHT_MAP,
    GEWICHT_DEFAULT,
    U_SCORE_MAP,
    U_SCORE_DEFAULT,
    M_SCORE_MAP,
    M_SCORE_DEFAULT,
    W_U_SCORE,
    W_M_SCORE,
)

logger = logging.getLogger(__name__)


def normalize_depth(depth_m: float) -> float:
    """
    Normalizes borehole depth (m) to [0.0, 1.0] score.

    Mapping:
    - depth < DEPTH_MIN_M (400m): Proportional scale 0.0 to 0.40
    - depth >= DEPTH_MIN_M and <= DEPTH_MAX_M (5000m): Linear interpolation 0.40 to 1.00
    - depth > DEPTH_MAX_M: Capped at 1.00
    """
    if pd.isna(depth_m) or depth_m <= 0:
        return 0.0
    if depth_m < DEPTH_MIN_M:
        return float(0.40 * (depth_m / DEPTH_MIN_M))
    if depth_m >= DEPTH_MAX_M:
        return 1.00
    
    # Linear scale between 400m (0.40) and 5000m (1.00)
    fraction = (depth_m - DEPTH_MIN_M) / (DEPTH_MAX_M - DEPTH_MIN_M)
    return float(0.40 + 0.60 * fraction)


def normalize_temp_count(temp_count: int) -> float:
    """
    Normalizes temperature measurement count using log-scaling capped at TEMP_COUNT_CAP.
    """
    if pd.isna(temp_count) or temp_count <= 0:
        return 0.0
    count_clamped = min(int(temp_count), TEMP_COUNT_CAP)
    # Logarithmic scaling so multiple measurements yield diminishing returns up to 10
    score = np.log1p(count_clamped) / np.log1p(TEMP_COUNT_CAP)
    return float(score)


def map_gewicht_factor(weight: float) -> float:
    """Maps empirical GEWICHT_DEF factor (0.2, 0.5, 0.9, 1.0) to numeric score [0.20, 1.00]."""
    if pd.isna(weight):
        return GEWICHT_DEFAULT
    # Round to 1 decimal to handle floating point imprecision
    weight_rounded = round(float(weight), 1)
    return GEWICHT_MAP.get(weight_rounded, GEWICHT_DEFAULT)


def compute_kwdb_svi(df_kwdb_wells: pd.DataFrame) -> pd.DataFrame:
    """
    Computes Scientific Value Index (SVI) for all aggregated KWDB wells.

    SVI = 0.35 * norm_depth + 0.25 * norm_gewicht + 0.20 * norm_temp_count + 0.12 * geo_log + 0.08 * dig_log

    Parameters
    ----------
    df_kwdb_wells : pd.DataFrame
        Aggregated KWDB wells DataFrame.

    Returns
    -------
    pd.DataFrame
        DataFrame with individual score components and final 'svi_score'.
    """
    logger.info(f"Computing SVI scores for {len(df_kwdb_wells)} KWDB wells...")
    df = df_kwdb_wells.copy()

    # Calculate sub-scores
    df["norm_depth"] = df["depth_m"].apply(normalize_depth)
    df["norm_gewicht"] = df["weight_factor"].apply(map_gewicht_factor)
    df["norm_temp_count"] = df["temp_count"].apply(normalize_temp_count)
    df["geo_log_score"] = df["geo_log"].astype(float)
    df["dig_log_score"] = df["dig_log"].astype(float)

    # Calculate weighted SVI score
    df["svi_score"] = (
        W_DEPTH * df["norm_depth"]
        + W_GEWICHT * df["norm_gewicht"]
        + W_TEMP_COUNT * df["norm_temp_count"]
        + W_GEO_LOG * df["geo_log_score"]
        + W_DIG_LOG * df["dig_log_score"]
    )

    logger.info(
        f"SVI computed. Min: {df['svi_score'].min():.3f}, "
        f"Mean: {df['svi_score'].mean():.3f}, Max: {df['svi_score'].max():.3f}"
    )

    return df


def parse_u_score(u_raw: str) -> float:
    """Maps raw U-score code (U1..U4, Ux) to numeric quality score."""
    if pd.isna(u_raw):
        return U_SCORE_DEFAULT
    u_clean = str(u_raw).strip()
    return U_SCORE_MAP.get(u_clean, U_SCORE_DEFAULT)


def parse_m_score(m_raw: str) -> float:
    """Maps raw M-score code (M1..M4, Mx, M3x, M4x) to numeric quality score."""
    if pd.isna(m_raw):
        return M_SCORE_DEFAULT
    m_clean = str(m_raw).strip()
    return M_SCORE_MAP.get(m_clean, M_SCORE_DEFAULT)


def compute_ghfdb_quality(df_ghfdb: pd.DataFrame) -> pd.DataFrame:
    """
    Computes quality scores for existing baseline GHFDB wells in Germany.

    Quality = 0.50 * U_score + 0.50 * M_score

    Parameters
    ----------
    df_ghfdb : pd.DataFrame
        Cleaned GHFDB DataFrame.

    Returns
    -------
    pd.DataFrame
        DataFrame with 'u_score_num', 'm_score_num', and 'ghfdb_quality'.
    """
    logger.info(f"Computing Quality scores for {len(df_ghfdb)} GHFDB wells...")
    df = df_ghfdb.copy()

    df["u_score_num"] = df["u_score_raw"].apply(parse_u_score)
    df["m_score_num"] = df["m_score_raw"].apply(parse_m_score)

    df["ghfdb_quality"] = (
        W_U_SCORE * df["u_score_num"] + W_M_SCORE * df["m_score_num"]
    )

    logger.info(
        f"GHFDB Quality computed. Mean: {df['ghfdb_quality'].mean():.3f}, "
        f"Max: {df['ghfdb_quality'].max():.3f}"
    )

    return df
