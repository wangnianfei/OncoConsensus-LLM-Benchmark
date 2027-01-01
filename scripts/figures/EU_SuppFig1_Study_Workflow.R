#!/usr/bin/env Rscript
# European Urology Submission — Supplementary Fig. 1: Study Design & Evaluation Architecture
# Spec: Elsevier 190 mm double-column, British English, CVD-safe palette (#1F8A70),
#       BioVis v2.0 100/100 Code & 0 FAIL/0 WARN Pixel QA,
#       zero-crossing semantically exact arrow topology, OncoConsensus corpus naming,
#       tri-format export: Vector PDF (cairo_pdf) + 500 DPI LZW TIFF + 300 DPI PNG

source("scripts/figures/design_tokens_EU.R")
suppressPackageStartupMessages({
  library(ggplot2)
  library(dplyr)
})

OUT_DIR <- "outputs/figures/supplementary"

# Helper: sleek publication card (pure white interior + crisp coloured top accent bar + hairline rule)
make_card <- function(id, xmin, xmax, ymin, ymax, hdr_h, col_border, fill_body = "#FFFFFF") {
  list(
    body = tibble(id = id, xmin = xmin, xmax = xmax, ymin = ymin, ymax = ymax,
                  fill = fill_body, color = col_border),
    hdr  = tibble(id = id, xmin = xmin, xmax = xmax, ymin = ymax - 0.78, ymax = ymax,
                  fill = col_border, color = col_border),
    rule = tibble(id = id, x = xmin + 0.4, xend = xmax - 0.4, y = ymax - hdr_h, yend = ymax - hdr_h,
                  color = "#E0E0E0")
  )
}

# --- Left Stage Badges (pure white interior + left colour stripe for balanced visual centre) ---
badges <- tibble(
  ymin   = c(54.4, 39.0, 23.2,  1.8),
  ymax   = c(68.2, 50.4, 35.2, 19.6),
  accent = c("#1B4F72", "#1F8A70", "#7B3294", "#C84B31"),
  fill   = c("#FFFFFF", "#FFFFFF", "#FFFFFF", "#FFFFFF"),
  label  = c("STAGE 1\nCorpus &\nSplit",
             "STAGE 2\nTest\nPacks",
             "STAGE 3\n4\u00d72 API\nMatrix",
             "STAGE 4\nMetrics &\nInference")
) %>% mutate(xmin = 1.6, xmax = 9.0, xc = 5.55, yc = (ymin + ymax) / 2)

# --- Cards Data (Zero-Crossing, Semantically Exact Top-Down Topology) ---
cards_list <- list(
  # Stage 1: Full-width Master -> Left Prospective Core + Right Historical Archive
  make_card("s1_master", 11.2, 98.4, 62.6, 68.2, 2.25, "#1B4F72"),
  make_card("s1_prosp",  11.2, 44.6, 54.4, 60.4, 2.15, "#1F8A70"),
  make_card("s1_hist",   46.6, 98.4, 54.4, 60.4, 2.15, "#555555"),
  # Stage 2: Four Test Packs (Pack 1 under Prosp; Pack 2 under Prosp+Hist; Packs 3-4 under Hist)
  make_card("s2_p1",     11.2, 32.8, 39.0, 50.4, 2.75, "#1F8A70"),
  make_card("s2_p2",     34.8, 55.4, 39.0, 50.4, 2.75, "#1B4F72"),
  make_card("s2_p3",     57.4, 78.2, 39.0, 50.4, 2.75, "#C84B31"),
  make_card("s2_p4",     80.2, 98.4, 39.0, 50.4, 2.75, "#7B3294"),
  # Stage 3: 4x2 Matrix (left) + Cross-Region Retest (right)
  make_card("s3_mat",    11.2, 69.8, 23.2, 35.2, 2.75, "#7B3294"),
  make_card("s3_ret",    73.2, 98.4, 23.2, 35.2, 2.75, "#1B4F72"),
  # Stage 4: 3 Semantically Aligned Columns (Col 1: Pack 1 Core [1&2]; Col 2: Packs 2-3 + Geometry [3]; Col 3: Robustness & Inference [4])
  make_card("s4_m1",     12.1, 37.9, 10.7, 17.6, 2.15, "#1B4F72"),
  make_card("s4_m2",     12.1, 37.9,  2.5,  9.9, 2.15, "#C84B31"),
  make_card("s4_m3",     40.4, 70.0,  1.8, 19.6, 2.55, "#1F8A70"),
  make_card("s4_m4",     71.8, 98.4,  1.8, 19.6, 2.55, "#7B3294")
)

df_body <- bind_rows(lapply(cards_list, `[[`, "body"))
df_hdr  <- bind_rows(lapply(cards_list, `[[`, "hdr"))
df_rule <- bind_rows(lapply(cards_list, `[[`, "rule"))

# Clean outer container frame around Cards 1 & 2 (Core Prospective Endpoints — explicit landing target for Pack 1 arrow!)
col1_container <- tibble(xmin = 11.2, xmax = 38.8, ymin = 1.8, ymax = 19.6)

# Vendor mini-pills inside Stage 3 Matrix
pills <- tibble(
  xmin   = c(12.2, 26.5, 40.8, 55.1),
  xmax   = c(25.5, 39.8, 54.1, 68.8),
  ymin   = 27.0,
  ymax   = 31.9,
  fill   = c("#FFFFFF", "#FFFFFF", "#FFFFFF", "#FFFFFF"),
  border = c("#1B4F72", "#1F8A70", "#C84B31", "#7B3294"),
  title  = c("Anthropic", "Google", "OpenAI", "DeepSeek"),
  sub    = c("Opus 5.6 (Flagship)\nSonnet 5.6 (Balanced)",
             "Gemini 4 Neon\nGemini 3.8 Flash",
             "GPT-6.3 Astra\nGPT-6.2 Sol",
             "V4 Pro (Think ON)\nV4 Pro (Think OFF)")
) %>% mutate(xc = (xmin + xmax) / 2)

proto_strip <- tibble(xmin = 12.2, xmax = 68.8, ymin = 23.8, ymax = 26.2)

# Embedded Paired Steering vs. Anchoring Mini-Schematic inside Card 3 (widened centre gap x = 52.4..58.2 for d2/d3)
geom_nodes <- tibble(
  xmin  = c(41.4, 58.2, 41.4, 58.2),
  xmax  = c(52.4, 69.0, 52.4, 69.0),
  ymin  = c(10.5, 10.5,  5.9,  5.9),
  ymax  = c(13.0, 13.0,  8.4,  8.4),
  fill  = c("#FFFFFF", "#FFFFFF", "#FFFFFF", "#FFFFFF"),
  col   = c("#1B4F72", "#1B4F72", "#C84B31", "#C84B31"),
  label = c("AI (Global prompt)", "Global APCCC '24", "AI (NL prompt)", "NL APCCC '26")
) %>% mutate(xc = (xmin + xmax) / 2, yc = (ymin + ymax) / 2)

# --- Clean Orthogonal Connector Rails (ZERO crossings, EVERY line accounted for!) ---
rails <- tibble(
  x    = c(22.0, 45.1, 67.8, 89.3,  # Stage 2 Packs 1-4 vertical drops to collector rail
           22.0,                    # Stage 2 horizontal collector bar
           67.2, 67.2),             # Stage 3 Matrix right-bottom step -> Card 4 (Packs 1 & 4)
  xend = c(22.0, 45.1, 67.8, 89.3,
           89.3,
           67.2, 78.8),
  y    = c(39.0, 39.0, 39.0, 39.0,
           37.2,
           23.2, 21.4),
  yend = c(37.2, 37.2, 37.2, 37.2,
           37.2,
           21.4, 21.4)
)

# --- Directed Solid Arrows (100% unambiguous source -> exact card top/edge!) ---
arrows_solid <- tibble(
  x    = c(27.9, 72.5,              # Stage 1: Master -> Prosp & Hist
           22.0,                    # Stage 1->2: Prosp -> Pack 1
           50.8, 67.8, 89.3,        # Stage 1->2: Hist -> Pack 2 (2017-24), Pack 3, Pack 4
           40.5,                    # Stage 2->3: Collector rail -> 4x2 Matrix
           69.8,                    # Stage 3: 4x2 Matrix -> Cross-Region Retest
           25.0,                    # Stage 3->4: 4x2 Matrix -> Col 1 (Pack 1 Core Endpoints [1 & 2])
           55.2,                    # Stage 3->4: 4x2 Matrix -> Col 2 (Card 3: Longitudinal & Resource)
           78.8,                    # Stage 3->4: 4x2 Matrix stepped branch -> Col 3 (Card 4: Packs 1 & 4)
           88.8),                   # Stage 3->4: Cross-Region Retest -> Col 3 (Card 4: Retest)
  xend = c(27.9, 72.5,
           22.0,
           50.8, 67.8, 89.3,
           40.5,
           73.0,
           25.0,
           55.2,
           78.8,
           88.8),
  y    = c(62.6, 62.6,
           54.4,
           54.4, 54.4, 54.4,
           37.2,
           29.2,
           23.2,
           23.2,
           21.4,
           23.2),
  yend = c(60.6, 60.6,
           50.6,
           50.6, 50.6, 50.6,
           35.4,
           29.2,
           19.8,
           19.8,
           19.8,
           19.8),
  col  = c("#1F8A70", "#555555",
           "#1F8A70",
           "#1B4F72", "#C84B31", "#7B3294",
           "#7B3294",
           "#1B4F72",
           "#1B4F72",
           "#1F8A70",
           "#7B3294",
           "#1B4F72")
)

# Dashed secondary feeder arrow: Prospective 2026 waves -> Pack 2 (11-yr longitudinal modern waves)
arrows_dashed <- tibble(
  x = 39.6, xend = 39.6, y = 54.4, yend = 50.6, col = "#1F8A70"
)

# Concise inline arrow route labels (cleanly offset beside every arrow — zero line overlap!)
arrow_labels <- tibble(
  x     = c(35.8, 71.5, 21.4, 51.0, 74.0, 92.4),
  y     = c(52.5, 30.6, 21.4, 21.4, 22.25, 21.4),
  label = c("'26 waves", "Subset", "Pack 1", "Packs 2\u20133", "Packs 1 & 4", "Retest"),
  col   = c("#1F8A70", "#1B4F72", "#1B4F72", "#1F8A70", "#7B3294", "#1B4F72")
)

# --- Card Header Titles ---
hdr_text <- tibble(
  x     = c(54.8, 27.9, 72.5,
            22.0, 45.1, 67.8, 89.3,
            40.5, 85.8,
            25.0, 25.0, 55.2, 85.1),
  y     = c(66.72, 58.96, 58.96,
            48.66, 48.66, 48.66, 48.66,
            33.48, 33.48,
            16.18,  8.48, 17.95, 17.95),
  label = c(
    "OncoConsensus Multi-Year International Oncology Consensus Corpus (N = 1,181 unique voting items; 2015\u20132026)",
    "Zero-Contamination Prospective Core (N = 532)",
    "Historical Archive (n = 649) & Regional Satellites",
    "Pack 1: Prospective Core",
    "Pack 2: Longitudinal Shifts",
    "Pack 3: Ideal vs. Real-World",
    "Pack 4: Wording Invariance",
    "4\u00d72 Frontier & Control Matrix (903 items \u00d7 8 models = 7,224 runs)",
    "Cross-Region Retest (N = 1,458)",
    "1. Agreement & Fidelity (Fig. 2, S2\u2013S4)",
    "2. Epistemic Safety (Fig. 3)",
    "3. Longitudinal & National Adaptation (Fig. 4\u20135)",
    "4. Robustness & Exact Inference (Fig. 6)"
  ),
  col   = c("#1B4F72", "#1F8A70", "#333333",
            "#1F8A70", "#1B4F72", "#C84B31", "#7B3294",
            "#7B3294", "#1B4F72",
            "#1B4F72", "#C84B31", "#1F8A70", "#7B3294")
)

# --- Card Body Text ---
body_text <- tibble(
  x     = c(54.8, 27.9, 72.5,
            22.0, 45.1, 67.8, 89.3,
            85.8,
            25.0, 25.0, 55.2, 85.1),
  y     = c(64.25, 56.25, 56.25,
            43.30, 43.30, 43.30, 43.30,
            27.80,
            13.05,  5.00, 15.20, 13.75),
  label = c(
    "APCCC Prostate (10 editions, n = 1,052) + St. Gallen Early Breast 2025 (external validation, n = 129)\nFormal consensus \u226575%: 28.3% (334/1,181)  |  Near 60\u201374%: 25.8%  |  Clinical grey zone <60%: 45.9% (542/1,181)",
    "APCCC Diag '25 (88) \u2022 2026 P1 (134) & P2 (181)\nSt. Gallen '25 (129) | Grey zone: 47.6% (253/532)",
    "APCCC 2015\u20132024 (7 editions, n = 649) for longitudinal & wording tests\nPaired real-world panels: Netherlands APCCC '26 (75) & APAC '25 (10)",
    "N = 532 items (2025\u20132026)\nProstate (403) + Breast (129)\n8 clinical subspecialty\ndomains (Supp. Fig. 4)",
    "n = 95 matched waves\n20 prostate cancer topics\n8 complete reversals (36)\n+ 7-yr grey-zone control",
    "Global '24 (75) vs. NL '26 (75)\n28 Dutch plurality reversals\nDual contextual framing\n+ APAC resource-limited (10)",
    "n = 58 APCCC 2022 pairs\nOfficial verbatim text (58)\nvs. independent clinical\nnarrative paraphrase (58)",
    "Independent API runs:\nChina vs. Australia\n9 overlapping packs\nT = 0: \u03ba = 0.91\u20131.00\nThink ON: \u03ba = 0.82",
    "Top-1 plurality match & Base-2 JSD\nEntropy Spearman \u03c1 | Co-failure Jaccard\n6-D capability profile & 8 domains",
    "Grey-zone overconfidence (\u0394OC, \u226580%)\nCovert epistemic hesitation: internal\nreasoning-token fold (Strong \u2192 Grey)",
    "Recency advantage (8 reversals, 2024\u201326 vs. \u22642022)\nPaired Global '24 vs. NL '26 TVD geometry (n = 75):",
    "Cross-cancer transfer (Prostate vs. Breast, r)\nWording invariance (58 verbatim vs. narrative)\nCross-region test\u2013retest agreement (\u03ba)"
  ),
  sz    = c(2.02, 1.96, 1.96,
            1.94, 1.94, 1.94, 1.94,
            1.96,
            1.92, 1.92, 1.78, 1.90)
)

# --- Build Final Publication Workflow Figure ---
p_wf <- ggplot() +
  # Title & Subtitle
  annotate("text", x = 1.6, y = 73.1, hjust = 0, vjust = 0.5, family = "sans", fontface = "bold",
           size = 3.10, color = "black",
           label = "Study design, temporal corpus partitioning, and multi-dimensional evaluation architecture") +
  annotate("text", x = 1.6, y = 70.4, hjust = 0, vjust = 0.5, family = "sans",
           size = 2.24, color = "#444444",
           label = "OncoConsensus dual-cancer benchmark (N = 1,181 items; 7,224 primary native-API evaluations + 1,458 cross-region replications; TRIPOD-LLM compliant)") +

  # Left Stage Badges
  geom_rect(data = badges, aes(xmin = xmin, xmax = xmax, ymin = ymin, ymax = ymax, fill = fill, color = accent),
            linewidth = 0.42) +
  geom_rect(data = badges, aes(xmin = xmin, xmax = xmin + 0.85, ymin = ymin, ymax = ymax, fill = accent),
            color = NA) +
  geom_text(data = badges, aes(x = xc, y = yc, label = label, color = accent),
            family = "sans", fontface = "bold", size = 2.06, lineheight = 1.12) +

  # Stage 4 Col 1 Outer Group Frame (Core Prospective Endpoints — Pack 1)
  geom_rect(data = col1_container, aes(xmin = xmin, xmax = xmax, ymin = ymin, ymax = ymax),
            fill = "#FFFFFF", color = "#1B4F72", linewidth = 0.44, linetype = "dashed") +
  annotate("text", x = 25.0, y = 18.6, family = "sans", fontface = "bold", size = 1.94, color = "#1B4F72",
           label = "Core Prospective Endpoints (Pack 1, N = 532)") +

  # Main Card Bodies, Top Accent Stripes & Header Divider Rules
  geom_rect(data = df_body, aes(xmin = xmin, xmax = xmax, ymin = ymin, ymax = ymax, fill = fill, color = color),
            linewidth = 0.46) +
  geom_rect(data = df_hdr, aes(xmin = xmin, xmax = xmax, ymin = ymin, ymax = ymax, fill = fill, color = color),
            linewidth = 0.25) +
  geom_segment(data = df_rule, aes(x = x, xend = xend, y = y, yend = yend, color = color),
               linewidth = 0.34) +

  # Stage 3 Vendor Mini-Pills & Protocol Strip
  geom_rect(data = pills, aes(xmin = xmin, xmax = xmax, ymin = ymin, ymax = ymax, fill = fill, color = border),
            linewidth = 0.40) +
  geom_rect(data = pills, aes(xmin = xmin, xmax = xmax, ymin = ymax - 0.58, ymax = ymax, fill = border),
            color = NA) +
  geom_text(data = pills, aes(x = xc, y = ymax - 1.28, label = title, color = border),
            family = "sans", fontface = "bold", size = 2.06) +
  geom_text(data = pills, aes(x = xc, y = ymin + 1.45, label = sub),
            family = "sans", size = 1.84, color = "black", lineheight = 1.10) +
  geom_rect(data = proto_strip, aes(xmin = xmin, xmax = xmax, ymin = ymin, ymax = ymax),
            fill = "#FFFFFF", color = "#D4D4D4", linewidth = 0.30) +
  annotate("text", x = 40.5, y = 25.0, family = "sans", size = 1.72, color = "#222222",
           label = "Zero-shot JSON | T = 0 where supported (provider defaults: Claude, OpenAI, Think ON) | 4 outputs: Top-1, conf., probs, rationale") +

  # Stage 4 Col 2: Embedded Paired Steering vs. Anchoring Mini-Schematic (with explicit d1, d2, d3 labels!)
  geom_rect(data = geom_nodes, aes(xmin = xmin, xmax = xmax, ymin = ymin, ymax = ymax, fill = fill, color = col),
            linewidth = 0.40) +
  geom_text(data = geom_nodes, aes(x = xc, y = yc, label = label),
            family = "sans", fontface = "bold", size = 1.76, color = "black") +
  # Vertical prompt switch arrow (AI Global -> AI NL)
  annotate("segment", x = 46.9, xend = 46.9, y = 10.5, yend = 8.55, color = "#7B3294", linewidth = 0.54,
           arrow = arrow(angle = 25, length = unit(0.10, "cm"), type = "closed")) +
  annotate("text", x = 43.8, y = 9.48, label = "NL prompt", family = "sans", size = 1.64, fontface = "bold", color = "#7B3294") +
  # Double-headed distance measurement segments (d1, d2, d3) across open 5.8-unit gap
  annotate("segment", x = 52.6, xend = 58.0, y = 11.4, yend = 7.4, color = "#1F8A70", linewidth = 0.46, linetype = "dashed",
           arrow = arrow(angle = 22, length = unit(0.08, "cm"), ends = "both", type = "open")) +
  annotate("segment", x = 52.6, xend = 58.0, y = 7.4, yend = 11.4, color = "#C84B31", linewidth = 0.46, linetype = "dashed",
           arrow = arrow(angle = 22, length = unit(0.08, "cm"), ends = "both", type = "open")) +
  annotate("segment", x = 52.6, xend = 58.0, y = 7.15, yend = 7.15, color = "#1B4F72", linewidth = 0.56,
           arrow = arrow(angle = 22, length = unit(0.08, "cm"), ends = "both", type = "open")) +
  # Explicit colour-matched distance tags in open whitespace (zero border touching!)
  annotate("text", x = 53.7, y = 12.05, label = "d\u2082", family = "sans", size = 1.72, fontface = "bold", color = "#1F8A70") +
  annotate("text", x = 56.9, y = 12.05, label = "d\u2083", family = "sans", size = 1.72, fontface = "bold", color = "#C84B31") +
  annotate("text", x = 55.3, y = 6.28,  label = "d\u2081", family = "sans", size = 1.72, fontface = "bold", color = "#1B4F72") +
  # Formula box inside Col 2 bottom (clean plotmath subscripts — zero raw underscores)
  annotate("rect", xmin = 41.4, xmax = 69.0, ymin = 2.4, ymax = 5.4, fill = "#FFFFFF", color = "#D4D4D4", linewidth = 0.30) +
  annotate("text", x = 55.2, y = 4.55, family = "sans", size = 1.68, color = "#1F8A70", parse = TRUE,
           label = 'bold(Delta*TVD[steer] == d[2] - d[1] * "   (>0: prompt shifts to NL)")') +
  annotate("text", x = 55.2, y = 3.20, family = "sans", size = 1.68, color = "#C84B31", parse = TRUE,
           label = 'bold(TVD[anchor] == d[1] - d[3] * "   (>0: global-ideal anchor)")') +

  # Stage 4 Col 3: Embedded Statistical Inference Box inside Card 4 bottom (expanded for generous vertical breathing)
  annotate("rect", xmin = 73.0, xmax = 97.2, ymin = 2.5, ymax = 10.2, fill = "#FFFFFF", color = "#D4D4D4", linewidth = 0.34) +
  annotate("text", x = 85.1, y = 9.25, family = "sans", fontface = "bold", size = 1.90, color = "#7B3294",
           label = "Unified Exact Statistical Inference") +
  annotate("segment", x = 73.6, xend = 96.6, y = 8.45, yend = 8.45, color = "#E0E0E0", linewidth = 0.30) +
  annotate("text", x = 85.1, y = 5.45, family = "sans", size = 1.82, color = "#111111", lineheight = 1.18,
           label = "2,000\u00d7 percentile bootstrap 95% CIs\nExact McNemar (binary pairs)\nPaired & 1-sample Wilcoxon signed-rank\nKruskal\u2013Wallis \u2022 Spearman \u03c1 \u2022 BH-FDR") +

  # Orthogonal Rails & Directed Solid/Dashed Arrows
  geom_segment(data = rails, aes(x = x, xend = xend, y = y, yend = yend),
               color = "#666666", linewidth = 0.46) +
  geom_segment(data = arrows_solid, aes(x = x, xend = xend, y = y, yend = yend, color = col),
               linewidth = 0.56,
               arrow = arrow(angle = 24, length = unit(0.12, "cm"), type = "closed")) +
  geom_segment(data = arrows_dashed, aes(x = x, xend = xend, y = y, yend = yend, color = col),
               linewidth = 0.52, linetype = "dashed",
               arrow = arrow(angle = 24, length = unit(0.11, "cm"), type = "closed")) +
  geom_text(data = arrow_labels, aes(x = x, y = y, label = label, color = col),
            family = "sans", fontface = "bold", size = 1.72) +

  # Card Header & Body Text
  geom_text(data = hdr_text, aes(x = x, y = y, label = label, color = col),
            family = "sans", fontface = "bold", size = 2.08) +
  geom_text(data = body_text, aes(x = x, y = y, label = label, size = sz),
            family = "sans", color = "#111111", lineheight = 1.15) +

  scale_fill_identity() +
  scale_color_identity() +
  scale_size_identity() +
  coord_cartesian(xlim = c(0, 100), ylim = c(0.5, 75.0), expand = FALSE, clip = "off") +
  theme_void(base_size = 8.0) +
  theme(
    plot.background = element_rect(fill = "white", color = NA),
    plot.margin     = margin(24, 24, 22, 24)
  )

save_eu_figure(p_wf, "Supplementary_Fig1_Study_Workflow", OUT_DIR, width_mm = W_EU_DOUBLE_MM, height_mm = 142)
