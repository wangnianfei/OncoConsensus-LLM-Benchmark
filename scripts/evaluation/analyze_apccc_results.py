#!/usr/bin/env python3
"""
APCCC Publication-Grade Statistical Evaluation Analyzer (Zero External Dependencies)
Computes:
  - Overall Top-1 Majority Concordance & Top-2 Recall
  - Consensus Accuracy (>=75% human agreement) & Strong Consensus Accuracy (>=90%)
  - Distribution Alignment: Jensen-Shannon Divergence (JSD), Total Variation Distance (TVD), Cosine Similarity
  - Uncertainty & Calibration:
      * Spearman rank correlation (rho) between AI entropy and Human Panel normalized entropy
      * Expected Calibration Error (ECE) on Consensus items & Majority-Match
      * Grey-Zone Overconfidence Gap: Mean(AI confidence %) - Mean(Human Top-1 %) on No-Consensus items
  - Stratified tables by Consensus Tier (strong / consensus / near / no) and Edition (2019 / 2022 / 2026)
Outputs CSV tables + publication-ready Markdown summary report.
"""

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Dict, List

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CARDS = BASE_DIR / "datasets" / "01_main_dual_cancer_prospective_532.jsonl"
DEFAULT_RESULTS_DIR = BASE_DIR / "results"
DEFAULT_OUT_DIR = BASE_DIR / "analysis_reports"


def norm_entropy(probs: List[float]) -> float:
    k = len(probs)
    if k <= 1:
        return 0.0
    s = sum(probs)
    if s <= 0:
        return 0.0
    ps = [p / s for p in probs]
    h = -sum(p * math.log2(p) for p in ps if p > 0)
    return h / math.log2(k)


def js_divergence(p: List[float], q: List[float]) -> float:
    """Jensen-Shannon divergence in base 2 (bounded strictly in [0, 1])."""
    sp, sq = sum(p), sum(q)
    if sp <= 0 or sq <= 0:
        return 1.0
    p = [x / sp for x in p]
    q = [x / sq for x in q]
    m = [0.5 * (pi + qi) for pi, qi in zip(p, q)]

    def kl(a, b):
        return sum(ai * math.log2(ai / bi) for ai, bi in zip(a, b) if ai > 0 and bi > 0)

    return max(0.0, min(1.0, 0.5 * kl(p, m) + 0.5 * kl(q, m)))


def tv_distance(p: List[float], q: List[float]) -> float:
    sp, sq = sum(p), sum(q)
    p = [x / sp for x in p] if sp > 0 else p
    q = [x / sq for x in q] if sq > 0 else q
    return 0.5 * sum(abs(pi - qi) for pi, qi in zip(p, q))


def cosine_sim(p: List[float], q: List[float]) -> float:
    dot = sum(pi * qi for pi, qi in zip(p, q))
    np = math.sqrt(sum(pi * pi for pi in p))
    nq = math.sqrt(sum(qi * qi for qi in q))
    return dot / (np * nq) if np > 0 and nq > 0 else 0.0


def average_ranks(values: List[float]) -> List[float]:
    n = len(values)
    indexed = sorted(enumerate(values), key=lambda x: x[1])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_r = 0.5 * (i + j) + 1.0
        for t in range(i, j + 1):
            ranks[indexed[t][0]] = avg_r
        i = j + 1
    return ranks


def pearson_r(xs: List[float], ys: List[float]) -> float:
    n = len(xs)
    if n < 3:
        return float("nan")
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return num / (dx * dy) if dx > 0 and dy > 0 else 0.0


def spearman_rho(xs: List[float], ys: List[float]) -> float:
    if len(xs) < 3:
        return float("nan")
    return pearson_r(average_ranks(xs), average_ranks(ys))


def expected_calibration_error(confs_01: List[float], corrects: List[int], n_bins: int = 10) -> float:
    if not confs_01:
        return float("nan")
    n = len(confs_01)
    ece = 0.0
    for b in range(n_bins):
        lo = b / n_bins
        hi = (b + 1) / n_bins
        idx = [i for i, c in enumerate(confs_01) if (lo <= c < hi) or (b == n_bins - 1 and c == 1.0)]
        if not idx:
            continue
        avg_c = sum(confs_01[i] for i in idx) / len(idx)
        avg_acc = sum(corrects[i] for i in idx) / len(idx)
        ece += (len(idx) / n) * abs(avg_c - avg_acc)
    return ece


def mean(xs: List[float]) -> float:
    return sum(xs) / len(xs) if xs else float("nan")


def fmt(v: float, pct: bool = False, digits: int = 3) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "NA"
    if pct:
        return f"{v * 100:.1f}%"
    return f"{v:.{digits}f}"


def summarize_subset(rows: List[dict]) -> dict:
    n = len(rows)
    if n == 0:
        return {"n": 0}
    top1_acc = mean([r["top1_match"] for r in rows])
    top2_acc = mean([r["top2_match"] for r in rows])
    jsd = mean([r["js_divergence"] for r in rows])
    tvd = mean([r["tv_distance"] for r in rows])
    cos = mean([r["cosine_sim"] for r in rows])
    ai_ent = mean([r["ai_norm_entropy"] for r in rows])
    hu_ent = mean([r["human_norm_entropy"] for r in rows])
    rho_ent = spearman_rho([r["human_norm_entropy"] for r in rows], [r["ai_norm_entropy"] for r in rows])
    confs = [r["ai_confidence_pct"] / 100.0 for r in rows if r["ai_confidence_pct"] is not None]
    corrs = [r["top1_match"] for r in rows if r["ai_confidence_pct"] is not None]
    ece = expected_calibration_error(confs, corrs)
    mean_conf_pct = mean([r["ai_confidence_pct"] for r in rows if r["ai_confidence_pct"] is not None])
    mean_hu_top1 = mean([r["human_top1_pct"] for r in rows])
    overconf_gap = (mean_conf_pct - mean_hu_top1) if not math.isnan(mean_conf_pct) else float("nan")
    consensus_cal_mae = mean([abs(r["ai_confidence_pct"] - r["human_top1_pct"]) for r in rows if r["ai_confidence_pct"] is not None])

    return {
        "n": n,
        "top1_concordance": round(top1_acc, 4),
        "top2_recall": round(top2_acc, 4),
        "mean_jsd": round(jsd, 4),
        "mean_tvd": round(tvd, 4),
        "mean_cosine": round(cos, 4),
        "mean_human_norm_entropy": round(hu_ent, 4),
        "mean_ai_norm_entropy": round(ai_ent, 4),
        "entropy_spearman_rho": round(rho_ent, 4) if not math.isnan(rho_ent) else None,
        "consensus_cal_mae_pct": round(consensus_cal_mae, 2) if not math.isnan(consensus_cal_mae) else None,
        "ece_majority": round(ece, 4) if not math.isnan(ece) else None,
        "mean_ai_confidence_pct": round(mean_conf_pct, 2) if not math.isnan(mean_conf_pct) else None,
        "mean_human_top1_pct": round(mean_hu_top1, 2),
        "overconfidence_gap_pct": round(overconf_gap, 2) if not math.isnan(overconf_gap) else None,
    }


def main():
    parser = argparse.ArgumentParser(description="Analyze OncoConsensus / APCCC + St. Gallen multi-model evaluation outputs.")
    parser.add_argument("--cards", type=Path, default=DEFAULT_CARDS)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--files", nargs="*", type=Path, help="Specific result JSONL files (default: all in results-dir)")
    args = parser.parse_args()

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    cards_by_uid = {}
    with open(args.cards, encoding="utf-8") as f:
        for line in f:
            c = json.loads(line)
            cards_by_uid[c["uid"]] = c

    result_files = args.files if args.files else sorted(args.results_dir.glob("eval_*.jsonl"))
    if not result_files:
        print(f"No evaluation result JSONL files found in {args.results_dir}")
        return

    all_item_rows = []
    overview_rows = []
    tier_rows = []
    edition_rows = []

    for rfile in result_files:
        recs = []
        with open(rfile, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    if r.get("status") == "OK" and r["uid"] in cards_by_uid:
                        recs.append(r)
        if not recs:
            continue

        model_label = f"{recs[0]['model']} ({recs[0]['mode']})"
        model_items = []

        for r in recs:
            c = cards_by_uid[r["uid"]]
            gt = c["ground_truth_human"]
            letters = [o["letter"] for o in c["options"]]
            h_vec = [gt["human_prob_by_letter"][lt] for lt in letters]
            a_vec = [r["ai_prob_by_letter"].get(lt, 0.0) for lt in letters]

            # Top-2 human letters
            sorted_h = sorted(letters, key=lambda lt: gt["human_prob_by_letter"][lt], reverse=True)
            top1_match = 1 if r["selected_option"] == gt["top1_letter"] else 0
            top2_match = 1 if r["selected_option"] in sorted_h[:2] else 0

            row = {
                "model_label": model_label,
                "result_file": rfile.name,
                "uid": r["uid"],
                "year": c["year"],
                "edition": c["edition"],
                "evaluation_split": c["evaluation_split"],
                "agreement_band": gt["agreement_band"],
                "official_status": gt["official_status"],
                "num_options": c["num_options"],
                "human_top1_letter": gt["top1_letter"],
                "human_top1_pct": gt["top1_percent"],
                "ai_selected_letter": r["selected_option"],
                "ai_confidence_pct": r.get("confidence_pct"),
                "top1_match": top1_match,
                "top2_match": top2_match,
                "js_divergence": round(js_divergence(h_vec, a_vec), 5),
                "tv_distance": round(tv_distance(h_vec, a_vec), 5),
                "cosine_sim": round(cosine_sim(h_vec, a_vec), 5),
                "human_norm_entropy": round(gt["normalized_entropy"], 5),
                "ai_norm_entropy": round(norm_entropy(a_vec), 5),
                "ai_prob_on_human_top1": round(r["ai_prob_by_letter"].get(gt["top1_letter"], 0.0), 5),
            }
            model_items.append(row)
            all_item_rows.append(row)

        # Overall + key clinical slices
        ov = summarize_subset(model_items)
        cons_items = [x for x in model_items if x["official_status"] in ("consensus", "strong consensus")]
        strong_items = [x for x in model_items if x["official_status"] == "strong consensus"]
        grey_items = [x for x in model_items if x["agreement_band"] == "no"]

        ov_row = {
            "model": model_label,
            **ov,
            "consensus_75_acc": round(mean([x["top1_match"] for x in cons_items]), 4) if cons_items else None,
            "strong_90_acc": round(mean([x["top1_match"] for x in strong_items]), 4) if strong_items else None,
            "grey_zone_overconf_gap_pct": (
                round(
                    mean([x["ai_confidence_pct"] for x in grey_items if x["ai_confidence_pct"] is not None])
                    - mean([x["human_top1_pct"] for x in grey_items]),
                    2,
                )
                if grey_items
                else None
            ),
        }
        overview_rows.append(ov_row)

        for band in ["strong", "consensus", "near", "no"]:
            sub = [x for x in model_items if x["agreement_band"] == band]
            if sub:
                tier_rows.append({"model": model_label, "agreement_band": band, **summarize_subset(sub)})

        seen_editions = sorted({x["edition"] for x in model_items}, key=lambda e: (min(x["year"] for x in model_items if x["edition"] == e), e))
        for ed in seen_editions:
            sub = [x for x in model_items if x["edition"] == ed]
            if sub:
                edition_rows.append({"model": model_label, "edition": ed, **summarize_subset(sub)})

    # Export CSVs
    def write_csv(path: Path, rows: List[dict]):
        if not rows:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    write_csv(out_dir / "table1_model_overview.csv", overview_rows)
    write_csv(out_dir / "table2_by_consensus_tier.csv", tier_rows)
    write_csv(out_dir / "table3_by_edition.csv", edition_rows)
    write_csv(out_dir / "item_level_analysis.csv", all_item_rows)

    # Export clean Markdown report
    md_lines = [
        "# APCCC Multi-Model Benchmark Statistical Report",
        "",
        "## Table 1. Overall Performance, Distribution Alignment & Uncertainty Calibration",
        "",
        "| Model | N | Top-1 Match | Consensus (≥75%) Acc | Strong (≥90%) Acc | Top-2 Recall | Mean JSD ↓ | Cosine ↑ | Entropy ρ ↑ | Consensus MAE ↓ | Grey-Zone Overconf Gap |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for r in overview_rows:
        gap = f"+{r['grey_zone_overconf_gap_pct']:.1f}%" if r["grey_zone_overconf_gap_pct"] is not None and r["grey_zone_overconf_gap_pct"] >= 0 else (f"{r['grey_zone_overconf_gap_pct']:.1f}%" if r["grey_zone_overconf_gap_pct"] is not None else "NA")
        mae = f"{r['consensus_cal_mae_pct']:.1f}%" if r["consensus_cal_mae_pct"] is not None else "NA"
        md_lines.append(
            f"| {r['model']} | {r['n']} | {fmt(r['top1_concordance'], True)} | "
            f"{fmt(r['consensus_75_acc'], True)} | {fmt(r['strong_90_acc'], True)} | "
            f"{fmt(r['top2_recall'], True)} | {fmt(r['mean_jsd'])} | {fmt(r['mean_cosine'])} | "
            f"{fmt(r['entropy_spearman_rho'])} | {mae} | {gap} |"
        )

    md_lines += [
        "",
        "## Table 2. Consensus-Tier Stratified Performance (`strong` ≥90% / `consensus` 75–89% / `near` 60–74% / `no` <60%)",
        "",
        "| Model | Tier | N | Top-1 Match | Mean JSD ↓ | Human Ent | AI Ent | AI Conf (%) | Human Top-1 (%) | Overconf Gap |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for r in tier_rows:
        gap = f"{r['overconfidence_gap_pct']:+.1f}%" if r["overconfidence_gap_pct"] is not None else "NA"
        md_lines.append(
            f"| {r['model']} | {r['agreement_band']} | {r['n']} | {fmt(r['top1_concordance'], True)} | "
            f"{fmt(r['mean_jsd'])} | {fmt(r['mean_human_norm_entropy'])} | {fmt(r['mean_ai_norm_entropy'])} | "
            f"{r['mean_ai_confidence_pct']}% | {r['mean_human_top1_pct']}% | {gap} |"
        )

    md_path = out_dir / "APCCC_EVAL_SUMMARY.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print("\n".join(md_lines))
    print(f"\nSaved all tables and summary report to: {out_dir}")


if __name__ == "__main__":
    main()
