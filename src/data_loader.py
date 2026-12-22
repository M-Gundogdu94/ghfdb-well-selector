"""
data_loader.py - Data Loading and Basic Verification Module
===========================================================
Loads raw GHFDB and KWDB dataset files from Excel spreadsheets.
"""

import logging
from pathlib import Path
from typing import Tuple, Optional
import pandas as pd

from src.config import (
    GHFDB_PATH,
    KWDB_PATH,
    GHFDB_SHEET_NAME,
    KWDB_SHEET_NAME,
    GHFDB_RAW_COLS,
    KWDB_RAW_COLS,
)

logger = logging.getLogger(__name__)


def load_ghfdb(filepath: Optional[Path] = None) -> pd.DataFrame:
    """
    Loads and standardizes raw GHFDB Excel data for Germany.

    Parameters
    ----------
    filepath : Path, optional
        Path to the GHFDB Excel file. Defaults to GHFDB_PATH from config.

    Returns
    -------
    pd.DataFrame
        Standardized DataFrame containing GHFDB wells for Germany.
    """
    path = filepath or GHFDB_PATH
    if not path.exists():
        raise FileNotFoundError(f"GHFDB dataset not found at path: {path}")

    logger.info(f"Loading GHFDB data from {path} (Sheet: {GHFDB_SHEET_NAME})")
    df_raw = pd.read_excel(path, sheet_name=GHFDB_SHEET_NAME)

    # Validate required columns
    missing_cols = [col for col in GHFDB_RAW_COLS.keys() if col not in df_raw.columns]
    if missing_cols:
        raise KeyError(f"Missing required columns in GHFDB Excel file: {missing_cols}")

    # Select and rename columns
    df = df_raw[list(GHFDB_RAW_COLS.keys())].rename(columns=GHFDB_RAW_COLS)

    # Filter for Germany ('Germany' or 'DE')
    if "country" in df.columns:
        df["country_clean"] = df["country"].astype(str).str.strip().str.upper()
        df_de = df[df["country_clean"].isin(["GERMANY", "DE", "DEU"])].copy()
        df_de.drop(columns=["country_clean"], inplace=True)
        logger.info(f"Filtered GHFDB for Germany: {len(df_de)} of {len(df)} records selected.")
    else:
        df_de = df.copy()

    # Drop rows with invalid coordinates
    df_de = df_de.dropna(subset=["longitude", "latitude"]).copy()
    logger.info(f"Loaded {len(df_de)} valid GHFDB wells.")
    return df_de


def load_kwdb(filepath: Optional[Path] = None) -> pd.DataFrame:
    """
    Loads raw KWDB temperature data (32,817 measurement rows).

    Parameters
    ----------
    filepath : Path, optional
        Path to the KWDB Excel file. Defaults to KWDB_PATH from config.

    Returns
    -------
    pd.DataFrame
        Standardized DataFrame containing un-grouped KWDB measurement rows.
    """
    path = filepath or KWDB_PATH
    if not path.exists():
        raise FileNotFoundError(f"KWDB dataset not found at path: {path}")

    logger.info(f"Loading KWDB data from {path} (Sheet: {KWDB_SHEET_NAME})")
    df_raw = pd.read_excel(path, sheet_name=KWDB_SHEET_NAME)

    # Validate required columns
    missing_cols = [col for col in KWDB_RAW_COLS.keys() if col not in df_raw.columns]
    if missing_cols:
        raise KeyError(f"Missing required columns in KWDB Excel file: {missing_cols}")

    # Select and rename columns
    df = df_raw[list(KWDB_RAW_COLS.keys())].rename(columns=KWDB_RAW_COLS)

    # Clean string columns
    df["well_id"] = df["well_id"].astype(str).str.strip()
    df["well_name"] = df["well_name"].astype(str).str.strip()

    # Drop rows with invalid coordinates
    initial_count = len(df)
    df = df.dropna(subset=["longitude", "latitude"]).copy()
    if len(df) < initial_count:
        logger.warning(f"Dropped {initial_count - len(df)} KWDB rows due to missing coordinates.")

    logger.info(f"Loaded {len(df)} raw KWDB measurement records.")
    return df


def load_all_data(
    ghfdb_path: Optional[Path] = None,
    kwdb_path: Optional[Path] = None
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Convenience function to load both GHFDB and KWDB datasets."""
    df_ghfdb = load_ghfdb(ghfdb_path)
    df_kwdb = load_kwdb(kwdb_path)
    return df_ghfdb, df_kwdb
