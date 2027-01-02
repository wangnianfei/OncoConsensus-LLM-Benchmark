"""Corrections to the St. Gallen 2025 questions, applied before every analysis.

The question packs and raw logs are kept as they were sent and received. After the runs, all
129 St. Gallen questions were compared with the official voting slides: 20 were excluded and the
vote shares of 6 were corrected. See data/corpus_metadata/stgallen_source_check_129.csv and
stgallen_corrected_votes_6.csv. Standard library only.
"""
import copy
import csv
import math
from pathlib import Path

META = Path(__file__).resolve().parents[2] / "data" / "corpus_metadata"


def _rows(name):
    with (META / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


EXCLUDED = {r["uid"] for r in _rows("stgallen_source_check_129.csv") if r["used_in_analysis"] == "no"}
VOTES = {}
for _r in _rows("stgallen_corrected_votes_6.csv"):
    VOTES.setdefault(_r["uid"], {})[_r["option_letter_source"]] = int(_r["votes"])


def tier(pct):
    r = int(pct + 0.5)
    return "strong" if r >= 90 else "consensus" if r >= 75 else "near" if r >= 60 else "no"


def summary(votes):
    """Most-voted option, its share (%), consensus tier, and normalised entropy."""
    n = sum(votes.values())
    top = max(sorted(votes), key=votes.get)
    h = -sum(v / n * math.log2(v / n) for v in votes.values() if v) / math.log2(len(votes))
    return {"top": top, "pct": round(100 * votes[top] / n, 2), "tier": tier(100 * votes[top] / n), "entropy": round(h, 4), "n": n}


def correct_cards(cards):
    """Return the question cards without excluded questions and with corrected votes."""
    out = {}
    for uid, card in cards.items():
        if uid in EXCLUDED:
            continue
        if uid in VOTES:
            card = copy.deepcopy(card)
            votes, s, gt = VOTES[uid], summary(VOTES[uid]), card["ground_truth_human"]
            for o in card["options"]:
                v = votes[o["orig_letter"]]
                o.update(human_votes=v, human_prob=round(v / s["n"], 6), human_percent=round(100 * v / s["n"], 2))
            gt.update(top1_letter=next(o["letter"] for o in card["options"] if o["orig_letter"] == s["top"]),
                      orig_top1_letter=s["top"], top1_percent=s["pct"], agreement_band=s["tier"],
                      official_status="consensus" if s["tier"] in ("strong", "consensus") else "no consensus",
                      consensus_note="", normalized_entropy=s["entropy"], valid_voters=s["n"], total_panel_voters=s["n"], abstentions=0,
                      human_prob_by_letter={o["letter"]: o["human_prob"] for o in card["options"]})
        out[uid] = card
    return out
