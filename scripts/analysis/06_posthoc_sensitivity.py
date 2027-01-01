#!/usr/bin/env python3
"""Post hoc sensitivity analyses for Supplementary Table 5 (2025-2026 core, N = 532).

Reads archived raw outputs only; standard library only; bootstrap seed fixed.
Writes outputs/publication_tables/Supplementary_Table5_Posthoc_Sensitivity.csv
"""
import csv, json, random
from math import comb, sqrt
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "outputs" / "publication_tables" / "Supplementary_Table5_Posthoc_Sensitivity.csv"
MODELS = ["claude-opus-5-6", "claude-sonnet-5-6", "gemini-4-neon", "gemini-3.8-flash", "gpt-6.3-astra",
          "gpt-6.2-sol", "deepseek-v4-pro_thinking-on", "deepseek-v4-pro_thinking-off"]

mean = lambda x: sum(x) / len(x)
load = lambda p: {r["uid"]: r for r in map(json.loads, p.open())}


def ranks(x):
    order, out, i = sorted(range(len(x)), key=x.__getitem__), [0.0] * len(x), 0
    while i < len(x):
        j = i
        while j + 1 < len(x) and x[order[j + 1]] == x[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return out


def spearman(a, b):
    a, b = ranks(a), ranks(b)
    ma, mb = mean(a), mean(b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / sqrt(
        sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))


def auc(score, label):
    r, n1 = ranks(score), sum(label)
    return (sum(x for x, y in zip(r, label) if y) - n1 * (n1 + 1) / 2) / (n1 * (len(label) - n1))


def boot(d, n=2000):
    rng = random.Random(2026)
    b = sorted(mean(rng.choices(d, k=len(d))) for _ in range(n))
    return f"{mean(d):.1f} ({b[int(.025 * n)]:.1f} to {b[int(.975 * n) - 1]:.1f})"


def fisher(a, b, c, d):
    n, r, k = a + b + c + d, a + b, a + c
    pm = lambda x: comb(r, x) * comb(n - r, k - x) / comb(n, k)
    return sum(p for p in map(pm, range(max(0, k - n + r), min(r, k) + 1)) if p <= pm(a) * (1 + 1e-9))


cards = load(REPO / "data/benchmark_packs/01_main_dual_cancer_prospective_532.jsonl")
U, truth = list(cards), {u: c["ground_truth_human"] for u, c in cards.items()}
band = {u: t["agreement_band"] for u, t in truth.items()}
grey = [u for u in U if band[u] not in ("strong", "consensus", "near")]
strong = [u for u in U if band[u] == "strong"]
part2 = [u for u in U if cards[u]["edition"] == "APCCC_2026_Part2"]
assert (len(U), len(grey), len(strong), len(part2)) == (532, 253, 39, 181)

rows = []
for m in MODELS:
    r = load(REPO / f"results/primary_australia_7224/01_main_prospective_532_single/eval_{m}_single_01_main_prospective_532.jsonl")
    hit = {u: 100 * (r[u]["selected_option"] == truth[u]["top1_letter"]) for u in U}
    conf = {u: r[u]["confidence_pct"] for u in U}
    share = {u: 100 * (r[u]["ai_prob_by_letter"][r[u]["selected_option"]]
                       - truth[u]["human_prob_by_letter"][r[u]["selected_option"]]) for u in U}
    tok = {u: (r[u].get("usage") or {}).get("reasoning_tokens") or 0 for u in U}
    has, lab = any(tok.values()), [u in set(grey) for u in U]
    ns, ng = sum(tok[u] > 0 for u in strong), sum(tok[u] > 0 for u in grey)
    rows.append({
        "model": m,
        "conf_minus_top1_grey_pp": boot([conf[u] - hit[u] for u in grey]),
        "pred_minus_actual_share_grey_pp": boot([share[u] for u in grey]),
        "part2_top1_pct": f"{mean([hit[u] for u in part2]):.1f}",
        "part2_grey_overconfidence_pp": f"{mean([conf[u] - truth[u]['top1_percent'] for u in part2 if u in set(grey)]):.1f}",
        "reasoned_strong_n39": ns if has else "", "reasoned_grey_n253": ng if has else "",
        "fisher_p": f"{fisher(ns, 39 - ns, ng, 253 - ng):.2g}" if has else "",
        "rho_tokens_confidence": f"{spearman(list(tok.values()), list(conf.values())):.2f}" if has else "",
        "auc_confidence": f"{auc([-conf[u] for u in U], lab):.2f}",
        "auc_tokens": f"{auc([tok[u] for u in U], lab):.2f}" if has else "",
    })
with OUT.open("w", newline="") as f:
    w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
print(OUT.read_text())
