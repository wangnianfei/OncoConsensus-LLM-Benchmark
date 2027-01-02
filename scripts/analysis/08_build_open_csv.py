#!/usr/bin/env python3
"""Build the plain CSV tables in data/csv/ from the question packs and raw model logs.

Standard library only. Nothing is recalculated here except the per-answer scores,
which use the same functions as 01_run_full_statistical_analysis.py.
"""
import csv
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKS, META, OUT = ROOT / "data/benchmark_packs", ROOT / "data/corpus_metadata", ROOT / "data/csv"
AUS, CHN = ROOT / "results/primary_australia_7224", ROOT / "results/retest_china_1458"
OUT.mkdir(parents=True, exist_ok=True)


def load_module(name):
    spec = importlib.util.spec_from_file_location("m" + name[:2], ROOT / "scripts/analysis" / name)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


A = load_module("01_run_full_statistical_analysis.py")
B = load_module("03_prepare_supplementary_data.py")
EXCLUDED, CORRECTED = A.EXCLUDED, set(A.VOTES)  # result of the St. Gallen source check

# question_set name -> (pack file, results folder)
SETS = {
    "core_2025_2026": ("01_main_dual_cancer_prospective_532.jsonl", "01_main_prospective_532"),
    "longitudinal": ("02_longitudinal_paradigm_shifts_95.jsonl", "02_longitudinal_drift_95"),
    "netherlands_2026": ("03a_realworld_netherlands_nl2026_75.jsonl", "03a_realworld_nl_75"),
    "global_2024": ("03b_idealworld_global2024_matched_75.jsonl", "03b_idealworld_global24_75"),
    "resource_limited": ("03c_resource_limited_apac_10.jsonl", "03c_resource_limited_10"),
    "wording_official": ("04a_wording_sensitivity_2022_verbatim_58.jsonl", "04a_wording_verbatim_58"),
    "wording_narrative": ("04b_wording_sensitivity_2022_narrative_58.jsonl", "04b_wording_narrative_58"),
}
TIER = {
    "strong": "strong consensus (>=90%)", "consensus": "consensus (75-89%)",
    "near": "near-consensus (60-74%)", "no": "grey zone (<60%)",
}
SOURCE = {  # data_source_type -> (where the votes come from, is the wording the official wording?)
    "official_supplement_pdf_exact": ("official supplement (vote counts)", "official"),
    "official_interactive_json": ("official interactive voting results (vote counts)", "official"),
    "official_supplement_pptx_exact": ("official supplement (vote counts)", "official"),
    "official_supplement_pptx_chart": ("official supplement (shares; counts calculated from the total)", "official"),
    "official_supplement_live_pptx": ("official supplement (shares; counts calculated from the total)", "official"),
    "official_table_verbatim": ("published table (vote counts)", "official"),
    "official_nl_docx_paired": ("official supplement (percentages)", "official"),
    "manuscript_narrative_parsed": ("percentages stated in the article text", "reconstructed from article text"),
    "pdf_narrative_parsed": ("percentages stated in the article text", "reconstructed from article text"),
    "xml_narrative_parsed": ("percentages stated in the article text", "reconstructed from article text"),
}
MISPLACED = {"APCCC_2026_Part2_Q165", "APCCC_2026_Part2_Q166"}
ASSUMED = {f"APCCC_REGIONAL_REG_{n}" for n in ("03", "05", "06", "07", "10")}
UNCLEAR = {"it", "do so"}

def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(name, data):
    # utf-8-sig so that Excel shows accents and symbols correctly
    with (OUT / name).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]))
        w.writeheader()
        w.writerows(data)
    print(f"{name}: {len(data)} rows")


packs = {s: A.load_cards(PACKS / f) for s, (f, _) in SETS.items()}
corpus = A.load_cards(PACKS / "optional_full_11yr_apccc_1052.jsonl")
core = packs["core_2025_2026"]
core.update(A.correct_cards(core))  # corrected votes; the 20 excluded questions keep the values first extracted
breast = {u: c for u, c in core.items() if u not in corpus}
master = dict(corpus, **breast)  # 1,161 corpus questions + 20 excluded after the source check
extra = {u: c for s in ("netherlands_2026", "resource_limited", "wording_official") for u, c in packs[s].items()}
unique = dict(master, **extra)
assert len(master) == 1181 and len(unique) == 1324

src_q = {r["uid"]: r["question_or_context"] for r in rows(META / "apccc_master_complete_2015_2026_questions.csv")}
src_q.update({r["question_id"]: r["question_text"] for r in rows(META / "stgallen_2025_questions.csv")})
src_o = {(r["uid"], r["letter"]): r["label"] for r in rows(META / "apccc_master_complete_2015_2026_options.csv")}
src_o.update({(r["question_id"], "ABCDEFGHIJ"[int(r["option_index"]) - 1]): r["option_text"]
              for r in rows(META / "stgallen_2025_options.csv")})
check = {r["uid"]: r for r in rows(META / "longitudinal_source_check_95.csv")}
sg_check = {r["uid"]: r for r in rows(META / "stgallen_source_check_129.csv")}


def analysed_in(s, uid):
    return uid not in EXCLUDED and (s != "longitudinal" or check[uid]["used_in_analysis"] == "yes")


def source_check(uid):
    return "excluded (source error)" if uid in EXCLUDED else "votes corrected" if uid in CORRECTED else "no error known"


pair = {c["paired_nl_uid"]: u for u, c in packs["global_2024"].items()}
pair.update({u: n for n, u in pair.items()})
for u, c in packs["wording_official"].items():
    pair[u] = c["matched_narrative_uid"]
wording_pair = {c["matched_narrative_uid"]: u for u, c in packs["wording_official"].items()}


def orig(o):
    return o.get("orig_letter") or o["letter"]


# ---------------------------------------------------------------- 01 questions, 02 expert votes
q_rows, v_rows = [], []
for uid, c in unique.items():
    gt = c["ground_truth_human"]
    used = [s for s in SETS if uid in packs[s]]
    votes_from, wording = SOURCE.get(c.get("data_source_type"), ("see resource_limited_10_vote_sources.csv", "adapted by the authors"))
    notes = []
    if uid in MISPLACED:
        notes.append("Part of an option text was misplaced in the text sent to the models; votes not affected.")
    if uid in ASSUMED:
        notes.append("Only the share of the most-voted option is a reported value; other shares are remainders or assumed.")
    if uid in packs["longitudinal"] and check[uid]["used_in_analysis"] != "yes":
        notes.append("Longitudinal set: " + check[uid]["result_of_check"])
    if any(o["label"].strip().lower() in UNCLEAR for o in c["options"]):
        notes.append("One option text is only 'It' or 'Do so' (text lost during extraction).")
    if len(c["options"]) == 1:
        notes.append("Only one option is reported in the article (unanimous vote).")
    if uid in EXCLUDED | CORRECTED:
        notes.append(sg_check[uid]["result_of_check"])
    if uid in EXCLUDED:
        notes.append("Options, shares, and tier are shown as first extracted and are not valid.")
    total = sum(o["human_percent"] for o in c["options"])
    if abs(total - 100) > 1.5 and uid not in EXCLUDED:
        notes.append(f"Reported shares sum to {total:g}%; rescaled to 100% for distribution measures.")
    r = int(gt["top1_percent"] + 0.5)
    by_rule = "strong" if r >= 90 else "consensus" if r >= 75 else "near" if r >= 60 else "no"
    if by_rule != gt["agreement_band"]:
        notes.append("Tier follows the published consensus statement; the share calculated from counts is just below the cut-off. Not used in tier analyses.")
    longi = uid in packs["longitudinal"]
    analysed = [s for s in used if analysed_in(s, uid)]
    q_rows.append({
        "uid": uid,
        "conference": c["edition"],
        "year": c["year"],
        "cancer_type": "breast" if uid in breast else "prostate",
        "chapter": c.get("chapter_title") or c.get("clinical_domain") or "",
        "section": c.get("subgroup_title") or "",
        "question_source_text": src_q.get(uid, c["prompt_question"]),
        "question_text_for_models": c["prompt_question"],
        "clinical_assumptions_for_models": c["clinical_assumptions"],
        "wording_status": wording,
        "votes_taken_from": votes_from,
        "source_check": source_check(uid),
        "n_options": len(c["options"]),
        "panel_size": "" if uid in EXCLUDED else (gt.get("total_panel_voters") or ""),
        "valid_votes": "" if uid in EXCLUDED else (gt.get("valid_voters") if gt.get("valid_voters") is not None else ""),
        "abstentions": "" if uid in EXCLUDED else (gt.get("abstentions") if gt.get("abstentions") is not None else ""),
        "most_voted_option": next(o["label"] for o in c["options"] if o["letter"] == gt["top1_letter"]),
        "most_voted_share_pct": gt["top1_percent"],
        "consensus_tier": TIER[gt["agreement_band"]],
        "expert_entropy": gt["normalized_entropy"],
        "in_corpus": "yes" if uid in master and uid not in EXCLUDED else "no",
        "sent_to_models": "yes" if used else "no",
        "question_sets_sent": "; ".join(used),
        "question_sets_analysed": "; ".join(analysed),
        "clinical_domain_core_only": B.classify_subspecialty(c) if uid in core and uid not in EXCLUDED else "",
        "longitudinal_topic_id": check[uid]["shift_id"] if longi else "",
        "longitudinal_topic": check[uid]["clinical_topic"] if longi else "",
        "longitudinal_trajectory": check[uid]["final_trajectory"] if longi and check[uid]["used_in_analysis"] == "yes" else "",
        "paired_uid_netherlands_global": pair.get(uid, "") if uid in packs["netherlands_2026"] or uid in packs["global_2024"] else "",
        "paired_uid_wording": pair.get(uid, "") if uid in packs["wording_official"] else wording_pair.get(uid, ""),
        "notes": " ".join(notes),
    })
    narr = {orig(o): o["letter"] for o in packs["wording_narrative"][uid]["options"]} if uid in packs["wording_narrative"] else {}
    for o in sorted(c["options"], key=orig):
        v_rows.append({
            "uid": uid,
            "option_letter_source": orig(o),
            "option_letter_for_models": o["letter"],
            "option_letter_narrative_set": narr.get(orig(o), ""),
            "option_source_text": src_o.get((uid, orig(o)), o["label"]),
            "option_text_for_models": o["label"],
            "expert_votes": o["human_votes"] if o.get("human_votes") is not None and uid not in EXCLUDED else "",
            "expert_share_pct": o["human_percent"],
            "expert_share_used": gt["human_prob_by_letter"][o["letter"]],
            "is_most_voted": 1 if o["letter"] == gt["top1_letter"] else 0,
        })
write("01_questions.csv", q_rows)
write("02_expert_votes.csv", v_rows)


# ---------------------------------------------------------------- 03 answers, 04 wide table, 05 repeat runs
def answer_rows(base, country):
    out = []
    for s, (_, stem) in SETS.items():
        cards = packs[s]
        for m in A.MODEL_ORDER:
            path = base / f"{stem}_single" / f"eval_{m}_single_{stem}.jsonl"
            if not path.exists():
                continue
            recs = A.load_jsonl_map(path)
            for uid in sorted(recs):
                c, r = cards[uid], recs[uid]
                sc = A.score_item(c, r)
                lab = {o["letter"]: o for o in c["options"]}
                row = {
                    "question_set": s, "uid": uid, "model": m, "model_name": A.MODEL_INFO[m]["label"],
                    "vendor": A.MODEL_INFO[m]["vendor"], "run_location": country,
                    "source_check": source_check(uid),
                    "used_in_analysis": "yes" if analysed_in(s, uid) else "no",
                    "selected_letter": r["selected_option"],
                    "selected_option_text": lab[r["selected_option"]]["label"],
                    "expert_most_voted_letter": c["ground_truth_human"]["top1_letter"],
                    "expert_most_voted_text": lab[c["ground_truth_human"]["top1_letter"]]["label"],
                    "expert_most_voted_share_pct": c["ground_truth_human"]["top1_percent"],
                    "consensus_tier": TIER[c["ground_truth_human"]["agreement_band"]],
                    "top1_match": sc["top1_match"], "confidence_pct": r["confidence_pct"],
                    "confidence_minus_expert_share_pp": sc["overconf_gap"],
                    "jsd": sc["jsd"], "model_entropy": sc["ai_entropy"],
                }
                for k in "ABCDEFG":
                    row[f"predicted_share_{k}"] = r["ai_prob_by_letter"].get(k, "") if k in lab else ""
                row.update({
                    "rationale": r.get("clinical_rationale") or "",
                    "reasoning_tokens": sc["reasoning_tokens"],
                    "timestamp_utc": r.get("timestamp_utc", ""),
                })
                out.append(row)
    return out


ans = answer_rows(AUS, "Australia")
rep = answer_rows(CHN, "China")
assert len(ans) == 7224 and len(rep) == 1458
write("03_model_answers.csv", ans)
wide = {}
for r in ans:
    w = wide.setdefault((r["question_set"], r["uid"]), {
        "question_set": r["question_set"], "uid": r["uid"], "used_in_analysis": r["used_in_analysis"], "source_check": r["source_check"],
        "question": packs[r["question_set"]][r["uid"]]["prompt_question"],
        "options_and_expert_shares": " | ".join(
            f"{o['letter']}. {o['label']} [{o['human_percent']:g}%]" for o in packs[r["question_set"]][r["uid"]]["options"]),
        "consensus_tier": r["consensus_tier"], "expert_most_voted_letter": r["expert_most_voted_letter"],
        "expert_most_voted_share_pct": r["expert_most_voted_share_pct"]})
    w[f"{r['model_name']}: choice"] = r["selected_letter"]
    w[f"{r['model_name']}: confidence"] = r["confidence_pct"]
for w in wide.values():
    w["n_models_matching_experts"] = sum(w[f"{x['label']}: choice"] == w["expert_most_voted_letter"] for x in A.MODEL_INFO.values())
write("04_answers_side_by_side.csv", list(wide.values()))
write("05_repeat_run_answers.csv", rep)
