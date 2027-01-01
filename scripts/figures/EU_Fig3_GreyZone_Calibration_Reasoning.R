#!/usr/bin/env Rscript
# European Urology Submission — Figure 3: Calibration Curve + Gradient Overconfidence Ridgelines + Covert Reasoning
# Spec: Elsevier 190 mm double-column, (A)/(B)/(C) uppercase bold tags, lowercase p < 0.001 (Assel/Vickers), 500 DPI TIFF

source("scripts/figures/design_tokens_EU.R")
suppressPackageStartupMessages({
  library(dplyr)
  library(tidyr)
  library(readr)
  library(ggridges)
  library(ggh4x)
  library(patchwork)
})

PLOT_DIR <- "outputs/plot_data"
OUT_DIR  <- "outputs/figures/main"

items <- read_csv(file.path(PLOT_DIR, "fig2_main_532_items.csv"), show_col_types = FALSE) %>%
  mutate(short_label = MODEL_SHORT[model])

# --- Panel (A): Reliability Calibration Curve ---
rep_models <- c("claude-opus-5-6", "gemini-4-neon", "gpt-6.3-astra",
                "deepseek-v4-pro_thinking-on", "deepseek-v4-pro_thinking-off")

cal_bins <- items %>%
  filter(model %in% rep_models) %>%
  mutate(bin = cut(human_top1_pct, breaks = c(0, 45, 55, 65, 75, 85, 100.1), include.lowest = TRUE)) %>%
  group_by(short_label, bin) %>%
  summarise(x_mean = mean(human_top1_pct), y_mean = mean(confidence_pct), y_se = sd(confidence_pct) / sqrt(n()), .groups = "drop") %>%
  mutate(short_label = factor(short_label, levels = MODEL_SHORT[rep_models]))

p_a <- ggplot(cal_bins, aes(x = x_mean, y = y_mean, color = short_label, fill = short_label)) +
  annotate("rect", xmin = -Inf, xmax = 60, ymin = -Inf, ymax = Inf, fill = "#FBECE8", color = NA) +
  geom_abline(slope = 1, intercept = 0, linetype = "dashed", linewidth = 0.44, color = "#444444") +
  geom_ribbon(aes(ymin = y_mean - 1.96 * y_se, ymax = y_mean + 1.96 * y_se), alpha = 0.16, color = NA, show.legend = FALSE) +
  geom_line(linewidth = 0.80) +
  geom_point(aes(shape = short_label), size = 2.2, color = "black", stroke = 0.38) +
  annotate("text", x = 32, y = 97.5, label = "Grey Zone (<60%)", size = 2.10, fontface = "bold", color = "#A93226", hjust = 0) +
  annotate("text", x = 75, y = 67.5, label = "Perfect calibration", angle = 37, size = 1.95, color = "#444444", fontface = "italic") +
  scale_color_manual(values = PAL_MODELS, name = NULL) +
  scale_fill_manual(values  = PAL_MODELS, name = NULL) +
  scale_shape_manual(values = SHAPE_MODELS, name = NULL) +
  scale_x_continuous(breaks = seq(30, 100, 10)) +
  scale_y_continuous(breaks = seq(40, 100, 10)) +
  coord_cartesian(xlim = c(30, 100), ylim = c(35, 100)) +
  labs(x = "Human expert Top-1 support (%)", y = "Model confidence (%)", title = "Confidence calibration curve") +
  theme_test(base_size = 7.9) +
  eu_box_overrides(7.9) +
  theme(
    axis.text = element_text(color = "black", size = 6.9),
    legend.position = c(0.67, 0.22),
    legend.background = element_rect(fill = alpha("white", 0.92), color = "#CCCCCC", linewidth = 0.25),
    legend.key.size = unit(0.22, "cm"),
    legend.text = element_text(size = 5.9)
  ) +
  guides(color = guide_legend(override.aes = list(size = 1.9, alpha = 1)))

# --- Panel (B): Gradient-Filled Grey-Zone Overconfidence Ridgelines ---
grey_df <- items %>% filter(agreement_band == "no")
model_ord_g <- grey_df %>%
  group_by(short_label) %>%
  summarise(mean_gap = mean(overconf_gap), pct80 = 100 * mean(confidence_pct >= 80), .groups = "drop") %>%
  arrange(mean_gap)

grey_df <- grey_df %>%
  mutate(short_f = factor(short_label, levels = rev(model_ord_g$short_label)))
model_ord_g <- model_ord_g %>%
  mutate(short_f = factor(short_label, levels = rev(short_label)))

p_b <- ggplot(grey_df, aes(x = overconf_gap, y = short_f, fill = after_stat(x))) +
  geom_vline(xintercept = 0, linetype = "dashed", linewidth = 0.42, color = "black") +
  geom_density_ridges_gradient(
    scale = 1.25, rel_min_height = 0.015, bandwidth = 4.6, from = -16, to = 62,
    color = "black", linewidth = 0.30, alpha = 0.90
  ) +
  geom_text(
    data = model_ord_g,
    aes(x = 64, y = short_f, label = sprintf("+%.1f pp (%.0f%%)", mean_gap, pct80)),
    inherit.aes = FALSE, hjust = 0, vjust = -0.35, size = 1.95, color = "black", fontface = "bold"
  ) +
  annotate("text", x = -1, y = 8.95, label = "0 (calibrated)", hjust = 1, size = 1.88, fontface = "italic", color = "#1B4F72") +
  scale_fill_gradientn(
    colours = c("#1B4F72", "#5D9BCE", "#F5F7FA", "#E6A94C", "#C84B31", "#8B1E14"),
    limits = c(-20, 60), oob = squish, breaks = c(-20, 0, 20, 40, 60), name = "Error (pp)"
  ) +
  scale_x_continuous(breaks = seq(-20, 60, 20)) +
  coord_cartesian(xlim = c(-22, 97), clip = "off") +
  labs(
    x = "Overconfidence error: AI conf. \u2212 Human Top-1 (pp, n = 253)",
    y = NULL,
    title = "Grey-zone overconfidence distribution (% \u226580% conf.)"
  ) +
  theme_classic(base_size = 7.9) +
  eu_classic_overrides(7.9) +
  theme(
    axis.text = element_text(color = "black", size = 6.7),
    legend.position = "top",
    legend.margin = margin(0, 0, -4, 0),
    legend.key.width = unit(0.85, "cm"),
    legend.key.height = unit(0.18, "cm"),
    legend.title = element_text(size = 6.3, face = "bold"),
    legend.text = element_text(size = 6.0)
  )

# --- Panel (C): Covert Epistemic Hesitation (European Urology Assel/Vickers p < 0.001 / p = 0.17 FDR) ---
rt_focus <- c("gemini-4-neon", "gemini-3.8-flash", "deepseek-v4-pro_thinking-on", "gpt-6.3-astra")
tier_abbr <- c("strong" = "Strong", "consensus" = "Cons.", "near" = "Near", "no" = "Grey")

rt_df <- items %>%
  filter(model %in% rt_focus, !is.na(reasoning_tokens), reasoning_tokens > 0) %>%
  mutate(
    band_short = factor(tier_abbr[agreement_band], levels = unname(tier_abbr[BAND_LEVELS])),
    facet_lab = case_when(
      model == "gemini-4-neon" ~ "Gemini 4 Neon\n3.15\u00d7 | \u03c1 = \u22120.47, p < 0.001",
      model == "gemini-3.8-flash" ~ "Gemini 3.8 Flash\n2.25\u00d7 | \u03c1 = \u22120.46, p < 0.001",
      model == "deepseek-v4-pro_thinking-on" ~ "DeepSeek V4 (Think ON)\n5.29\u00d7 | \u03c1 = \u22120.28, p < 0.001",
      model == "gpt-6.3-astra" ~ "GPT-6.3 Astra (default)\n1.00\u00d7 | \u03c1 = \u22120.08, p = 0.17"
    ),
    facet_f = factor(facet_lab, levels = c(
      "Gemini 4 Neon\n3.15\u00d7 | \u03c1 = \u22120.47, p < 0.001",
      "Gemini 3.8 Flash\n2.25\u00d7 | \u03c1 = \u22120.46, p < 0.001",
      "DeepSeek V4 (Think ON)\n5.29\u00d7 | \u03c1 = \u22120.28, p < 0.001",
      "GPT-6.3 Astra (default)\n1.00\u00d7 | \u03c1 = \u22120.08, p = 0.17"
    ))
  )

rt_meds <- rt_df %>% group_by(facet_f, band_short) %>% summarise(med = median(reasoning_tokens), .groups = "drop")
pal_abbr <- setNames(unname(PAL_BANDS[BAND_LEVELS]), unname(tier_abbr[BAND_LEVELS]))
strip_cols_c <- c(STRIP_TINT_TEAL, STRIP_TINT_TEAL, STRIP_TINT_PLUM, STRIP_TINT_TERRA)

p_c <- ggplot(rt_df, aes(x = band_short, y = reasoning_tokens, fill = band_short)) +
  geom_violin(width = 0.80, alpha = 0.72, color = "black", linewidth = 0.28, trim = TRUE) +
  geom_boxplot(width = 0.22, outlier.shape = NA, alpha = 0.94, color = "black", linewidth = 0.36) +
  geom_jitter(width = 0.08, height = 0, size = 0.48, alpha = 0.22, color = "#222222") +
  geom_line(data = rt_meds, aes(x = band_short, y = med, group = 1), inherit.aes = FALSE, color = "black", linewidth = 0.68) +
  geom_point(data = rt_meds, aes(x = band_short, y = med), inherit.aes = FALSE, shape = 21, size = 1.9, fill = "white", color = "black", stroke = 0.48) +
  facet_wrap2(
    ~ facet_f, nrow = 1, scales = "free_y",
    strip = strip_themed(background_x = elem_list_rect(fill = strip_cols_c, color = NA))
  ) +
  scale_fill_manual(values = pal_abbr) +
  scale_y_log10(labels = label_comma()) +
  labs(
    x = "Human consensus tier (Strong \u226590%, Cons. 75\u201389%, Near 60\u201374%, Grey <60%; N = 532)",
    y = "Reasoning tokens (log\u2081\u2080)",
    title = "Covert epistemic hesitation: internal reasoning expands 2.3\u00d7\u20135.3\u00d7 in clinical grey zones"
  ) +
  theme_test(base_size = 7.9) +
  eu_box_overrides(7.9) +
  theme(
    axis.text = element_text(color = "black", size = 6.9),
    legend.position = "none",
    strip.text = element_text(size = 6.6, face = "bold", lineheight = 1.08, color = "black"),
    panel.spacing.x = unit(0.22, "cm")
  )

top_row3 <- (free(p_a, side = "l") | p_b) + plot_layout(widths = c(0.88, 1.24))
fig3_eu <- (top_row3 / p_c) +
  plot_layout(heights = c(1.08, 1.00)) +
  plot_annotation(tag_levels = "A", tag_prefix = "(", tag_suffix = ")") &
  theme(plot.tag = element_text(face = "bold", size = 10.5, color = "black"))

save_eu_figure(fig3_eu, "Fig3_GreyZone_Calibration_Reasoning", OUT_DIR, width_mm = W_EU_DOUBLE_MM, height_mm = 148)
