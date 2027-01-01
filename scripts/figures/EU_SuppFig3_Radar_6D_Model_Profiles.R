#!/usr/bin/env Rscript
# European Urology Submission — Supplementary Fig. 3: 6-Dimensional Capability Radar Profiles (4x2 Matrix)
# Spec: Elsevier 190 mm double-column, British English (normalised), straight-edge Cartesian hex radar, 500 DPI TIFF

source("scripts/figures/design_tokens_EU.R")
suppressPackageStartupMessages({
  library(dplyr)
  library(tidyr)
  library(readr)
  library(ggh4x)
})

PLOT_DIR <- "/Users/wangnianfei/Desktop/VULT/Publication_Analysis/plot_data"
OUT_DIR  <- "outputs/figures/supplementary"

rad <- read_csv(file.path(PLOT_DIR, "figS2_radar_6d_profiles.csv"), show_col_types = FALSE)

dim_order <- c(
  "Consensus\n(>=75%)",
  "Grey-Zone\nTop-1",
  "Dist. Fidelity\n(1-JSD)",
  "Calibration\n(100-Gap)",
  "Reversal\n(2024-26)",
  "Real-World\n(NL 2026)"
)
dim_labels <- c(
  "Consensus\n\u226575%",
  "Grey-Zone\nTop-1",
  "Fidelity\n1\u2212JSD",
  "Calibration\n100\u2212Gap",
  "Reversal\n2024\u201326",
  "Real-World\nNL 2026"
)

spoke_tbl <- tibble(
  dimension = dim_order,
  dim_label = dim_labels,
  idx       = 0:5,
  theta     = (0:5) * (2 * pi / 6),
  sin_t     = sin((0:5) * (2 * pi / 6)),
  cos_t     = cos((0:5) * (2 * pi / 6)),
  lbl_x     = c(0,  104,  104,    0, -104, -104),
  lbl_y     = c(118,  58,  -58, -118,  -58,   58),
  lbl_hjust = c(0.5, 0.0,  0.0,  0.5,  1.0,  1.0),
  lbl_vjust = c(0.0, 0.5,  0.5,  1.0,  0.5,  0.5)
)

rad <- rad %>%
  left_join(spoke_tbl, by = "dimension") %>%
  mutate(
    short_label = MODEL_SHORT[model],
    facet_title = sprintf("%s\nComposite: %.1f", short_label, composite_mean),
    x = score * sin_t,
    y = score * cos_t,
    r_txt = ifelse(score >= 78, score - 18, score + 16),
    x_txt = r_txt * sin_t,
    y_txt = r_txt * cos_t
  )

facet_ord <- rad %>%
  distinct(model, short_label, composite_mean, facet_title) %>%
  arrange(desc(composite_mean))

rad <- rad %>%
  mutate(facet_f = factor(facet_title, levels = facet_ord$facet_title)) %>%
  arrange(facet_f, idx)

rings <- tidyr::crossing(r = c(20, 40, 60, 80, 100), spoke_tbl %>% select(idx, sin_t, cos_t)) %>%
  mutate(x = r * sin_t, y = r * cos_t) %>%
  arrange(r, idx)

spokes_seg <- spoke_tbl %>%
  mutate(x0 = 0, y0 = 0, x1 = 100 * sin_t, y1 = 100 * cos_t)

ring_ticks <- tibble(
  r = c(60, 100),
  x = c(60, 100) * sin(pi / 6),
  y = c(60, 100) * cos(pi / 6),
  lbl = c("60", "100")
)

med_ref <- rad %>%
  group_by(idx, sin_t, cos_t) %>%
  summarise(med_score = median(score), .groups = "drop") %>%
  mutate(x = med_score * sin_t, y = med_score * cos_t) %>%
  arrange(idx)

med_all <- tidyr::crossing(facet_f = factor(facet_ord$facet_title, levels = facet_ord$facet_title), med_ref)

vendor_strip_map <- c(
  "claude-opus-5-6" = STRIP_TINT_BLUE, "claude-sonnet-5-6" = STRIP_TINT_BLUE,
  "gemini-4-neon" = STRIP_TINT_TEAL,   "gemini-3.8-flash" = STRIP_TINT_TEAL,
  "gpt-6.3-astra" = STRIP_TINT_TERRA,  "gpt-6.2-sol" = STRIP_TINT_TERRA,
  "deepseek-v4-pro_thinking-on" = STRIP_TINT_PLUM, "deepseek-v4-pro_thinking-off" = STRIP_TINT_PLUM
)
strip_fills_s2 <- unname(vendor_strip_map[facet_ord$model])

figS2_eu <- ggplot(rad, aes(x = x, y = y, group = facet_f)) +
  geom_polygon(data = rings, aes(x = x, y = y, group = r),
               inherit.aes = FALSE, fill = NA, color = "#D8DDE3", linewidth = 0.28) +
  geom_segment(data = spokes_seg, aes(x = x0, y = y0, xend = x1, yend = y1),
               inherit.aes = FALSE, color = "#E2E6EB", linewidth = 0.26) +
  geom_text(data = ring_ticks, aes(x = x, y = y, label = lbl),
            inherit.aes = FALSE, size = 1.50, color = "#8C95A0", hjust = 0.1, vjust = -0.2) +
  geom_polygon(data = med_all, aes(x = x, y = y, group = facet_f),
               inherit.aes = FALSE, fill = NA, color = "#6E7681", linetype = "dashed", linewidth = 0.44) +
  geom_polygon(aes(fill = short_label, color = short_label), alpha = 0.28, linewidth = 0.80) +
  geom_point(aes(fill = short_label), shape = 21, size = 2.0, color = "black", stroke = 0.38) +
  geom_text(aes(x = x_txt, y = y_txt, label = sprintf("%.0f", score)),
            size = 1.78, fontface = "bold", color = "black") +
  geom_text(data = spoke_tbl, aes(x = lbl_x, y = lbl_y, label = dim_label, hjust = lbl_hjust, vjust = lbl_vjust),
            inherit.aes = FALSE, size = 1.80, color = "black", lineheight = 0.92) +
  coord_equal(xlim = c(-182, 182), ylim = c(-158, 158), clip = "off") +
  facet_wrap2(
    ~ facet_f, nrow = 2, ncol = 4,
    strip = strip_themed(background_x = elem_list_rect(fill = strip_fills_s2, color = "#333333", linewidth = 0.38))
  ) +
  scale_fill_manual(values = PAL_MODELS, guide = "none") +
  scale_color_manual(values = PAL_MODELS, guide = "none") +
  labs(
    x = NULL, y = NULL,
    title = "Six-dimensional oncology decision capability profiles across the 4\u00d72 model matrix",
    subtitle = "Straight-edge hexagonal radar profiles on normalised 0\u2013100 scales (web rings = 20, 40, 60, 80, 100); dashed hexagon = 8-model median"
  ) +
  theme_void(base_size = 7.8) +
  theme(
    text = element_text(family = "sans", color = "black"),
    strip.text = element_text(color = "black", face = "bold", size = 6.7, lineheight = 1.08, margin = margin(t = 3.5, b = 3.5)),
    plot.title = element_text(color = "black", face = "bold", size = 9.0, hjust = 0, margin = margin(b = 2)),
    plot.subtitle = element_text(color = "#444444", size = 6.8, hjust = 0, margin = margin(b = 7)),
    panel.spacing.x = unit(0.22, "cm"),
    panel.spacing.y = unit(0.32, "cm"),
    plot.background = element_rect(fill = "white", color = NA),
    plot.margin = margin(6, 8, 6, 8)
  )

save_eu_figure(figS2_eu, "Supplementary_Fig3_Radar_6D_Model_Profiles", OUT_DIR, width_mm = W_EU_DOUBLE_MM, height_mm = 142)
