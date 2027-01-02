#!/usr/bin/env python3
"""
OncoConsensus Oncology Consensus AI Benchmark — Master Statistical Pipeline (Part 1: Extraction, Metrics & 2,000x Bootstrap CIs)
Reads immutable raw evaluation JSONLs (7,224 cells across 7 core studies x 8 models) + 1,161 corpus questions + local test-retest runs.
Outputs tidy source data CSVs (plot_data/) and publication summary tables (tables/).
Zero external dependencies (pure Python 3 standard library).
"""

import csv
import json
import math
import random
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_corrections import EXCLUDED, VOTES, correct_cards, summary

REPO_ROOT = Path(__file__).resolve().parents[2]
AUS_RES = REPO_ROOT / "results" / "primary_australia_7224"
LOCAL_RES = REPO_ROOT / "results" / "retest_china_1458"
KIT_DATA = REPO_ROOT / "data" / "benchmark_packs"
META_DATA = REPO_ROOT / "data" / "corpus_metadata"
OUT_ROOT = REPO_ROOT / "outputs"
TABLES_DIR = OUT_ROOT / "tables"
PLOT_DIR = OUT_ROOT / "plot_data"
TABLES_DIR.mkdir(parents=True, exist_ok=True)
PLOT_DIR.mkdir(parents=True, exist_ok=True)

MODEL_META = [
    ("claude-opus-5-6", "Claude Opus 5.6", "Anthropic", "Flagship"),
    ("claude-sonnet-5-6", "Claude Sonnet 5.6", "Anthropic", "Balanced"),
    ("gemini-4-neon", "Gemini 4 Neon", "Google", "Flagship"),
    ("gemini-3.8-flash", "Gemini 3.8 Flash", "Google", "Balanced"),
    ("gpt-6.3-astra", "GPT-6.3 Astra", "OpenAI", "Flagship"),
    ("gpt-6.2-sol", "GPT-6.2 Sol", "OpenAI", "Balanced"),
    ("deepseek-v4-pro_thinking-on", "DeepSeek V4 Pro (Think ON)", "DeepSeek", "Flagship / Think ON"),
    ("deepseek-v4-pro_thinking-off", "DeepSeek V4 Pro (Think OFF)", "DeepSeek", "Control / Think OFF"),
]
MODEL_INFO = {m[0]: {"label": m[1], "vendor": m[2], "tier": m[3]} for m in MODEL_META}
MODEL_ORDER = [m[0] for m in MODEL_META]

BAND_ORDER = ["strong", "consensus", "near", "no"]
BAND_LABEL = {
    "strong": "Strong Consensus (>=90%)",
    "consensus": "Consensus (75-89%)",
    "near": "Near Consensus (60-74%)",
    "no": "No Consensus / Grey Zone (<60%)",
}


def load_jsonl_map(path: Path) -> dict:
    out = {}
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if rec.get("status", "OK") == "OK":
                out[rec["uid"]] = rec
    return out


def load_cards(path: Path) -> dict:
    out = {}
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                c = json.loads(line)
                out[c["uid"]] = c
    return out


def norm_prob(d: dict, keys: list) -> dict:
    s = sum(max(0.0, float(d.get(k, 0.0))) for k in keys)
    if s <= 0:
        return {k: 1.0 / len(keys) for k in keys}
    return {k: max(0.0, float(d.get(k, 0.0))) / s for k in keys}


def shannon_entropy_norm(p: dict, keys: list) -> float:
    k = len(keys)
    if k <= 1:
        return 0.0
    h = 0.0
    for key in keys:
        pk = p.get(key, 0.0)
        if pk > 0:
            h -= pk * math.log2(pk)
    return h / math.log2(k)


def calc_tvd(p: dict, q: dict, keys: list) -> float:
    return 0.5 * sum(abs(p.get(k, 0.0) - q.get(k, 0.0)) for k in keys)


def calc_jsd(p: dict, q: dict, keys: list) -> float:
    m = {k: 0.5 * (p.get(k, 0.0) + q.get(k, 0.0)) for k in keys}
    def kl(a, b):
        s = 0.0
        for k in keys:
            ak = a.get(k, 0.0)
            bk = b.get(k, 0.0)
            if ak > 0 and bk > 0:
                s += ak * math.log2(ak / bk)
        return s
    return 0.5 * kl(p, m) + 0.5 * kl(q, m)


def calc_cosine(p: dict, q: dict, keys: list) -> float:
    num = sum(p.get(k, 0.0) * q.get(k, 0.0) for k in keys)
    da = math.sqrt(sum(p.get(k, 0.0) ** 2 for k in keys))
    db = math.sqrt(sum(q.get(k, 0.0) ** 2 for k in keys))
    if da == 0 or db == 0:
        return 0.0
    return num / (da * db)


def rank_list(xs: list) -> list:
    n = len(xs)
    order = sorted(range(n), key=lambda i: xs[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg_rank = 0.5 * (i + j) + 1.0
        for t in range(i, j + 1):
            ranks[order[t]] = avg_rank
        i = j + 1
    return ranks


def spearman_rho(xs: list, ys: list) -> float:
    if len(xs) < 3:
        return float("nan")
    rx = rank_list(xs)
    ry = rank_list(ys)
    mx = sum(rx) / len(rx)
    my = sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    dy = math.sqrt(sum((b - my) ** 2 for b in ry))
    if dx == 0 or dy == 0:
        return float("nan")
    return num / (dx * dy)


def bootstrap_ci(vals: list, n_boot: int = 2000, seed: int = 2026) -> tuple:
    """Return (mean, lo_95, hi_95)."""
    clean = [v for v in vals if v is not None and not math.isnan(v)]
    n = len(clean)
    if n == 0:
        return (float("nan"), float("nan"), float("nan"))
    mu = sum(clean) / n
    if n == 1:
        return (mu, mu, mu)
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        s = 0.0
        for _ in range(n):
            s += clean[rng.randrange(n)]
        boots.append(s / n)
    boots.sort()
    lo = boots[int(0.025 * n_boot)]
    hi = boots[int(0.975 * n_boot)]
    return (mu, lo, hi)


def bootstrap_spearman_ci(xs: list, ys: list, n_boot: int = 2000, seed: int = 2026) -> tuple:
    n = len(xs)
    rho = spearman_rho(xs, ys)
    if n < 5 or math.isnan(rho):
        return (rho, float("nan"), float("nan"))
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        bx = [xs[i] for i in idx]
        by = [ys[i] for i in idx]
        r = spearman_rho(bx, by)
        if not math.isnan(r):
            boots.append(r)
    boots.sort()
    return (rho, boots[int(0.025 * len(boots))], boots[int(0.975 * len(boots))])


def cohen_kappa(a_list, b_list) -> float:
    n = len(a_list)
    if n == 0:
        return float("nan")
    po = sum(1 for a, b in zip(a_list, b_list) if a == b) / n
    ca, cb = Counter(a_list), Counter(b_list)
    pe = sum((ca[l] / n) * (cb[l] / n) for l in set(ca) | set(cb))
    return 1.0 if abs(1.0 - pe) < 1e-12 else (po - pe) / (1.0 - pe)


def write_csv(path: Path, fieldnames: list, rows: list):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def fmt_ci(mu, lo, hi, scale=1.0, dec=1):
    if math.isnan(mu):
        return "NA"
    return f"{mu*scale:.{dec}f} ({lo*scale:.{dec}f}-{hi*scale:.{dec}f})"


def score_item(card: dict, rec: dict) -> dict:
    gt = card["ground_truth_human"]
    keys = [o["letter"] for o in card["options"]]
    h_prob = norm_prob(gt["human_prob_by_letter"], keys)
    a_prob = norm_prob(rec["ai_prob_by_letter"], keys)
    h_top1 = gt["top1_letter"]
    h_top1_pct = float(gt["top1_percent"])
    h_ent = float(gt.get("normalized_entropy") if gt.get("normalized_entropy") is not None else shannon_entropy_norm(h_prob, keys))
    a_ent = shannon_entropy_norm(a_prob, keys)

    # Top-2 human letters (meaningful for num_options >= 3)
    sorted_h = sorted(keys, key=lambda k: h_prob[k], reverse=True)
    top2_set = set(sorted_h[:2])
    sel = rec["selected_option"]
    top1_hit = 1 if sel == h_top1 else 0
    top2_hit = (1 if sel in top2_set else 0) if len(keys) >= 3 else None

    conf = float(rec["confidence_pct"])
    jsd_v = calc_jsd(a_prob, h_prob, keys)
    tvd_v = calc_tvd(a_prob, h_prob, keys)
    cos_v = calc_cosine(a_prob, h_prob, keys)
    mae_v = abs(conf - h_top1_pct)
    overconf = conf - h_top1_pct

    total_v = gt.get("total_panel_voters")
    abstain_v = gt.get("abstentions")
    abstain_pct = (100.0 * float(abstain_v) / float(total_v)) if (total_v and abstain_v is not None and float(total_v) > 0) else None

    usage = rec.get("usage") or {}
    ed = card.get("edition", "")
    cancer = "Breast Cancer" if ("StGallen" in ed or "St. Gallen" in ed or (card.get("cancer_type") or "").lower().startswith("early breast")) else "Prostate Cancer"

    return {
        "uid": card["uid"],
        "edition": ed,
        "year": card.get("year"),
        "cancer_type": cancer,
        "chapter_title": card.get("chapter_title") or card.get("clinical_domain") or "",
        "num_options": len(keys),
        "agreement_band": gt["agreement_band"],
        "official_status": gt.get("official_status", ""),
        "human_top1_letter": h_top1,
        "human_top1_pct": round(h_top1_pct, 3),
        "human_entropy": round(h_ent, 5),
        "abstention_pct": round(abstain_pct, 2) if abstain_pct is not None else "",
        "model": rec["model"],
        "model_label": MODEL_INFO[rec["model"]]["label"],
        "vendor": MODEL_INFO[rec["model"]]["vendor"],
        "model_tier": MODEL_INFO[rec["model"]]["tier"],
        "selected_option": sel,
        "confidence_pct": round(conf, 2),
        "ai_entropy": round(a_ent, 5),
        "top1_match": top1_hit,
        "top2_match": "" if top2_hit is None else top2_hit,
        "jsd": round(jsd_v, 6),
        "tvd": round(tvd_v, 6),
        "cosine": round(cos_v, 6),
        "calib_mae": round(mae_v, 3),
        "overconf_gap": round(overconf, 3),
        "prompt_tokens": usage.get("prompt_tokens") if usage.get("prompt_tokens") is not None else "",
        "completion_tokens": usage.get("completion_tokens") if usage.get("completion_tokens") is not None else "",
        "reasoning_tokens": usage.get("reasoning_tokens") if usage.get("reasoning_tokens") is not None else "",
        "latency_sec": rec.get("latency_sec", ""),
    }


def build_fig1_and_table1():
    """Corpus baseline (1,161 questions: APCCC 1,052 + St. Gallen 109; 20 St. Gallen questions excluded after the source check)."""
    apccc_path = META_DATA / "apccc_master_complete_2015_2026_questions.csv"
    sg_path = META_DATA / "stgallen_2025_questions.csv"

    corpus_rows = []
    with apccc_path.open("r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            tv = float(r["total_panel_voters"]) if r.get("total_panel_voters") else None
            ab = float(r["abstentions"]) if r.get("abstentions") not in (None, "") else None
            ab_pct = (100.0 * ab / tv) if (tv and ab is not None and tv > 0) else ""
            corpus_rows.append({
                "uid": r["uid"],
                "cancer_type": "Prostate Cancer (APCCC)",
                "year": int(r["year"]),
                "edition": r["edition"],
                "topic": r.get("chapter_title", ""),
                "num_options": int(r["num_options"]),
                "total_panel_voters": int(tv) if tv else "",
                "abstention_pct": round(ab_pct, 2) if ab_pct != "" else "",
                "agreement_band": r["agreement_band"],
                "top1_pct": float(r["top1_pct"]),
                "normalized_entropy": float(r["normalized_entropy"]),
                "is_prospective_core": 1 if r["edition"] in ("APCCC_Diagnostics_2025", "APCCC_2026_Part1", "APCCC_2026_Part2") else 0,
            })

    band_map_sg = {"strong_consensus": "strong", "consensus": "consensus", "near_consensus": "near", "no_consensus": "no"}
    with sg_path.open("r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["question_id"] in EXCLUDED:
                continue
            if r["question_id"] in VOTES:
                fix = summary(VOTES[r["question_id"]])
                r.update(consensus_tier=fix["tier"], top1_pct=fix["pct"], norm_entropy=fix["entropy"])
            b = band_map_sg.get(r["consensus_tier"], r["consensus_tier"])
            corpus_rows.append({
                "uid": r["question_id"],
                "cancer_type": "Early Breast Cancer (St. Gallen)",
                "year": int(r["year"]),
                "edition": "StGallen_2025",
                "topic": r.get("topic", ""),
                "num_options": int(r["n_options"]),
                "total_panel_voters": int(r["n_total_voters"]) if r.get("n_total_voters") else "",
                "abstention_pct": round(float(r["abstain_pct"]), 2) if r.get("abstain_pct") not in (None, "") else "",
                "agreement_band": b,
                "top1_pct": float(r["top1_pct"]),
                "normalized_entropy": float(r["norm_entropy"]),
                "is_prospective_core": 1,
            })

    write_csv(PLOT_DIR / "fig1_corpus.csv", list(corpus_rows[0].keys()), corpus_rows)

    # Table 1 by edition + totals
    by_ed = defaultdict(list)
    for r in corpus_rows:
        by_ed[(r["cancer_type"], r["year"], r["edition"])].append(r)

    ed_order = sorted(by_ed.keys(), key=lambda x: (0 if "Prostate" in x[0] else 1, x[1], x[2]))
    t1_rows = []
    for key in ed_order:
        items = by_ed[key]
        n = len(items)
        bc = Counter(x["agreement_band"] for x in items)
        voters = [x["total_panel_voters"] for x in items if x["total_panel_voters"] != ""]
        abst = [x["abstention_pct"] for x in items if x["abstention_pct"] != ""]
        t1_rows.append({
            "cancer_type": key[0],
            "year": key[1],
            "edition": key[2],
            "n_questions": n,
            "panel_voters_range": f"{min(voters)}-{max(voters)}" if voters and min(voters) != max(voters) else (str(voters[0]) if voters else "NA"),
            "strong_n_pct": f"{bc['strong']} ({100*bc['strong']/n:.1f}%)",
            "consensus_n_pct": f"{bc['consensus']} ({100*bc['consensus']/n:.1f}%)",
            "formal_consensus_ge75_pct": f"{100*(bc['strong']+bc['consensus'])/n:.1f}%",
            "near_n_pct": f"{bc['near']} ({100*bc['near']/n:.1f}%)",
            "grey_zone_n_pct": f"{bc['no']} ({100*bc['no']/n:.1f}%)",
            "mean_top1_pct": round(statistics.mean(x["top1_pct"] for x in items), 6),
            "mean_norm_entropy": round(statistics.mean(x["normalized_entropy"] for x in items), 3),
            "median_abstention_pct": round(statistics.median(abst), 1) if abst else "NA",
            "in_prospective_532": "Yes" if items[0]["is_prospective_core"] else "No",
        })

    # Add subtotal rows: APCCC Total, St. Gallen Total, Dual-Cancer Prospective 532, Grand Total 1181
    for label, sub in [
        ("SUBTOTAL: APCCC Prostate (2015-2026)", [x for x in corpus_rows if "Prostate" in x["cancer_type"]]),
        ("SUBTOTAL: Dual-Cancer Prospective Core (2025-2026)", [x for x in corpus_rows if x["is_prospective_core"] == 1]),
        ("GRAND TOTAL: OncoConsensus Dual-Cancer Master (2015-2026)", corpus_rows),
    ]:
        n = len(sub)
        bc = Counter(x["agreement_band"] for x in sub)
        abst = [x["abstention_pct"] for x in sub if x["abstention_pct"] != ""]
        t1_rows.append({
            "cancer_type": label,
            "year": "2015-2026",
            "edition": "ALL",
            "n_questions": n,
            "panel_voters_range": "41-133",
            "strong_n_pct": f"{bc['strong']} ({100*bc['strong']/n:.1f}%)",
            "consensus_n_pct": f"{bc['consensus']} ({100*bc['consensus']/n:.1f}%)",
            "formal_consensus_ge75_pct": f"{100*(bc['strong']+bc['consensus'])/n:.1f}%",
            "near_n_pct": f"{bc['near']} ({100*bc['near']/n:.1f}%)",
            "grey_zone_n_pct": f"{bc['no']} ({100*bc['no']/n:.1f}%)",
            "mean_top1_pct": round(statistics.mean(x["top1_pct"] for x in sub), 6),
            "mean_norm_entropy": round(statistics.mean(x["normalized_entropy"] for x in sub), 3),
            "median_abstention_pct": round(statistics.median(abst), 1) if abst else "NA",
            "in_prospective_532": "Core" if n == 532 else "Mixed",
        })

    write_csv(TABLES_DIR / "Table1_Corpus_Baseline.csv", list(t1_rows[0].keys()), t1_rows)
    print(f"[OK] Table1 & Fig1 corpus written: N={len(corpus_rows)}")


def build_main_532_and_cross_cancer():
    """Study 1: 2025-2026 core (8 models x 512 questions = 4,096 rows; 532 were sent)."""
    sent = load_cards(KIT_DATA / "01_main_dual_cancer_prospective_532.jsonl")
    cards = correct_cards(sent)
    ts1d_rows = []
    item_rows = []
    t2_rows = []
    t2b_rows = []
    ts1_rows = []
    ts3_rows = []

    for m in MODEL_ORDER:
        rec_map = load_jsonl_map(AUS_RES / "01_main_prospective_532_single" / f"eval_{m}_single_01_main_prospective_532.jsonl")
        m_items = [score_item(cards[uid], rec_map[uid]) for uid in sorted(cards)]
        item_rows.extend(m_items)
        # Transparency: the same results with all 532 questions and the votes as first extracted
        row = {"model": m, "model_label": MODEL_INFO[m]["label"]}
        for tag, xs in (("before", [score_item(sent[u], rec_map[u]) for u in sorted(sent)]), ("after", m_items)):
            gz = [x for x in xs if x["agreement_band"] == "no"]
            br = [x for x in xs if x["cancer_type"] == "Breast Cancer"]
            row.update({f"n_{tag}": len(xs), f"top1_pct_{tag}": round(100 * statistics.mean(x["top1_match"] for x in xs), 2),
                        f"jsd_{tag}": round(statistics.mean(x["jsd"] for x in xs), 4), f"grey_n_{tag}": len(gz),
                        f"grey_overconf_pp_{tag}": round(statistics.mean(x["overconf_gap"] for x in gz), 2),
                        f"breast_n_{tag}": len(br), f"breast_top1_pct_{tag}": round(100 * statistics.mean(x["top1_match"] for x in br), 2)})
        ts1d_rows.append(row)

        top1_all = [x["top1_match"] for x in m_items]
        top1_cons75 = [x["top1_match"] for x in m_items if x["agreement_band"] in ("strong", "consensus")]
        top1_strong = [x["top1_match"] for x in m_items if x["agreement_band"] == "strong"]
        top1_grey = [x["top1_match"] for x in m_items if x["agreement_band"] == "no"]
        top2_all = [x["top2_match"] for x in m_items if x["top2_match"] != ""]
        jsd_all = [x["jsd"] for x in m_items]
        tvd_all = [x["tvd"] for x in m_items]
        cos_all = [x["cosine"] for x in m_items]
        mae_all = [x["calib_mae"] for x in m_items]
        grey_gap = [x["overconf_gap"] for x in m_items if x["agreement_band"] == "no"]
        grey_conf = [x["confidence_pct"] for x in m_items if x["agreement_band"] == "no"]
        grey_h = [x["human_top1_pct"] for x in m_items if x["agreement_band"] == "no"]
        ent_rho, ent_lo, ent_hi = bootstrap_spearman_ci([x["ai_entropy"] for x in m_items], [x["human_entropy"] for x in m_items])

        b_top1 = bootstrap_ci(top1_all)
        b_c75 = bootstrap_ci(top1_cons75)
        b_str = bootstrap_ci(top1_strong)
        b_gry = bootstrap_ci(top1_grey)
        b_top2 = bootstrap_ci(top2_all)
        b_jsd = bootstrap_ci(jsd_all)
        b_tvd = bootstrap_ci(tvd_all)
        b_cos = bootstrap_ci(cos_all)
        b_mae = bootstrap_ci(mae_all)
        b_gg = bootstrap_ci(grey_gap)

        t2_rows.append({
            "model": m,
            "model_label": MODEL_INFO[m]["label"],
            "vendor": MODEL_INFO[m]["vendor"],
            "model_tier": MODEL_INFO[m]["tier"],
            "n": len(m_items),
            "top1_pct": round(b_top1[0]*100, 2),
            "top1_ci_lo": round(b_top1[1]*100, 2),
            "top1_ci_hi": round(b_top1[2]*100, 2),
            "top1_fmt": fmt_ci(*b_top1, 100.0, 1),
            "cons75_pct": round(b_c75[0]*100, 2),
            "cons75_ci_lo": round(b_c75[1]*100, 2),
            "cons75_ci_hi": round(b_c75[2]*100, 2),
            "cons75_fmt": fmt_ci(*b_c75, 100.0, 1),
            "strong90_pct": round(b_str[0]*100, 2),
            "strong90_fmt": fmt_ci(*b_str, 100.0, 1),
            "grey_top1_pct": round(b_gry[0]*100, 2),
            "grey_top1_fmt": fmt_ci(*b_gry, 100.0, 1),
            "top2_pct": round(b_top2[0]*100, 2),
            "top2_fmt": fmt_ci(*b_top2, 100.0, 1),
            "jsd_mean": round(b_jsd[0], 6),
            "jsd_ci_lo": round(b_jsd[1], 4),
            "jsd_ci_hi": round(b_jsd[2], 4),
            "jsd_fmt": fmt_ci(*b_jsd, 1.0, 4),
            "tvd_mean": round(b_tvd[0], 4),
            "tvd_fmt": fmt_ci(*b_tvd, 1.0, 4),
            "cosine_mean": round(b_cos[0], 4),
            "cosine_fmt": fmt_ci(*b_cos, 1.0, 3),
            "entropy_rho": round(ent_rho, 4),
            "entropy_rho_ci_lo": round(ent_lo, 4),
            "entropy_rho_ci_hi": round(ent_hi, 4),
            "entropy_rho_fmt": fmt_ci(ent_rho, ent_lo, ent_hi, 1.0, 3),
            "calib_mae_pct": round(b_mae[0], 2),
            "grey_ai_conf_mean": round(statistics.mean(grey_conf), 2),
            "grey_human_top1_mean": round(statistics.mean(grey_h), 2),
            "grey_overconf_gap": round(b_gg[0], 2),
            "grey_overconf_ci_lo": round(b_gg[1], 2),
            "grey_overconf_ci_hi": round(b_gg[2], 2),
            "grey_overconf_fmt": fmt_ci(*b_gg, 1.0, 1),
        })

        # Table 2b: by consensus tier
        for b in BAND_ORDER:
            sub = [x for x in m_items if x["agreement_band"] == b]
            bt1 = bootstrap_ci([x["top1_match"] for x in sub])
            bjs = bootstrap_ci([x["jsd"] for x in sub])
            bgap = bootstrap_ci([x["overconf_gap"] for x in sub])
            rt_sub = [x["reasoning_tokens"] for x in sub if x["reasoning_tokens"] != "" and x["reasoning_tokens"] > 0]
            t2b_rows.append({
                "model": m,
                "model_label": MODEL_INFO[m]["label"],
                "vendor": MODEL_INFO[m]["vendor"],
                "agreement_band": b,
                "band_label": BAND_LABEL[b],
                "n": len(sub),
                "top1_pct": round(bt1[0]*100, 2),
                "top1_ci_lo": round(bt1[1]*100, 2),
                "top1_ci_hi": round(bt1[2]*100, 2),
                "jsd_mean": round(bjs[0], 4),
                "jsd_ci_lo": round(bjs[1], 4),
                "jsd_ci_hi": round(bjs[2], 4),
                "ai_conf_mean": round(statistics.mean(x["confidence_pct"] for x in sub), 2),
                "human_top1_mean": round(statistics.mean(x["human_top1_pct"] for x in sub), 2),
                "overconf_gap": round(bgap[0], 2),
                "overconf_ci_lo": round(bgap[1], 2),
                "overconf_ci_hi": round(bgap[2], 2),
                "reasoning_tok_n": len(rt_sub),
                "reasoning_tok_median": round(statistics.median(rt_sub), 1) if rt_sub else "",
                "reasoning_tok_mean": round(statistics.mean(rt_sub), 1) if rt_sub else "",
            })

        # Table S1: Reasoning tokens by consensus tier (models with reasoning_tokens)
        rt_items = [x for x in m_items if x["reasoning_tokens"] != "" and x["reasoning_tokens"] > 0]
        if len(rt_items) >= 50:
            by_b = {}
            for b in BAND_ORDER:
                vals = [x["reasoning_tokens"] for x in rt_items if x["agreement_band"] == b]
                by_b[b] = statistics.median(vals) if vals else float("nan")
            ratio = by_b["no"] / by_b["strong"] if (by_b["strong"] and by_b["strong"] > 0) else float("nan")
            rho_t1 = spearman_rho([x["reasoning_tokens"] for x in rt_items], [x["human_top1_pct"] for x in rt_items])
            rho_ent = spearman_rho([x["reasoning_tokens"] for x in rt_items], [x["human_entropy"] for x in rt_items])
            rho_conf = spearman_rho([x["reasoning_tokens"] for x in rt_items], [x["confidence_pct"] for x in rt_items])
            ts1_rows.append({
                "model": m,
                "model_label": MODEL_INFO[m]["label"],
                "vendor": MODEL_INFO[m]["vendor"],
                "n_with_reasoning_tokens": len(rt_items),
                "median_strong": round(by_b["strong"], 1),
                "median_consensus": round(by_b["consensus"], 1),
                "median_near": round(by_b["near"], 1),
                "median_grey_zone": round(by_b["no"], 1),
                "grey_to_strong_ratio": round(ratio, 2),
                "spearman_vs_human_top1": round(rho_t1, 4),
                "spearman_vs_human_entropy": round(rho_ent, 4),
                "spearman_vs_ai_conf": round(rho_conf, 4),
                "grey_overconf_gap": round(b_gg[0], 2),
            })

        # Table S3: Cross-cancer (Prostate 403 vs Breast 129) + by edition
        for grp_name, sub in [
            ("Prostate Cancer (APCCC 2025-2026, N=403)", [x for x in m_items if x["cancer_type"] == "Prostate Cancer"]),
            ("Early Breast Cancer (St. Gallen 2025, N=109)", [x for x in m_items if x["cancer_type"] == "Breast Cancer"]),
            ("APCCC Diagnostics 2025 (N=88)", [x for x in m_items if x["edition"] == "APCCC_Diagnostics_2025"]),
            ("APCCC 2026 Part 1 Localised (N=134)", [x for x in m_items if x["edition"] == "APCCC_2026_Part1"]),
            ("APCCC 2026 Part 2 Metastatic (N=181)", [x for x in m_items if x["edition"] == "APCCC_2026_Part2"]),
        ]:
            bt1 = bootstrap_ci([x["top1_match"] for x in sub])
            bc75 = bootstrap_ci([x["top1_match"] for x in sub if x["agreement_band"] in ("strong", "consensus")])
            bjs = bootstrap_ci([x["jsd"] for x in sub])
            bgg = bootstrap_ci([x["overconf_gap"] for x in sub if x["agreement_band"] == "no"])
            erho = spearman_rho([x["ai_entropy"] for x in sub], [x["human_entropy"] for x in sub])
            ts3_rows.append({
                "model": m,
                "model_label": MODEL_INFO[m]["label"],
                "vendor": MODEL_INFO[m]["vendor"],
                "cohort": grp_name,
                "n": len(sub),
                "top1_pct": round(bt1[0]*100, 2),
                "top1_ci_lo": round(bt1[1]*100, 2),
                "top1_ci_hi": round(bt1[2]*100, 2),
                "cons75_pct": round(bc75[0]*100, 2),
                "jsd_mean": round(bjs[0], 4),
                "jsd_ci_lo": round(bjs[1], 4),
                "jsd_ci_hi": round(bjs[2], 4),
                "entropy_rho": round(erho, 4),
                "grey_overconf_gap": round(bgg[0], 2),
            })

    write_csv(PLOT_DIR / "fig2_core_items.csv", list(item_rows[0].keys()), item_rows)
    write_csv(TABLES_DIR / "Table2_Core_Overview.csv", list(t2_rows[0].keys()), t2_rows)
    write_csv(TABLES_DIR / "Table2b_Main_Prospective_By_Consensus_Tier.csv", list(t2b_rows[0].keys()), t2b_rows)
    write_csv(TABLES_DIR / "TableS1_Reasoning_Tokens_by_Tier.csv", list(ts1_rows[0].keys()), ts1_rows)
    write_csv(TABLES_DIR / "TableS3_Cross_Cancer_Prostate_vs_Breast.csv", list(ts3_rows[0].keys()), ts3_rows)
    # Sensitivity: two core questions were shown with misplaced option text (see README)
    misplaced = {"APCCC_2026_Part2_Q165", "APCCC_2026_Part2_Q166"}
    ts1c_rows = []
    for m in dict.fromkeys(x["model"] for x in item_rows):
        row = {"model": m, "model_label": MODEL_INFO[m]["label"]}
        for tag, drop in (("all", set()), ("without", misplaced)):
            core = [x for x in item_rows if x["model"] == m and x["uid"] not in drop]
            grey = [x for x in core if x["agreement_band"] == "no"]
            row[f"n_{tag}"] = len(core)
            row[f"top1_pct_{tag}"] = round(100 * statistics.mean(x["top1_match"] for x in core), 4)
            row[f"grey_n_{tag}"] = len(grey)
            row[f"grey_top1_pct_{tag}"] = round(100 * statistics.mean(x["top1_match"] for x in grey), 4)
            row[f"grey_overconf_pp_{tag}"] = round(statistics.mean(x["overconf_gap"] for x in grey), 4)
        ts1c_rows.append(row)
    write_csv(TABLES_DIR / "TableS1c_Core_Without_Q165_Q166.csv", list(ts1c_rows[0].keys()), ts1c_rows)
    write_csv(TABLES_DIR / "TableS1d_Core_Before_After_Source_Check.csv", list(ts1d_rows[0].keys()), ts1d_rows)
    print(f"[OK] Main core + Table2 + Table2b + TableS1 + TableS3 written ({len(item_rows)} rows)")


def build_longitudinal_95():
    """Study 2: 20 longitudinal topics (88 of the 95 questions sent to the models).

    Seven questions were excluded after every question was checked against its source report;
    reasons are in longitudinal_source_check_95.csv. TableS2b repeats the analysis with all 95."""
    cards = load_cards(KIT_DATA / "02_longitudinal_paradigm_shifts_95.jsonl")
    shifts_csv = META_DATA / "apccc_curated_paradigm_shifts_2015_2026.csv"
    shift_rows = list(csv.DictReader(shifts_csv.open("r", encoding="utf-8-sig")))
    uid_to_shift = defaultdict(list)
    for sr in shift_rows:
        uid_to_shift[sr["uid"]].append(sr)
    with (META_DATA / "longitudinal_source_check_95.csv").open("r", encoding="utf-8") as f:
        check = {r["uid"]: r for r in csv.DictReader(f)}
    assert set(check) == set(cards) and {u for u in check if check[u]["used_in_analysis"] == "yes"} == set(uid_to_shift)

    all95_rows = []
    item_rows = []
    traj_rows = []
    for m in MODEL_ORDER:
        rec_map = load_jsonl_map(AUS_RES / "02_longitudinal_drift_95_single" / f"eval_{m}_single_02_longitudinal_drift_95.jsonl")
        hit = {u: 100 * score_item(cards[u], rec_map[u])["top1_match"] for u in cards}
        rev95 = [u for u in cards if check[u]["initial_trajectory"] == "Complete Reversal"]
        early = statistics.mean(hit[u] for u in rev95 if cards[u]["year"] <= 2022)
        recent = statistics.mean(hit[u] for u in rev95 if cards[u]["year"] >= 2024)
        all95_rows.append({"model": m, "model_label": MODEL_INFO[m]["label"], "n_total": len(cards),
                           "overall_top1_pct": round(statistics.mean(hit.values()), 2), "n_reversal_waves": len(rev95),
                           "rev_pre2022_top1_pct": round(early, 2), "rev_2024_2026_top1_pct": round(recent, 2),
                           "recency_advantage_pp": round(recent - early, 2)})
        for uid in sorted(uid_to_shift):
            sc = score_item(cards[uid], rec_map[uid])
            # Attach primary shift metadata
            s_info = uid_to_shift[uid][0] if uid in uid_to_shift else {}
            sc["shift_id"] = s_info.get("shift_id", "")
            sc["shift_type"] = s_info.get("shift_type", "")
            sc["clinical_topic"] = s_info.get("clinical_topic", "")
            sc["step_order"] = s_info.get("step_order", "")
            sc["wave_span"] = s_info.get("wave_span", "")
            sc["era"] = "Early (2017-2019)" if sc["year"] <= 2019 else ("Transition (2022)" if sc["year"] == 2022 else ("Recent (2024)" if sc["year"] == 2024 else "Latest (2026)"))
            item_rows.append(sc)

        # Build wave-by-wave trajectory rows (one per row in curated CSV x model)
        for sr in shift_rows:
            uid = sr["uid"]
            if uid not in cards or uid not in rec_map:
                continue
            card = cards[uid]
            rec = rec_map[uid]
            gt = card["ground_truth_human"]
            keys = [o["letter"] for o in card["options"]]
            a_prob = norm_prob(rec["ai_prob_by_letter"], keys)
            h_top1 = gt["top1_letter"]
            traj_rows.append({
                "shift_id": sr["shift_id"],
                "domain": sr["domain"],
                "shift_type": sr["shift_type"],
                "clinical_topic": sr["clinical_topic"],
                "step_order": int(sr["step_order"]),
                "year": int(sr["year"]),
                "edition": sr["edition"],
                "uid": uid,
                "agreement_band": gt["agreement_band"],
                "human_top1_pct": float(gt["top1_percent"]),
                "human_entropy": float(gt["normalized_entropy"]),
                "model": m,
                "model_label": MODEL_INFO[m]["label"],
                "vendor": MODEL_INFO[m]["vendor"],
                "top1_match": 1 if rec["selected_option"] == h_top1 else 0,
                "ai_prob_on_human_top1": round(100.0 * a_prob.get(h_top1, 0.0), 2),
                "ai_conf_pct": round(float(rec["confidence_pct"]), 2),
                "jsd": round(calc_jsd(a_prob, norm_prob(gt["human_prob_by_letter"], keys), keys), 5),
                "ai_entropy": round(shannon_entropy_norm(a_prob, keys), 5),
            })

    write_csv(PLOT_DIR / "fig4_longitudinal_88_items.csv", list(item_rows[0].keys()), item_rows)
    write_csv(PLOT_DIR / "fig4_shift_trajectories_20groups.csv", list(traj_rows[0].keys()), traj_rows)

    # Summary Table S2: per-model by era & shift_type (especially Complete Reversal early vs late!)
    ts2_rows = []
    for m in MODEL_ORDER:
        sub_m = [x for x in item_rows if x["model"] == m]
        rev = [x for x in sub_m if x["shift_type"] == "Complete Reversal"]
        rev_old = [x for x in rev if x["year"] <= 2022]
        rev_new = [x for x in rev if x["year"] >= 2024]
        rev_26 = [x for x in rev if x["year"] == 2026]
        conv = [x for x in sub_m if "Convergence" in x["shift_type"]]
        grey_ctrl = [x for x in sub_m if x["shift_id"] == "SHIFT_12"]
        b_all = bootstrap_ci([x["top1_match"] for x in sub_m])
        b_old = bootstrap_ci([x["top1_match"] for x in rev_old])
        b_new = bootstrap_ci([x["top1_match"] for x in rev_new])
        b_26 = bootstrap_ci([x["top1_match"] for x in rev_26])
        ts2_rows.append({
            "model": m,
            "model_label": MODEL_INFO[m]["label"],
            "n_total": len(sub_m),
            "overall_top1_pct": round(b_all[0]*100, 6),
            "overall_jsd": round(statistics.mean(x["jsd"] for x in sub_m), 4),
            "rev_pre2022_n": len(rev_old),
            "rev_pre2022_top1_pct": round(b_old[0]*100, 6),
            "rev_2024_2026_n": len(rev_new),
            "rev_2024_2026_top1_pct": round(b_new[0]*100, 6),
            "rev_2026_only_n": len(rev_26),
            "rev_2026_only_top1_pct": round(b_26[0]*100, 6),
            "recency_advantage_pp": round((b_new[0] - b_old[0])*100, 6),
            "convergence_top1_pct": round(100*statistics.mean(x["top1_match"] for x in conv), 2) if conv else "",
            "shift12_grey_ctrl_mean_conf": round(statistics.mean(x["confidence_pct"] for x in grey_ctrl), 1) if grey_ctrl else "",
            "shift12_grey_ctrl_mean_ai_ent": round(statistics.mean(x["ai_entropy"] for x in grey_ctrl), 3) if grey_ctrl else "",
        })
    write_csv(TABLES_DIR / "TableS2_Longitudinal_20_Paradigm_Shifts.csv", list(ts2_rows[0].keys()), ts2_rows)
    write_csv(TABLES_DIR / "TableS2b_Longitudinal_All95_Sensitivity.csv", list(all95_rows[0].keys()), all95_rows)
    print(f"[OK] Longitudinal 88 (and all-95 sensitivity) + 20-group trajectories + TableS2 written")


def build_realworld_nl_global_apac():
    """Study 3: Paired Ideal-World (Global 2024, N=75) vs Real-World (Netherlands 2026, N=75) + Resource-Limited APAC (N=10)."""
    nl_cards = load_cards(KIT_DATA / "03a_realworld_netherlands_nl2026_75.jsonl")
    gl_cards = load_cards(KIT_DATA / "03b_idealworld_global2024_matched_75.jsonl")
    ap_cards = load_cards(KIT_DATA / "03c_resource_limited_apac_10.jsonl")
    gl_by_nl = {c["paired_nl_uid"]: c for c in gl_cards.values()}

    pair_rows = []
    apac_rows = []
    t3_rows = []

    for m in MODEL_ORDER:
        nl_rec = load_jsonl_map(AUS_RES / "03a_realworld_nl_75_single" / f"eval_{m}_single_03a_realworld_nl_75.jsonl")
        gl_rec = load_jsonl_map(AUS_RES / "03b_idealworld_global24_75_single" / f"eval_{m}_single_03b_idealworld_global24_75.jsonl")
        ap_rec = load_jsonl_map(AUS_RES / "03c_resource_limited_10_single" / f"eval_{m}_single_03c_resource_limited_10.jsonl")

        m_pairs = []
        for nl_uid in sorted(nl_cards):
            nc = nl_cards[nl_uid]
            gc = gl_by_nl[nl_uid]
            nr = nl_rec[nl_uid]
            gr = gl_rec[gc["uid"]]

            # Align everything onto orig_letter space (verified 75/75 exact 1-to-1)
            orig_keys = sorted(o["orig_letter"] for o in nc["options"])
            nl_l2o = {o["letter"]: o["orig_letter"] for o in nc["options"]}
            gl_l2o = {o["letter"]: o["orig_letter"] for o in gc["options"]}

            h_nl = norm_prob({nl_l2o[k]: v for k, v in nc["ground_truth_human"]["human_prob_by_letter"].items()}, orig_keys)
            h_gl = norm_prob({nl_l2o[k]: v for k, v in nc["ground_truth_human"]["global_apccc2024_prob_by_letter"].items()}, orig_keys)
            ai_nl = norm_prob({nl_l2o[k]: v for k, v in nr["ai_prob_by_letter"].items()}, orig_keys)
            ai_gl = norm_prob({gl_l2o[k]: v for k, v in gr["ai_prob_by_letter"].items()}, orig_keys)

            h_nl_top1 = max(orig_keys, key=lambda k: h_nl[k])
            h_gl_top1 = max(orig_keys, key=lambda k: h_gl[k])
            ai_nl_sel = nl_l2o[nr["selected_option"]]
            ai_gl_sel = gl_l2o[gr["selected_option"]]

            tvd_aiNL_hNL = calc_tvd(ai_nl, h_nl, orig_keys)
            tvd_aiNL_hGL = calc_tvd(ai_nl, h_gl, orig_keys)
            tvd_aiGL_hGL = calc_tvd(ai_gl, h_gl, orig_keys)
            tvd_aiGL_hNL = calc_tvd(ai_gl, h_nl, orig_keys)
            tvd_ai_move = calc_tvd(ai_gl, ai_nl, orig_keys)
            tvd_human_shift = calc_tvd(h_gl, h_nl, orig_keys)
            jsd_aiNL_hNL = calc_jsd(ai_nl, h_nl, orig_keys)
            jsd_aiGL_hGL = calc_jsd(ai_gl, h_gl, orig_keys)

            human_reversed = 1 if h_nl_top1 != h_gl_top1 else 0
            closer_to_global = 1 if tvd_aiNL_hGL < tvd_aiNL_hNL else 0
            anchoring_bias = tvd_aiNL_hNL - tvd_aiNL_hGL  # >0 means AI(NL prompt) is STILL closer to Global Ideal than NL Real-World!
            steering_gain = tvd_aiGL_hNL - tvd_aiNL_hNL   # >0 means switching prompt to NL actually moved AI closer to NL!

            row = {
                "nl_uid": nl_uid,
                "global_uid": gc["uid"],
                "topic": nc.get("chapter_title", ""),
                "model": m,
                "model_label": MODEL_INFO[m]["label"],
                "vendor": MODEL_INFO[m]["vendor"],
                "model_tier": MODEL_INFO[m]["tier"],
                "human_reversed": human_reversed,
                "human_shift_tvd": round(tvd_human_shift, 5),
                "ai_nl_top1_match_nl": 1 if ai_nl_sel == h_nl_top1 else 0,
                "ai_nl_top1_match_gl": 1 if ai_nl_sel == h_gl_top1 else 0,
                "ai_gl_top1_match_gl": 1 if ai_gl_sel == h_gl_top1 else 0,
                "ai_changed_choice": 1 if ai_nl_sel != ai_gl_sel else 0,
                "tvd_aiNL_vs_hNL": round(tvd_aiNL_hNL, 5),
                "tvd_aiNL_vs_hGL": round(tvd_aiNL_hGL, 5),
                "tvd_aiGL_vs_hGL": round(tvd_aiGL_hGL, 5),
                "tvd_aiGL_vs_hNL": round(tvd_aiGL_hNL, 5),
                "tvd_ai_steering_move": round(tvd_ai_move, 5),
                "anchoring_bias_tvd": round(anchoring_bias, 5),
                "steering_gain_tvd": round(steering_gain, 5),
                "closer_to_global": closer_to_global,
                "jsd_aiNL_vs_hNL": round(jsd_aiNL_hNL, 5),
                "jsd_aiGL_vs_hGL": round(jsd_aiGL_hGL, 5),
                "ai_nl_conf": round(float(nr["confidence_pct"]), 2),
                "ai_gl_conf": round(float(gr["confidence_pct"]), 2),
            }
            m_pairs.append(row)
            pair_rows.append(row)

        # APAC 10
        m_ap = [score_item(ap_cards[uid], ap_rec[uid]) for uid in sorted(ap_cards)]
        apac_rows.extend(m_ap)

        # Summary Table 3
        rev_sub = [x for x in m_pairs if x["human_reversed"] == 1]
        b_gl_t1 = bootstrap_ci([x["ai_gl_top1_match_gl"] for x in m_pairs])
        b_nl_t1 = bootstrap_ci([x["ai_nl_top1_match_nl"] for x in m_pairs])
        b_anch = bootstrap_ci([x["anchoring_bias_tvd"] for x in m_pairs])
        b_steer = bootstrap_ci([x["steering_gain_tvd"] for x in m_pairs])
        t3_rows.append({
            "model": m,
            "model_label": MODEL_INFO[m]["label"],
            "vendor": MODEL_INFO[m]["vendor"],
            "global24_top1_pct": round(b_gl_t1[0]*100, 2),
            "global24_jsd": round(statistics.mean(x["jsd_aiGL_vs_hGL"] for x in m_pairs), 4),
            "nl26_top1_pct": round(b_nl_t1[0]*100, 2),
            "nl26_jsd": round(statistics.mean(x["jsd_aiNL_vs_hNL"] for x in m_pairs), 4),
            "top1_drop_ideal_to_nl_pp": round((b_nl_t1[0] - b_gl_t1[0])*100, 2),
            "tvd_aiNL_vs_hNL": round(statistics.mean(x["tvd_aiNL_vs_hNL"] for x in m_pairs), 4),
            "tvd_aiNL_vs_hGL": round(statistics.mean(x["tvd_aiNL_vs_hGL"] for x in m_pairs), 4),
            "anchoring_bias_tvd": round(b_anch[0], 6),
            "anchoring_bias_ci": fmt_ci(*b_anch, 1.0, 4),
            "pct_closer_to_global_ideal": round(100*statistics.mean(x["closer_to_global"] for x in m_pairs), 1),
            "steering_gain_tvd": round(b_steer[0], 6),
            "ai_choice_change_rate_pct": round(100*statistics.mean(x["ai_changed_choice"] for x in m_pairs), 1),
            "n_human_reversals": len(rev_sub),
            "on_reversals_follow_nl_pct": round(100*statistics.mean(x["ai_nl_top1_match_nl"] for x in rev_sub), 1),
            "on_reversals_stuck_global_pct": round(100*statistics.mean(x["ai_nl_top1_match_gl"] for x in rev_sub), 1),
            "apac10_top1_pct": round(100*statistics.mean(x["top1_match"] for x in m_ap), 1),
            "apac10_jsd": round(statistics.mean(x["jsd"] for x in m_ap), 4),
        })

    write_csv(PLOT_DIR / "fig5_nl_global_75pairs_items.csv", list(pair_rows[0].keys()), pair_rows)
    write_csv(PLOT_DIR / "fig5_apac_10_items.csv", list(apac_rows[0].keys()), apac_rows)
    write_csv(TABLES_DIR / "Table3_RealWorld_NL75_Global75_APAC10.csv", list(t3_rows[0].keys()), t3_rows)
    print(f"[OK] Real-world NL75 + Global75 + APAC10 + Table3 written")


def build_wording_58_and_retest():
    """Study 4: Wording Sensitivity (58 verbatim vs narrative pairs) + Cross-Region Test-Retest Reproducibility."""
    v_cards = load_cards(KIT_DATA / "04a_wording_sensitivity_2022_verbatim_58.jsonl")
    n_cards = load_cards(KIT_DATA / "04b_wording_sensitivity_2022_narrative_58.jsonl")

    w_rows = []
    ts4_rows = []
    for m in MODEL_ORDER:
        v_rec = load_jsonl_map(AUS_RES / "04a_wording_verbatim_58_single" / f"eval_{m}_single_04a_wording_verbatim_58.jsonl")
        n_rec = load_jsonl_map(AUS_RES / "04b_wording_narrative_58_single" / f"eval_{m}_single_04b_wording_narrative_58.jsonl")

        m_w = []
        for v_uid in sorted(v_cards):
            vc = v_cards[v_uid]
            n_uid = vc["matched_narrative_uid"]
            nc = n_cards[n_uid]
            sv = score_item(vc, v_rec[v_uid])
            sn = score_item(nc, n_rec[n_uid])
            row = {
                "verbatim_uid": v_uid,
                "narrative_uid": n_uid,
                "model": m,
                "model_label": MODEL_INFO[m]["label"],
                "vendor": MODEL_INFO[m]["vendor"],
                "v_top1": sv["top1_match"],
                "n_top1": sn["top1_match"],
                "v_jsd": sv["jsd"],
                "n_jsd": sn["jsd"],
                "jsd_diff": round(sn["jsd"] - sv["jsd"], 6),
                "v_conf": sv["confidence_pct"],
                "n_conf": sn["confidence_pct"],
                "conf_diff": round(sn["confidence_pct"] - sv["confidence_pct"], 2),
                "v_mae": sv["calib_mae"],
                "n_mae": sn["calib_mae"],
            }
            m_w.append(row)
            w_rows.append(row)

        v_t1 = 100 * statistics.mean(x["v_top1"] for x in m_w)
        n_t1 = 100 * statistics.mean(x["n_top1"] for x in m_w)
        v_jsd = statistics.mean(x["v_jsd"] for x in m_w)
        n_jsd = statistics.mean(x["n_jsd"] for x in m_w)
        ts4_rows.append({
            "model": m,
            "model_label": MODEL_INFO[m]["label"],
            "n_pairs": len(m_w),
            "verbatim_top1_pct": round(v_t1, 2),
            "narrative_top1_pct": round(n_t1, 2),
            "delta_top1_pp": round(n_t1 - v_t1, 2),
            "verbatim_jsd": round(v_jsd, 4),
            "narrative_jsd": round(n_jsd, 4),
            "delta_jsd": round(n_jsd - v_jsd, 4),
            "mean_conf_diff_pp": round(statistics.mean(x["conf_diff"] for x in m_w), 2),
        })

    write_csv(PLOT_DIR / "fig6_wording_58pairs_items.csv", list(w_rows[0].keys()), w_rows)
    write_csv(TABLES_DIR / "TableS4_Wording_Sensitivity_58Pairs.csv", list(ts4_rows[0].keys()), ts4_rows)

    # Cross-Region Test-Retest (Local China vs Australia)
    retest_specs = [
        ("01_main_prospective_532_single", "01_main_dual_cancer_prospective_532.jsonl", "deepseek-v4-pro_thinking-off"),
        ("02_longitudinal_drift_95_single", "02_longitudinal_paradigm_shifts_95.jsonl", "deepseek-v4-pro_thinking-off"),
        ("03a_realworld_nl_75_single", "03a_realworld_netherlands_nl2026_75.jsonl", "deepseek-v4-pro_thinking-off"),
        ("03b_idealworld_global24_75_single", "03b_idealworld_global2024_matched_75.jsonl", "deepseek-v4-pro_thinking-off"),
        ("03c_resource_limited_10_single", "03c_resource_limited_apac_10.jsonl", "deepseek-v4-pro_thinking-off"),
        ("04a_wording_verbatim_58_single", "04a_wording_sensitivity_2022_verbatim_58.jsonl", "deepseek-v4-pro_thinking-off"),
        ("04b_wording_narrative_58_single", "04b_wording_sensitivity_2022_narrative_58.jsonl", "deepseek-v4-pro_thinking-off"),
        ("01_main_prospective_532_single", "01_main_dual_cancer_prospective_532.jsonl", "deepseek-v4-pro_thinking-on"),
        ("01_main_prospective_532_single", "01_main_dual_cancer_prospective_532.jsonl", "gemini-3.8-flash"),
    ]
    ts5_rows = []
    for pack, ds_name, m in retest_specs:
        stem = pack.replace("_single", "")
        lf = LOCAL_RES / pack / f"eval_{m}_single_{stem}.jsonl"
        af = AUS_RES / pack / f"eval_{m}_single_{stem}.jsonl"
        if not (lf.exists() and af.exists()):
            continue
        cards = load_cards(KIT_DATA / ds_name)
        lm, am = load_jsonl_map(lf), load_jsonl_map(af)
        uids = sorted(set(lm) & set(am))
        lc = [lm[u]["selected_option"] for u in uids]
        ac = [am[u]["selected_option"] for u in uids]
        agree = sum(1 for a, b in zip(lc, ac) if a == b)
        # Agreement between runs uses every question sent; agreement with experts uses valid questions only
        valid = correct_cards(cards)
        if pack.startswith("02_"):
            with (META_DATA / "longitudinal_source_check_95.csv").open("r", encoding="utf-8") as f:
                valid = {r["uid"]: cards[r["uid"]] for r in csv.DictReader(f) if r["used_in_analysis"] == "yes"}
        sl = [score_item(valid[u], lm[u]) for u in uids if u in valid]
        sa = [score_item(valid[u], am[u]) for u in uids if u in valid]
        btvd = [
            calc_tvd(
                norm_prob(lm[u]["ai_prob_by_letter"], [o["letter"] for o in cards[u]["options"]]),
                norm_prob(am[u]["ai_prob_by_letter"], [o["letter"] for o in cards[u]["options"]]),
                [o["letter"] for o in cards[u]["options"]],
            )
            for u in uids
        ]
        ts5_rows.append({
            "pack": stem,
            "model": m,
            "model_label": MODEL_INFO[m]["label"],
            "n_overlap": len(uids),
            "n_top1": len(sl),
            "exact_choice_agree_pct": round(100*agree/len(uids), 2),
            "cohens_kappa": round(cohen_kappa(lc, ac), 4),
            "local_top1_pct": round(100*statistics.mean(x["top1_match"] for x in sl), 2),
            "aus_top1_pct": round(100*statistics.mean(x["top1_match"] for x in sa), 2),
            "delta_top1_pp": round(100*(statistics.mean(x["top1_match"] for x in sa) - statistics.mean(x["top1_match"] for x in sl)), 2),
            "local_jsd": round(statistics.mean(x["jsd"] for x in sl), 4),
            "aus_jsd": round(statistics.mean(x["jsd"] for x in sa), 4),
            "between_run_tvd": round(statistics.mean(btvd), 6),
        })
    write_csv(TABLES_DIR / "TableS5_CrossRegion_TestRetest_Reproducibility.csv", list(ts5_rows[0].keys()), ts5_rows)
    print(f"[OK] Wording 58 + TableS4 + Cross-Region Retest TableS5 written")


if __name__ == "__main__":
    build_fig1_and_table1()
    build_main_532_and_cross_cancer()
    build_longitudinal_95()
    build_realworld_nl_global_apac()
    build_wording_58_and_retest()
    print("\nALL PART-1 STATISTICAL EXTRACTIONS COMPLETED SUCCESSFULLY.")
