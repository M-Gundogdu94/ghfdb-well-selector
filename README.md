# GHFDB Geothermal Borehole Selection Workflow (`ghfdb_well_selector`)

Reproducible Python spatial decision support workflow developed for the Master's thesis:

> **A Spatial Optimization Algorithm for Borehole Selection Using Quality-Weighted Scoring and Spatial Distribution Strategies**  
> *Geospatial Data Integration and Spatial Coverage Optimization for Germany*  
> **Author:** Muhammet Gündoğdu  
> **Institution:** Technische Universität Berlin, Faculty VI (Planning Building Environment), Institute of Geodesy and Geoinformation Science  
> **Examiners:** Prof. Dr.-Ing. Martin Kada (First Examiner), Prof. Dr.-Ing. Marc-Oliver Löwner (Second Examiner)

---

## Overview

This workflow screens archival borehole temperature records from the German *Kohlenwasserstoffdatenbank* (KWDB) to augment the spatial coverage of the German subset of the International Heat Flow Commission's Global Heat Flow Database (GHFDB) in **ETRS89 / UTM Zone 32N (`EPSG:25832`)**:

1. **Data Ingestion & Harmonisation (`src/data_loader.py`, `src/preprocessor.py`):** Validates raw headers, filters German GHFDB records, normalises mixed boolean log flags, aggregates row-level KWDB observations to borehole keys, and projects all coordinates from WGS84 (`EPSG:4326`) to UTM Zone 32N (`EPSG:25832`).
2. **Multicriteria Scoring (`src/scorer.py`):** Computes the five-component **Scientific Value Index ($\mathrm{SVI} \in [0, 1]$)** combining piecewise-normalised depth ($W = 0.35$), four-tier graduated methodological reliability weight ($W = 0.25$), log-normalised temperature reading count ($W = 0.20$), geological log availability ($W = 0.12$), and digital wireline log availability ($W = 0.08$).
3. **Dual Spatial Optimisation (`src/optimizer.py`):** Enforces a shared $10,000\text{ m}$ KD-tree exclusion buffer and compares:
   - **Approach A (Farthest Point Sampling):** Coverage-first geometric gap filling over $\mathrm{SVI} \ge 0.70$.
   - **Approach B (SVI-Ranked Greedy Selection):** Metadata-priority selection halted at $K = 100$ wells.
4. **Evaluation & Export (`src/evaluator.py`, `src/visualizer.py`):** Computes $20\text{ km}$ grid coverage, Clark–Evans ANN $R$ trajectories, selection overlap, multisheet Excel workbooks, OGC GeoJSON layers for QGIS, and 300 DPI figures.

---

## Repository Structure

```text
ghfdb_well_selector/
├── main.py                  # End-to-end pipeline orchestrator
├── verify_synthetic.py      # Standalone synthetic verification (no restricted data required)
├── requirements.txt         # Python dependencies
├── data/
│   ├── raw/                 # Place raw GHFDB & KWDB Excel files here (excluded from Git)
│   └── processed/           # Intermediate outputs (excluded from Git)
├── src/
│   ├── config.py            # Centralised paths, CRS codes, SVI weights, and spatial buffers
│   ├── data_loader.py       # Spreadsheet ingestion and schema validation
│   ├── preprocessor.py      # Well-level aggregation and WGS84 -> UTM 32N reprojection
│   ├── scorer.py            # SVI subscore and baseline GHFDB summary index calculations
│   ├── optimizer.py         # Approach A (FPS) and Approach B (SVI Greedy) via KDTree
│   ├── evaluator.py         # 20 km quadrat coverage, overlap, and comparative metrics
│   └── visualizer.py        # Excel, GeoJSON, and 300 DPI Matplotlib figure exports
└── outputs/
    ├── germany_*.geojson    # Public German administrative boundary polygons
    └── figures/             # Thesis figures (300 DPI PNG)
```

---

## Quickstart

### 1. Install Dependencies

Requires Python 3.10+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Run Unrestricted Synthetic Verification (No Restricted Data Required)

To verify UTM 32N reprojection, graduated SVI scoring, $10\text{ km}$ KD-tree buffering, and Approach A / B pool equivalence immediately on a synthetic 40-well fixture:

```bash
python3 verify_synthetic.py
```

### 3. Full Empirical Reproduction (Requires Archival Input Files)

Due to third-party data licensing restrictions, the raw German KWDB temperature extract is **not** included in this repository:

- **German GHFDB Baseline:** Publicly accessible via GFZ Data Services (`doi:10.5880/GFZ.4.8.2022.015` and `doi:10.5880/fidgeo.2024.014`).
- **German KWDB Temperature Extract:** Managed by LBEG / German state geological surveys and accessible for academic geothermal research via LIAG / GeotIS (Hannover) under a data usage agreement.

Place both Excel files in `data/raw/` (matching the filenames configured in `src/config.py`) and run:

```bash
python3 main.py
```
