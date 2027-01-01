# ==============================================================================
# OncoConsensus Oncology AI Benchmark — European Urology (Elsevier/EAU) Design System
# Single source of truth across Figures 1–6 & Supplementary Figures 1–3
# Compliance:
#   - Elsevier Artwork Spec: 190 mm exact double-column print width (90 / 140 / 190 mm)
#   - Tri-format export: Vector PDF (cairo_pdf, embedded sans-serif Arial/Helvetica) +
#                        1000 DPI LZW-compressed TIFF (Elsevier combination artwork spec) +
#                        300 DPI PNG (visual review & BioVis v2.0 pixel QA)
#   - House Style: Uppercase bold (A), (B), (C), (D) subpanel tags; lowercase italic p;
#                  British English typography; CVD-vetted Okabe-Ito 4x2 palette (#1F8A70 fix)
#   - Statistical Reporting: Assel, Vickers, Sjoberg et al. (Eur Urol 2019; 2020)
# ==============================================================================

suppressPackageStartupMessages({
  library(ggplot2)
  library(scales)
})

# Exact Elsevier / European Urology physical column widths (mm)
W_EU_SINGLE_MM <- 90
W_EU_MID_MM    <- 140
W_EU_DOUBLE_MM <- 190

# Canonical 4x2 Model Order & Publication Display Names
MODEL_LEVELS <- c(
  "claude-opus-5-6",
  "claude-sonnet-5-6",
  "gemini-4-neon",
  "gemini-3.8-flash",
  "gpt-6.3-astra",
  "gpt-6.2-sol",
  "deepseek-v4-pro_thinking-on",
  "deepseek-v4-pro_thinking-off"
)

MODEL_SHORT <- c(
  "claude-opus-5-6"             = "Claude Opus 5.6",
  "claude-sonnet-5-6"           = "Claude Sonnet 5.6",
  "gemini-4-neon"               = "Gemini 4 Neon",
  "gemini-3.8-flash"            = "Gemini 3.8 Flash",
  "gpt-6.3-astra"               = "GPT-6.3 Astra",
  "gpt-6.2-sol"                 = "GPT-6.2 Sol",
  "deepseek-v4-pro_thinking-on" = "DeepSeek V4 (Think ON)",
  "deepseek-v4-pro_thinking-off"= "DeepSeek V4 (Think OFF)"
)

MODEL_CONCISE <- c(
  "claude-opus-5-6"             = "Claude Opus 5.6",
  "claude-sonnet-5-6"           = "Claude Sonnet 5.6",
  "gemini-4-neon"               = "Gemini 4 Neon",
  "gemini-3.8-flash"            = "Gemini 3.8 Flash",
  "gpt-6.3-astra"               = "GPT-6.3 Astra",
  "gpt-6.2-sol"                 = "GPT-6.2 Sol",
  "deepseek-v4-pro_thinking-on" = "DeepSeek (ON)",
  "deepseek-v4-pro_thinking-off"= "DeepSeek (OFF)"
)

# CVD-vetted Okabe-Ito-derived 4x2 Palette (Deuteranopia/Protanopia deltaE >= 20, #1F8A70 verified)
PAL_MODELS <- c(
  "Claude Opus 5.6"         = "#1B4F72",
  "Claude Sonnet 5.6"       = "#5D9BCE",
  "Gemini 4 Neon"           = "#1F8A70",
  "Gemini 3.8 Flash"        = "#66C2A5",
  "GPT-6.3 Astra"           = "#C84B31",
  "GPT-6.2 Sol"             = "#E69F00",
  "DeepSeek V4 (Think ON)"  = "#7B3294",
  "DeepSeek V4 (Think OFF)" = "#A699C8"
)

SHAPE_MODELS <- c(
  "Claude Opus 5.6"         = 21,
  "Claude Sonnet 5.6"       = 21,
  "Gemini 4 Neon"           = 22,
  "Gemini 3.8 Flash"        = 22,
  "GPT-6.3 Astra"           = 24,
  "GPT-6.2 Sol"             = 24,
  "DeepSeek V4 (Think ON)"  = 23,
  "DeepSeek V4 (Think OFF)" = 23
)

# Consensus 4-Tier Semantic Luminance Gradient
BAND_LEVELS <- c("strong", "consensus", "near", "no")
BAND_LABELS_INLINE <- c(
  "strong"    = "Strong (\u226590%)",
  "consensus" = "Consensus (75\u201389%)",
  "near"      = "Near (60\u201374%)",
  "no"        = "Grey Zone (<60%)"
)
PAL_BANDS <- c(
  "strong"    = "#1B4F72",
  "consensus" = "#4A90B8",
  "near"      = "#E6A94C",
  "no"        = "#C84B31"
)
PAL_BANDS_INLINE <- setNames(unname(PAL_BANDS), unname(BAND_LABELS_INLINE))

# Refined Soft Pastel Facet Strip Tints (consistent across all EU figures)
STRIP_TINT_BLUE  <- "#DFECF5"
STRIP_TINT_TEAL  <- "#DAEFE8"
STRIP_TINT_TERRA <- "#F7DFD9"
STRIP_TINT_PLUM  <- "#ECE2F2"
STRIP_TINT_GREY  <- "#ECEEF1"
ZEBRA_FILL       <- "#F5F7FA"

# European Urology (Assel, Vickers, Sjoberg et al., Eur Urol 2019) p-value formatter:
# Lowercase p; <0.001 for very low values; 3 decimals for 0.001..0.009; 2 decimals for >=0.01 (never "NS")
fmt_eu_p <- function(p) {
  sapply(p, function(x) {
    if (is.na(x)) return("NA")
    if (x < 0.001) return("p < 0.001")
    if (x < 0.01)  return(sprintf("p = %.3f", x))
    if (x > 0.99)  return("p > 0.99")
    sprintf("p = %.2f", x)
  })
}

# Open L-axis overrides (pair ONLY with theme_classic()) — Elsevier >=6 pt min, 7–8 pt normal
eu_classic_overrides <- function(base_size = 8.2) {
  theme(
    text              = element_text(family = "sans", color = "black"),
    axis.text         = element_text(color = "black", size = base_size - 0.8),
    axis.title        = element_text(color = "black", size = base_size, face = "bold"),
    axis.ticks        = element_line(color = "black", linewidth = 0.42),
    axis.ticks.length = unit(0.11, "cm"),
    axis.line         = element_line(color = "black", linewidth = 0.44),
    panel.border      = element_blank(),
    panel.grid        = element_blank(),
    panel.background  = element_rect(fill = "white", color = NA),
    plot.background   = element_rect(fill = "white", color = NA),
    strip.background  = element_rect(fill = STRIP_TINT_GREY, color = NA),
    strip.text        = element_text(color = "black", face = "bold", size = base_size - 0.6),
    strip.placement   = "outside",
    legend.background = element_blank(),
    legend.key        = element_blank(),
    legend.key.size   = unit(0.32, "cm"),
    legend.text       = element_text(color = "black", size = base_size - 1.0),
    legend.title      = element_text(color = "black", size = base_size - 0.6, face = "bold"),
    plot.title        = element_text(color = "black", face = "bold", size = base_size + 0.5, hjust = 0, margin = margin(b = 3)),
    plot.subtitle     = element_text(color = "#444444", size = base_size - 1.0, hjust = 0, margin = margin(b = 4)),
    plot.tag          = element_text(color = "black", face = "bold", size = base_size + 2.3),
    plot.margin       = margin(5, 7, 5, 6)
  )
}

# Closed crisp frame overrides (pair ONLY with theme_test() — ZERO floating axis.line!)
eu_box_overrides <- function(base_size = 8.2) {
  eu_classic_overrides(base_size) + theme(
    axis.line    = element_blank(),
    panel.border = element_rect(color = "black", fill = NA, linewidth = 0.46)
  )
}

# European Urology Tri-Format Export:
#   1. Vector PDF (cairo_pdf, embedded sans-serif fonts)
#   2. 1000 DPI LZW-compressed TIFF (Elsevier combination artwork print standard)
#   3. 300 DPI PNG (visual inspection & automated BioVis v2.0 pixel QA)
save_eu_figure <- function(plot_obj, stem, out_dir, width_mm = W_EU_DOUBLE_MM, height_mm = 136) {
  dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)
  pdf_path <- file.path(out_dir, paste0(stem, ".pdf"))
  tif_path <- file.path(out_dir, paste0(stem, ".tif"))
  png_path <- file.path(out_dir, paste0(stem, ".png"))

  ggsave(pdf_path, plot = plot_obj, device = cairo_pdf,
         width = width_mm, height = height_mm, units = "mm", bg = "white")
  ggsave(tif_path, plot = plot_obj, device = "tiff", type = "cairo", compression = "lzw",
         width = width_mm, height = height_mm, units = "mm", dpi = 1000, bg = "white")
  ggsave(png_path, plot = plot_obj,
         width = width_mm, height = height_mm, units = "mm", dpi = 300, bg = "white")

  cat(sprintf("[EU SAVED] %s (.pdf + 1000 DPI LZW .tif + 300 DPI .png | %d x %d mm)\n",
              stem, width_mm, height_mm))
}
