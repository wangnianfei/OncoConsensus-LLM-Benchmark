#!/usr/bin/env python3
"""
Prepare verified plot-ready CSVs for Supplementary Figures S1, S2, and S3:
  - Fig S1: UpSet Error/Disagreement Intersection Matrix across 8 models (N = 532 prospective items)
  - Fig S2: 6-Dimensional Capability Radar / Polar Rose Profiles (8 models x 6 normalized dimensions)
  - Fig S3: 8 Clinical Oncology Subspecialty Domains x 8 Models Stratified Performance Matrix
"""

import csv
import json
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_corrections import correct_cards

REPO_ROOT = Path(__file__).resolve().parents[2]
PLOT_DIR = REPO_ROOT / "outputs" / "plot_data"
TAB_DIR = REPO_ROOT / "outputs" / "tables"
KIT_532 = REPO_ROOT / "data" / "benchmark_packs" / "01_main_dual_cancer_prospective_532.jsonl"

MODEL_ORDER = [
    "claude-opus-5-6",
    "claude-sonnet-5-6",
    "gemini-4-neon",
    "gemini-3.8-flash",
    "gpt-6.3-astra",
    "gpt-6.2-sol",
    "deepseek-v4-pro_thinking-on",
    "deepseek-v4-pro_thinking-off",
]

MODEL_SHORT = {
    "claude-opus-5-6": "Claude Opus 5.6",
    "claude-sonnet-5-6": "Claude Sonnet 5.6",
    "gemini-4-neon": "Gemini 4 Neon",
    "gemini-3.8-flash": "Gemini 3.8 Flash",
    "gpt-6.3-astra": "GPT-6.3 Astra",
    "gpt-6.2-sol": "GPT-6.2 Sol",
    "deepseek-v4-pro_thinking-on": "DeepSeek V4 (Think ON)",
    "deepseek-v4-pro_thinking-off": "DeepSeek V4 (Think OFF)",
}


def write_csv(path: Path, fieldnames: list, rows: list):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def classify_subspecialty(card: dict) -> str:
    """Clinically faithful, mutually exclusive classification into 8 oncology subspecialty domains."""
    ed = card.get("edition", "")
    chap = (card.get("chapter_title") or "").lower()
    stem = (card.get("prompt_question") or "").lower()
    opts = " ".join((o.get("label") or "").lower() for o in card.get("options", []))
    text = f"{chap} {stem} {opts}"

    # 1. Radioligand Therapy (177Lu-PSMA / RLT) — explicit chapter or core stem mention
    if "177lu" in chap or "radioligand" in chap or re.search(r"\b(177lu|lu-?177|lutetium|radioligand|actinium|225ac|psma-?rlt)\b", stem):
        return "Radioligand Therapy (177Lu-PSMA)"

    # 2. Supportive Care, Bone Health & Older Adults
    if any(k in chap for k in ("side effect", "bone protection", "osteoclast", "older breast")):
        return "Supportive, Bone & Geriatric"
    if re.search(r"\b(denosumab|zoledronic|bisphosphonate|osteoporosis|bone density|dexa|hot flash|fatigue|cardiotox|fracture|geriatric|frail|life expectancy)\b", stem):
        return "Supportive, Bone & Geriatric"

    # 3. Diagnostics, Staging & Molecular Imaging
    if ed == "APCCC_Diagnostics_2025":
        return "Diagnostics & Molecular Imaging"
    if re.search(r"\b(psma pet|pet/ct|mp-?mri|mri|biopsy|screening|psa threshold|staging|imaging|ct scan|bone scan|terminology)\b", stem) and not re.search(r"\b(treat|therapy|radiotherapy|radiation|surgery|prostatectomy|adt|arpi|olaparib|docetaxel)\b", stem):
        return "Diagnostics & Molecular Imaging"

    # 4. Targeted Therapy, Biomarkers & Genetics
    if any(k in chap for k in ("genetic", "genomic")):
        return "Targeted Therapy & Biomarkers"
    if re.search(r"\b(brca|hrr|parp|olaparib|niraparib|talazoparib|rucaparib|germline|somatic|decipher|oncotype|mammaprint|her2|trastuzumab|t-dxd|cdk4/6|abemaciclib|ribociclib|palbociclib|pembrolizumab|immunotherapy|checkpoint|pten|msi-h|brca1|brca2|gene expression|biomarker|ctdna)\b", text):
        return "Targeted Therapy & Biomarkers"

    # 5. Radiation Therapy
    if "radiation therapy" in chap:
        return "Radiation Therapy"
    if re.search(r"\b(radiotherapy|radiation|sbrt|sabrt|mdt|metastasis-directed|salvage rt|adjuvant rt|pelvic nodal irradi|brachytherapy|boost|hypofraction|pmrt|rni|whole-breast|partial breast)\b", stem):
        return "Radiation Therapy"

    # 6. Surgery & Local Resection
    if any(k in chap for k in ("surgery", "ductal carcinoma in situ")):
        return "Surgery & Local Management"
    if re.search(r"\b(prostatectomy|plnd|lymph node dissection|axillary|sentinel lymph|slnb|mastectomy|lumpectomy|breast-conserving|re-excision|margin|dcis|surgical)\b", stem):
        return "Surgery & Local Management"

    # 7. Chemotherapy & Systemic Intensification (AVPC/NEPC/Docetaxel/Cabazitaxel/Triplet/Chemo)
    if "aggressive variant" in chap or "neuroendocrine" in chap:
        return "Chemotherapy & Intensification"
    if re.search(r"\b(docetaxel|cabazitaxel|triplet|carboplatin|cisplatin|etoposide|chemotherapy|anthracycline|taxane|paclitaxel|capecitabine|avpc|neuroendocrine)\b", stem):
        return "Chemotherapy & Intensification"

    # 8. Hormonal / Endocrine Therapy & ADT/ARPI (remainder of mHSPC/mCRPC/BCR/HR+ breast endocrine)
    return "Hormonal / Endocrine & ARPI"


def main():
    # Load core cards
    cards = {}
    with KIT_532.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                c = json.loads(line)
                cards[c["uid"]] = c
    cards = correct_cards(cards)
    N = len(cards)

    # Load item-level 532 scores (4,096 rows)
    items = list(csv.DictReader((PLOT_DIR / "fig2_core_items.csv").open("r", encoding="utf-8")))
    by_uid = defaultdict(dict)
    for r in items:
        by_uid[r["uid"]][r["model"]] = r

    # ------------------------------------------------------------------
    # 1. Fig S1: UpSet Error/Disagreement Intersection Data
    # ------------------------------------------------------------------
    pattern_counts = defaultdict(lambda: Counter())
    model_total_misses = Counter()
    item_miss_rows = []

    for uid, m_map in sorted(by_uid.items()):
        band = m_map[MODEL_ORDER[0]]["agreement_band"]
        missed_models = [m for m in MODEL_ORDER if int(m_map[m]["top1_match"]) == 0]
        for m in missed_models:
            model_total_misses[m] += 1
        item_miss_rows.append({
            "uid": uid,
            "edition": m_map[MODEL_ORDER[0]]["edition"],
            "agreement_band": band,
            "n_models_missed": len(missed_models),
            "pattern": "|".join(missed_models) if missed_models else "ALL_CORRECT",
        })
        if missed_models:
            pat = "|".join(missed_models)
            pattern_counts[pat][band] += 1

    # Export Top 18 intersection patterns (sorted by total count desc)
    pat_totals = sorted(
        [(pat, sum(bc.values()), bc) for pat, bc in pattern_counts.items()],
        key=lambda x: (-x[1], -len(x[0].split("|")))
    )
    print(f"[S1 UpSet] Total items with >=1 model miss: {sum(x[1] for x in pat_totals)} / {N}")
    print(f"[S1 UpSet] All 8 models correct simultaneously: {N - sum(x[1] for x in pat_totals)} / {N} ({100*(N - sum(x[1] for x in pat_totals))/N:.1f}%)")
    print("[S1 UpSet] Top 10 miss intersection patterns:")
    for pat, tot, bc in pat_totals[:10]:
        ms = [MODEL_SHORT[m].split()[0] + ("-" + MODEL_SHORT[m].split()[1] if len(MODEL_SHORT[m].split()) > 1 else "") for m in pat.split("|")]
        print(f"  n={tot:3d} (grey={bc['no']}, near={bc['near']}, cons={bc['consensus']+bc['strong']}) | k={len(ms)} | {', '.join(ms)}")

    upset_bars = []
    upset_matrix = []
    top_k = 18
    for rank_i, (pat, tot, bc) in enumerate(pat_totals[:top_k], start=1):
        m_set = set(pat.split("|"))
        for b in ["strong", "consensus", "near", "no"]:
            upset_bars.append({
                "pattern_rank": rank_i,
                "pattern_id": pat,
                "degree": len(m_set),
                "total_n": tot,
                "agreement_band": b,
                "band_n": bc[b],
            })
        for m in MODEL_ORDER:
            upset_matrix.append({
                "pattern_rank": rank_i,
                "pattern_id": pat,
                "degree": len(m_set),
                "total_n": tot,
                "model": m,
                "model_label": MODEL_SHORT[m],
                "is_missed": 1 if m in m_set else 0,
            })

    upset_sets = [
        {"model": m, "model_label": MODEL_SHORT[m], "total_misses": model_total_misses[m], "miss_pct": round(100 * model_total_misses[m] / N, 1)}
        for m in MODEL_ORDER
    ]
    write_csv(PLOT_DIR / "figS1_upset_bars.csv", list(upset_bars[0].keys()), upset_bars)
    write_csv(PLOT_DIR / "figS1_upset_matrix.csv", list(upset_matrix[0].keys()), upset_matrix)
    write_csv(PLOT_DIR / "figS1_upset_set_sizes.csv", list(upset_sets[0].keys()), upset_sets)

    # ------------------------------------------------------------------
    # 2. Fig S2: 6-Dimensional Capability Radar / Polar Rose Profiles
    # ------------------------------------------------------------------
    t2 = {r["model"]: r for r in csv.DictReader((TAB_DIR / "Table2_Core_Overview.csv").open("r", encoding="utf-8"))}
    ts2 = {r["model"]: r for r in csv.DictReader((TAB_DIR / "TableS2_Longitudinal_20_Paradigm_Shifts.csv").open("r", encoding="utf-8"))}
    t3 = {r["model"]: r for r in csv.DictReader((TAB_DIR / "Table3_RealWorld_NL75_Global75_APAC10.csv").open("r", encoding="utf-8"))}

    radar_rows = []
    for m in MODEL_ORDER:
        dims = [
            ("Consensus\n(>=75%)",      float(t2[m]["cons75_pct"])),
            ("Grey-Zone\nTop-1",        float(t2[m]["grey_top1_pct"])),
            ("Dist. Fidelity\n(1-JSD)", 100.0 * (1.0 - float(t2[m]["jsd_mean"]))),
            ("Calibration\n(100-Gap)",  100.0 - float(t2[m]["grey_overconf_gap"])),
            ("Reversal\n(2024-26)",     float(ts2[m]["rev_2024_2026_top1_pct"])),
            ("Real-World\n(NL 2026)",   float(t3[m]["nl26_top1_pct"])),
        ]
        comp_score = statistics.mean(v for _, v in dims)
        for dim_idx, (dim_name, val) in enumerate(dims, start=1):
            radar_rows.append({
                "model": m,
                "model_label": MODEL_SHORT[m],
                "dim_order": dim_idx,
                "dimension": dim_name,
                "score": round(val, 2),
                "composite_mean": round(comp_score, 2),
            })
    write_csv(PLOT_DIR / "figS2_radar_6d_profiles.csv", list(radar_rows[0].keys()), radar_rows)
    print("\n[S2 Radar 6D] Composite 6-dim mean scores:")
    for m in MODEL_ORDER:
        c_val = next(r["composite_mean"] for r in radar_rows if r["model"] == m)
        print(f"  {MODEL_SHORT[m]:28s}: {c_val:.2f}")

    # ------------------------------------------------------------------
    # 3. Fig S3: 8 Clinical Subspecialty Domains x 8 Models Matrix
    # ------------------------------------------------------------------
    uid_domain = {uid: classify_subspecialty(cards[uid]) for uid in cards}
    dom_counts = Counter(uid_domain.values())
    print(f"\n[S3 Subspecialty Domains] Item counts across N={N}:")
    for dom, cnt in dom_counts.most_common():
        print(f"  {dom:34s}: n={cnt}")

    s3_rows = []
    dom_meta = []
    for dom, cnt in dom_counts.most_common():
        dom_uids = [u for u, d in uid_domain.items() if d == dom]
        grey_pct = 100.0 * sum(1 for u in dom_uids if cards[u]["ground_truth_human"]["agreement_band"] == "no") / len(dom_uids)
        mean_ent = statistics.mean(float(cards[u]["ground_truth_human"]["normalized_entropy"]) for u in dom_uids)
        model_t1s = []
        for m in MODEL_ORDER:
            sub = [by_uid[u][m] for u in dom_uids]
            t1 = 100.0 * statistics.mean(int(x["top1_match"]) for x in sub)
            jsd_m = statistics.mean(float(x["jsd"]) for x in sub)
            oc_m = statistics.mean(float(x["overconf_gap"]) for x in sub)
            model_t1s.append(t1)
            s3_rows.append({
                "domain": dom,
                "n_items": len(dom_uids),
                "grey_zone_pct": round(grey_pct, 1),
                "mean_human_entropy": round(mean_ent, 3),
                "model": m,
                "model_label": MODEL_SHORT[m],
                "top1_pct": round(t1, 1),
                "jsd_mean": round(jsd_m, 4),
                "mean_overconf_gap": round(oc_m, 1),
            })
        dom_meta.append({
            "domain": dom,
            "n_items": len(dom_uids),
            "grey_zone_pct": round(grey_pct, 1),
            "mean_human_entropy": round(mean_ent, 3),
            "mean_model_top1_pct": round(statistics.mean(model_t1s), 1),
        })

    write_csv(PLOT_DIR / "figS3_subspecialty_heatmap.csv", list(s3_rows[0].keys()), s3_rows)
    write_csv(PLOT_DIR / "figS3_subspecialty_meta.csv", list(dom_meta[0].keys()), dom_meta)
    print("\n[OK] All Supplementary S1, S2, S3 source CSVs written.")


if __name__ == "__main__":
    main()
