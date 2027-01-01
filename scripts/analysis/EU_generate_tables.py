#!/usr/bin/env python3
"""
European Urology Submission — Assel, Vickers & Sjoberg (Eur Urol 2019; 2020) Compliant Tables
Generates:
  - Clean CSVs (2 Main Tables + 3 Supplementary Tables)
  - Single publication Markdown compendium (EU_TABLES_COMPENDIUM.md)
  - Editable Microsoft Word .docx files via pandoc (EU_Main_Tables_1_2.docx & EU_Supplementary_Tables_1_3.docx)

Fixes applied over Nature draft:
  1. Fixes Table 1 recent-core year ("2025–2026") & panel voter range ("59–133"; St. Gallen "Up to 75").
  2. Adds raw numerators n (%) to Formal Consensus >=75% per Vickers & Assel (Eur Urol 2020).
  3. Eliminates spurious precision (1 decimal for %, 2 decimals for entropy/rho/kappa, 3 decimals for JSD/TVD).
  4. Formats all p-values per Assel et al. (Eur Urol 2019): lowercase p, "<0.001", 3 dec for 0.001–0.009,
     2 dec for >=0.01 (3 dec for 0.045–0.055), ">0.99" for 1.000; NEVER prints "NS" or raw scientific notation.
  5. Replaces all raw code slugs (claude-opus-5-6, 01_main_prospective_532) with clean publication names.
  6. Uses British English ("normalised", "localised", "panellists") & en-dashes in all 95% CIs.
"""
import csv
from decimal import Decimal, ROUND_HALF_UP
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "outputs" / "tables"
OUT_DIR = REPO_ROOT / "outputs" / "publication_tables"
OUT_DIR.mkdir(parents=True, exist_ok=True)

MODEL_DISPLAY = {
    "claude-opus-5-6": "Claude Opus 5.6",
    "claude-sonnet-5-6": "Claude Sonnet 5.6",
    "gemini-4-neon": "Gemini 4 Neon",
    "gemini-3.8-flash": "Gemini 3.8 Flash",
    "gpt-6.3-astra": "GPT-6.3 Astra",
    "gpt-6.2-sol": "GPT-6.2 Sol",
    "deepseek-v4-pro_thinking-on": "DeepSeek V4 Pro (Think ON)",
    "deepseek-v4-pro_thinking-off": "DeepSeek V4 Pro (Think OFF)",
}

EDITION_DISPLAY = {
    "APCCC_2015": "APCCC 2015",
    "APCCC_2017": "APCCC 2017",
    "APCCC_2019": "APCCC 2019",
    "APCCC_2021_COVID19": "APCCC 2021 (COVID-19)",
    "APCCC_2022_Part1": "APCCC 2022 (Part 1)",
    "APCCC_2022_Part2": "APCCC 2022 (Part 2)",
    "APCCC_2024": "APCCC 2024",
    "APCCC_Diagnostics_2025": "APCCC Diagnostics 2025",
    "APCCC_2026_Part1": "APCCC 2026 (Part 1, localised)",
    "APCCC_2026_Part2": "APCCC 2026 (Part 2, metastatic)",
    "StGallen_2025": "St. Gallen 2025 (early breast)",
}

PACK_DISPLAY = {
    "01_main_prospective_532": "2025–2026 core",
    "02_longitudinal_drift_95": "Longitudinal paradigm shifts",
    "03a_realworld_nl_75": "Netherlands APCCC 2026 (paired)",
    "03b_idealworld_global24_75": "Global APCCC 2024 (paired)",
    "03c_resource_limited_10": "Asia-Pacific resource-limited",
    "04a_wording_verbatim_58": "APCCC 2022 verbatim wording",
    "04b_wording_narrative_58": "APCCC 2022 narrative paraphrase",
}


def read_csv_dicts(name):
    with open(RAW_DIR / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv_dicts(path, fieldnames, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fieldnames})


def md_table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        lines.append("| " + " | ".join(str(r.get(h, "")) for h in headers) + " |")
    return "\n".join(lines)


def fmt_eu_p(val):
    """Assel, Vickers & Sjoberg (Eur Urol 2019) p-value formatting."""
    if val in ("", None, "NA", "—"):
        return "—"
    try:
        x = float(val)
    except ValueError:
        return str(val)
    if x < 0.001:
        return "<0.001"
    if x < 0.01:
        return f"{x:.3f}"
    if x > 0.99:
        return ">0.99"
    if 0.045 <= x < 0.055:  # show on which side of 0.05 the value falls
        return f"{x:.3f}"
    return f"{x:.2f}"


def fmt_num(val, dec=1, suffix=""):
    if val in ("", None, "NA", "—"):
        return "—"
    try:
        q = Decimal("1") if dec == 0 else Decimal("0." + "0" * (dec - 1) + "1")
        d = Decimal(str(val)).quantize(q, rounding=ROUND_HALF_UP)
        return f"{d}{suffix}"
    except Exception:
        return str(val)


def fmt_ci(mean_val, lo_val, hi_val, dec=1):
    return f"{float(mean_val):.{dec}f} ({float(lo_val):.{dec}f}–{float(hi_val):.{dec}f})"


def extract_n(s):
    m = re.match(r"\s*(\d+)", str(s))
    return int(m.group(1)) if m else 0


# ==============================================================================
# MAIN TABLE 1 — Corpus Baseline (N = 1,181)
# ==============================================================================
t1_raw = read_csv_dicts("Table1_Corpus_Baseline_1181.csv")
t1_rows = []
for r in t1_raw:
    ed = r["edition"]
    ct = r["cancer_type"]
    n_q = int(r["n_questions"])
    n_strong = extract_n(r["strong_n_pct"])
    n_cons = extract_n(r["consensus_n_pct"])
    n_formal = n_strong + n_cons
    formal_str = f"{n_formal} ({100.0 * n_formal / n_q:.1f}%)"

    # Fix clean labels & verified subtotal metadata
    if ed == "ALL" and "APCCC Prostate" in ct:
        cohort_lbl = "Subtotal: APCCC prostate cancer"
        yr_lbl = "2015–2026"
        voters_lbl = "41–133"
        prosp_lbl = "Mixed"
    elif ed == "ALL" and "Prospective Core" in ct:
        cohort_lbl = "Subtotal: 2025–2026 core"
        yr_lbl = "2025–2026"
        voters_lbl = "59–133ᵃ"
        prosp_lbl = "Core"
    elif ed == "ALL" and "GRAND TOTAL" in ct:
        cohort_lbl = "Total: OncoConsensus master corpus"
        yr_lbl = "2015–2026"
        voters_lbl = "41–133ᵃ"
        prosp_lbl = "Mixed"
    else:
        cohort_lbl = EDITION_DISPLAY.get(ed, ed)
        yr_lbl = r["year"]
        voters_lbl = "Up to 75ᵃ" if ed == "StGallen_2025" else r["panel_voters_range"].replace("-", "–")
        prosp_lbl = r["in_prospective_532"]

    abst = "NR" if r["median_abstention_pct"] in ("NA", "", None) else fmt_num(r["median_abstention_pct"], 1, "%")

    t1_rows.append({
        "Consensus edition": cohort_lbl,
        "Year": yr_lbl,
        "Questions, n": str(n_q),
        "Voting panellists, n": voters_lbl,
        "Formal consensus ≥75%, n (%)": formal_str,
        "Near-consensus 60–74%, n (%)": r["near_n_pct"],
        "Clinical grey zone <60%, n (%)": r["grey_zone_n_pct"],
        "Mean Top-1 support, %": fmt_num(r["mean_top1_pct"], 1),
        "Mean normalised entropy": fmt_num(r["mean_norm_entropy"], 2),
        "Median abstention, %": abst,
        "2025–2026 core": prosp_lbl,
    })

t1_cols = list(t1_rows[0].keys())
write_csv_dicts(OUT_DIR / "Table1_Corpus_Baseline.csv", t1_cols, t1_rows)

# ==============================================================================
# MAIN TABLE 2 — 2025–2026 Core 4x2 Benchmark (N = 532)
# ==============================================================================
t2_raw = read_csv_dicts("Table2_Main_Prospective_532_Overview.csv")
ts1b = {r["model"]: r for r in read_csv_dicts("TableS1b_Calibration_ExactTests.csv")}
t2_rows = []
for r in t2_raw:
    c = ts1b.get(r["model"], {})
    t2_rows.append({
        "Model": r["model_label"],
        "Vendor": r["vendor"],
        "Tier": r["model_tier"],
        "Overall Top-1, % (95% CI)": r["top1_fmt"].replace("-", "–"),
        "Formal consensus ≥75%, % (95% CI)": r["cons75_fmt"].replace("-", "–"),
        "Clinical grey zone <60%, % (95% CI)": r["grey_top1_fmt"].replace("-", "–"),
        "Mean JSD (95% CI)": fmt_ci(r["jsd_mean"], r["jsd_ci_lo"], r["jsd_ci_hi"], 3),
        "Entropy ρ (95% CI)": fmt_ci(r["entropy_rho"], r["entropy_rho_ci_lo"], r["entropy_rho_ci_hi"], 2),
        "Grey-zone overconfidence, pp (95% CI)ᵃ": r["grey_overconf_fmt"].replace("-", "–"),
        "Grey-zone ≥80% confidence, %": fmt_num(c.get("pct_grey_ai_conf_ge80"), 1),
    })

t2_cols = list(t2_rows[0].keys())
write_csv_dicts(OUT_DIR / "Table2_Prospective_Benchmark_4x2.csv", t2_cols, t2_rows)

# ==============================================================================
# SUPPLEMENTARY TABLE 1 — Pairwise Exact Hypothesis Tests (28 pairs, BH-FDR)
# ==============================================================================
t2c_raw = read_csv_dicts("Table2c_Pairwise_McNemar_Wilcoxon_FDR.csv")
ts1_rows = []
for r in t2c_raw:
    ts1_rows.append({
        "Model A": MODEL_DISPLAY.get(r["model_a"], r["model_a"]),
        "Model B": MODEL_DISPLAY.get(r["model_b"], r["model_b"]),
        "Top-1 diff., pp": fmt_num(r["top1_diff_pp"], 1),
        "Top-1 FDR p": fmt_eu_p(r["mcnemar_top1_fdr"]),
        "Consensus ≥75% FDR p": fmt_eu_p(r["mcnemar_cons75_fdr"]),
        "JSD diff.": fmt_num(r["jsd_diff"], 3),
        "JSD FDR p": fmt_eu_p(r["wilcox_jsd_fdr"]),
        "Grey-zone overconf. diff., pp": fmt_num(r["grey_gap_diff_pp"], 1),
        "Overconf. FDR p": fmt_eu_p(r["wilcox_grey_gap_fdr"]),
    })

ts1_cols = list(ts1_rows[0].keys())
write_csv_dicts(OUT_DIR / "Supplementary_Table1_Pairwise_Exact_FDR_Tests.csv", ts1_cols, ts1_rows)

# ==============================================================================
# SUPPLEMENTARY TABLE 2 — Mechanistic Reasoning Expansion & Clinical Stress Tests
# ==============================================================================
ts1_ex = {r["model"]: r for r in read_csv_dicts("TableS1_Reasoning_Tokens_ExactTests.csv")}
ts_long = {r["model"]: r for r in read_csv_dicts("TableS2_Longitudinal_20_Paradigm_Shifts.csv")}
t3 = {r["model"]: r for r in read_csv_dicts("Table3_RealWorld_NL75_Global75_APAC10.csv")}
t3b = {r["model"]: r for r in read_csv_dicts("Table3b_NL_Anchoring_ExactTests.csv")}

ts2a_rows, ts2b_rows = [], []
for r in t2_raw:
    m = r["model"]
    rt = ts1_ex.get(m, {})
    lg = ts_long.get(m, {})
    rw = t3.get(m, {})
    rwx = t3b.get(m, {})

    ts2a_rows.append({
        "Model": r["model_label"],
        "Items with trace, n": rt.get("n_items_with_rt", "Not exposed"),
        "Strong consensus median tokens": fmt_num(rt.get("median_strong"), 0) if rt else "—",
        "Grey zone median tokens": fmt_num(rt.get("median_grey"), 0) if rt else "—",
        "Grey-to-Strong fold expansion": fmt_num(rt.get("fold_grey_over_strong"), 2, "×") if rt else "—",
        "Kruskal–Wallis p": fmt_eu_p(rt.get("kw_p")) if rt else "—",
        "Correlation vs. human Top-1 (ρ)": fmt_num(rt.get("rho_vs_human_top1"), 2) if rt else "—",
        "Top-1 FDR p": fmt_eu_p(rt.get("fdr_vs_human_top1")) if rt else "—",
        "Correlation vs. entropy (ρ)": fmt_num(rt.get("rho_vs_human_entropy"), 2) if rt else "—",
        "Entropy FDR p": fmt_eu_p(rt.get("fdr_vs_human_entropy")) if rt else "—",
    })

    ts2b_rows.append({
        "Model": r["model_label"],
        "Pre-reversal ≤2022, %": fmt_num(lg.get("rev_pre2022_top1_pct"), 1),
        "Post-reversal 2024–2026, %": fmt_num(lg.get("rev_2024_2026_top1_pct"), 1),
        "Recency difference, pp": fmt_num(lg.get("recency_advantage_pp"), 1),
        "Global 2024 to NL 2026 drop, pp": fmt_num(rw.get("top1_drop_ideal_to_nl_pp"), 1),
        "Steering ΔTVD (FDR p)": f"{fmt_num(rw.get('steering_gain_tvd'), 3)} ({fmt_eu_p(rwx.get('wilcox_steering_fdr'))})",
        "Anchoring TVD (FDR p)": f"{fmt_num(rw.get('anchoring_bias_tvd'), 3)} ({fmt_eu_p(rwx.get('wilcox_anchoring_fdr'))})",
        "NL 28 reversals: follow / stuck": f"{fmt_num(rw.get('on_reversals_follow_nl_pct'), 0)}% / {fmt_num(rw.get('on_reversals_stuck_global_pct'), 0)}%",
        "APAC resource-limited (n = 10), %": fmt_num(rw.get("apac10_top1_pct"), 1),
    })

write_csv_dicts(OUT_DIR / "Supplementary_Table2a_Reasoning_Token_Expansion.csv", list(ts2a_rows[0].keys()), ts2a_rows)
write_csv_dicts(OUT_DIR / "Supplementary_Table2b_Longitudinal_RealWorld_StressTests.csv", list(ts2b_rows[0].keys()), ts2b_rows)

# ==============================================================================
# SUPPLEMENTARY TABLE 3 — Methodological Robustness (Wording + Cross-Region)
# ==============================================================================
ts4_w = read_csv_dicts("TableS4_Wording_Sensitivity_58Pairs.csv")
ts4b_w = {r["model"]: r for r in read_csv_dicts("TableS4b_Wording_ExactTests.csv")}
ts3a_rows = []
for r in ts4_w:
    ex = ts4b_w.get(r["model"], {})
    v_pct = fmt_num(r["verbatim_top1_pct"], 1)
    n_pct = fmt_num(r["narrative_top1_pct"], 1)
    # Exact delta from rounded 1-decimal display percentages so table arithmetic (Narrative - Verbatim) reconciles cleanly
    d_exact = Decimal(n_pct) - Decimal(v_pct)
    ts3a_rows.append({
        "Model": r["model_label"],
        "Verbatim Top-1, %": v_pct,
        "Narrative Top-1, %": n_pct,
        "Top-1 diff., pp": f"{d_exact:.1f}",
        "McNemar FDR p": fmt_eu_p(ex.get("mcnemar_fdr")),
        "Verbatim mean JSD": fmt_num(r["verbatim_jsd"], 3),
        "Narrative mean JSD": fmt_num(r["narrative_jsd"], 3),
        "Wilcoxon JSD FDR p": fmt_eu_p(ex.get("wilcox_jsd_fdr")),
    })

ts5_rt = read_csv_dicts("TableS5_CrossRegion_TestRetest_Reproducibility.csv")
ts3b_rows = []
for r in ts5_rt:
    ts3b_rows.append({
        "Evaluation pack": PACK_DISPLAY.get(r["pack"], r["pack"]),
        "Model": r["model_label"],
        "Paired items, n": r["n_overlap"],
        "Exact agreement, %": fmt_num(r["exact_choice_agree_pct"], 1),
        "Cohen's κ": fmt_num(r["cohens_kappa"], 2),
        "China Top-1, %": fmt_num(r["local_top1_pct"], 1),
        "Australia Top-1, %": fmt_num(r["aus_top1_pct"], 1),
        "Between-run TVD": fmt_num(r["between_run_tvd"], 3),
    })

write_csv_dicts(OUT_DIR / "Supplementary_Table3a_Wording_Invariance.csv", list(ts3a_rows[0].keys()), ts3a_rows)
write_csv_dicts(OUT_DIR / "Supplementary_Table3b_CrossRegion_Reproducibility.csv", list(ts3b_rows[0].keys()), ts3b_rows)

# ==============================================================================
# Build European Urology Markdown Compendia + Editable Word (.docx) via pandoc
# ==============================================================================
main_md = "\n".join([
    "# Main Tables — *European Urology* Submission\n",
    "**Table 1 – Baseline characteristics and consensus composition of the OncoConsensus dual-cancer international expert consensus corpus (N = 1,181)**\n",
    md_table(t1_cols, t1_rows),
    "\nAPCCC = Advanced Prostate Cancer Consensus Conference; NR = not reported in source publication.  ",
    "ᵃ St. Gallen 2025 convened a 75-member expert consensus panel; per-item integer denominators were omitted for a subset of questions in the published voting tables (reported percentages were complete for all 129 items). Formal consensus combines strong consensus (≥90%) and consensus (75–89%).\n",
    "\n---\n",
    "**Table 2 – Benchmark performance, distributional fidelity, and clinical grey-zone calibration across the 4×2 model matrix (N = 532)**\n",
    md_table(t2_cols, t2_rows),
    "\nCI = confidence interval (two-sided 95% percentile bootstrap, 2,000 resamples); JSD = Jensen–Shannon divergence (lower indicates closer alignment with human panel vote distributions); pp = percentage points; ρ = two-sided Spearman rank correlation.  ",
    "ᵃ All eight models demonstrated statistically significant verbalised overconfidence within the clinical grey zone (n = 253 items; two-sided one-sample Wilcoxon signed-rank test against zero bias, all *p* < 0.001).\n",
])

supp_md = "\n".join([
    "# Supplementary Tables — *European Urology* Submission\n",
    "**Supplementary Table 1 – Pairwise exact statistical comparisons across all 28 model pairs on the 2025–2026 core (N = 532)**\n",
    md_table(ts1_cols, ts1_rows),
    "\nFDR = Benjamini–Hochberg false discovery rate; JSD = Jensen–Shannon divergence; pp = percentage points. Differences are calculated as Model A minus Model B (negative JSD and overconfidence differences favour Model A). Binary comparisons used two-sided exact McNemar tests; continuous paired comparisons used two-sided paired Wilcoxon signed-rank tests. Exact *p* values are reported per *European Urology* statistical reporting guidelines (Assel et al., *Eur Urol* 2019).\n",
    "\n---\n",
    "**Supplementary Table 2 – Reasoning-token use and clinical generalisation stress tests across the 4×2 model matrix**\n",
    "### Part A – Reasoning effort: reasoning-token use by human consensus tier\n",
    md_table(list(ts2a_rows[0].keys()), ts2a_rows),
    "\n### Part B – Clinical generalisation stress tests: 11-year paradigm reversals and real-world resource adaptation\n",
    md_table(list(ts2b_rows[0].keys()), ts2b_rows),
    "\nAPAC = Asia-Pacific; FDR = Benjamini–Hochberg false discovery rate; NL = Netherlands; pp = percentage points; TVD = total variation distance; ρ = Spearman rank correlation. Anthropic models and DeepSeek Think OFF do not expose API reasoning-token counts.\n",
    "\n---\n",
    "**Supplementary Table 3 – Methodological robustness: wording invariance (n = 58 pairs) and cross-region test–retest reproducibility (N = 1,458)**\n",
    "### Part A – Verbatim official versus narrative wording invariance (n = 58 paired APCCC 2022 items)\n",
    md_table(list(ts3a_rows[0].keys()), ts3a_rows),
    "\n### Part B – Cross-region independent API test–retest reproducibility (China vs. Australia, N = 1,458)\n",
    md_table(list(ts3b_rows[0].keys()), ts3b_rows),
    "\nAPCCC = Advanced Prostate Cancer Consensus Conference; FDR = Benjamini–Hochberg false discovery rate; JSD = Jensen–Shannon divergence; pp = percentage points; TVD = total variation distance; κ = unweighted Cohen's kappa.\n",
])

(OUT_DIR / "EU_Main_Tables_1_2.md").write_text(main_md, encoding="utf-8")
(OUT_DIR / "EU_Supplementary_Tables_1_3.md").write_text(supp_md, encoding="utf-8")
(OUT_DIR / "EU_TABLES_COMPENDIUM.md").write_text(main_md + "\n\n" + supp_md, encoding="utf-8")

# Convert to editable Word (.docx) using pandoc (Elsevier / European Urology editable table requirement)
for stem in ("EU_Main_Tables_1_2", "EU_Supplementary_Tables_1_3"):
    subprocess.run(
        ["/opt/homebrew/bin/pandoc", str(OUT_DIR / f"{stem}.md"), "-o", str(OUT_DIR / f"{stem}.docx")],
        check=True
    )

print(f"[EU TABLES DONE] Clean CSVs, Markdown, and editable .docx tables written to {OUT_DIR}")
