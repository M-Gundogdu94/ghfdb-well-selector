"""
main.py - End-to-End Orchestrator for Geothermal Well Selection
===============================================================
TUB M.Sc. Thesis Project: Augmenting German GHFDB with KWDB Wells
"""

import sys
import logging
from pathlib import Path

# Add project root to python path for modular imports
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import OUTPUTS_DIR, OUTPUTS_FIGURES_DIR
from src.data_loader import load_all_data
from src.preprocessor import group_kwdb_wells, clean_ghfdb
from src.scorer import compute_kwdb_svi, compute_ghfdb_quality
from src.optimizer import run_both_approaches
from src.evaluator import compare_approaches
from src.visualizer import (
    export_to_excel,
    export_to_geojson,
    plot_svi_distribution,
    plot_optimization_trajectory,
    plot_selected_wells_map,
)


def setup_logging():
    """Configures clean logging to both stdout and main execution log file."""
    log_file = OUTPUTS_DIR / "pipeline_execution.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(log_file, encoding="utf-8"),
        ],
    )


def main():
    """Executes the complete geothermal well selection pipeline."""
    setup_logging()
    logger = logging.getLogger("main")
    logger.info("=" * 70)
    logger.info("  GHFDB DE WELL SELECTION & AUGMENTATION OPTIMIZER (TU BERLIN)  ")
    logger.info("=" * 70)

    # 1. Load Data
    logger.info("\n[STEP 1/6] Loading raw datasets...")
    df_ghfdb_raw, df_kwdb_raw = load_all_data()

    # 2. Preprocess & Grouping
    logger.info("\n[STEP 2/6] Preprocessing and grouping KWDB wells...")
    df_ghfdb = clean_ghfdb(df_ghfdb_raw)
    df_kwdb_wells = group_kwdb_wells(df_kwdb_raw)

    # 3. Compute SVI & Quality Scores
    logger.info("\n[STEP 3/6] Computing Scientific Value Index (SVI) scores...")
    df_kwdb_scored = compute_kwdb_svi(df_kwdb_wells)
    df_ghfdb_scored = compute_ghfdb_quality(df_ghfdb)

    # 4. Greedy Spatial Optimization (Both Approaches)
    logger.info("\n[STEP 4/6] Executing Greedy Spatial Optimization (10 km buffer)...")
    results = run_both_approaches(df_ghfdb_scored, df_kwdb_scored)

    df_sel_a = results["approach_a"]["selected"]
    df_traj_a = results["approach_a"]["trajectory"]

    df_sel_b = results["approach_b"]["selected"]
    df_traj_b = results["approach_b"]["trajectory"]

    # 5. Evaluate & Compare Approaches
    logger.info("\n[STEP 5/6] Comparing Approach A (Coverage-Target) vs Approach B (Count-Target)...")
    df_comparison = compare_approaches(df_ghfdb_scored, df_sel_a, df_sel_b)

    print("\n" + "=" * 70)
    print("                    APPROACH COMPARISON SUMMARY                     ")
    print("=" * 70)
    print(df_comparison.to_string(index=False))
    print("=" * 70 + "\n")

    # Save dedicated comparison table Excel
    comp_excel_path = OUTPUTS_DIR / "approach_comparison.xlsx"
    df_comparison.to_excel(comp_excel_path, index=False)
    logger.info(f"Approach comparison saved to {comp_excel_path}")

    # 6. Export Final Results and Generate Visualizations
    logger.info("\n[STEP 6/6] Exporting results and generating publication figures...")
    
    # Export multi-sheet Excel and dedicated files for Approach A and Approach B
    export_to_excel(df_ghfdb_scored, df_kwdb_scored, df_sel_a, df_sel_b, df_comparison)
    export_to_geojson(df_sel_a, filename="selected_wells_approach_A.geojson")
    export_to_geojson(df_sel_b, filename="selected_wells_approach_B.geojson")
    from src.visualizer import export_ghfdb_to_geojson
    export_ghfdb_to_geojson(df_ghfdb_scored)

    # Generate figures
    plot_svi_distribution(df_kwdb_scored, df_sel_b)
    plot_optimization_trajectory(df_traj_a, df_traj_b)
    plot_selected_wells_map(df_ghfdb_scored, df_kwdb_scored, df_sel_a, df_sel_b)
    from src.visualizer import plot_statistical_breakdown
    plot_statistical_breakdown(df_sel_a, df_sel_b)

    logger.info("\n" + "=" * 70)
    logger.info("  PIPELINE EXECUTION COMPLETED SUCCESSFULLY!  ")
    logger.info(f"  - Primary Excel Output: {OUTPUTS_DIR / 'selected_wells_final.xlsx'}")
    logger.info(f"  - Comparison Excel Output: {comp_excel_path}")
    logger.info(f"  - GeoJSON Layer Output: {OUTPUTS_DIR / 'selected_wells.geojson'}")
    logger.info(f"  - Figures Directory: {OUTPUTS_FIGURES_DIR}")
    logger.info("=" * 70)


if __name__ == "__main__":
    main()
