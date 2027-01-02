#!/usr/bin/env Rscript
# Graphical Abstract (Elsevier 5:2 ratio, 190 x 76 mm)
# Same style as Supplementary Fig. 1: study -> four key results -> conclusion.
# Coordinates are millimetres.

source("scripts/figures/design_tokens_EU.R")
suppressPackageStartupMessages(library(ggplot2))

OUT_DIR <- "outputs/figures/main"

W <- 190; H <- 76
col_w <- 44; gap <- 3.4
x0 <- (W - 4 * col_w - 3 * gap) / 2 + (0:3) * (col_w + gap)
xc <- x0 + col_w / 2
xl <- x0[1]; xr <- x0[4] + col_w
pal <- c("#1B4F72", "#C84B31", "#C84B31", "#1F8A70")
ink <- "#222222"

box <- function(x1, x2, y1, y2, fill, border)
  annotate("rect", xmin = x1, xmax = x2, ymin = y1, ymax = y2, fill = fill, colour = border, linewidth = 0.45)
txt <- function(x, y, label, size, face = "plain", colour = ink)
  annotate("text", x = x, y = y, label = label, size = size, fontface = face, colour = colour, lineheight = 1.08)
arr <- function(x, y1, y2)
  annotate("segment", x = x, xend = x, y = y1, yend = y2, colour = "#666666", linewidth = 0.5,
           arrow = arrow(length = unit(1.7, "mm"), type = "closed"))

head <- c("Settled questions", "Clinical grey zones", "Overconfidence", "Dutch practice")
num  <- c("80.0\u201397.1%", "49.2\u201362.2%", "+17 to +39 points", "32\u201354%")
desc <- c("agreement with experts\n(\u226575% of votes for one option)",
          "agreement with experts\n(<60% of votes for any option)",
          "stated confidence above\nexpert support in grey zones",
          "Dutch choice followed on 28\nquestions where panels differed")

p <- ggplot() +
  txt(W / 2, 71, "Overconfidence of Frontier LLMs in Clinical Grey Zones of Prostate Cancer", 4.5, "bold", "#1B4F72") +
  box(xl, xr, 53, 66, "#F4F6F8", "#555555") +
  txt(W / 2, 61.9, "8 LLM configurations vs. expert panel votes", 3.9, "bold") +
  txt(W / 2, 56.6, "1,161 prostate and breast cancer questions, 2015\u20132026  |  main comparison: 512 questions from 2025\u20132026", 3.1) +
  box(xl, xr, 2, 12, "#1B4F72", "#1B4F72") +
  txt(W / 2, 7, "Use LLM advice to prompt multidisciplinary discussion, not to replace it", 3.9, "bold", "white")

for (i in 1:4) {
  p <- p +
    arr(xc[i], 53, 48.3) +
    box(x0[i], x0[i] + col_w, 16, 48, "white", pal[i]) +
    box(x0[i], x0[i] + col_w, 40.5, 48, pal[i], pal[i]) +
    txt(xc[i], 44.2, head[i], 3.5, "bold", "white") +
    txt(xc[i], 33.4, num[i], if (i == 3) 4.6 else 5.6, "bold", pal[i]) +
    txt(xc[i], 23.2, desc[i], 2.8)
}

p <- p +
  scale_x_continuous(limits = c(0, W), expand = c(0, 0)) +
  scale_y_continuous(limits = c(0, H), expand = c(0, 0)) +
  theme_void() +
  theme(plot.background = element_rect(fill = "white", colour = NA), plot.margin = margin(0, 0, 0, 0))

save_eu_figure(p, "Graphical_Abstract", OUT_DIR, width_mm = W, height_mm = H)
