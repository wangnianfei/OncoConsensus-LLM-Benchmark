#!/usr/bin/env bash
set -euo pipefail

echo "=== [1/5] Verifying SHA-256 integrity of datasets and raw API logs ==="
shasum -a 256 -c results/SHA256SUMS.txt

echo "=== [2/5] Running master statistical pipeline (2,000x percentile bootstrap) ==="
python3 scripts/analysis/01_run_full_statistical_analysis.py

echo "=== [3/5] Running exact hypothesis tests (McNemar, Wilcoxon, Spearman, BH-FDR) ==="
Rscript scripts/analysis/02_exact_hypothesis_tests.R

echo "=== [4/5] Building supplementary datasets and formatted publication tables ==="
python3 scripts/analysis/03_prepare_supplementary_data.py
python3 scripts/analysis/05_prepare_figS1_v2_data.py
python3 scripts/analysis/EU_generate_tables.py
python3 scripts/analysis/06_posthoc_sensitivity.py
Rscript scripts/analysis/07_normality_and_small_sample_checks.R
python3 scripts/analysis/08_build_open_csv.py
python3 scripts/analysis/09_reproduce_from_csv.py
python3 scripts/analysis/10_build_prompts_and_reversals.py

echo "=== [5/5] Rendering all publication figures (numbering map in README.md) ==="
for script in \
  scripts/figures/EU_Fig1_Consensus_Landscape.R \
  scripts/figures/EU_Fig2_Main_Benchmark_4x2.R \
  scripts/figures/EU_Fig3_GreyZone_Calibration_Reasoning.R \
  scripts/figures/EU_Fig4_Longitudinal_Paradigm_Shifts.R \
  scripts/figures/EU_Fig5_Ideal_vs_RealWorld_Anchoring.R \
  scripts/figures/EU_Fig6_CrossCancer_Wording_Robustness.R \
  scripts/figures/EU_SuppFig1_Study_Workflow.R \
  scripts/figures/EU_SuppFig2_MultiModel_Error_Architecture.R \
  scripts/figures/EU_SuppFig3_Radar_6D_Model_Profiles.R \
  scripts/figures/EU_SuppFig4_Subspecialty_Domain_Heatmap.R \
  scripts/figures/EU_Graphical_Abstract.R; do
  echo "  -> $script"
  Rscript "$script"
done

echo "=== ALL ANALYSES, TABLES, AND FIGURES REPRODUCED SUCCESSFULLY ==="
