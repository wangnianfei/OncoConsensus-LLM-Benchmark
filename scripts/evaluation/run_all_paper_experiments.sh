#!/usr/bin/env bash
# ==============================================================================
# OncoConsensus Oncology Consensus Benchmark — Turnkey Paper Evaluation Runner (v2.0)
# Self-contained kit for remote execution (8-thread concurrent, zero dependencies)
#
# 4x2 Model Matrix (4 Flagships + 4 Balanced / Thinking-Ablation Controls = 8 runs):
#   1. Gemini   : gemini-4-neon             vs  gemini-3.8-flash
#   2. Claude   : claude-opus-5-6           vs  claude-sonnet-5-6
#   3. OpenAI   : gpt-6.3-astra             vs  gpt-6.2-sol
#   4. DeepSeek : deepseek-v4-pro (think=on) vs deepseek-v4-pro (think=off)
#
# Usage:
#   # 1. Verify live model IDs on your API account:
#   bash run_all_paper_experiments.sh check-models openrouter
#   bash run_all_paper_experiments.sh check-models native
#
#   # 2. Quick 5-question smoke test across all 8 models (~$0.20, confirms all keys work):
#   bash run_all_paper_experiments.sh smoke openrouter
#   bash run_all_paper_experiments.sh smoke native
#
#   # 3. Run ALL 7 core paper benchmark datasets (903 Qs x 8 models, single mode, 8 threads):
#   bash run_all_paper_experiments.sh core openrouter
#   bash run_all_paper_experiments.sh core native
#
#   # 4. Run Virtual AI Panel (M=10, T=0.7) on the 532-question main prospective set:
#   #    (By default runs the 4 balanced/fast models or set PANEL_SCOPE=all8 for all 8)
#   bash run_all_paper_experiments.sh panel openrouter
#
#   # 5. Optional: Run the full 11-year APCCC 1,052-question archive:
#   bash run_all_paper_experiments.sh optional-full openrouter
#
#   # 6. Package all results + provenance logs + tables into a zip to send back:
#   bash run_all_paper_experiments.sh pack-results
#
# Optional env overrides:
#   WORKERS=8          (concurrent threads per model)
#   N_SAMPLES=10       (samples per question in panel mode)
#   PANEL_SCOPE=fast4  (fast4 | flagship4 | all8)
#   DRY_RUN=1          (preview commands without making API calls)
# ==============================================================================
set -euo pipefail

KIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
RUNNER="${KIT_DIR}/scripts/evaluation/run_apccc_eval_as_executed.py"
ANALYZER="${KIT_DIR}/scripts/evaluation/analyze_apccc_results.py"
DATA_DIR="${KIT_DIR}/data/benchmark_packs"

ACTION="${1:-help}"
CHANNEL="${2:-openrouter}"     # openrouter | native | mock
WORKERS="${WORKERS:-8}"
N_SAMPLES="${N_SAMPLES:-10}"
PANEL_SCOPE="${PANEL_SCOPE:-fast4}"
DRY_RUN="${DRY_RUN:-0}"

run_one_model() {
  local pack_name="$1"
  local dataset_file="$2"
  local mode="$3"
  local limit="$4"
  local provider="$5"
  local model_id="$6"
  local tag="$7"
  local thinking="$8"

  local out_dir="${KIT_DIR}/rerun/results/${pack_name}_${mode}"
  mkdir -p "${out_dir}"
  local out_file="${out_dir}/eval_${tag}_${mode}_${pack_name}.jsonl"

  local temp="0.0"
  local samples="1"
  if [[ "${mode}" == "panel" ]]; then
    temp="0.7"
    samples="${N_SAMPLES}"
  fi

  local cmd=(
    python3 "${RUNNER}"
    --dataset "${dataset_file}"
    --provider "${provider}"
    --model "${model_id}"
    --model-tag "${tag}"
    --mode "${mode}"
    --n-samples "${samples}"
    --temperature "${temp}"
    --thinking "${thinking}"
    --workers "${WORKERS}"
    --limit "${limit}"
    --output "${out_file}"
    --resume
  )

  echo "------------------------------------------------------------------"
  echo "[${pack_name} | ${mode}] tag=${tag} | provider=${provider} | model=${model_id} | think=${thinking} | workers=${WORKERS}"
  if [[ "${DRY_RUN}" == "1" ]]; then
    printf '%q ' '  DRY-RUN:' "${cmd[@]}"
    echo ""
  else
    "${cmd[@]}"
  fi
}

run_matrix_on_pack() {
  local pack_name="$1"
  local dataset_file="$2"
  local mode="$3"
  local limit="$4"
  local scope="${5:-all8}"

  echo "=================================================================="
  echo ">>> PACK: ${pack_name} (${dataset_file##*/}) | mode=${mode} | channel=${CHANNEL} | scope=${scope}"
  echo "=================================================================="

  if [[ "${CHANNEL}" == "mock" ]]; then
    run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" mock "mock-calibrated"    "mock-flagship_thinking-on"  "on"
    run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" mock "mock-overconfident" "mock-control_thinking-off"  "off"
  elif [[ "${CHANNEL}" == "openrouter" ]]; then
    if [[ "${scope}" == "all8" || "${scope}" == "flagship4" ]]; then
      run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" openrouter "google/gemini-4-neon"        "gemini-4-neon"                 "auto"
      run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" openrouter "anthropic/claude-opus-5-6"   "claude-opus-5-6"               "auto"
      run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" openrouter "openai/gpt-6.3-astra"        "gpt-6.3-astra"                 "auto"
      run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" openrouter "deepseek/deepseek-v4-pro"    "deepseek-v4-pro_thinking-on"   "on"
    fi
    if [[ "${scope}" == "all8" || "${scope}" == "fast4" ]]; then
      run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" openrouter "google/gemini-3.8-flash"     "gemini-3.8-flash"              "auto"
      run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" openrouter "anthropic/claude-sonnet-5-6" "claude-sonnet-5-6"             "auto"
      run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" openrouter "openai/gpt-6.2-sol"          "gpt-6.2-sol"                   "auto"
      run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" openrouter "deepseek/deepseek-v4-pro"    "deepseek-v4-pro_thinking-off"  "off"
    fi
  elif [[ "${CHANNEL}" == "native" ]]; then
    if [[ "${scope}" == "all8" || "${scope}" == "flagship4" ]]; then
      run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" gemini     "gemini-4-neon"               "gemini-4-neon"                 "auto"
      run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" anthropic  "claude-opus-5-6"             "claude-opus-5-6"               "auto"
      run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" openai     "gpt-6.3-astra"               "gpt-6.3-astra"                 "auto"
      run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" deepseek   "deepseek-v4-pro"             "deepseek-v4-pro_thinking-on"   "on"
    fi
    if [[ "${scope}" == "all8" || "${scope}" == "fast4" ]]; then
      run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" gemini     "gemini-3.8-flash"            "gemini-3.8-flash"              "auto"
      run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" anthropic  "claude-sonnet-5-6"           "claude-sonnet-5-6"             "auto"
      run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" openai     "gpt-6.2-sol"                 "gpt-6.2-sol"                   "auto"
      run_one_model "${pack_name}" "${dataset_file}" "${mode}" "${limit}" deepseek   "deepseek-v4-pro"             "deepseek-v4-pro_thinking-off"  "off"
    fi
  else
    echo "Unknown channel: ${CHANNEL}. Use: openrouter | native | mock"
    exit 1
  fi

  local res_dir="${KIT_DIR}/rerun/results/${pack_name}_${mode}"
  local rep_dir="${KIT_DIR}/rerun/analysis_reports/${pack_name}_${mode}"
  if [[ "${DRY_RUN}" == "1" ]]; then
    echo "  [DRY-RUN ANALYZE] ${res_dir} -> ${rep_dir}"
  else
    python3 "${ANALYZER}" --cards "${dataset_file}" --results-dir "${res_dir}" --out-dir "${rep_dir}"
  fi
}

case "${ACTION}" in
  check-models)
    if [[ "${CHANNEL}" == "openrouter" ]]; then
      python3 "${RUNNER}" --provider openrouter --list-models --model-filter "gemini-4"
      python3 "${RUNNER}" --provider openrouter --list-models --model-filter "claude-opus"
      python3 "${RUNNER}" --provider openrouter --list-models --model-filter "gpt-6"
      python3 "${RUNNER}" --provider openrouter --list-models --model-filter "deepseek-v4"
    elif [[ "${CHANNEL}" == "native" ]]; then
      python3 "${RUNNER}" --provider gemini    --list-models --model-filter "gemini"
      python3 "${RUNNER}" --provider anthropic --list-models --model-filter "claude"
      python3 "${RUNNER}" --provider openai    --list-models --model-filter "gpt-6"
      python3 "${RUNNER}" --provider deepseek  --list-models
    else
      python3 "${RUNNER}" --provider mock --list-models
    fi
    ;;

  smoke)
    # 5-question smoke test on the main dataset across all 8 models
    run_matrix_on_pack "00_smoke5" "${DATA_DIR}/01_main_dual_cancer_prospective_532.jsonl" "single" 5 "all8"
    ;;

  core)
    # All 7 core datasets needed for Figures 1-6, Tables 1-3, and Supplementary Sensitivity Checks
    run_matrix_on_pack "01_main_prospective_532"     "${DATA_DIR}/01_main_dual_cancer_prospective_532.jsonl"       "single" 0 "all8"
    run_matrix_on_pack "02_longitudinal_drift_95"    "${DATA_DIR}/02_longitudinal_paradigm_shifts_95.jsonl"        "single" 0 "all8"
    run_matrix_on_pack "03a_realworld_nl_75"         "${DATA_DIR}/03a_realworld_netherlands_nl2026_75.jsonl"       "single" 0 "all8"
    run_matrix_on_pack "03b_idealworld_global24_75"  "${DATA_DIR}/03b_idealworld_global2024_matched_75.jsonl"      "single" 0 "all8"
    run_matrix_on_pack "03c_resource_limited_10"     "${DATA_DIR}/03c_resource_limited_apac_10.jsonl"              "single" 0 "all8"
    run_matrix_on_pack "04a_wording_verbatim_58"     "${DATA_DIR}/04a_wording_sensitivity_2022_verbatim_58.jsonl"  "single" 0 "all8"
    run_matrix_on_pack "04b_wording_narrative_58"    "${DATA_DIR}/04b_wording_sensitivity_2022_narrative_58.jsonl" "single" 0 "all8"
    echo "ALL 7 CORE PAPER BENCHMARKS COMPLETED! Run: bash run_all_paper_experiments.sh pack-results"
    ;;

  panel)
    # Virtual AI Panel (M=10 independent samples at T=0.7) on the 532-question main set
    run_matrix_on_pack "01_main_prospective_532" "${DATA_DIR}/01_main_dual_cancer_prospective_532.jsonl" "panel" 0 "${PANEL_SCOPE}"
    ;;

  optional-full)
    # Optional full 11-year 1,052-question APCCC archive
    run_matrix_on_pack "optional_full_1052" "${DATA_DIR}/optional_full_11yr_apccc_1052.jsonl" "single" 0 "all8"
    ;;

  pack-results)
    STAMP="$(date +%Y%m%d_%H%M)"
    ZIP_OUT="${KIT_DIR}/OncoConsensus_RESULTS_RETURN_PACKAGE_${STAMP}.zip"
    (cd "${KIT_DIR}/rerun" && zip -r -q "${ZIP_OUT}" results analysis_reports)
    echo "=================================================================="
    echo "SUCCESS! Return package created:"
    ls -lh "${ZIP_OUT}"
    echo "Please send this single ZIP file back!"
    ;;

  *)
    echo "Usage: bash run_all_paper_experiments.sh <action> [openrouter|native|mock]"
    echo "Actions:"
    echo "  check-models  -> List available exact Model IDs on your API key"
    echo "  smoke         -> 5-question smoke test across all 8 models (recommended first!)"
    echo "  core          -> Run ALL 7 core paper datasets (903 Qs x 8 models, single mode)"
    echo "  panel         -> Run Virtual AI Panel (M=10, T=0.7) on main 532 Qs (PANEL_SCOPE=fast4|flagship4|all8)"
    echo "  optional-full -> Run full 11-year 1,052 Qs archive (optional)"
    echo "  pack-results  -> Zip results/ and analysis_reports/ to send back"
    ;;
esac
