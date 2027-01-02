#!/usr/bin/env python3
"""Write the prompts as sent and the questions behind the consensus reversals as plain CSV.

Outputs: data/csv/07_prompts_as_sent.csv (903 prompts), data/csv/08_longitudinal_questions.csv (95 questions),
outputs/tables/TableS2c_Reversals_Without_pN1_Topic.csv. Standard library only. Run after 08_build_open_csv.py.
"""
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/evaluation"))
sys.dont_write_bytecode = True
from run_apccc_eval import build_user_prompt, get_system_prompt  # the functions used for the model runs

D, P = ROOT / "data/csv", ROOT / "data/benchmark_packs"
PACKS = {"core_2025_2026": "01_main", "longitudinal": "02_", "netherlands_2026": "03a", "global_2024": "03b",
         "resource_limited": "03c", "wording_official": "04a", "wording_narrative": "04b"}


def read(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(p, rows):
    with p.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{p.relative_to(ROOT)}: {len(rows)} rows")


prompts = []
for s, prefix in PACKS.items():
    for line in next(P.glob(prefix + "*.jsonl")).open(encoding="utf-8"):
        c = json.loads(line)
        prompts.append({"question_set": s, "uid": c["uid"], "system_prompt": get_system_prompt(c), "user_prompt": build_user_prompt(c)})
assert len(prompts) == 903
write(D / "07_prompts_as_sent.csv", prompts)

Q = {r["uid"]: r for r in read(D / "01_questions.csv")}
V = defaultdict(list)
for r in read(D / "02_expert_votes.csv"):
    V[r["uid"]].append((float(r["expert_share_pct"]), r["option_text_for_models"]))
A = defaultdict(dict)
for r in read(D / "03_model_answers.csv"):
    if r["question_set"] == "longitudinal":
        A[r["uid"]][r["model_name"]] = r
clean = lambda t: re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f]", " ", t)).strip()
rows = []
for u in sorted((u for u in A), key=lambda u: (Q[u]["longitudinal_topic_id"], int(Q[u]["year"]), [int(x) for x in re.findall(r"\d+", u)])):
    q, a = Q[u], A[u]
    used = {r["used_in_analysis"] for r in a.values()}
    assert len(a) == 8 and len(used) == 1, u
    row = {"topic_id": q["longitudinal_topic_id"], "topic": q["longitudinal_topic"],
           "trajectory": q["longitudinal_trajectory"], "year": q["year"], "uid": u, "used_in_analysis": used.pop(),
           "period": "up to 2022" if int(q["year"]) <= 2022 else "2024-2026", "wording_status": q["wording_status"],
           "question_text_for_models": clean(q["question_text_for_models"]),
           "most_voted_option": clean(q["most_voted_option"]), "most_voted_share_pct": q["most_voted_share_pct"],
           "consensus_tier": q["consensus_tier"],
           "all_options_and_expert_shares": " | ".join(f"{clean(t)} [{s:g}%]" for s, t in sorted(V[u], key=lambda x: -x[0])),
           "n_models_matching_experts": sum(int(r["top1_match"]) for r in a.values())}
    row.update({f"{m}: choice": clean(r["selected_option_text"]) for m, r in a.items()})
    rows.append(row)
assert len(rows) == 95
write(D / "08_longitudinal_questions.csv", rows)

out = []
for m in next(iter(A.values())):
    rec = {"model": m}
    for label, skip in (("seven_topics", ()), ("without_pN1_topic", ("SHIFT_13",))):
        g = {"up to 2022": [], "2024-2026": []}
        for r in rows:
            if r["used_in_analysis"] == "yes" and r["trajectory"] == "Complete Reversal" and r["topic_id"] not in skip:
                g[r["period"]].append(int(A[r["uid"]][m]["top1_match"]))
        o, n = (100 * sum(x) / len(x) for x in (g["up to 2022"], g["2024-2026"]))
        rec.update({f"{label}_n_to_2022": len(g["up to 2022"]), f"{label}_n_2024_2026": len(g["2024-2026"]),
                    f"{label}_top1_to_2022_pct": round(o, 1), f"{label}_top1_2024_2026_pct": round(n, 1), f"{label}_difference_pp": round(n - o, 1)})
    out.append(rec)
write(ROOT / "outputs/tables/TableS2c_Reversals_Without_pN1_Topic.csv", out)
