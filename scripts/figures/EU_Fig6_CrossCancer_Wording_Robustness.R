#!/usr/bin/env Rscript
# European Urology Submission — Figure 6: Cross-Cancer Generalisation, Sub-Cohort Heatmap, Wording Invariance & Retest
# Spec: Elsevier 190 mm double-column, (A)/(B)/(C)/(D) uppercase bold tags, British English, lowercase p, 1000 DPI TIFF

source("scripts/figures/design_tokens_EU.R")
suppressPackageStartupMessages({
  library(dplyr)
  library(tidyr)
  library(readr)
  library(ggh4x)
  library(patchwork)
  library(ggrepel)
})

TAB_DIR <- "outputs/tables"
OUT_DIR <- "outputs/figures/main"

ts3  <- read_csv(file.path(TAB_DIR, "TableS3_Cross_Cancer_Prostate_vs_Breast.csv"), show_col_types = FALSE) %>%
  mutate(short_label = MODEL_SHORT[model], concise_label = MODEL_CONCISE[model])
ts4b <- read_csv(file.path(TAB_DIR, "TableS4b_Wording_ExactTests.csv"), show_col_types = FALSE) %>%
  mutate(short_label = MODEL_SHORT[model])
ts5  <- read_csv(file.path(TAB_DIR, "TableS5_CrossRegion_TestRetest_Reproducibility.csv"), show_col_types = FALSE)

# --- Panel (A): Cross-Cancer Generalisation Scatter ---
cc_wide <- ts3 %>%
  filter(grepl("Prostate Cancer|Early Breast", cohort)) %>%
  mutate(cancer = ifelse(grepl("Prostate", cohort), "Prostate", "Breast")) %>%
  select(model, short_label, concise_label, cancer, top1_pct, jsd_mean) %>%
  pivot_wider(names_from = cancer, values_from = c(top1_pct, jsd_mean))

ct_cc <- cor.test(cc_wide$top1_pct_Prostate, cc_wide$top1_pct_Breast, method = "pearson")

cc_lbl <- tibble(
  model = c("claude-opus-5-6", "claude-sonnet-5-6", "gemini-4-neon", "gemini-3.8-flash",
            "gpt-6.3-astra", "gpt-6.2-sol", "deepseek-v4-pro_thinking-on", "deepseek-v4-pro_thinking-off"),
  lbl   = c("Opus 5.6", "Sonnet 5.6", "Gemini 4 Neon", "Gemini Flash",
            "GPT-6.3 Astra", "GPT-6.2 Sol", "DeepSeek ON", "DeepSeek OFF"),
  lx    = c(81.5, 80.2, 74.0, 73.2, 78.6, 66.8, 65.5, 70.8),
  ly    = c(68.2, 55.6, 70.6, 56.2, 59.6, 65.6, 55.0, 48.2)
) %>%
  left_join(cc_wide %>% select(model, top1_pct_Prostate, top1_pct_Breast), by = "model")

p_a <- ggplot(cc_wide, aes(x = top1_pct_Prostate, y = top1_pct_Breast)) +
  geom_abline(slope = 1, intercept = 0, linetype = "dashed", linewidth = 0.40, color = "#666666") +
  geom_smooth(method = "lm", formula = y ~ x, se = TRUE, color = "#2C6E91", fill = "#DDEBF4", linewidth = 0.65, alpha = 0.55) +
  geom_segment(data = cc_lbl, aes(x = top1_pct_Prostate, y = top1_pct_Breast, xend = lx, yend = ly),
               color = "#999999", linewidth = 0.25) +
  geom_point(aes(fill = short_label, shape = short_label), size = 2.85, color = "black", stroke = 0.45) +
  geom_text(data = cc_lbl, aes(x = lx, y = ly, label = lbl), size = 2.00, color = "black", fontface = "bold") +
  annotate("text", x = 62.6, y = 76.2,
           label = sprintf("Pearson r = %.2f\n%s", ct_cc$estimate, fmt_eu_p(ct_cc$p.value)),
           hjust = 0, size = 2.10, fontface = "bold", color = "#1B4F72", lineheight = 0.96) +
  scale_fill_manual(values = PAL_MODELS, guide = "none") +
  scale_shape_manual(values = SHAPE_MODELS, guide = "none") +
  scale_x_continuous(limits = c(62, 85), breaks = seq(65, 80, 5)) +
  scale_y_continuous(limits = c(46, 79), breaks = seq(50, 75, 5)) +
  labs(x = "Prostate Top-1 (APCCC, n = 403, %)", y = "Breast Top-1 (St. Gallen, n = 129, %)", title = "Cross-cancer generalisation") +
  theme_test(base_size = 7.9) +
  eu_box_overrides(7.9) +
  theme(axis.text = element_text(color = "black", size = 7.0), legend.position = "none")

# --- Panel (B): Sub-Cohort Bubble Heatmap (Fill = Top-1%, Size = 1 - JSD) ---
ed_sub <- ts3 %>%
  filter(grepl("Diagnostics|Part 1|Part 2|Early Breast", cohort)) %>%
  mutate(
    ed_clean = case_when(
      grepl("Diagnostics", cohort) ~ "Diag 25\n(n = 88)",
      grepl("Part 1", cohort)      ~ "2026 P1\n(n = 134)",
      grepl("Part 2", cohort)      ~ "2026 P2\n(n = 181)",
      grepl("Breast", cohort)      ~ "St. Gallen\n(n = 129)"
    ),
    cancer_facet = factor(
      ifelse(grepl("Breast", cohort), "Breast", "Prostate (APCCC)"),
      levels = c("Prostate (APCCC)", "Breast")
    ),
    ed_f = factor(ed_clean, levels = c("Diag 25\n(n = 88)", "2026 P1\n(n = 134)", "2026 P2\n(n = 181)", "St. Gallen\n(n = 129)")),
    short_f = factor(short_label, levels = rev(MODEL_SHORT[MODEL_LEVELS])),
    fidelity = 1 - jsd_mean
  )

p_b <- ggplot(ed_sub, aes(x = ed_f, y = short_f)) +
  geom_tile(aes(fill = top1_pct), color = "white", linewidth = 0.55, alpha = 0.56) +
  geom_point(aes(fill = top1_pct, size = fidelity), shape = 21, color = "black", stroke = 0.44) +
  geom_text(
    aes(label = sprintf("%.0f", top1_pct),
        color = ifelse(top1_pct >= 74 | top1_pct <= 54, "white", "black")),
    size = 2.00, fontface = "bold"
  ) +
  facet_grid2(
    . ~ cancer_facet, scales = "free_x", space = "free_x",
    strip = strip_themed(background_x = elem_list_rect(fill = c(STRIP_TINT_BLUE, STRIP_TINT_TERRA), color = NA))
  ) +
  scale_color_identity() +
  scale_fill_gradientn(
    colours = c("#C84B31", "#F4A582", "#FFFFFF", "#6BAED6", "#1B4F72"),
    limits = c(48, 86), oob = squish, name = "Top-1 (%)"
  ) +
  scale_size_continuous(range = c(4.4, 7.1), breaks = c(0.86, 0.92, 0.97), name = "1 \u2212 JSD") +
  labs(x = NULL, y = NULL, title = "Sub-cohort bubble heatmap (size = 1 \u2212 JSD)") +
  theme_classic(base_size = 7.9) +
  eu_classic_overrides(7.9) +
  theme(
    axis.text = element_text(color = "black", size = 6.6),
    axis.line = element_blank(),
    axis.ticks = element_blank(),
    panel.spacing.x = unit(0.14, "cm"),
    strip.text = element_text(size = 6.6, face = "bold", color = "black"),
    legend.position = "right",
    legend.key.width = unit(0.24, "cm"),
    legend.key.height = unit(0.42, "cm"),
    legend.title = element_text(size = 6.4, face = "bold"),
    legend.text = element_text(size = 6.2)
  ) +
  guides(size = guide_legend(override.aes = list(fill = "#6BAED6", alpha = 1)))

# --- Panel (C): Wording Invariance (n = 58 Verbatim vs Narrative) ---
w_ord <- ts4b %>%
  mutate(short_f = factor(short_label, levels = rev(MODEL_SHORT[MODEL_LEVELS])), y_pos = as.numeric(short_f))
zebra_c <- w_ord %>% filter(y_pos %% 2 == 1)

p_c <- ggplot(w_ord, aes(y = y_pos)) +
  geom_rect(data = zebra_c, aes(ymin = y_pos - 0.46, ymax = y_pos + 0.46),
            xmin = -Inf, xmax = Inf, fill = ZEBRA_FILL, inherit.aes = FALSE) +
  geom_segment(aes(x = v_jsd, xend = n_jsd, yend = y_pos), color = "#999999", linewidth = 0.85) +
  geom_point(aes(x = v_jsd, fill = "Verbatim", shape = "Verbatim"), size = 2.45, color = "black", stroke = 0.44) +
  geom_point(aes(x = n_jsd, fill = "Narrative", shape = "Narrative"), size = 2.45, color = "black", stroke = 0.44) +
  annotate("text", x = 0.036, y = 7.5, label = "0/8 significant\n(all FDR p \u2265 0.14)",
           hjust = 0, size = 2.05, fontface = "italic", color = "#333333", lineheight = 0.95) +
  scale_fill_manual(values = c("Verbatim" = "#1B4F72", "Narrative" = "#E69F00"), name = NULL) +
  scale_shape_manual(values = c("Verbatim" = 21, "Narrative" = 22), name = NULL) +
  scale_y_continuous(breaks = w_ord$y_pos, labels = w_ord$short_f, expand = expansion(mult = c(0.06, 0.06))) +
  scale_x_continuous(limits = c(0, 0.080), breaks = seq(0, 0.08, 0.02)) +
  labs(x = "Mean JSD (n = 58 paired 2022 items)", y = NULL, title = "Wording invariance (n = 58)") +
  theme_classic(base_size = 7.9) +
  eu_classic_overrides(7.9) +
  theme(
    axis.text = element_text(color = "black", size = 7.0),
    legend.position = "top",
    legend.margin = margin(0, 0, -4, 0),
    legend.text = element_text(size = 6.7)
  )

# --- Panel (D): Cross-Region Retest Lollipop (China vs Australia, N = 1,458) ---
retest_plot <- ts5 %>%
  mutate(
    label_short = case_when(
      pack == "01_main_prospective_532" & grepl("thinking-off", model) ~ "Main 532 (DS OFF)",
      pack == "01_main_prospective_532" & grepl("thinking-on", model)  ~ "Main 532 (DS ON)",
      pack == "01_main_prospective_532" & grepl("gemini", model)       ~ "Main 23 (Gemini)",
      pack == "02_longitudinal_drift_95"   ~ "Longit. 95 (DS OFF)",
      pack == "03a_realworld_nl_75"        ~ "NL 75 (DS OFF)",
      pack == "03b_idealworld_global24_75" ~ "Global 75 (DS OFF)",
      pack == "03c_resource_limited_10"    ~ "APAC 10 (DS OFF)",
      pack == "04a_wording_verbatim_58"    ~ "Verbatim 58 (DS OFF)",
      pack == "04b_wording_narrative_58"   ~ "Narrative 58 (DS OFF)"
    ),
    grp = ifelse(grepl("DS ON", label_short), "Stochastic CoT", "Deterministic (T = 0)")
  ) %>%
  arrange(exact_choice_agree_pct) %>%
  mutate(label_f = factor(label_short, levels = label_short), y_pos = as.numeric(label_f))
zebra_d <- retest_plot %>% filter(y_pos %% 2 == 1)

p_d <- ggplot(retest_plot, aes(y = y_pos)) +
  geom_rect(data = zebra_d, aes(ymin = y_pos - 0.46, ymax = y_pos + 0.46),
            xmin = -Inf, xmax = Inf, fill = ZEBRA_FILL, inherit.aes = FALSE) +
  geom_segment(aes(x = 75, xend = exact_choice_agree_pct, yend = y_pos, color = grp), linewidth = 1.2) +
  geom_point(aes(x = exact_choice_agree_pct, fill = grp), shape = 21, size = 2.6, color = "black", stroke = 0.44) +
  geom_text(aes(x = exact_choice_agree_pct + 1.0, label = sprintf("%.1f%% (\u03ba = %.2f)", exact_choice_agree_pct, cohens_kappa)),
            hjust = 0, size = 1.98, color = "black") +
  scale_color_manual(values = c("Deterministic (T = 0)" = "#2C6E91", "Stochastic CoT" = "#7B3294"), name = NULL) +
  scale_fill_manual(values  = c("Deterministic (T = 0)" = "#2C6E91", "Stochastic CoT" = "#7B3294"), name = NULL) +
  scale_y_continuous(breaks = retest_plot$y_pos, labels = retest_plot$label_f, expand = expansion(mult = c(0.06, 0.06))) +
  scale_x_continuous(limits = c(75, 115), breaks = seq(75, 100, 5)) +
  labs(x = "Cross-region exact agreement (%)", y = NULL, title = "Cross-region retest (CN vs. AU)") +
  theme_classic(base_size = 7.9) +
  eu_classic_overrides(7.9) +
  theme(
    axis.text = element_text(color = "black", size = 6.7),
    legend.position = "top",
    legend.margin = margin(0, 0, -4, 0),
    legend.text = element_text(size = 6.6),
    legend.key.size = unit(0.24, "cm")
  )

top_row6 <- (p_a | p_b) + plot_layout(widths = c(0.86, 1.24))
bot_row6 <- (p_c | p_d) + plot_layout(widths = c(1.0, 1.05))
fig6_eu <- (free(top_row6) / bot_row6) +
  plot_layout(heights = c(1.04, 0.96)) +
  plot_annotation(tag_levels = "A", tag_prefix = "(", tag_suffix = ")") &
  theme(plot.tag = element_text(face = "bold", size = 10.5, color = "black"))

save_eu_figure(fig6_eu, "Fig6_CrossCancer_Wording_Robustness", OUT_DIR, width_mm = W_EU_DOUBLE_MM, height_mm = 140)
