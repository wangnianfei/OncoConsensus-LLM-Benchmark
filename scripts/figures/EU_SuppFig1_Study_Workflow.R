#!/usr/bin/env Rscript
# European Urology Submission — Supplementary Fig. 1: Study design and outcome measures
# One top-to-bottom flow: corpus -> four question sets -> eight models -> what each set measures.
# Coordinates are millimetres on a 190 x 104 mm canvas.

source("scripts/figures/design_tokens_EU.R")
suppressPackageStartupMessages(library(ggplot2))

OUT_DIR <- "outputs/figures/supplementary"

W <- 190; H <- 104
col_w <- 44; gap <- 3.4
x0 <- (W - 4 * col_w - 3 * gap) / 2 + (0:3) * (col_w + gap)
xc <- x0 + col_w / 2
xl <- x0[1]; xr <- x0[4] + col_w
pal  <- c("#1B4F72", "#1F8A70", "#C84B31", "#7B3294")
tint <- c("#EAF1F6", "#E8F4F0", "#FBEEEA", "#F3ECF7")
ink <- "#222222"; grey <- "#666666"

box <- function(x1, x2, y1, y2, fill, border, lwd = 0.45)
  annotate("rect", xmin = x1, xmax = x2, ymin = y1, ymax = y2, fill = fill, colour = border, linewidth = lwd)
txt <- function(x, y, label, size = 2.65, face = "plain", colour = ink, ...)
  annotate("text", x = x, y = y, label = label, size = size, fontface = face, colour = colour, lineheight = 1.08, ...)
arr <- function(x, y1, y2, colour = grey)
  annotate("segment", x = x, xend = x, y = y1, yend = y2, colour = colour, linewidth = 0.5,
           arrow = arrow(length = unit(1.7, "mm"), type = "closed"))

set_name <- c("Recent core", "Topics over time", "Global vs. Dutch", "Question wording")
set_n    <- c("532 questions", "95 questions", "75 question pairs", "58 question pairs")
set_desc <- c("Prostate (403) and breast (129)\nconsensus votes, 2025\u20132026",
              "20 prostate cancer topics,\nincluding 8 complete reversals",
              "Same questions, two panels\n(+10 Asia-Pacific questions)",
              "Official wording vs.\nclinical narrative (2022)")
out_name <- c("Agreement and calibration", "Updating", "National adaptation", "Robustness")
out_desc <- c("Top-1 agreement\nVote-distribution distance (JSD)\nOverconfidence = stated\nconfidence \u2212 panel support\nReasoning tokens",
              "Recency difference =\nTop-1 in 2024\u20132026 \u2212\nTop-1 in 2022 or earlier",
              "Steering towards Dutch votes\nAnchoring to global votes\nDutch reversals followed (28)",
              "Top-1 and JSD by wording\nAgreement between runs in\nChina and Australia\n(1,458 pairs)")
out_fig <- c("Figs. 1 and 2", "Fig. 3", "Fig. 4", "Supplementary Fig. 6")

p <- ggplot() +
  # Corpus
  box(xl, xr, 90, 102, "#F4F6F8", "#555555") +
  txt(W / 2, 98.4, "OncoConsensus corpus: 1,181 expert-voted questions", 3.5, "bold") +
  txt(W / 2, 93.4, "10 APCCC prostate cancer editions, 2015\u20132026 (1,052)  +  St. Gallen breast cancer 2025 (129)", 2.8) +
  # Models
  box(xl, xr, 40.5, 54.5, "#F4F6F8", "#555555") +
  txt(W / 2, 51, "8 model configurations answered all four question sets (7,224 runs)", 3.3, "bold") +
  txt(W / 2, 46.9, "Claude Opus 5.6, Sonnet 5.6  |  Gemini 4 Neon, 3.8 Flash  |  GPT-6.3 Astra, GPT-6.2 Sol  |  DeepSeek V4 Pro (Think ON, Think OFF)", 2.6) +
  txt(W / 2, 43, "Each answer: chosen option, stated confidence, and predicted expert vote shares", 2.6, colour = grey)

for (i in 1:4) {
  p <- p +
    arr(xc[i], 90, 85.2) +
    box(x0[i], x0[i] + col_w, 60, 85, "white", pal[i]) +
    annotate("rect", xmin = x0[i], xmax = x0[i] + col_w, ymin = 78.5, ymax = 85, fill = pal[i], colour = pal[i], linewidth = 0.45) +
    txt(xc[i], 81.7, set_name[i], 3.1, "bold", "white") +
    txt(xc[i], 74.3, set_n[i], 3.1, "bold", pal[i]) +
    txt(xc[i], 66.6, set_desc[i], 2.6) +
    arr(xc[i], 60, 54.7) +
    arr(xc[i], 40.5, 35.7, pal[i]) +
    box(x0[i], x0[i] + col_w, 2, 35.5, tint[i], pal[i]) +
    txt(xc[i], 31.6, out_name[i], 2.95, "bold", pal[i]) +
    txt(xc[i], 28, out_desc[i], 2.6, vjust = 1) +
    txt(xc[i], 5, out_fig[i], 2.6, "bold", pal[i])
}

p <- p +
  scale_x_continuous(limits = c(0, W), expand = c(0, 0)) +
  scale_y_continuous(limits = c(0, H), expand = c(0, 0)) +
  theme_void() +
  theme(plot.background = element_rect(fill = "white", colour = NA), plot.margin = margin(0, 0, 0, 0))

save_eu_figure(p, "Supplementary_Fig1_Study_Workflow", OUT_DIR, width_mm = W, height_mm = H)
