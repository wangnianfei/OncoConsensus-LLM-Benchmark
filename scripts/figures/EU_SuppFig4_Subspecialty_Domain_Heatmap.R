#!/usr/bin/env Rscript
# European Urology Submission — Supplementary Fig. 4: Oncology Subspecialty Performance Heatmap (N = 532)
# Spec: Elsevier 190 mm double-column, British English (Radiotherapy), CVD #1F8A70, 500 DPI LZW TIFF + PDF + PNG

source("scripts/figures/design_tokens_EU.R")
suppressPackageStartupMessages({
  library(dplyr)
  library(tidyr)
  library(readr)
  library(patchwork)
})

PLOT_DIR <- "/Users/wangnianfei/Desktop/VULT/Publication_Analysis/plot_data"
OUT_DIR  <- "outputs/figures/supplementary"

hm_df   <- read_csv(file.path(PLOT_DIR, "figS3_subspecialty_heatmap.csv"), show_col_types = FALSE)
meta_df <- read_csv(file.path(PLOT_DIR, "figS3_subspecialty_meta.csv"), show_col_types = FALSE)

meta_ord <- meta_df %>%
  arrange(desc(mean_model_top1_pct)) %>%
  mutate(
    dom_pretty = case_when(
      domain == "Radioligand Therapy (177Lu-PSMA)" ~ "Radioligand Therapy (\u00b9\u2077\u2077Lu-PSMA)",
      domain == "Radiation Therapy"                ~ "Radiotherapy",
      TRUE                                         ~ domain
    ),
    dom_lbl = sprintf("%s (n = %d)", dom_pretty, n_items)
  )

dom_levels <- rev(meta_ord$dom_lbl)
model_ord_x <- c("claude-opus-5-6", "claude-sonnet-5-6", "gemini-4-neon", "gpt-6.3-astra",
                 "gemini-3.8-flash", "gpt-6.2-sol", "deepseek-v4-pro_thinking-on", "deepseek-v4-pro_thinking-off")
mod_clean <- c(
  "claude-opus-5-6" = "Claude Opus 5.6", "claude-sonnet-5-6" = "Claude Sonnet 5.6",
  "gemini-4-neon" = "Gemini 4 Neon",     "gpt-6.3-astra" = "GPT-6.3 Astra",
  "gemini-3.8-flash" = "Gemini 3.8 Flash", "gpt-6.2-sol" = "GPT-6.2 Sol",
  "deepseek-v4-pro_thinking-on" = "DeepSeek Think ON", "deepseek-v4-pro_thinking-off" = "DeepSeek Think OFF"
)

hm_df <- hm_df %>%
  left_join(meta_ord %>% select(domain, dom_lbl), by = "domain") %>%
  mutate(
    dom_f = factor(dom_lbl, levels = dom_levels),
    mod_f = factor(mod_clean[model], levels = unname(mod_clean[model_ord_x]))
  )

meta_ord <- meta_ord %>% mutate(dom_f = factor(dom_lbl, levels = dom_levels))

top_mod <- hm_df %>%
  group_by(model, mod_f) %>%
  summarise(macro_t1 = mean(top1_pct), .groups = "drop") %>%
  mutate(short_label = MODEL_SHORT[model])

p_top <- ggplot(top_mod, aes(x = mod_f, y = macro_t1, fill = short_label)) +
  geom_col(width = 0.60, color = "white", linewidth = 0.28, alpha = 0.88) +
  geom_text(aes(y = macro_t1 + 4.5, label = sprintf("%.1f%%", macro_t1)),
            size = 2.02, fontface = "bold", color = "black") +
  scale_fill_manual(values = PAL_MODELS, guide = "none") +
  scale_y_continuous(limits = c(0, 98), breaks = c(0, 40, 80), expand = expansion(mult = c(0, 0.02))) +
  labs(x = NULL, y = NULL, subtitle = "Macro-average Top-1 accuracy across 8 domains (%)") +
  theme_classic(base_size = 7.9) +
  eu_classic_overrides(7.9) +
  theme(
    axis.text.x = element_blank(),
    axis.ticks.x = element_blank(),
    axis.text.y = element_text(color = "black", size = 6.9),
    plot.subtitle = element_text(color = "black", face = "bold", size = 7.2, hjust = 0, margin = margin(b = 3)),
    plot.margin = margin(2, 4, 2, 4)
  )

p_main <- ggplot(hm_df, aes(x = mod_f, y = dom_f, fill = top1_pct)) +
  geom_tile(color = "white", linewidth = 0.60) +
  geom_text(
    aes(label = sprintf("%.0f%%", top1_pct),
        color = ifelse(top1_pct >= 76 | top1_pct <= 52, "white", "black")),
    size = 2.20, fontface = "bold"
  ) +
  scale_color_identity() +
  scale_fill_gradientn(
    colours = c("#C84B31", "#F2A88A", "#FFFFFF", "#6BAED6", "#1B4F72"),
    limits = c(40, 92), oob = squish, breaks = c(45, 60, 75, 90), name = "Top-1 accuracy (%)"
  ) +
  labs(x = NULL, y = NULL) +
  theme_classic(base_size = 7.9) +
  eu_classic_overrides(7.9) +
  theme(
    axis.text.x = element_text(color = "black", size = 6.9, angle = 32, hjust = 1, vjust = 1),
    axis.text.y = element_text(color = "black", size = 7.1, face = "bold"),
    axis.line = element_blank(),
    axis.ticks = element_blank(),
    legend.position = "bottom",
    legend.margin = margin(2, 0, 0, 0),
    legend.key.width = unit(1.25, "cm"),
    legend.key.height = unit(0.24, "cm"),
    legend.title = element_text(size = 6.9, face = "bold", color = "black"),
    legend.text = element_text(size = 6.6, color = "black"),
    plot.margin = margin(2, 4, 4, 4)
  )

p_right <- ggplot(meta_ord, aes(x = grey_zone_pct, y = dom_f)) +
  geom_col(width = 0.64, fill = "#C84B31", alpha = 0.80, color = "white", linewidth = 0.25) +
  geom_text(aes(x = grey_zone_pct + 2.2, label = sprintf("%.0f%%", grey_zone_pct)),
            hjust = 0, size = 2.05, fontface = "bold", color = "black") +
  scale_x_continuous(limits = c(0, 76), breaks = c(0, 30, 60), expand = expansion(mult = c(0, 0.04))) +
  labs(x = "Grey-zone share (%)", y = NULL, subtitle = "Human disagreement") +
  theme_classic(base_size = 7.9) +
  eu_classic_overrides(7.9) +
  theme(
    axis.text.y = element_blank(),
    axis.ticks.y = element_blank(),
    axis.text.x = element_text(color = "black", size = 6.8),
    plot.subtitle = element_text(color = "black", face = "bold", size = 7.2, hjust = 0, margin = margin(b = 3)),
    plot.margin = margin(2, 8, 4, 2)
  )

figS3_eu <- (p_top | plot_spacer()) / (p_main | p_right) +
  plot_layout(widths = c(2.05, 0.78), heights = c(0.46, 1.54)) +
  plot_annotation(
    title = "Clinical oncology subspecialty performance across 8 therapeutic and diagnostic domains",
    subtitle = "Prospective dual-cancer cohort (N = 532 items); rows ranked by 8-model mean Top-1 accuracy, paired with domain human grey-zone burden",
    theme = theme(
      plot.title = element_text(family = "sans", face = "bold", size = 9.1, color = "black", margin = margin(t = 2, b = 2, l = 4)),
      plot.subtitle = element_text(family = "sans", size = 7.1, color = "#444444", margin = margin(b = 5, l = 4)),
      plot.background = element_rect(fill = "white", color = NA),
      plot.margin = margin(4, 6, 4, 4)
    )
  )

save_eu_figure(figS3_eu, "Supplementary_Fig4_Subspecialty_Domain_Heatmap", OUT_DIR, width_mm = W_EU_DOUBLE_MM, height_mm = 132)
