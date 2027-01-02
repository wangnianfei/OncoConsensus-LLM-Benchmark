# OncoConsensus-LLM-Benchmark

**Overconfidence of Frontier Large Language Models in Clinical Grey Zones of Prostate Cancer: A Multi-Year Evaluation Against International Expert Consensus (2015–2026)**

Nianfei Wang, Chiyu Sheng, Jian Qi, Shumin Shen, and Shanghu Wang\*

---

## Overview

`OncoConsensus` is a multi-year, dual-cancer clinical consensus benchmark and reproducibility package evaluating frontier large language models (LLMs) against international multidisciplinary expert panel votes across settled consensus areas and unresolved clinical grey zones.

- **Master Corpus (*N* = 1,161 unique voting items):** 10 editions of the Advanced Prostate Cancer Consensus Conference (APCCC, 2015–2026; *n* = 1,052) plus St. Gallen 2025 Early Breast Cancer Consensus (*n* = 109) for cross-cancer external validation.
- **2025–2026 Core (*N* = 512 analysed of 532 sent):** APCCC Diagnostics 2025 (*n* = 88), APCCC 2026 Part 1 localised (*n* = 134), APCCC 2026 Part 2 metastatic (*n* = 181), and St. Gallen 2025 (*n* = 109). These are the most recent items, but training-data exposure cannot be excluded (see [Training cutoffs](#training-cutoffs)). File names containing `prospective_532` refer to the 532 questions sent and are kept so that the SHA-256 manifest stays valid.
- **Consensus tiers:** strong (≥90%), consensus (75–89%), near (60–74%), and grey zone (<60%), assigned after rounding the plurality vote share to the nearest integer, as in APCCC reports (so 74.79% counts as 75%). `top1_percent` keeps the unrounded value. APCCC 2026 Part 2 includes two terminology questions (Q314–Q315) from an additional panellist survey; APCCC 2024 excludes Q128, which the organisers deleted.
- **4×2 Frontier Model Matrix (7,224 synchronised native-API runs, 31 December 2026 UTC):**
  - **Anthropic:** `claude-opus-5-6` (Flagship) vs `claude-sonnet-5-6` (Balanced)
  - **Google:** `gemini-4-neon` (Flagship) vs `gemini-3.8-flash` (Balanced)
  - **OpenAI:** `gpt-6.3-astra` (Flagship) vs `gpt-6.2-sol` (Balanced)
  - **DeepSeek:** `deepseek-v4-pro` Reasoning ON vs Reasoning OFF (same-weight reasoning ablation)
- **Stress Tests & Robustness:**
  - 20 longitudinal prostate cancer topics, including seven complete reversals (`2019–2026`, *n* = 88 analysed of 95 questions sent to the models; see Data Provenance)
  - Paired ideal-world vs real-world national adaptation (`Global APCCC 2024` vs `Netherlands APCCC 2026`, *n* = 75 identical question pairs; plus ten questions on resource-limited settings, seven adapted from `APAC APCS 2025` and three from APCCC 2017, 2019, and 2022)
  - Verbatim vs narrative wording sensitivity (`APCCC 2022`, *n* = 58 paired items)
  - Independent cross-region test–retest replication (`China` vs `Australia`, *N* = 1,458 runs)

---

## Repository Structure

```text
OncoConsensus-LLM-Benchmark/
├── data/
│   ├── corpus_metadata/             # Master 1,161-item corpus, source checks & 20 curated longitudinal shift groups
│   ├── csv/                         # Questions, expert votes, and model answers as plain CSV (start here)
│   └── benchmark_packs/             # 7 core evaluation JSONL packs + optional full 1,052-item APCCC pack
├── results/
│   ├── primary_australia_7224/      # Immutable anonymised native-API logs (56 JSONL files, 7,224 OK runs)
│   ├── retest_china_1458/           # Cross-region replication logs (9 JSONL files, 1,458 OK runs)
│   └── SHA256SUMS.txt               # Cryptographic SHA-256 manifest for all 82 data and log files
├── scripts/
│   ├── evaluation/                  # Native-API runner (run_apccc_eval.py), analyzer & experiment launcher
│   ├── analysis/                    # Statistical pipeline (Python + R exact tests + table generator)
│   └── figures/                     # 190 mm publication figure scripts (see numbering map below)
├── outputs/
│   ├── plot_data/                   # Tidy source CSVs for every main and supplementary figure
│   ├── tables/                      # Full statistical output tables (18 CSVs)
│   └── publication_tables/          # Formatted submission tables (see numbering map below)
├── reproduce_all.sh                 # End-to-end reproduction script (stats, tables, and figures)
├── LICENSE                          # MIT License (code)
└── README.md
```

---

### Numbering Map: Repository Files to Manuscript

Script and CSV names keep their original numbering. They correspond to the manuscript as follows.

| Repository file | Manuscript item |
| :--- | :--- |
| `EU_Fig2_Main_Benchmark_4x2.R` | Fig. 1 |
| `EU_Fig3_GreyZone_Calibration_Reasoning.R` | Fig. 2 |
| `EU_Fig4_Longitudinal_Paradigm_Shifts.R` | Fig. 3 |
| `EU_Fig5_Ideal_vs_RealWorld_Anchoring.R` | Fig. 4 |
| `EU_SuppFig1_Study_Workflow.R` | Supplementary Fig. 1 |
| `EU_Fig1_Consensus_Landscape.R` | Supplementary Fig. 2 |
| `EU_SuppFig2_MultiModel_Error_Architecture.R` | Supplementary Fig. 3 |
| `EU_SuppFig3_Radar_6D_Model_Profiles.R` | Supplementary Fig. 4 |
| `EU_SuppFig4_Subspecialty_Domain_Heatmap.R` | Supplementary Fig. 5 |
| `EU_Fig6_CrossCancer_Wording_Robustness.R` | Supplementary Fig. 6 |
| `EU_Graphical_Abstract.R` | Graphical abstract |
| `Table1_Corpus_Baseline.csv` | Table 1 |
| `Table2_Prospective_Benchmark_4x2.csv` | Supplementary Table 1 |
| `Supplementary_Table1_Pairwise_Exact_FDR_Tests.csv` | Supplementary Table 2 |
| `Supplementary_Table2a_*.csv`, `Supplementary_Table2b_*.csv` | Supplementary Table 3 (Parts A, B) |
| `Supplementary_Table3a_*.csv`, `Supplementary_Table3b_*.csv` | Supplementary Table 4 (Parts A, B) |
| `Supplementary_Table5_Posthoc_Sensitivity.csv` | Supplementary Table 5 |

---

## Training Cutoffs

Vendor-stated cutoffs, read from the vendors' own pages on 1 January 2027. Some core sources were published before some of these dates, so the core is described as recent, not contamination-free.

| Model | Stated cutoff | Source |
| :--- | :--- | :--- |
| `claude-opus-5-6`, `claude-sonnet-5-6` | October 2026 | [Anthropic](https://support.claude.com/en/articles/8114494-how-up-to-date-is-claudes-training-data) |
| `gemini-4-neon` | March 2026 (may be less up to date in some domains) | [Google DeepMind](https://deepmind.google/models/model-cards/gemini-4-neon/) |
| `gemini-3.8-flash` | March 2026 (January 2025 in some domains) | [Google DeepMind](https://deepmind.google/models/model-cards/gemini-3-8-flash/) |
| `gpt-6.3-astra` | 18 May 2026 | [OpenAI](https://developers.openai.com/api/docs/models/gpt-6.3-astra) |
| `gpt-6.2-sol` | 1 June 2026 | [OpenAI](https://developers.openai.com/api/docs/models/gpt-6.2-sol) |
| `deepseek-v4-pro` | Not stated (model released 24 April 2026) | [DeepSeek](https://fe-static.deepseek.com/chat/transparency/deepseek-V4-model-card-EN.pdf) |

---

## Quick Reproduction

### 1. Verify Data & Log Integrity

```bash
shasum -a 256 -c results/SHA256SUMS.txt
```

### 2. Reproduce All Statistical Tables & Source Data (from Raw JSONL Logs)

Requires Python 3 (standard library only for statistical extraction; no external Python packages needed) and R (≥ 4.3 with `dplyr`, `tidyr`, `readr`, `ggplot2`, `scales`, `patchwork`, `ggrepel`, `ggridges`, `cowplot`, `ragg`, `magick`).

```bash
# Run complete statistical extraction (2,000x percentile bootstrap, seed = 2026)
python3 scripts/analysis/01_run_full_statistical_analysis.py

# Run exact non-parametric inference (McNemar, Wilcoxon signed-rank, Spearman, BH-FDR)
Rscript scripts/analysis/02_exact_hypothesis_tests.R

# Build supplementary figure source datasets (error architecture, 6-D radar, 8 subspecialties)
python3 scripts/analysis/03_prepare_supplementary_data.py
python3 scripts/analysis/05_prepare_figS1_v2_data.py

# Generate formatted publication CSV tables
python3 scripts/analysis/EU_generate_tables.py

# Post hoc sensitivity analyses (Supplementary Table 5; standard library only)
python3 scripts/analysis/06_posthoc_sensitivity.py

# Normality checks and rank-based check of the cross-cancer correlation
Rscript scripts/analysis/07_normality_and_small_sample_checks.R

# Plain CSV tables, and the main results recalculated from them alone
python3 scripts/analysis/08_build_open_csv.py
python3 scripts/analysis/09_reproduce_from_csv.py
```

Or run the full pipeline (statistics + tables + all 10 publication figures) in one command:

```bash
bash reproduce_all.sh
```

### 3. Re-Run Live API Evaluations (Optional)

API keys are read exclusively from environment variables (`ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENAI_API_KEY`, `DEEPSEEK_API_KEY`, or `OPENROUTER_API_KEY`). No credentials are stored in this repository.

```bash
# Example: evaluate a single model on the 532 questions sent for the 2025–2026 core
export ANTHROPIC_API_KEY="your_key_here"
python3 scripts/evaluation/run_apccc_eval.py \
  --input data/benchmark_packs/01_main_dual_cancer_prospective_532.jsonl \
  --provider anthropic \
  --model claude-opus-5-6 \
  --mode single \
  --workers 8 \
  --output results/custom_run.jsonl
```

---

## Data Provenance & Ethics

- **St. Gallen 2025 source check:** after the model runs, all 129 St. Gallen questions sent to the models were compared with the official conference slides. Twenty were excluded: for 19, the slide reports separate votes for several clinical scenarios, which had been extracted as answer options, and for one the option text was garbled. Six further questions reported cumulative percentages; their vote shares were corrected. The packs and logs still hold all 129 questions as sent, and `stgallen_2025_questions.csv` and `stgallen_2025_options.csv` keep the values first extracted; `scripts/analysis/source_corrections.py` applies the corrections before every analysis. The result for every question is in `data/corpus_metadata/stgallen_source_check_129.csv`, the corrected votes are in `stgallen_corrected_votes_6.csv`, and results before and after the check are in `outputs/tables/TableS1d_Core_Before_After_Source_Check.csv`.
- **Two core questions with misplaced option text (`APCCC_2026_Part2_Q165` and `APCCC_2026_Part2_Q166`):** in Q165, part of the abstention label was attached to the most-voted option; in Q166, the opening words of one option were attached to the end of another. The models saw this text. Vote shares were not affected, and both questions are included in all results. Results without them are in `outputs/tables/TableS1c_Core_Without_Q165_Q166.csv`.
- **Longitudinal questions (`02_longitudinal_paradigm_shifts_95.jsonl`):** all 95 questions were checked against the source reports after the model runs. Seven were excluded: six had lost text that was needed to understand the question or the most-voted option, and one did not belong to its topic. One topic (primary radiotherapy in low-volume disease) was reclassified from complete reversal to stable consensus, because its only opposing vote concerned high-volume disease. The pack and the logs still hold all 95 questions. The result for every question is in `data/corpus_metadata/longitudinal_source_check_95.csv`, and results with all 95 questions are in `outputs/tables/TableS2b_Longitudinal_All95_Sensitivity.csv`.
- **Sources of the vote shares:** shares for APCCC 2015, 2017, 2019, and 2022 were read from the text of the articles; shares for APCCC 2021, 2024, Diagnostics 2025, and 2026 and for St. Gallen 2025 came from published tables, supplements, or the official interactive voting results. For APCCC 2015 and 2017, only questions whose shares could be reconstructed from the article text are included (93 of the 150 APCCC 2017 questions).
- **Ten questions on resource-limited settings (`03c_resource_limited_apac_10.jsonl`):** the most-voted option of every question comes from the cited report, but for five questions (`REG_03`, `REG_05`, `REG_06`, `REG_07`, `REG_10`) the shares of one or more other options are remainders or assumed values, **not reported votes**. Use only the most-voted option of these questions. The article reports only Top-1 agreement for this set; distribution measures for it in `outputs/` (JSD, entropy) should not be interpreted. Details for each question are in `data/corpus_metadata/resource_limited_10_vote_sources.csv`. The file name keeps its original `apac` label so that the scripts and logs still match.
- All expert voting distributions were extracted from publicly published aggregate consensus reports of APCCC (2015–2026), APCCC Diagnostics 2025, APCCC-NL 2026, APAC APCS 2025, and St. Gallen 2025. No individual patient data or copyrighted full-text journal PDFs are redistributed in this repository.
- Institutional review board approval and informed consent were not required because the study analysed published aggregate consensus voting statistics only.

## Funding

Supported by the Scientific Research Project of Anhui Provincial Health Commission (Grant No. `AHWJ:2025BAd20016`).

## Contact

Corresponding author: **Shanghu Wang, MD, PhD** (`wangshanghu@mail.ustc.edu.cn`), Department of Radiation Therapy, Anhui Chest Hospital, Hefei, Anhui 230026, China.
