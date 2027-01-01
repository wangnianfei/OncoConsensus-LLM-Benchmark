#!/usr/bin/env python3
"""
Prepare data for Redesigned Supplementary Figure S1 (Zero-Void 3-Panel Error Architecture):
  Panel a: Error Multiplicity Spectrum (0 to 8 models missing, N = 532), stacked by Human Consensus Tier
  Panel b: 8x8 Pairwise Co-Failure Matrix (Jaccard error similarity & shared miss count; diagonal = total misses)
  Panel c: Per-Model Miss Anatomy (Unique miss [1 model] vs. Partial shared [2-6] vs. Universal blind spot [7-8])
"""
import csv
from collections import Counter, defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PLOT_DIR = REPO_ROOT / "outputs" / "plot_data"
IN_CSV = PLOT_DIR / "fig2_main_532_items.csv"

MODEL_ORDER = [
    "claude-opus-5-6",
    "claude-sonnet-5-6",
    "gemini-4-neon",
    "gpt-6.3-astra",
    "gemini-3.8-flash",
    "gpt-6.2-sol",
    "deepseek-v4-pro_thinking-on",
    "deepseek-v4-pro_thinking-off",
]
BAND_ORDER = ["strong", "consensus", "near", "no"]

rows = list(csv.DictReader(open(IN_CSV, encoding="utf-8")))
# Map item -> band and set of models that missed Top-1
item_band = {}
item_misses = defaultdict(set)
model_miss_items = defaultdict(set)

for r in rows:
    qid = r["uid"]
    m = r["model"]
    item_band[qid] = r["agreement_band"]
    hit = int(float(r["top1_match"]))
    if hit == 0:
        item_misses[qid].add(m)
        model_miss_items[m].add(qid)

all_qids = sorted(item_band.keys())
assert len(all_qids) == 532, f"Expected 532 items, got {len(all_qids)}"

# --- 1. Panel a: Error Multiplicity (0..8) x Consensus Tier ---
mult_counts = Counter()
mult_totals = Counter()
for qid in all_qids:
    k = len(item_misses[qid])
    b = item_band[qid]
    mult_counts[(k, b)] += 1
    mult_totals[k] += 1

with open(PLOT_DIR / "figS1v2_multiplicity.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["n_models_missed", "agreement_band", "count", "mult_total", "grey_pct"])
    for k in range(0, 9):
        tot = mult_totals[k]
        grey_pct = 100.0 * mult_counts[(k, "no")] / tot if tot else 0.0
        for b in BAND_ORDER:
            w.writerow([k, b, mult_counts[(k, b)], tot, round(grey_pct, 2)])

# --- 2. Panel b: 8x8 Pairwise Co-Failure Matrix (Jaccard + Shared Count) ---
with open(PLOT_DIR / "figS1v2_jaccard_matrix.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["model_row", "model_col", "is_diag", "shared_n", "union_n", "jaccard", "jaccard_pct"])
    for m1 in MODEL_ORDER:
        s1 = model_miss_items[m1]
        for m2 in MODEL_ORDER:
            s2 = model_miss_items[m2]
            inter = len(s1 & s2)
            union = len(s1 | s2)
            j = inter / union if union else 0.0
            w.writerow([m1, m2, int(m1 == m2), inter, union, round(j, 4), round(100.0 * j, 1)])

# --- 3. Panel c: Per-Model Miss Anatomy (Unique [1] vs Partial [2-6] vs Universal [7-8]) ---
with open(PLOT_DIR / "figS1v2_miss_anatomy.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["model", "category", "count", "total_misses", "share_pct", "grey_share_in_cat_pct"])
    for m in MODEL_ORDER:
        tot = len(model_miss_items[m])
        cat_items = {
            "Universal (\u22657 models)": [],
            "Partial shared (2\u20136 models)": [],
            "Model-unique (1 model only)": [],
        }
        for qid in model_miss_items[m]:
            k = len(item_misses[qid])
            if k >= 7:
                cat_items["Universal (\u22657 models)"].append(qid)
            elif k >= 2:
                cat_items["Partial shared (2\u20136 models)"].append(qid)
            else:
                cat_items["Model-unique (1 model only)"].append(qid)
        for cat, qlist in cat_items.items():
            cnt = len(qlist)
            g_pct = 100.0 * sum(1 for q in qlist if item_band[q] == "no") / cnt if cnt else 0.0
            w.writerow([m, cat, cnt, tot, round(100.0 * cnt / tot, 1), round(g_pct, 1)])

print("=== Panel a: Error Multiplicity (0..8) ===")
for k in range(0, 9):
    tot = mult_totals[k]
    g = mult_counts[(k, "no")]
    c75 = mult_counts[(k, "strong")] + mult_counts[(k, "consensus")]
    print(f"  k={k}: total={tot:3d} ({100*tot/532:4.1f}%) | Cons>=75%={c75:3d} ({100*c75/tot:4.1f}%) | Grey={g:3d} ({100*g/tot:4.1f}%)")

print("\n=== Panel c: Per-Model Miss Anatomy ===")
for m in MODEL_ORDER:
    tot = len(model_miss_items[m])
    u = sum(1 for q in model_miss_items[m] if len(item_misses[q]) == 1)
    p = sum(1 for q in model_miss_items[m] if 2 <= len(item_misses[q]) <= 6)
    univ = sum(1 for q in model_miss_items[m] if len(item_misses[q]) >= 7)
    print(f"  {m:30s}: total={tot:3d} | Univ(>=7)={univ:2d} | Partial(2-6)={p:2d} | Unique(1)={u:2d}")
