# Questions, expert votes, and model answers as CSV

These tables hold the study data in plain form (UTF-8; they open directly in Excel). They are built from the question packs and raw model logs by `scripts/analysis/08_build_open_csv.py`; files 07 and 08 are built by `10_build_prompts_and_reversals.py`.

| File | One row is | Rows |
| :--- | :--- | ---: |
| `01_questions.csv` | one question, with its text, classification, and use in the study | 1,324 |
| `02_expert_votes.csv` | one answer option, with the expert vote | 4,277 |
| `03_model_answers.csv` | one answer from one model (main runs) | 7,224 |
| `04_answers_side_by_side.csv` | one question as sent, with all eight models side by side | 903 |
| `05_repeat_run_answers.csv` | one answer from the repeat runs | 1,458 |
| `06_reproduced_results.csv` | one result recalculated from these tables and compared with `outputs/tables/` | 185 |
| `07_prompts_as_sent.csv` | the full system and user prompt of one question in one question set | 903 |
| `08_longitudinal_questions.csv` | one longitudinal question, with its topic, all expert votes, and the choice of each model | 95 |

`uid` links all tables.

## How the questions add up

- 1,161 corpus questions (`in_corpus = yes`): 1,052 APCCC and 109 St. Gallen 2025. All are used in the corpus description (Table 1).
- 20 further St. Gallen 2025 questions were sent to the models but excluded from every analysis after a check against the source slides (`source_check = excluded (source error)`).
- 143 other questions: 75 from the Netherlands 2026 panel, 10 on resource-limited settings, and 58 with the official APCCC 2022 wording. Total: 1,324.
- 848 of the 1,324 were sent to the models (`sent_to_models`). Some belong to more than one set, which gives 903 question-set entries x 8 models = 7,224 answers.

| `question_set` | Questions | Used for |
| :--- | ---: | :--- |
| `core_2025_2026` | 532 (512 analysed) | main analysis |
| `longitudinal` | 95 (88 analysed) | change of expert opinion over time |
| `netherlands_2026`, `global_2024` | 75 + 75 | paired comparison of national and global panels |
| `resource_limited` | 10 | resource-limited settings |
| `wording_official`, `wording_narrative` | 58 + 58 | effect of question wording |

## How the questions are classified

- **Consensus tier** (`consensus_tier`): share of the most-voted option, rounded to a whole number. Strong consensus >=90%, consensus 75-89%, near-consensus 60-74%, grey zone <60%. Abstentions are not counted.
- **Cancer type and conference**: from the source report.
- **Clinical domain** (`clinical_domain_core_only`): eight domains, assigned to the core questions by keyword rules in a fixed order; see `classify_subspecialty` in `scripts/analysis/03_prepare_supplementary_data.py`.
- **Longitudinal topic and trajectory**: 20 topics chosen by the authors; see `data/corpus_metadata/apccc_curated_paradigm_shifts_2015_2026.csv`. *Complete reversal* means that the most-voted answer changed between editions, not that formal consensus existed on both sides; see the main README.

## Question wording and votes

- `question_source_text` and `option_source_text` hold the text taken from the source. `question_text_for_models` and `option_text_for_models` hold the text used in the prompt.
- `wording_status`: `official` means that the question comes from an official supplement, table, or voting page. `reconstructed from article text` applies to APCCC 2015, 2017, 2019, and 2022, whose articles describe the votes in sentences. These are **not the original ballot questions**.
- Options were reordered before they were sent, so letters differ from the source. `option_letter_source` is the original letter. In 36 of the 58 `wording_narrative` questions the order differed again; use `option_letter_narrative_set` for that set.
- `expert_votes` is empty where the source gives percentages only. `expert_share_used` is the value used in the calculations.
- The full prompts are in `07_prompts_as_sent.csv`. They are built by `get_system_prompt` and `build_user_prompt` in `scripts/evaluation/run_apccc_eval.py`.

## Model answers

`selected_letter`, `confidence_pct`, `predicted_share_A` to `predicted_share_G` (expert vote predicted by the model, 0-1), and `rationale` come from the model. `top1_match`, `confidence_minus_expert_share_pp`, `jsd` (base 2), and `model_entropy` (0-1) are calculated. Complete raw responses are in `results/`.

## St. Gallen source check and known limits

On 1 January 2027, after the model runs, all 129 St. Gallen 2025 questions were compared with the official slides. The column `source_check` gives the result:

- `excluded (source error)`, 20 questions: for 19, the slide reports separate votes for several clinical scenarios, and the scenarios had been used as answer options; for one, the option text was garbled. Their options, shares, and tiers are shown as first extracted and are **not valid**. They have `used_in_analysis = no`.
- `votes corrected`, 6 questions: cumulative percentages had been read as separate vote shares. All tables here hold the corrected votes.

The result for each question is in `data/corpus_metadata/stgallen_source_check_129.csv`. Results before and after the check are in `outputs/tables/TableS1d_Core_Before_After_Source_Check.csv`. The repeat-run comparison of choices uses all questions sent; Top-1 agreement uses only the questions analysed.

Six `wording_narrative` questions have an option that reads only "It" or "Do so". Other limits are given in `notes`.

## Reproduce the results

```bash
python3 scripts/analysis/08_build_open_csv.py       # raw logs -> CSV
python3 scripts/analysis/09_reproduce_from_csv.py   # CSV -> results, compared with outputs/tables/
python3 scripts/analysis/10_build_prompts_and_reversals.py   # prompts and longitudinal questions
```

Only Python 3 is needed. Confidence intervals, significance tests, and figures are produced by `reproduce_all.sh`.
