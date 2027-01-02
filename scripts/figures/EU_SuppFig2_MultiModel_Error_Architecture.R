#!/usr/bin/env Rscript
# Supplementary Fig. 2: Multi-Model Error Architecture (N = 512)
# Spec: 190 mm double-column, (A)/(B)/(C) uppercase bold tags, zero-void 3-panel layout, 1000 DPI LZW TIFF + PDF + PNG

source("scripts/figures/design_tokens_EU.R")
suppressPackageStartupMessages({
  library(dplyr)
  library(tidyr)
  library(readr)
  library(patchwork)
})

PLOT_DIR <- "outputs/plot_data"
OUT_DIR  <- "outputs/figures/supplementary"

mult_df <- read_csv(file.path(PLOT_DIR, "figS1v2_multiplicity.csv"), show_col_types = FALSE)
jacc_df <- read_csv(file.path(PLOT_DIR, "figS1v2_jaccard_matrix.csv"), show_col_types = FALSE)
anat_df <- read_csv(file.path(PLOT_DIR, "figS1v2_miss_anatomy.csv"), show_col_types = FALSE)

# --- Panel (A): Multi-Model Error Multiplicity Spectrum (0..8 models missed, N = 512) ---
mult_df <- mult_df %>%
  mutate(
    k_f    = factor(n_models_missed, levels = 0:8),
    band_f = factor(BAND_LABELS_INLINE[agreement_band], levels = rev(unname(BAND_LABELS_INLINE[BAND_LEVELS])))
  )
mult_tot <- mult_df %>% distinct(k_f, n_models_missed, mult_total, grey_pct)
n_k <- function(k, bands = BAND_LEVELS) sum(mult_df$count[mult_df$n_models_missed == k & mult_df$agreement_band %in% bands])
hit_all  <- n_k(0)
miss_all <- n_k(8)

p_a <- ggplot(mult_df, aes(x = k_f, y = count, fill = band_f)) +
  geom_col(width = 0.72, color = "white", linewidth = 0.25, alpha = 0.92) +
  geom_text(
    data = mult_tot,
    aes(x = k_f, y = mult_total + 6.5, label = mult_total),
    inherit.aes = FALSE, size = 2.05, fontface = "bold", color = "black"
  ) +
  annotate("text", x = 3.2, y = 178,
           label = sprintf("All 8 models match:\n%d items (%.1f%%);\n%.1f%% Consensus \u226575%%", hit_all, 100 * hit_all / sum(mult_df$count), 100 * n_k(0, c("strong", "consensus")) / hit_all),
           hjust = 0, size = 1.98, fontface = "italic", color = "#1B4F72", lineheight = 1.02) +
  annotate("curve", x = 3.05, xend = 1.48, y = 182, yend = 186,
           curvature = 0.18, linewidth = 0.38, color = "#1B4F72",
           arrow = arrow(length = unit(0.10, "cm"), type = "closed")) +
  annotate("text", x = 4.5, y = 104,
           label = sprintf("Universal 8-model misses:\n%d/%d (%.1f%%) Grey Zone\n(%d/%d Consensus)", n_k(8, "no"), miss_all, 100 * n_k(8, "no") / miss_all, n_k(8, c("strong", "consensus")), miss_all),
           hjust = 0, size = 1.98, fontface = "italic", color = "#A93226", lineheight = 1.02) +
  annotate("curve", x = 7.75, xend = 8.92, y = 85, yend = 56,
           curvature = -0.22, linewidth = 0.38, color = "#A93226",
           arrow = arrow(length = unit(0.10, "cm"), type = "closed")) +
  scale_fill_manual(
    values = PAL_BANDS_INLINE,
    breaks = unname(BAND_LABELS_INLINE[BAND_LEVELS]),
    name = "Human tier"
  ) +
  scale_y_continuous(limits = c(0, 222), breaks = seq(0, 200, 50), expand = expansion(mult = c(0, 0.02))) +
  labs(
    x = "Number of models missing Top-1 (out of 8)",
    y = "Clinical items (n)",
    title = "Error multiplicity spectrum (N = 512)"
  ) +
  theme_classic(base_size = 7.9) +
  eu_classic_overrides(7.9) +
  theme(
    axis.text = element_text(color = "black", size = 7.0),
    legend.position = "top",
    legend.margin = margin(0, 0, -2, 0),
    legend.text = element_text(size = 6.2),
    legend.title = element_text(size = 6.4, face = "bold"),
    legend.key.size = unit(0.24, "cm"),
    plot.margin = margin(4, 6, 4, 6)
  ) +
  guides(fill = guide_legend(nrow = 2, byrow = TRUE))

# --- Panel (B): 8x8 Pairwise Co-Failure Matrix (Jaccard % off-diagonal; Total Misses on diagonal) ---
mod_ord_b <- c(
  "claude-opus-5-6", "claude-sonnet-5-6", "gemini-4-neon", "gpt-6.3-astra",
  "gemini-3.8-flash", "gpt-6.2-sol", "deepseek-v4-pro_thinking-on", "deepseek-v4-pro_thinking-off"
)
mod_tiny <- c(
  "claude-opus-5-6"              = "Opus 5.6",
  "claude-sonnet-5-6"            = "Sonnet 5.6",
  "gemini-4-neon"                = "Gemini 4",
  "gpt-6.3-astra"                = "GPT-6.3",
  "gemini-3.8-flash"             = "Flash 3.8",
  "gpt-6.2-sol"                  = "GPT-6.2",
  "deepseek-v4-pro_thinking-on"  = "DS (ON)",
  "deepseek-v4-pro_thinking-off" = "DS (OFF)"
)

jacc_df <- jacc_df %>%
  mutate(
    row_f = factor(mod_tiny[model_row], levels = rev(unname(mod_tiny[mod_ord_b]))),
    col_f = factor(mod_tiny[model_col], levels = unname(mod_tiny[mod_ord_b])),
    fill_val = ifelse(is_diag == 1, NA_real_, jaccard_pct),
    cell_lbl = ifelse(is_diag == 1, sprintf("n=%d", shared_n), sprintf("%.0f", 100 * shared_n / union_n)),
    txt_col  = case_when(
      is_diag == 1 ~ "#1B4F72",
      jaccard_pct >= 54 ~ "white",
      TRUE ~ "black"
    ),
    txt_face = ifelse(is_diag == 1, "bold", "plain")
  )

p_b <- ggplot(jacc_df, aes(x = col_f, y = row_f)) +
  geom_tile(aes(fill = fill_val), color = "white", linewidth = 0.55) +
  geom_tile(data = jacc_df %>% filter(is_diag == 1), fill = "#EDF2F7", color = "white", linewidth = 0.55) +
  geom_text(aes(label = cell_lbl, color = txt_col, fontface = txt_face), size = 1.98) +
  scale_color_identity() +
  scale_fill_gradientn(
    colours = c("#F7FAFC", "#C6DBEF", "#6BAED6", "#2B6CB0", "#1B4F72"),
    limits = c(25, 76), oob = squish, breaks = c(30, 50, 70),
    name = "Jaccard (%)", na.value = "#EDF2F7"
  ) +
  coord_equal() +
  labs(
    x = NULL, y = NULL,
    title = "Pairwise error Jaccard overlap (%)",
    subtitle = "Diagonal = per-model total misses (n)"
  ) +
  theme_classic(base_size = 7.9) +
  eu_classic_overrides(7.9) +
  theme(
    axis.text.x = element_text(color = "black", size = 6.5, angle = 35, hjust = 1, vjust = 1),
    axis.text.y = element_text(color = "black", size = 6.6, face = "bold"),
    axis.line = element_blank(),
    axis.ticks = element_blank(),
    legend.position = "right",
    legend.key.width = unit(0.24, "cm"),
    legend.key.height = unit(0.85, "cm"),
    legend.title = element_text(size = 6.4, face = "bold"),
    legend.text = element_text(size = 6.2),
    plot.margin = margin(4, 6, 4, 4)
  )

# --- Panel (C): Full-Width Per-Model Miss Anatomy ---
cat_levels <- c(
  "Model-unique (1 model only)",
  "Partial shared (2\u20136 models)",
  "Universal (\u22657 models)"
)
pal_anat <- c(
  "Universal (\u22657 models)"        = "#C84B31",
  "Partial shared (2\u20136 models)" = "#5D9BCE",
  "Model-unique (1 model only)"      = "#1B4F72"
)

anat_df <- anat_df %>%
  mutate(
    short_f = factor(MODEL_SHORT[model], levels = rev(MODEL_SHORT[mod_ord_b])),
    cat_f   = factor(category, levels = cat_levels)
  )

anat_totals <- anat_df %>%
  group_by(model, short_f, total_misses) %>%
  summarise(unique_n = sum(count[category == "Model-unique (1 model only)"]), .groups = "drop") %>%
  mutate(end_lbl = sprintf("%d total  (%d unique, %.1f%%)", total_misses, unique_n, 100 * unique_n / total_misses))

p_c <- ggplot(anat_df, aes(x = count, y = short_f, fill = cat_f)) +
  geom_col(width = 0.66, color = "white", linewidth = 0.30, alpha = 0.92) +
  geom_text(
    aes(group = cat_f,
        label = ifelse(count >= 12, as.character(count), ""),
        color = ifelse(category == "Partial shared (2\u20136 models)", "black", "white")),
    position = position_stack(vjust = 0.5),
    size = 2.05, fontface = "bold"
  ) +
  geom_text(
    data = anat_totals,
    aes(x = total_misses + 3.5, y = short_f, label = end_lbl),
    inherit.aes = FALSE, hjust = 0, size = 2.05, color = "black", fontface = "bold"
  ) +
  scale_color_identity() +
  scale_fill_manual(values = pal_anat, breaks = rev(cat_levels), name = "Miss category") +
  scale_x_continuous(limits = c(0, 278), breaks = seq(0, 200, 50), expand = expansion(mult = c(0, 0.02))) +
  labs(
    x = "Number of missed items (out of N = 512)",
    y = NULL,
    title = "Per-model miss anatomy: three proprietary flagships make only 2\u20134 solo errors (<0.8%)"
  ) +
  theme_classic(base_size = 7.9) +
  eu_classic_overrides(7.9) +
  theme(
    axis.text = element_text(color = "black", size = 7.0),
    axis.text.y = element_text(color = "black", size = 7.0, face = "bold"),
    legend.position = "top",
    legend.margin = margin(0, 0, -2, 0),
    legend.text = element_text(size = 6.8),
    legend.title = element_text(size = 7.0, face = "bold"),
    legend.key.size = unit(0.26, "cm"),
    plot.margin = margin(4, 8, 5, 6)
  ) +
  guides(fill = guide_legend(nrow = 1))

top_row <- (p_a | p_b) + plot_layout(widths = c(1.06, 1.04))
figS1_eu <- (free(top_row, side = "l") / p_c) +
  plot_layout(heights = c(1.12, 0.92)) +
  plot_annotation(tag_levels = "A", tag_prefix = "(", tag_suffix = ")") &
  theme(plot.tag = element_text(face = "bold", size = 10.5, color = "black"))

save_eu_figure(figS1_eu, "Supplementary_Fig2_MultiModel_Error_Architecture", OUT_DIR, width_mm = W_EU_DOUBLE_MM, height_mm = 146)
