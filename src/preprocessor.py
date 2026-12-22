"""
preprocessor.py - Data Preprocessing, Aggregation, and Coordinate Transformation
================================================================================
Converts row-level KWDB measurements to unique well-level features and projects
all spatial data to UTM Zone 32N (EPSG:25832).
"""

import logging
from typing import Tuple
import numpy as np
import pandas as pd
from pyproj import Transformer

from src.config import CRS_LATLON, CRS_UTM_GERMANY

logger = logging.getLogger(__name__)

# Initialize pyproj transformer for fast coordinate conversion
transformer_to_utm = Transformer.from_crs(CRS_LATLON, CRS_UTM_GERMANY, always_xy=True)


def project_to_utm(df: pd.DataFrame, lon_col: str = "longitude", lat_col: str = "latitude") -> pd.DataFrame:
    """
    Transforms WGS84 geographic coordinates (lon, lat) to UTM Zone 32N (x_utm, y_utm).

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame with geographic coordinate columns.
    lon_col : str
        Column name for longitude.
    lat_col : str
        Column name for latitude.

    Returns
    -------
    pd.DataFrame
        DataFrame with added 'x_utm' and 'y_utm' columns in meters.
    """
    df = df.copy()
    lons = df[lon_col].values
    lats = df[lat_col].values

    # pyproj transformer accepts (lon, lat) when always_xy=True
    x_utm, y_utm = transformer_to_utm.transform(lons, lats)
    df["x_utm"] = x_utm
    df["y_utm"] = y_utm

    return df


def parse_boolean_log(series: pd.Series) -> bool:
    """Helper to convert log status (TRUE/FALSE, text, numbers) to clean boolean."""
    if series.empty:
        return False
    # Check if any value is True, 1, or string "true" / "1"
    for val in series.dropna():
        if isinstance(val, bool) and val:
            return True
        if isinstance(val, (int, float)) and val > 0:
            return True
        if isinstance(val, str) and val.strip().lower() in ("true", "1", "ja", "yes", "x"):
            return True
    return False


def group_kwdb_wells(df_kwdb: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregates multi-row KWDB temperature measurements (32,817 rows)
    into unique well records (approx. 4,185 wells).

    Aggregation Rules per well_id:
    - longitude, latitude, well_name, project_name: First valid value
    - depth_m: Maximum borehole depth reported
    - weight_factor: Maximum quality weight factor (1.0 > 0.9 > 0.5 > 0.2)
    - temp_count: Total count of temperature measurements
    - max_temp_c: Maximum measured temperature (°C)
    - geo_log: True if Schichtenverzeichnis is present for any measurement row
    - dig_log: True if Digitale Logdaten is present for any measurement row

    Parameters
    ----------
    df_kwdb : pd.DataFrame
        Raw measurement-level KWDB DataFrame.

    Returns
    -------
    pd.DataFrame
        Aggregated well-level DataFrame.
    """
    logger.info(f"Grouping {len(df_kwdb)} measurement rows by 'well_id'...")

    grouped_records = []

    for well_id, group in df_kwdb.groupby("well_id", sort=False):
        # Coordinates and metadata
        first_row = group.iloc[0]
        well_name = str(first_row.get("well_name", "")).strip()
        project_name = str(first_row.get("project_name", "")).strip()
        lon = float(first_row["longitude"])
        lat = float(first_row["latitude"])

        # Borehole depth
        depths = group["depth_m"].dropna()
        depth_m = float(depths.max()) if not depths.empty else 0.0

        # Maximum weight factor (0.2, 0.5, 0.9, or 1.0)
        weights = group["weight_factor"].dropna()
        max_weight = float(weights.max()) if not weights.empty else 0.20

        # Temperature measurement count
        temp_count = int(group["temperature_c"].dropna().count())

        # Max temperature
        temps = group["temperature_c"].dropna()
        max_temp_c = float(temps.max()) if not temps.empty else np.nan

        # Logs presence
        geo_log = parse_boolean_log(group["geo_log_raw"])
        dig_log = parse_boolean_log(group["dig_log_raw"])

        grouped_records.append({
            "well_id": well_id,
            "well_name": well_name,
            "project_name": project_name,
            "longitude": lon,
            "latitude": lat,
            "depth_m": depth_m,
            "weight_factor": max_weight,
            "temp_count": temp_count,
            "max_temp_c": max_temp_c,
            "geo_log": geo_log,
            "dig_log": dig_log,
        })

    df_wells = pd.DataFrame(grouped_records)

    # Filter out wells with invalid coordinates or zero depth
    initial_count = len(df_wells)
    df_wells = df_wells[(df_wells["longitude"].notna()) & (df_wells["latitude"].notna())].copy()
    logger.info(f"Grouped into {len(df_wells)} unique wells (from {initial_count} grouped entries).")

    # Project coordinates to metric UTM 32N
    df_wells = project_to_utm(df_wells)

    return df_wells


def clean_ghfdb(df_ghfdb: pd.DataFrame) -> pd.DataFrame:
    """
    Cleans raw GHFDB data for Germany and projects to UTM 32N.

    Parameters
    ----------
    df_ghfdb : pd.DataFrame
        Raw GHFDB DataFrame.

    Returns
    -------
    pd.DataFrame
        Processed GHFDB DataFrame with projected metric coordinates.
    """
    logger.info(f"Processing GHFDB data ({len(df_ghfdb)} wells)...")
    df = df_ghfdb.copy()

    # Clean text columns
    df["u_score_raw"] = df["u_score_raw"].astype(str).str.strip()
    df["m_score_raw"] = df["m_score_raw"].astype(str).str.strip()
    df["well_id"] = df["ghfdb_id"].astype(str).str.strip()

    # Project coordinates to UTM 32N
    df = project_to_utm(df)

    logger.info(f"Cleaned {len(df)} GHFDB wells.")
    return df
