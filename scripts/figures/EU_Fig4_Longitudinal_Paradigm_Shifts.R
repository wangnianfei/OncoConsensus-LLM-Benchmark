#!/usr/bin/env Rscript
# European Urology Submission — Figure 4: 11-Year Oncology Paradigm Shifts (2017–2026)
# Spec: Elsevier 190 mm double-column, (A)/(B) uppercase bold tags, CVD #1F8A70, 1000 DPI LZW TIFF + PDF + PNG

source("scripts/figures/design_tokens_EU.R")
suppressPackageStartupMessages({
  library(dplyr)
  library(tidyr)
  library(readr)
  library(ggh4x)
  library(patchwork)
})

PLOT_DIR <- "outputs/plot_data"
TAB_DIR  <- "outputs/tables"
OUT_DIR  <- "outputs/figures/main"

ts2  <- read_csv(file.path(TAB_DIR, "TableS2_Longitudinal_20_Paradigm_Shifts.csv"), show_col_types = FALSE) %>%
  mutate(short_label = MODEL_SHORT[model])
traj <- read_csv(file.path(PLOT_DIR, "fig4_shift_trajectories_20groups.csv"), show_col_types = FALSE) %>%
  mutate(short_label = MODEL_SHORT[model])

# --- Panel (A): Reversal-Wave Temporal Adaptation Dumbbell ---
ts2_ord <- ts2 %>%
  arrange(recency_advantage_pp) %>%
  mutate(
    short_f = factor(short_label, levels = short_label),
    y_pos = as.numeric(short_f),
    mid_x = (rev_pre2022_top1_pct + rev_2024_2026_top1_pct) / 2,
    dir_grp = ifelse(recency_advantage_pp >= 0, "Modern updating", "Historical inertia")
  )
zebra_a <- ts2_ord %>% filter(y_pos %% 2 == 1)

pts_long <- bind_rows(
  ts2_ord %>% transmute(y_pos, val = rev_pre2022_top1_pct,   era = "Pre-reversal (\u22642022, n = 15)"),
  ts2_ord %>% transmute(y_pos, val = rev_2024_2026_top1_pct, era = "Post-reversal (2024\u20132026, n = 21)"),
  ts2_ord %>% transmute(y_pos, val = rev_2026_only_top1_pct, era = "Latest 2026 only (n = 12)")
) %>%
  mutate(era = factor(era, levels = c(
    "Pre-reversal (\u22642022, n = 15)",
    "Post-reversal (2024\u20132026, n = 21)",
    "Latest 2026 only (n = 12)"
  )))

p_a <- ggplot(ts2_ord, aes(y = y_pos)) +
  geom_rect(data = zebra_a, aes(ymin = y_pos - 0.46, ymax = y_pos + 0.46),
            xmin = -Inf, xmax = Inf, fill = ZEBRA_FILL, inherit.aes = FALSE) +
  geom_segment(aes(x = rev_pre2022_top1_pct, xend = rev_2024_2026_top1_pct, yend = y_pos),
               color = "#C4C4C4", linewidth = 1.35) +
  geom_segment(aes(x = rev_pre2022_top1_pct, xend = mid_x, yend = y_pos, color = dir_grp),
               linewidth = 0.95, arrow = arrow(angle = 26, length = unit(0.11, "cm"), type = "closed"), show.legend = FALSE) +
  geom_point(data = pts_long, aes(x = val, y = y_pos, fill = era, shape = era),
             size = 2.6, color = "black", stroke = 0.45) +
  geom_text(
    aes(x = pmax(rev_pre2022_top1_pct, rev_2024_2026_top1_pct, rev_2026_only_top1_pct) + 1.8,
        label = sprintf("%+.1f pp", recency_advantage_pp),
        color = dir_grp),
    hjust = 0, size = 2.15, fontface = "bold", show.legend = FALSE
  ) +
  scale_color_manual(values = c("Modern updating" = "#1B4F72", "Historical inertia" = "#C84B31")) +
  scale_fill_manual(values = c(
    "Pre-reversal (\u22642022, n = 15)"      = "white",
    "Post-reversal (2024\u20132026, n = 21)" = "#1B4F72",
    "Latest 2026 only (n = 12)"              = "#E69F00"
  ), name = NULL) +
  scale_shape_manual(values = c(
    "Pre-reversal (\u22642022, n = 15)"      = 21,
    "Post-reversal (2024\u20132026, n = 21)" = 21,
    "Latest 2026 only (n = 12)"              = 23
  ), name = NULL) +
  scale_y_continuous(breaks = ts2_ord$y_pos, labels = ts2_ord$short_f, expand = expansion(mult = c(0.06, 0.06))) +
  scale_x_continuous(limits = c(36, 94), breaks = seq(40, 90, 10)) +
  labs(
    x = "Top-1 match on complete-reversal waves (%)",
    y = NULL,
    title = "Reversal-wave temporal adaptation (8 landmark paradigm reversals)"
  ) +
  theme_classic(base_size = 8.0) +
  eu_classic_overrides(8.0) +
  theme(
    axis.text = element_text(color = "black", size = 7.1),
    legend.position = "top",
    legend.margin = margin(0, 0, -3, 0),
    legend.text = element_text(size = 6.8)
  ) +
  guides(fill = guide_legend(nrow = 1, override.aes = list(size = 2.5)))

# --- Panel (B): Full-Width 2x3 Multi-Wave Clinical Trajectories ---
selected_shifts <- c("SHIFT_02", "SHIFT_04", "SHIFT_05", "SHIFT_07", "SHIFT_14", "SHIFT_12")
shift_titles <- c(
  "SHIFT_02" = "BRCA mHSPC + PARPi\n(AMPLITUDE reversal)",
  "SHIFT_04" = "Low-Volume Primary RT\n(STAMPEDE 5-wave reversal)",
  "SHIFT_05" = "ARPI-to-ARPI Switch\n(CARD reversal)",
  "SHIFT_07" = "Zoledronic Post-Denosumab\n(2022\u21922026 reversal)",
  "SHIFT_14" = "RT + ADT + Abiraterone\n(STAMPEDE convergence)",
  "SHIFT_12" = "Oligoprogressive mCRPC\n(7-yr grey-zone control)"
)
strip_cols_4 <- c(STRIP_TINT_BLUE, STRIP_TINT_BLUE, STRIP_TINT_BLUE, STRIP_TINT_BLUE, STRIP_TINT_TEAL, STRIP_TINT_TERRA)
flagships <- c("claude-opus-5-6", "gemini-4-neon", "gpt-6.3-astra", "deepseek-v4-pro_thinking-on")

tr_sub <- traj %>%
  filter(shift_id %in% selected_shifts, model %in% flagships) %>%
  group_by(shift_id, year, short_label) %>%
  summarise(human_top1_pct = mean(human_top1_pct), ai_prob = mean(ai_prob_on_human_top1), .groups = "drop") %>%
  mutate(
    shift_f = factor(shift_titles[shift_id], levels = unname(shift_titles[selected_shifts])),
    short_f = factor(short_label, levels = MODEL_SHORT[flagships])
  )
tr_human <- tr_sub %>% distinct(shift_f, year, human_top1_pct)

year_breaks <- function(lims) {
  b <- c(2017, 2019, 2022, 2024, 2026)
  b[b >= floor(lims[1]) & b <= ceiling(lims[2])]
}
year_fmt <- function(x) paste0("'", sprintf("%02d", x %% 100))

p_b <- ggplot() +
  annotate("rect", xmin = -Inf, xmax = Inf, ymin = 75, ymax = 102, fill = "#D4E8F6", alpha = 0.85, color = NA) +
  geom_hline(yintercept = 75, linetype = "dashed", linewidth = 0.36, color = "#4A789C") +
  geom_line(data = tr_sub, aes(x = year, y = ai_prob, color = short_f, group = short_f), linewidth = 0.90, alpha = 0.96) +
  geom_point(data = tr_sub, aes(x = year, y = ai_prob, fill = short_f, shape = short_f), size = 2.1, color = "black", stroke = 0.34) +
  geom_line(data = tr_human, aes(x = year, y = human_top1_pct, group = 1), color = "black", linewidth = 1.15) +
  geom_point(data = tr_human, aes(x = year, y = human_top1_pct), shape = 21, size = 2.3, fill = "black", color = "white", stroke = 0.44) +
  facet_wrap2(
    ~ shift_f, nrow = 2, scales = "free_x",
    strip = strip_themed(background_x = elem_list_rect(fill = strip_cols_4, color = NA))
  ) +
  scale_color_manual(values = PAL_MODELS, name = NULL) +
  scale_fill_manual(values  = PAL_MODELS, name = NULL) +
  scale_shape_manual(values = SHAPE_MODELS, name = NULL) +
  scale_x_continuous(breaks = year_breaks, labels = year_fmt, expand = expansion(mult = c(0.09, 0.09))) +
  scale_y_continuous(limits = c(0, 103), breaks = seq(0, 100, 25)) +
  labs(
    x = "APCCC conference year (2017\u20132026)",
    y = "Support for wave Top-1 (%)",
    title = "Multi-wave clinical trajectories: modern evidence hindsight vs. persistent grey-zone stability",
    subtitle = "Bold black line: Human expert panel | Shaded blue band: Formal consensus (\u226575%)"
  ) +
  theme_test(base_size = 7.9) +
  eu_box_overrides(7.9) +
  theme(
    axis.text = element_text(color = "black", size = 6.9),
    legend.position = "bottom",
    legend.margin = margin(-2, 0, 0, 0),
    legend.text = element_text(size = 6.8),
    legend.key.size = unit(0.28, "cm"),
    strip.text = element_text(size = 6.6, face = "bold", lineheight = 1.05, color = "black"),
    panel.spacing = unit(0.22, "cm")
  ) +
  guides(color = guide_legend(nrow = 1, byrow = TRUE, override.aes = list(size = 2.3, alpha = 1)))

fig4_eu <- (free(p_a, side = "l") / p_b) +
  plot_layout(heights = c(0.86, 1.18)) +
  plot_annotation(tag_levels = "A", tag_prefix = "(", tag_suffix = ")") &
  theme(plot.tag = element_text(face = "bold", size = 10.5, color = "black"))

save_eu_figure(fig4_eu, "Fig4_Longitudinal_Paradigm_Shifts", OUT_DIR, width_mm = W_EU_DOUBLE_MM, height_mm = 146)
