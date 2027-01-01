#!/usr/bin/env Rscript
# European Urology Submission — Figure 5: Ideal-World Anchoring vs. Real-World Implementation Adaptation (n = 75)
# Spec: Elsevier 190 mm double-column, (A)/(B)/(C) uppercase bold tags, Assel/Vickers exact p-values (NO "ns"!), 1000 DPI TIFF

source("scripts/figures/design_tokens_EU.R")
suppressPackageStartupMessages({
  library(dplyr)
  library(tidyr)
  library(readr)
  library(patchwork)
  library(ggrepel)
})

TAB_DIR <- "outputs/tables"
OUT_DIR <- "outputs/figures/main"

t3  <- read_csv(file.path(TAB_DIR, "Table3_RealWorld_NL75_Global75_APAC10.csv"), show_col_types = FALSE) %>%
  mutate(short_label = MODEL_SHORT[model], concise_label = MODEL_CONCISE[model])
t3b <- read_csv(file.path(TAB_DIR, "Table3b_NL_Anchoring_ExactTests.csv"), show_col_types = FALSE)

# Assel, Vickers & Sjoberg (Eur Urol 2019): NEVER print "ns" — display exact numeric p for non-significant models!
df_m <- t3 %>%
  left_join(t3b %>% select(model, wilcox_anchoring_fdr, wilcox_steering_fdr), by = "model") %>%
  arrange(desc(nl26_top1_pct), desc(global24_top1_pct)) %>%
  mutate(
    short_f = factor(short_label, levels = rev(short_label)),
    y_pos = as.numeric(short_f),
    mid_x = (global24_top1_pct + nl26_top1_pct) / 2,
    steer_lbl = ifelse(wilcox_steering_fdr < 0.001,
                       paste0(concise_label, " (***)"),
                       sprintf("%s (p = %.2f)", concise_label, wilcox_steering_fdr))
  )
zebra_5 <- df_m %>% filter(y_pos %% 2 == 1)

# --- Panel (A): Enhanced Dumbbell (Global Ideal 2024 -> NL Real-World 2026) ---
p_a <- ggplot(df_m, aes(y = y_pos)) +
  geom_rect(data = zebra_5, aes(ymin = y_pos - 0.46, ymax = y_pos + 0.46),
            xmin = -Inf, xmax = Inf, fill = ZEBRA_FILL, inherit.aes = FALSE) +
  geom_segment(aes(x = global24_top1_pct, xend = nl26_top1_pct, yend = y_pos), color = "#C5C5C5", linewidth = 1.2) +
  geom_segment(aes(x = global24_top1_pct, xend = mid_x - 1.0, yend = y_pos), color = "#C84B31", linewidth = 0.80,
               arrow = arrow(angle = 26, length = unit(0.11, "cm"), type = "closed")) +
  geom_point(aes(x = global24_top1_pct, fill = "Global Ideal (2024)"), shape = 21, size = 2.55, color = "black", stroke = 0.44) +
  geom_point(aes(x = nl26_top1_pct, fill = "NL Real-World (2026)"), shape = 22, size = 2.45, color = "black", stroke = 0.44) +
  geom_text(aes(x = nl26_top1_pct - 1.6, label = sprintf("\u2212%.1f pp", abs(top1_drop_ideal_to_nl_pp))),
            hjust = 1, size = 2.02, color = "#A93226", fontface = "bold") +
  scale_fill_manual(values = c("Global Ideal (2024)" = "#2C6E91", "NL Real-World (2026)" = "#C84B31"), name = NULL) +
  scale_y_continuous(breaks = df_m$y_pos, labels = df_m$short_f, expand = expansion(mult = c(0.06, 0.06))) +
  scale_x_continuous(limits = c(39, 88), breaks = seq(45, 85, 10)) +
  labs(x = "Top-1 match (%, n = 75 paired)", y = NULL, title = "Ideal-to-real-world drop") +
  theme_classic(base_size = 8.0) +
  eu_classic_overrides(8.0) +
  theme(
    axis.text = element_text(color = "black", size = 7.0),
    legend.position = "top",
    legend.margin = margin(0, 0, -4, 0),
    legend.text = element_text(size = 6.7)
  ) +
  guides(fill = guide_legend(override.aes = list(size = 2.4)))

# --- Panel (B): Quadrant Bubble Plot (Steering Gain vs. Residual Anchoring Bias) ---
p_b <- ggplot(df_m, aes(x = steering_gain_tvd, y = anchoring_bias_tvd)) +
  annotate("rect", xmin = -Inf, xmax = Inf, ymin = 0, ymax = Inf, fill = "#FBECE8", alpha = 0.72, color = NA) +
  annotate("rect", xmin = -Inf, xmax = Inf, ymin = -Inf, ymax = 0, fill = "#E6F1F8", alpha = 0.72, color = NA) +
  geom_hline(yintercept = 0, linetype = "dashed", linewidth = 0.44, color = "#333333") +
  geom_vline(xintercept = 0, linetype = "dotted", linewidth = 0.38, color = "#666666") +
  geom_point(aes(fill = short_label, size = on_reversals_follow_nl_pct), shape = 21, color = "black", stroke = 0.46, alpha = 0.92) +
  geom_text_repel(
    aes(label = steer_lbl),
    size = 1.98, color = "black", box.padding = 0.46, point.padding = 0.34,
    nudge_y = ifelse(df_m$model == "gemini-4-neon", 0.011, 0),
    nudge_x = ifelse(df_m$model == "gemini-4-neon", -0.010, 0),
    force = 7, segment.color = "#777777", segment.size = 0.25, seed = 2026, max.overlaps = 20
  ) +
  annotate("text", x = 0.002, y = 0.056, label = "Anchored to Global Ideal (TVD\u2099\u2097 > TVD Global)",
           hjust = 0, size = 1.95, color = "#A93226", fontface = "italic") +
  annotate("text", x = 0.002, y = -0.064, label = "Adapted to NL Real-World (TVD\u2099\u2097 < TVD Global)",
           hjust = 0, size = 1.95, color = "#1B4F72", fontface = "italic") +
  scale_fill_manual(values = PAL_MODELS, guide = "none") +
  scale_size_area(max_size = 5.2, breaks = c(35, 45, 55), name = "NL follow (%)") +
  scale_x_continuous(limits = c(-0.002, 0.120), breaks = seq(0, 0.10, 0.02)) +
  scale_y_continuous(limits = c(-0.070, 0.062), breaks = seq(-0.05, 0.05, 0.025)) +
  labs(
    x = "Prompt steering gain (\u0394TVD; *** FDR p < 0.001)",
    y = "Anchoring bias (TVD\u2099\u2097 \u2212 TVD Global)",
    title = "Steering gain vs. anchoring bias"
  ) +
  theme_test(base_size = 8.0) +
  eu_box_overrides(8.0) +
  theme(
    axis.text = element_text(color = "black", size = 7.0),
    legend.position = "top",
    legend.margin = margin(0, 0, -4, 0),
    legend.key.size = unit(0.22, "cm"),
    legend.title = element_text(size = 6.4, face = "bold"),
    legend.text = element_text(size = 6.2)
  ) +
  guides(size = guide_legend(nrow = 1, override.aes = list(fill = "#2C6E91", alpha = 1)))

# --- Panel (C): Balanced 100% Stacked Outcome on 28 NL-vs-Global Reversals ---
rev_long <- df_m %>%
  mutate(other_pct = pmax(0, 100 - on_reversals_follow_nl_pct - on_reversals_stuck_global_pct)) %>%
  select(short_f,
         `Followed NL Real-World` = on_reversals_follow_nl_pct,
         `Stuck in Global Ideal`  = on_reversals_stuck_global_pct,
         `Other Option`           = other_pct) %>%
  pivot_longer(-short_f, names_to = "outcome", values_to = "pct") %>%
  mutate(outcome = factor(outcome, levels = c("Other Option", "Stuck in Global Ideal", "Followed NL Real-World")))

p_c <- ggplot(rev_long, aes(x = pct, y = short_f, fill = outcome)) +
  geom_col(width = 0.60, alpha = 0.76, color = "white", linewidth = 0.35) +
  geom_text(
    data = rev_long %>% filter(pct >= 18),
    aes(group = outcome,
        label = sprintf("%.0f%%", pct),
        color = ifelse(outcome == "Other Option", "black", "white")),
    position = position_stack(vjust = 0.5), size = 2.05, fontface = "bold"
  ) +
  scale_color_identity() +
  scale_fill_manual(
    values = c("Followed NL Real-World" = "#2C6E91", "Stuck in Global Ideal" = "#D05A45", "Other Option" = "#DFDFDF"),
    breaks = c("Followed NL Real-World", "Stuck in Global Ideal", "Other Option"),
    name = NULL
  ) +
  scale_x_continuous(expand = expansion(mult = c(0, 0.02)), breaks = seq(0, 100, 25)) +
  labs(
    x = "Share of 28 NL-vs-Global reversal items (%)",
    y = NULL,
    title = "Decision outcome when Dutch experts reversed Global consensus (n = 28)"
  ) +
  theme_classic(base_size = 8.0) +
  eu_classic_overrides(8.0) +
  theme(
    axis.text = element_text(color = "black", size = 7.0),
    legend.position = "top",
    legend.margin = margin(0, 0, -4, 0),
    legend.text = element_text(size = 6.7),
    legend.key.size = unit(0.26, "cm")
  )

top_row5 <- (p_a | p_b) + plot_layout(widths = c(1.0, 1.06))
fig5_eu <- (top_row5 / p_c) +
  plot_layout(heights = c(1.32, 0.80)) +
  plot_annotation(tag_levels = "A", tag_prefix = "(", tag_suffix = ")") &
  theme(plot.tag = element_text(face = "bold", size = 10.5, color = "black"))

save_eu_figure(fig5_eu, "Fig5_Ideal_vs_RealWorld_Anchoring", OUT_DIR, width_mm = W_EU_DOUBLE_MM, height_mm = 132)
