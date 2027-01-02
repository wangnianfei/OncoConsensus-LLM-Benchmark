#!/usr/bin/env python3
"""Recalculate the main results from the tables in data/csv/ only, and compare them with outputs/tables/.

Standard library only; does not read the JSON files. Usage: python3 scripts/analysis/09_reproduce_from_csv.py
Writes data/csv/06_reproduced_results.csv and exits with an error if any value differs.
"""
import csv
import math
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
D, T = ROOT / "data/csv", ROOT / "outputs/tables"


def read(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


Q = {r["uid"]: r for r in read(D / "01_questions.csv")}
ANS, REP = read(D / "03_model_answers.csv"), read(D / "05_repeat_run_answers.csv")
VOTE, VOTE_NARR, LETTER_SRC = defaultdict(dict), defaultdict(dict), defaultdict(dict)
for r in read(D / "02_expert_votes.csv"):
    VOTE[r["uid"]][r["option_letter_for_models"]] = float(r["expert_share_used"])
    LETTER_SRC[r["uid"]][r["option_letter_for_models"]] = r["option_letter_source"]
    if r["option_letter_narrative_set"]:
        VOTE_NARR[r["uid"]][r["option_letter_narrative_set"]] = float(r["expert_share_used"])


def norm(d):
    s = sum(d.values())
    return {k: v / s for k, v in d.items()} if s > 0 else {k: 1 / len(d) for k in d}


def entropy(p):
    return -sum(x * math.log2(x) for x in p.values() if x > 0) / math.log2(len(p)) if len(p) > 1 else 0.0


def jsd(p, q):
    kl = lambda a: sum(a[k] * math.log2(2 * a[k] / (p[k] + q[k])) for k in p if a[k] > 0)
    return (kl(p) + kl(q)) / 2


def tvd(p, q):
    return sum(abs(p[k] - q[k]) for k in p) / 2


def ranks(x):
    o, out, i = sorted(range(len(x)), key=x.__getitem__), [0] * len(x), 0
    while i < len(x):
        j = i
        while j + 1 < len(x) and x[o[j + 1]] == x[o[i]]:
            j += 1
        for k in range(i, j + 1):
            out[o[k]] = (i + j) / 2
        i = j + 1
    return out


def spearman(x, y):
    a, b = ranks(x), ranks(y)
    ma, mb = st.mean(a), st.mean(b)
    return sum((i - ma) * (j - mb) for i, j in zip(a, b)) / math.sqrt(sum((i - ma) ** 2 for i in a) * sum((j - mb) ** 2 for j in b))


def score(r):
    v = norm((VOTE_NARR if r["question_set"] == "wording_narrative" else VOTE)[r["uid"]])
    p = norm({k: max(0.0, float(r["predicted_share_" + k])) for k in v})
    r["hit"] = int(r["selected_letter"] == r["expert_most_voted_letter"])
    r["p"], r["jsd_"], r["ent"] = p, jsd(p, v), entropy(p)
    r["gap"] = float(r["confidence_pct"]) - float(r["expert_most_voted_share_pct"])
    return r


by = defaultdict(list)
for r in ANS:
    by[r["question_set"], r["model"]].append(score(r))
pct = lambda x: 100 * st.mean(x)
out, bad = [], 0


def check(table, model, measure, n, value, published, tol):
    global bad
    ok = abs(value - float(published)) <= tol
    bad += not ok
    out.append({"table": table, "model": model, "measure": measure, "n": n, "from_csv": round(value, 6),
                "in_repository": published, "agrees": "yes" if ok else "NO"})


def table(name, key="model"):
    return {r[key]: r for r in read(T / name)}


c = Counter((r["consensus_tier"].split(" (")[0]) for r in Q.values() if r["in_corpus"] == "yes")
g = [r for r in read(T / "Table1_Corpus_Baseline.csv") if r["edition"].startswith("GRAND") or r["cancer_type"].startswith("GRAND")][0]
check("Table1", "-", "corpus questions", 1161, sum(c.values()), g["n_questions"], 0)
check("Table1", "-", "grey-zone questions", 1161, c["grey zone"], g["grey_zone_n_pct"].split()[0], 0)

t2, t2s, t3, t4, t3b = (table(x) for x in ("Table2_Core_Overview.csv", "TableS2_Longitudinal_20_Paradigm_Shifts.csv",
                                      "Table3_RealWorld_NL75_Global75_APAC10.csv", "TableS4_Wording_Sensitivity_58Pairs.csv",
                                           "TableS3b_Cross_Cancer_Difference_Tests.csv"))
for m in t2:
    x = [r for r in by["core_2025_2026", m] if r["used_in_analysis"] == "yes"]
    tier = lambda *w: [r for r in x if r["consensus_tier"].startswith(w)]
    formal, grey = tier("strong", "consensus"), tier("grey")
    a = t2[m]
    breast = [r for r in x if Q[r["uid"]]["cancer_type"] == "breast"]
    prostate = [r for r in x if Q[r["uid"]]["cancer_type"] == "prostate"]
    check("TableS3b", m, "breast Top-1, %", len(breast), pct(r["hit"] for r in breast), t3b[m]["breast_top1_pct"], .006)
    check("TableS3b", m, "prostate Top-1, %", len(prostate), pct(r["hit"] for r in prostate), t3b[m]["prostate_top1_pct"], .006)
    check("Table2", m, "Top-1, %", len(x), pct(r["hit"] for r in x), a["top1_pct"], .006)
    check("Table2", m, "Top-1 formal consensus, %", len(formal), pct(r["hit"] for r in formal), a["cons75_pct"], .006)
    check("Table2", m, "Top-1 grey zone, %", len(grey), pct(r["hit"] for r in grey), a["grey_top1_pct"], .006)
    check("Table2", m, "mean JSD", len(x), st.mean(r["jsd_"] for r in x), a["jsd_mean"], .00001)
    check("Table2", m, "entropy Spearman rho", len(x), spearman([round(r["ent"], 5) for r in x], [float(Q[r["uid"]]["expert_entropy"]) for r in x]), a["entropy_rho"], .0002)
    check("Table2", m, "grey-zone overconfidence, pp", len(grey), st.mean(r["gap"] for r in grey), a["grey_overconf_gap"], .006)
    x = [r for r in by["longitudinal", m] if r["used_in_analysis"] == "yes"]
    rev = [r for r in x if Q[r["uid"]]["longitudinal_trajectory"] == "Complete Reversal"]
    old, new = ([r for r in rev if (int(Q[r["uid"]]["year"]) <= 2022) == e] for e in (True, False))
    check("TableS2", m, "longitudinal Top-1, %", len(x), pct(r["hit"] for r in x), t2s[m]["overall_top1_pct"], .00001)
    check("TableS2", m, "before reversal (to 2022), %", len(old), pct(r["hit"] for r in old), t2s[m]["rev_pre2022_top1_pct"], .00001)
    check("TableS2", m, "after reversal (2024-2026), %", len(new), pct(r["hit"] for r in new), t2s[m]["rev_2024_2026_top1_pct"], .00001)
    res = by["resource_limited", m]
    check("Table3", m, "resource-limited Top-1, %", len(res), pct(r["hit"] for r in res), t3[m]["apac10_top1_pct"], .06)
    for s, col in (("wording_official", "verbatim"), ("wording_narrative", "narrative")):
        x = by[s, m]
        check("TableS4", m, s + " Top-1, %", len(x), pct(r["hit"] for r in x), t4[m][col + "_top1_pct"], .006)
        check("TableS4", m, s + " mean JSD", len(x), st.mean(r["jsd_"] for r in x), t4[m][col + "_jsd"], .0001)
    # Netherlands and Global sets: options are compared by their letter in the source, ties go to the first option
    for s, col in (("global_2024", "global24_top1_pct"), ("netherlands_2026", "nl26_top1_pct")):
        h = []
        for r in by[s, m]:
            src = LETTER_SRC[r["uid"]]
            if s == "global_2024":
                v = {src[k]: round(VOTE[r["uid"]][k], 2) for k in src}
            else:
                v = {src[k]: VOTE[r["uid"]][k] for k in src}
            h.append(src[r["selected_letter"]] == max(sorted(v), key=v.get))
        check("Table3", m, s + " Top-1, %", len(h), pct(h), t3[m][col], .006)

first = {(r["question_set"], r["model"], r["uid"]): r for r in ANS}
pairs = defaultdict(list)
for r in REP:
    pairs[r["question_set"], r["model"]].append((score(r), first[r["question_set"], r["model"], r["uid"]]))
names = {"core_2025_2026": "01_main", "longitudinal": "02_", "netherlands_2026": "03a", "global_2024": "03b",
         "resource_limited": "03c", "wording_official": "04a", "wording_narrative": "04b"}
for a in read(T / "TableS5_CrossRegion_TestRetest_Reproducibility.csv"):
    p = next(v for (s, m), v in pairs.items() if m == a["model"] and a["pack"].startswith(names[s]))
    n = len(p)
    po = sum(x["selected_letter"] == y["selected_letter"] for x, y in p) / n
    ca, cb = Counter(x["selected_letter"] for x, _ in p), Counter(y["selected_letter"] for _, y in p)
    pe = sum(ca[k] * cb[k] for k in ca) / n ** 2
    check("TableS5", a["model"], a["pack"] + " exact agreement, %", n, 100 * po, a["exact_choice_agree_pct"], .006)
    check("TableS5", a["model"], a["pack"] + " kappa", n, 1.0 if pe == 1 else (po - pe) / (1 - pe), a["cohens_kappa"], .0001)
    check("TableS5", a["model"], a["pack"] + " between-run TVD", n, st.mean(tvd(x["p"], y["p"]) for x, y in p), a["between_run_tvd"], .00001)
    kept = [(x, y) for x, y in p if y["used_in_analysis"] == "yes"]
    check("TableS5", a["model"], a["pack"] + " Top-1 China, %", len(kept), pct(x["hit"] for x, _ in kept), a["local_top1_pct"], .006) if not a["pack"].startswith("03") else None
    check("TableS5", a["model"], a["pack"] + " Top-1 Australia, %", len(kept), pct(y["hit"] for _, y in kept), a["aus_top1_pct"], .006) if not a["pack"].startswith("03") else None

with (D / "06_reproduced_results.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
print(f"{len(out)} values recalculated from data/csv/; {len(out) - bad} agree with outputs/tables/, {bad} differ.")
for r in out:
    if r["agrees"] == "NO":
        print("  ", r)
sys.exit(bool(bad))
