#!/usr/bin/env Rscript
# Figure 1: 11-Year Consensus Landscape & Disagreement Density
# Spec: 190 mm double-column, (A)/(B) uppercase bold tags, British English, 1000 DPI LZW TIFF + PDF + PNG
# Provenance: 顶刊美图社 #206 (Nature 2024 ggalluvial sigmoid flow) + #272 (Nature 2026 barcode-rug ridgeline)

source("scripts/figures/design_tokens_EU.R")
suppressPackageStartupMessages({
  library(dplyr)
  library(tidyr)
  library(readr)
  library(ggalluvial)
  library(ggridges)
  library(patchwork)
})
set.seed(2026)  # fixes the random jitter of the points

PLOT_DIR <- "outputs/plot_data"
OUT_DIR  <- "outputs/figures/main"

df <- read_csv(file.path(PLOT_DIR, "fig1_corpus.csv"), show_col_types = FALSE)

wave_map <- c(
  "APCCC_2015"             = "'15",
  "APCCC_2017"             = "'17",
  "APCCC_2019"             = "'19",
  "APCCC_2021_COVID19"     = "'21",
  "APCCC_2022_Part1"       = "'22\nP1",
  "APCCC_2022_Part2"       = "'22\nP2",
  "APCCC_2024"             = "'24",
  "APCCC_Diagnostics_2025" = "Diag\n'25*",
  "APCCC_2026_Part1"       = "'26\nP1*",
  "APCCC_2026_Part2"       = "'26\nP2*",
  "StGallen_2025"          = "Breast\n'25*"
)

df <- df %>%
  mutate(
    wave_f = factor(wave_map[edition], levels = unname(wave_map)),
    band_f = factor(BAND_LABELS_INLINE[agreement_band], levels = unname(BAND_LABELS_INLINE[BAND_LEVELS]))
  )

# --- Panel (A): 11-Year Alluvial Consensus Flow (N = 1,161) ---
alluv_df <- df %>%
  count(wave_f, band_f) %>%
  group_by(wave_f) %>%
  mutate(total_n = sum(n), pct = 100 * n / total_n) %>%
  ungroup()
wave_tot <- alluv_df %>% distinct(wave_f, total_n)

p_a <- ggplot(alluv_df, aes(x = wave_f, y = pct, fill = band_f, alluvium = band_f, stratum = band_f)) +
  geom_alluvium(width = 0.56, alpha = 0.34, color = "white", linewidth = 0.28, curve_type = "sigmoid") +
  geom_stratum(width = 0.56, alpha = 0.94, color = "white", linewidth = 0.40) +
  geom_text(
    data = wave_tot, aes(x = wave_f, y = 103.5, label = total_n),
    inherit.aes = FALSE, size = 2.05, color = "black", fontface = "bold"
  ) +
  annotate("segment", x = 7.5, xend = 7.5, y = 0, yend = 108, linetype = "dashed", linewidth = 0.42, color = "#1B4F72") +
  annotate("text", x = 4.0, y = 112.2, label = "Historical Archive (N = 649)", size = 2.25, fontface = "bold", color = "#4A5560") +
  annotate("text", x = 9.5, y = 112.2, label = "2025\u20132026 Core* (N = 512)", size = 2.25, fontface = "bold", color = "#1B4F72") +
  scale_fill_manual(values = PAL_BANDS_INLINE, name = "Consensus tier") +
  scale_y_continuous(breaks = seq(0, 100, 25), expand = expansion(mult = c(0, 0.16))) +
  coord_cartesian(ylim = c(0, 116), clip = "off") +
  labs(
    x = "Consensus conference edition (top numbers = question count)",
    y = "Share of voting items (%)",
    title = "Eleven-year consensus composition across prostate and breast oncology (N = 1,161)"
  ) +
  theme_classic(base_size = 8.1) +
  eu_classic_overrides(8.1) +
  theme(
    axis.text = element_text(color = "black", size = 7.1),
    legend.position = "top",
    legend.margin = margin(0, 0, -2, 0),
    legend.text = element_text(size = 7.0),
    legend.key.size = unit(0.28, "cm")
  ) +
  guides(fill = guide_legend(nrow = 1))

# --- Panel (B): Cohort-Level Disagreement Density with Item-Level Barcode Rugs ---
ridge_df <- df %>%
  mutate(
    cohort_grp = case_when(
      edition == "StGallen_2025"          ~ "St. Gallen 2025 Breast (n = 109)",
      edition == "APCCC_2026_Part2"       ~ "APCCC 2026 P2 Metastatic (n = 181)",
      edition == "APCCC_2026_Part1"       ~ "APCCC 2026 P1 Localised (n = 134)",
      edition == "APCCC_Diagnostics_2025" ~ "APCCC Diagnostics 2025 (n = 88)",
      TRUE                                ~ "APCCC Historical 2015\u201324 (n = 649)"
    ),
    cohort_f = factor(cohort_grp, levels = rev(c(
      "APCCC Historical 2015\u201324 (n = 649)",
      "APCCC Diagnostics 2025 (n = 88)",
      "APCCC 2026 P1 Localised (n = 134)",
      "APCCC 2026 P2 Metastatic (n = 181)",
      "St. Gallen 2025 Breast (n = 109)"
    )))
  )

pal_ridge <- c(
  "APCCC Historical 2015\u201324 (n = 649)" = "#8D99AE",
  "APCCC Diagnostics 2025 (n = 88)"         = "#4A90B8",
  "APCCC 2026 P1 Localised (n = 134)"       = "#1B4F72",
  "APCCC 2026 P2 Metastatic (n = 181)"      = "#1F8A70",
  "St. Gallen 2025 Breast (n = 109)"        = "#C84B31"
)

ridge_meds <- ridge_df %>%
  group_by(cohort_f) %>%
  summarise(med = median(normalized_entropy), grey = 100 * mean(agreement_band == "no"), .groups = "drop")

p_b <- ggplot(ridge_df, aes(x = normalized_entropy, y = cohort_f, fill = cohort_f)) +
  geom_vline(xintercept = 0.72, linetype = "dashed", linewidth = 0.38, color = "#555555") +
  geom_density_ridges(
    jittered_points = TRUE,
    position = position_points_jitter(width = 0.008, height = 0),
    point_shape = "|", point_size = 1.6, point_alpha = 0.55,
    from = 0, to = 1.0,
    scale = 1.05, rel_min_height = 0.01, alpha = 0.76, color = "black", linewidth = 0.35
  ) +
  geom_text(
    data = ridge_meds,
    aes(x = 1.03, y = cohort_f, label = sprintf("Med H = %.2f | Grey %.0f%%", med, grey)),
    inherit.aes = FALSE, hjust = 0, vjust = -0.35, size = 2.02, color = "black", fontface = "bold"
  ) +
  scale_fill_manual(values = pal_ridge, guide = "none") +
  scale_x_continuous(breaks = seq(0, 1.0, 0.25), expand = expansion(mult = c(0.02, 0.02))) +
  coord_cartesian(xlim = c(0, 1.40)) +
  labs(
    x = "Normalised panel Shannon entropy (H; dashed line = corpus mean 0.72)",
    y = NULL,
    title = "Cohort-level expert disagreement density with item-level barcode rugs"
  ) +
  theme_classic(base_size = 8.1) +
  eu_classic_overrides(8.1) +
  theme(
    axis.text = element_text(color = "black", size = 7.1),
    legend.position = "none"
  )

fig1_eu <- (free(p_a, side = "l") / p_b) +
  plot_layout(heights = c(1.06, 1.04)) +
  plot_annotation(tag_levels = "A", tag_prefix = "(", tag_suffix = ")") &
  theme(plot.tag = element_text(face = "bold", size = 10.5, color = "black"))

save_eu_figure(fig1_eu, "Fig1_Consensus_Landscape", OUT_DIR, width_mm = W_EU_DOUBLE_MM, height_mm = 140)
