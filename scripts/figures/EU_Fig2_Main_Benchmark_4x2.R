#!/usr/bin/env Rscript
# European Urology Submission — Figure 2: 4x2 Benchmark Forest Table + Pareto Frontier + 2x2 Vendor Ribbons
# Spec: Elsevier 190 mm double-column, (A)/(B)/(C) uppercase bold tags, CVD #1F8A70, 1000 DPI LZW TIFF + PDF + PNG

source("scripts/figures/design_tokens_EU.R")
suppressPackageStartupMessages({
  library(dplyr)
  library(tidyr)
  library(readr)
  library(ggh4x)
  library(patchwork)
})

TAB_DIR <- "outputs/tables"
OUT_DIR <- "outputs/figures/main"

t2  <- read_csv(file.path(TAB_DIR, "Table2_Main_Prospective_532_Overview.csv"), show_col_types = FALSE)
# Label JSD from item-level means: the 4-decimal table value would be rounded twice
jsd_exact <- read_csv(file.path(dirname(TAB_DIR), "plot_data", "fig2_main_532_items.csv"), show_col_types = FALSE) %>%
  group_by(model) %>% summarise(jsd_exact = mean(jsd))
t2  <- left_join(t2, jsd_exact, by = "model")
t2b <- read_csv(file.path(TAB_DIR, "Table2b_Main_Prospective_By_Consensus_Tier.csv"), show_col_types = FALSE)

# --- Panel (A): Full-Width Forest Table-Plot (N = 532) ---
t2_ord <- t2 %>%
  mutate(short_label = MODEL_SHORT[model], concise_label = MODEL_CONCISE[model]) %>%
  arrange(desc(top1_pct)) %>%
  mutate(
    row_id   = rev(row_number()),
    top1_txt = gsub("-", "\u2013", top1_fmt),
    cons_txt = gsub("-", "\u2013", cons75_fmt),
    jsd_txt  = sprintf("%.3f", jsd_exact),
    rho_txt  = sprintf("%.2f", entropy_rho)
  )
stripe_a <- t2_ord %>% filter(row_number() %% 2 == 0)

p_a <- ggplot(t2_ord, aes(y = row_id)) +
  geom_rect(
    data = stripe_a, aes(ymin = row_id - 0.48, ymax = row_id + 0.48),
    xmin = 0, xmax = 218, fill = ZEBRA_FILL, inherit.aes = FALSE
  ) +
  annotate("segment", x = 75, xend = 75, y = 0.50, yend = 8.48, linetype = "dashed", linewidth = 0.36, color = "#999999") +
  annotate("segment", x = 0, xend = 218, y = 8.56, yend = 8.56, linewidth = 0.46, color = "black") +
  annotate("segment", x = 0, xend = 218, y = 0.45, yend = 0.45, linewidth = 0.44, color = "black") +
  geom_errorbar(aes(xmin = cons75_ci_lo, xmax = cons75_ci_hi), orientation = "y", width = 0, linewidth = 0.55, color = "#1B4F72", position = position_nudge(y = 0.14)) +
  geom_point(aes(x = cons75_pct), shape = 21, size = 2.35, fill = "#1B4F72", color = "black", stroke = 0.40, position = position_nudge(y = 0.14)) +
  geom_errorbar(aes(xmin = top1_ci_lo, xmax = top1_ci_hi), orientation = "y", width = 0, linewidth = 0.55, color = "#C84B31", position = position_nudge(y = -0.14)) +
  geom_point(aes(x = top1_pct), shape = 22, size = 2.25, fill = "#C84B31", color = "black", stroke = 0.40, position = position_nudge(y = -0.14)) +
  geom_text(aes(x = 2, label = short_label), hjust = 0, size = 2.20, color = "black", fontface = "bold") +
  geom_text(aes(x = 110, label = top1_txt), hjust = 0, size = 2.10, color = "black") +
  geom_text(aes(x = 148, label = cons_txt), hjust = 0, size = 2.10, color = "#1B4F72", fontface = "bold") +
  geom_text(aes(x = 192, label = jsd_txt),  hjust = 0.5, size = 2.10, color = "black") +
  geom_text(aes(x = 210, label = rho_txt),  hjust = 0.5, size = 2.10, color = "black") +
  annotate("text", x = 2,   y = 9.08, label = "Model (4\u00d72 matrix)", hjust = 0, fontface = "bold", size = 2.30) +
  annotate("text", x = 77,  y = 9.08, label = "Agreement (%, 95% CI)", hjust = 0.5, fontface = "bold", size = 2.30) +
  annotate("text", x = 110, y = 9.08, label = "Overall Top-1 (N = 532)", hjust = 0, fontface = "bold", size = 2.20, color = "#C84B31") +
  annotate("text", x = 148, y = 9.08, label = "Consensus \u226575% (n = 144)", hjust = 0, fontface = "bold", size = 2.20, color = "#1B4F72") +
  annotate("text", x = 192, y = 9.08, label = "Mean JSD", hjust = 0.5, fontface = "bold", size = 2.20) +
  annotate("text", x = 210, y = 9.08, label = "Entropy \u03c1", hjust = 0.5, fontface = "bold", size = 2.20) +
  annotate("point", x = 4, y = -0.32, shape = 22, size = 2.05, fill = "#C84B31", color = "black", stroke = 0.36) +
  annotate("text",  x = 8, y = -0.32, label = "Overall Top-1 (N = 532)", hjust = 0, size = 2.05, color = "black") +
  annotate("point", x = 112, y = -0.32, shape = 21, size = 2.05, fill = "#1B4F72", color = "black", stroke = 0.36) +
  annotate("text",  x = 116, y = -0.32, label = "Formal Consensus \u226575% (n = 144)", hjust = 0, size = 2.05, color = "black") +
  scale_x_continuous(limits = c(0, 219), breaks = c(55, 70, 85, 100), expand = c(0, 0)) +
  scale_y_continuous(limits = c(-0.68, 9.6), expand = c(0, 0)) +
  coord_cartesian(clip = "off") +
  labs(x = NULL, y = NULL, title = "Dual-cancer 2025\u20132026 core benchmark (N = 532)") +
  theme_classic(base_size = 8.0) +
  eu_classic_overrides(8.0) +
  theme(
    axis.text = element_text(color = "black", size = 7.0),
    axis.text.y = element_blank(),
    axis.ticks.y = element_blank(),
    axis.line = element_blank(),
    axis.ticks.x = element_line(color = "black", linewidth = 0.40),
    plot.title = element_text(margin = margin(t = 2, b = 4)),
    plot.margin = margin(5, 6, 4, 12)
  )

# --- Panel (B): Multi-Objective Pareto Bubble Frontier ---
arrow_pairs <- tibble(
  from = c("Claude Sonnet 5.6", "Gemini 3.8 Flash", "GPT-6.2 Sol", "DeepSeek V4 (Think OFF)"),
  to   = c("Claude Opus 5.6",   "Gemini 4 Neon",    "GPT-6.3 Astra", "DeepSeek V4 (Think ON)")
) %>%
  left_join(t2_ord %>% select(short_label, x1 = jsd_mean, y1 = top1_pct), by = c("from" = "short_label")) %>%
  left_join(t2_ord %>% select(short_label, x2 = jsd_mean, y2 = top1_pct), by = c("to" = "short_label"))

lbl_pos <- tibble(
  model = c("claude-opus-5-6", "claude-sonnet-5-6", "gemini-4-neon", "gpt-6.3-astra",
            "gemini-3.8-flash", "gpt-6.2-sol", "deepseek-v4-pro_thinking-on", "deepseek-v4-pro_thinking-off"),
  concise = c("Opus 5.6", "Sonnet 5.6", "Gemini 4 Neon", "GPT-6.3 Astra",
              "Gemini Flash", "GPT-6.2 Sol", "DeepSeek ON", "DeepSeek OFF"),
  lx = c(0.056, 0.090, 0.044, 0.102, 0.068, 0.128, 0.084, 0.114),
  ly = c(79.8,  77.6,  69.6,  74.8,  66.2,  71.6,  62.6,  57.5)
) %>%
  left_join(t2_ord %>% select(model, jsd_mean, top1_pct), by = "model")

p_b <- ggplot(t2_ord, aes(x = jsd_mean, y = top1_pct)) +
  geom_segment(
    data = arrow_pairs, aes(x = x1, y = y1, xend = x2, yend = y2),
    color = "#666666", linewidth = 0.48, arrow = arrow(length = unit(0.11, "cm"), type = "closed")
  ) +
  geom_segment(data = lbl_pos, aes(x = jsd_mean, y = top1_pct, xend = lx, yend = ly), color = "#999999", linewidth = 0.25) +
  geom_point(aes(fill = short_label, size = entropy_rho), shape = 21, color = "black", stroke = 0.45, alpha = 0.92) +
  geom_text(data = lbl_pos, aes(x = lx, y = ly, label = concise), size = 2.00, color = "black", fontface = "bold") +
  annotate("text", x = 0.145, y = 82.6, label = "Pareto optimum \u2192 top-right", hjust = 0, size = 2.00, fontface = "italic", color = "#1B4F72") +
  scale_fill_manual(values = PAL_MODELS, guide = "none") +
  scale_size_area(max_size = 5.1, breaks = c(0.25, 0.45, 0.65), name = "Entropy \u03c1") +
  scale_x_reverse(limits = c(0.148, 0.024), breaks = seq(0.04, 0.14, 0.02)) +
  scale_y_continuous(limits = c(55, 84), breaks = seq(60, 80, 5)) +
  labs(x = "Mean JSD (lower = better)", y = "Overall Top-1 (%)", title = "Fidelity & uncertainty frontier") +
  theme_test(base_size = 7.9) +
  eu_box_overrides(7.9) +
  theme(
    axis.text = element_text(color = "black", size = 6.9),
    legend.position = "top",
    legend.margin = margin(0, 0, -4, 0),
    legend.key.size = unit(0.22, "cm"),
    legend.title = element_text(size = 6.4, face = "bold"),
    legend.text = element_text(size = 6.2)
  ) +
  guides(size = guide_legend(nrow = 1, override.aes = list(fill = "#5D9BCE", alpha = 1)))

# --- Panel (C): 2x2 Vendor-Faceted Flagship vs. Balanced Decay Ribbons ---
tier_short <- c("strong" = "Strong", "consensus" = "Cons.", "near" = "Near", "no" = "Grey")
v_df <- t2b %>%
  mutate(
    band_f = factor(tier_short[agreement_band], levels = unname(tier_short[BAND_LEVELS])),
    band_num = as.numeric(band_f),
    role = ifelse(model %in% c("claude-opus-5-6", "gemini-4-neon", "gpt-6.3-astra", "deepseek-v4-pro_thinking-on"),
                  "Flagship / Think ON", "Balanced / Think OFF"),
    vendor_f = factor(vendor, levels = c("Anthropic", "Google", "OpenAI", "DeepSeek"))
  )

v_rib <- v_df %>%
  select(vendor_f, band_num, role, top1_pct) %>%
  pivot_wider(names_from = role, values_from = top1_pct)

pal_vendor_eu <- c("Anthropic" = "#1B4F72", "Google" = "#1F8A70", "OpenAI" = "#C84B31", "DeepSeek" = "#7B3294")
strip_vendor_eu <- c(STRIP_TINT_BLUE, STRIP_TINT_TEAL, STRIP_TINT_TERRA, STRIP_TINT_PLUM)

p_c <- ggplot(v_df, aes(x = band_num, y = top1_pct)) +
  annotate("rect", xmin = 3.55, xmax = 4.35, ymin = -Inf, ymax = Inf, fill = "#FBEAE5", color = NA) +
  geom_ribbon(
    data = v_rib,
    aes(x = band_num, ymin = pmin(`Balanced / Think OFF`, `Flagship / Think ON`),
        ymax = pmax(`Balanced / Think OFF`, `Flagship / Think ON`), fill = vendor_f),
    inherit.aes = FALSE, alpha = 0.28
  ) +
  geom_line(aes(color = vendor_f, linetype = role, group = role), linewidth = 0.80) +
  geom_point(aes(fill = vendor_f, shape = role), size = 2.05, color = "black", stroke = 0.38) +
  facet_wrap2(
    ~ vendor_f, nrow = 2, ncol = 2,
    strip = strip_themed(background_x = elem_list_rect(fill = strip_vendor_eu, color = NA))
  ) +
  scale_color_manual(values = pal_vendor_eu, guide = "none") +
  scale_fill_manual(values  = pal_vendor_eu, guide = "none") +
  scale_linetype_manual(values = c("Flagship / Think ON" = "solid", "Balanced / Think OFF" = "dashed"), name = NULL) +
  scale_shape_manual(values = c("Flagship / Think ON" = 21, "Balanced / Think OFF" = 24), name = NULL) +
  scale_x_continuous(breaks = 1:4, labels = unname(tier_short[BAND_LEVELS]), limits = c(0.7, 4.35)) +
  scale_y_continuous(limits = c(44, 101), breaks = c(50, 75, 100)) +
  labs(
    x = "Human consensus tier (shaded = Grey Zone <60%)",
    y = "Top-1 agreement (%)",
    title = "Within-vendor Flagship vs. Balanced grey-zone drop"
  ) +
  theme_test(base_size = 7.9) +
  eu_box_overrides(7.9) +
  theme(
    axis.text = element_text(color = "black", size = 6.6),
    strip.text = element_text(size = 6.7, face = "bold", color = "black", margin = margin(t = 2, b = 2)),
    legend.position = "top",
    legend.margin = margin(0, 0, -4, 0),
    legend.text = element_text(size = 6.5),
    panel.spacing = unit(0.18, "cm")
  ) +
  guides(shape = guide_legend(override.aes = list(fill = "#1B4F72", size = 2.2)))

bottom_row <- (free(p_b, side = "b") | p_c) + plot_layout(widths = c(0.98, 1.18))
fig2_eu <- (free(p_a, side = "l") / bottom_row) +
  plot_layout(heights = c(0.88, 1.18)) +
  plot_annotation(tag_levels = "A", tag_prefix = "(", tag_suffix = ")") &
  theme(plot.tag = element_text(face = "bold", size = 10.5, color = "black"))

save_eu_figure(fig2_eu, "Fig2_Main_Benchmark_4x2", OUT_DIR, width_mm = W_EU_DOUBLE_MM, height_mm = 148)
