"""
config.py - Global Configuration and Hyperparameters
=====================================================
TUB M.Sc. Thesis: Augmenting German GHFDB with KWDB Wells
"""

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Directory Paths
# ---------------------------------------------------------------------------
SRC_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SRC_DIR.parent
THESIS_ROOT = PROJECT_ROOT.parent

DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
OUTPUTS_FIGURES_DIR = OUTPUTS_DIR / "figures"

# Ensure directories exist
for path in [DATA_RAW_DIR, DATA_PROCESSED_DIR, OUTPUTS_DIR, OUTPUTS_FIGURES_DIR]:
    path.mkdir(parents=True, exist_ok=True)

# Default Raw Data Files (checking thesis root then data/raw)
GHFDB_FILENAME = "GHFDB_DE_072025_Muhammed_SE.xlsx"
KWDB_FILENAME = "temperaturen_kwdb.xlsx"

def resolve_data_path(filename: str) -> Path:
    """Finds input file in raw directory or thesis root directory."""
    raw_path = DATA_RAW_DIR / filename
    if raw_path.exists():
        return raw_path
    root_path = THESIS_ROOT / filename
    if root_path.exists():
        return root_path
    return raw_path  # Default fallback path

GHFDB_PATH = resolve_data_path(GHFDB_FILENAME)
KWDB_PATH = resolve_data_path(KWDB_FILENAME)

# ---------------------------------------------------------------------------
# Coordinate Reference Systems (CRS)
# ---------------------------------------------------------------------------
CRS_LATLON = "EPSG:4326"       # WGS84 Geographic (Lon/Lat)
CRS_UTM_GERMANY = "EPSG:25832"  # ETRS89 / UTM Zone 32N (Metric)

# ---------------------------------------------------------------------------
# Excel Sheet Names & Raw Schema Column Mappings
# ---------------------------------------------------------------------------
GHFDB_SHEET_NAME = "GHFDB_DE_072025"
KWDB_SHEET_NAME = "temperaturen_kwdb"

# Columns to extract from GHFDB
GHFDB_RAW_COLS = {
    "Name": "ghfdb_id",
    "Site_name": "well_name",
    "Geographic": "latitude",
    "Geograph_1": "longitude",
    "uncertaint": "u_score_raw",
    "methodolog": "m_score_raw",
    "Country": "country",
}

# Columns to extract from KWDB
KWDB_RAW_COLS = {
    "Projektname": "project_name",
    "Bohrlochname": "well_name",
    "ID_1_12": "well_id",
    "x_coord": "longitude",
    "y_coord": "latitude",
    "Final depth": "depth_m",
    "Schichtenverzeichnis": "geo_log_raw",
    "Digitale Logdaten": "dig_log_raw",
    "Log-Datei": "log_file_raw",
    "Teufe [Depth of Temperature]": "temp_depth_m",
    "Temperatur": "temperature_c",
    "BEZEICHNUNG": "temp_type",
    "GEWICHT_DEF = Weighting factor from KWDB": "weight_factor",
}

# ---------------------------------------------------------------------------
# Scoring Hyperparameters (Scientific Value Index - SVI)
# ---------------------------------------------------------------------------
# SVI Weights (Sum to 1.00)
W_DEPTH = 0.35
W_GEWICHT = 0.25
W_TEMP_COUNT = 0.20
W_GEO_LOG = 0.12
W_DIG_LOG = 0.08

# Depth Normalization Bounds (meters)
DEPTH_MIN_M = 400.0   # SVI depth score = 0.40
DEPTH_MAX_M = 5000.0  # SVI depth score = 1.00

# Measurement Temperature Count Cap for Normalization
TEMP_COUNT_CAP = 10   # Log-scaled normalization saturates at 10 measurements

# GEWICHT_DEF Mapping (Methodological Temperature Quality)
# Empirical KWDB archive classes: 0.2 (low reliability), 0.5 (single/uncorrected BHT),
# 0.9 (corrected BHT / intermediate reliability), 1.0 (DST / equilibrium continuous log).
GEWICHT_MAP = {
    0.2: 0.20,  # Low-reliability reading
    0.5: 0.40,  # Single BHT measurement (Moderate-low reliability)
    0.9: 0.75,  # Corrected BHT / intermediate reliability
    1.0: 1.00,  # DST / Equilibrium continuous log (High reliability)
}
GEWICHT_DEFAULT = 0.20

# GHFDB Quality Score Mappings
U_SCORE_MAP = {
    "U1": 1.00,
    "U2": 0.75,
    "U3": 0.50,
    "U4": 0.25,
    "Ux": 0.00,
}
U_SCORE_DEFAULT = 0.00

M_SCORE_MAP = {
    "M1": 1.00,
    "M2": 0.75,
    "M3": 0.50,
    "M3x": 0.45,
    "M4": 0.25,
    "M4x": 0.20,
    "Mx": 0.10,
}
M_SCORE_DEFAULT = 0.10

# SVI Weights for GHFDB Baseline Quality
W_U_SCORE = 0.50
W_M_SCORE = 0.50

# ---------------------------------------------------------------------------
# Spatial Optimization Hyperparameters
# ---------------------------------------------------------------------------

# Approach B (Quality / Value-First Greedy Selection)
APPROACH_B_MIN_DISTANCE_M = 10000.0  # 10 km minimum buffer distance
TARGET_COUNT = 100                  # Approach B target well count (100 wells)

# Approach A (Pure Spatial Gap-Filling / Farthest-Point Sampling)
APPROACH_A_MIN_DISTANCE_M = 10000.0  # 10 km minimum spatial exclusion buffer
APPROACH_A_MIN_SVI = 0.70           # Minimum SVI quality score threshold (0.70)
ANN_THRESHOLD = 0.85                 # Target ANN R-ratio

# Spatial Grid Evaluation
HEX_CELL_SIZE_M = 20000.0  # 20 km hexagonal grid cell resolution for spatial coverage
