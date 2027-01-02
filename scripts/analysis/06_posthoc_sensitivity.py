#!/usr/bin/env python3
"""Post hoc sensitivity analyses for Supplementary Table 5 (2025-2026 core, N = 512).

Reads archived raw outputs only; standard library only; bootstrap seed fixed.
Writes outputs/publication_tables/Supplementary_Table5_Posthoc_Sensitivity.csv
"""
import csv, json, random
from math import comb, sqrt
from pathlib import Path

from source_corrections import correct_cards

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


def residual(y, xs):
    """Residual of y after least-squares adjustment for xs (Gram-Schmidt)."""
    basis = [[1.0] * len(y)]
    def strip(v):
        for q in basis:
            c = sum(a * b for a, b in zip(v, q)) / sum(a * a for a in q)
            v = [a - c * b for a, b in zip(v, q)]
        return v
    for x in xs:
        basis.append(strip(list(x)))
    return strip(list(y))


def pearson(a, b):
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


cards = correct_cards(load(REPO / "data/benchmark_packs/01_main_dual_cancer_prospective_532.jsonl"))
U, truth = list(cards), {u: c["ground_truth_human"] for u, c in cards.items()}
band = {u: t["agreement_band"] for u, t in truth.items()}
grey = [u for u in U if band[u] not in ("strong", "consensus", "near")]
strong = [u for u in U if band[u] == "strong"]
part2 = [u for u in U if cards[u]["edition"] == "APCCC_2026_Part2"]
assert (len(U), len(grey), len(strong), len(part2)) == (512, 238, 38, 181)

# Adjustment covariates for the token-plurality association (ranks of option count and prompt length)
ADJ = [ranks([cards[u]["num_options"] for u in U]),
       ranks([len(json.dumps([o["label"] for o in cards[u]["options"]]) + cards[u]["prompt_question"]
                  + cards[u]["clinical_assumptions"]) for u in U])]
PLUR = residual(ranks([truth[u]["top1_percent"] for u in U]), ADJ)
reversal = {r["model"]: r for r in csv.DictReader((REPO / "outputs/tables/TableS2_Longitudinal_20_Paradigm_Shifts.csv").open())}


def reversal_p(m):
    """Fisher exact test of Top-1 agreement in post- versus pre-reversal waves."""
    r = reversal[m]
    n1, n0 = int(r["rev_2024_2026_n"]), int(r["rev_pre2022_n"])
    k1, k0 = round(float(r["rev_2024_2026_top1_pct"]) * n1 / 100), round(float(r["rev_pre2022_top1_pct"]) * n0 / 100)
    return fisher(k1, n1 - k1, k0, n0 - k0)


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
        "reasoned_strong_n38": ns if has else "", "reasoned_grey_n238": ng if has else "",
        "fisher_p": f"{fisher(ns, 38 - ns, ng, 238 - ng):.2g}" if has else "",
        "rho_tokens_confidence": f"{spearman(list(tok.values()), list(conf.values())):.2f}" if has else "",
        "auc_confidence": f"{auc([-conf[u] for u in U], lab):.2f}",
        "auc_tokens": f"{auc([tok[u] for u in U], lab):.2f}" if has else "",
        "partial_rho_tokens_plurality": f"{pearson(residual(ranks(list(tok.values())), ADJ), PLUR):.2f}" if has else "",
        "reversal_fisher_p": f"{reversal_p(m):.2f}",
    })
with OUT.open("w", newline="") as f:
    w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
print(OUT.read_text())
