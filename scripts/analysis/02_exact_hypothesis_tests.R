#!/usr/bin/env Rscript
# OncoConsensus Oncology Consensus AI Benchmark — Part 2: Exact Statistical Inference (McNemar, Wilcoxon, Spearman, BH-FDR)
suppressPackageStartupMessages({
  library(dplyr)
  library(tidyr)
  library(readr)
})

ROOT <- "outputs"
PLOT_DIR <- file.path(ROOT, "plot_data")
TAB_DIR  <- file.path(ROOT, "tables")

# Exact two-sided p-value for Spearman rho (large-N t-approximation to avoid 0.00e+00 underflow)
spearman_exact_p <- function(x, y) {
  ok <- is.finite(x) & is.finite(y)
  x <- x[ok]; y <- y[ok]
  n <- length(x)
  if (n < 5) return(list(n = n, rho = NA_real_, p = NA_real_, p_fmt = "NA"))
  ct <- suppressWarnings(cor.test(x, y, method = "spearman", exact = FALSE))
  rho <- unname(ct$estimate)
  # Asymptotic t-distribution gives accurate non-zero scientific notation even at 1e-40
  if (abs(rho) >= 1) {
    p_val <- 0
  } else {
    t_stat <- rho * sqrt((n - 2) / (1 - rho^2))
    p_val <- 2 * pt(-abs(t_stat), df = n - 2)
  }
  p_fmt <- if (is.na(p_val)) "NA" else if (p_val < 1e-16) formatC(p_val, format = "e", digits = 2) else if (p_val < 1e-4) formatC(p_val, format = "e", digits = 2) else sprintf("%.4f", p_val)
  list(n = n, rho = rho, p = p_val, p_fmt = p_fmt)
}

wilcox_paired_safe <- function(a, b) {
  ok <- is.finite(a) & is.finite(b)
  d <- a[ok] - b[ok]
  d_nz <- d[d != 0]
  if (length(d_nz) < 3) return(list(n = sum(ok), mean_diff = mean(d), median_diff = median(d), p = 1.0))
  wt <- suppressWarnings(wilcox.test(a[ok], b[ok], paired = TRUE, exact = FALSE))
  list(n = sum(ok), mean_diff = mean(d), median_diff = median(d), p = wt$p.value)
}

mcnemar_safe <- function(a, b) {
  # a, b binary 0/1
  n01 <- sum(a == 0 & b == 1, na.rm = TRUE)
  n10 <- sum(a == 1 & b == 0, na.rm = TRUE)
  if ((n01 + n10) == 0) return(list(n10 = n10, n01 = n01, p = 1.0))
  # Exact binomial test on discordant pairs (exact McNemar)
  p <- binom.test(min(n01, n10), n01 + n10, p = 0.5)$p.value
  list(n10 = n10, n01 = n01, p = p)
}

# ==============================================================================
# 1. MAIN PROSPECTIVE 532: Pairwise McNemar (Top-1, Cons>=75%) & Wilcoxon (JSD, Grey-Zone Gap)
# ==============================================================================
main_df <- read_csv(file.path(PLOT_DIR, "fig2_core_items.csv"), show_col_types = FALSE)
models <- unique(main_df$model)

pair_res <- list()
idx <- 1
for (i in seq_len(length(models) - 1)) {
  for (j in (i + 1):length(models)) {
    m1 <- models[i]; m2 <- models[j]
    d1 <- main_df %>% filter(model == m1) %>% arrange(uid)
    d2 <- main_df %>% filter(model == m2) %>% arrange(uid)
    stopifnot(all(d1$uid == d2$uid))

    mc_all <- mcnemar_safe(d1$top1_match, d2$top1_match)
    c75_idx <- d1$agreement_band %in% c("strong", "consensus")
    mc_c75 <- mcnemar_safe(d1$top1_match[c75_idx], d2$top1_match[c75_idx])
    w_jsd  <- wilcox_paired_safe(d1$jsd, d2$jsd)
    gry_idx <- d1$agreement_band == "no"
    w_gry  <- wilcox_paired_safe(d1$overconf_gap[gry_idx], d2$overconf_gap[gry_idx])

    pair_res[[idx]] <- tibble(
      model_a = m1,
      model_b = m2,
      top1_a_pct = round(100 * mean(d1$top1_match), 2),
      top1_b_pct = round(100 * mean(d2$top1_match), 2),
      top1_diff_pp = round(100 * (mean(d1$top1_match) - mean(d2$top1_match)), 2),
      mcnemar_top1_p = mc_all$p,
      cons75_a_pct = round(100 * mean(d1$top1_match[c75_idx]), 2),
      cons75_b_pct = round(100 * mean(d2$top1_match[c75_idx]), 2),
      mcnemar_cons75_p = mc_c75$p,
      jsd_a = round(mean(d1$jsd), 4),
      jsd_b = round(mean(d2$jsd), 4),
      jsd_diff = round(mean(d1$jsd) - mean(d2$jsd), 4),
      wilcox_jsd_p = w_jsd$p,
      grey_gap_diff_pp = round(w_gry$mean_diff, 6),
      wilcox_grey_gap_p = w_gry$p
    )
    idx <- idx + 1
  }
}

pair_df <- bind_rows(pair_res) %>%
  mutate(
    mcnemar_top1_fdr = p.adjust(mcnemar_top1_p, method = "BH"),
    mcnemar_cons75_fdr = p.adjust(mcnemar_cons75_p, method = "BH"),
    wilcox_jsd_fdr = p.adjust(wilcox_jsd_p, method = "BH"),
    wilcox_grey_gap_fdr = p.adjust(wilcox_grey_gap_p, method = "BH")
  )
write_csv(pair_df, file.path(TAB_DIR, "Table2c_Pairwise_McNemar_Wilcoxon_FDR.csv"))
cat("[OK] Table2c pairwise McNemar + Wilcoxon (28 pairs, BH-FDR) written\n")

# ==============================================================================
# 2. REASONING TOKENS: Exact Spearman & Kruskal-Wallis across 5 reasoning models (Main 532 + Full 903)
# ==============================================================================
rt_models <- c("gemini-4-neon", "gemini-3.8-flash", "gpt-6.3-astra", "gpt-6.2-sol", "deepseek-v4-pro_thinking-on")
rt_stats <- list()
for (m in rt_models) {
  sub <- main_df %>% filter(model == m, !is.na(reasoning_tokens), reasoning_tokens > 0)
  s_top1 <- spearman_exact_p(sub$reasoning_tokens, sub$human_top1_pct)
  s_ent  <- spearman_exact_p(sub$reasoning_tokens, sub$human_entropy)
  s_conf <- spearman_exact_p(sub$reasoning_tokens, sub$confidence_pct)
  s_abst <- spearman_exact_p(sub$reasoning_tokens, sub$abstention_pct)
  kw <- kruskal.test(reasoning_tokens ~ factor(agreement_band, levels = c("strong", "consensus", "near", "no")), data = sub)
  meds <- sub %>% group_by(agreement_band) %>% summarise(med = median(reasoning_tokens), mn = mean(reasoning_tokens), n = n(), .groups = "drop")
  get_med <- function(b) { v <- meds$med[meds$agreement_band == b]; if (length(v)==0) NA_real_ else v }
  rt_stats[[m]] <- tibble(
    model = m,
    model_label = first(sub$model_label),
    vendor = first(sub$vendor),
    n_items_with_rt = nrow(sub),
    median_strong = get_med("strong"),
    median_consensus = get_med("consensus"),
    median_near = get_med("near"),
    median_grey = get_med("no"),
    fold_grey_over_strong = round(get_med("no") / get_med("strong"), 2),
    kw_p = kw$p.value,
    rho_vs_human_top1 = round(s_top1$rho, 4),
    p_vs_human_top1 = s_top1$p,
    p_vs_human_top1_fmt = s_top1$p_fmt,
    rho_vs_human_entropy = round(s_ent$rho, 4),
    p_vs_human_entropy = s_ent$p,
    p_vs_human_entropy_fmt = s_ent$p_fmt,
    rho_vs_ai_conf = round(s_conf$rho, 4),
    p_vs_ai_conf = s_conf$p,
    rho_vs_human_abstention = round(s_abst$rho, 4),
    p_vs_human_abstention = s_abst$p
  )
}
rt_df <- bind_rows(rt_stats) %>%
  mutate(
    fdr_vs_human_top1 = p.adjust(p_vs_human_top1, method = "BH"),
    fdr_vs_human_entropy = p.adjust(p_vs_human_entropy, method = "BH")
  )
write_csv(rt_df, file.path(TAB_DIR, "TableS1_Reasoning_Tokens_ExactTests.csv"))
cat("[OK] TableS1_Reasoning_Tokens_ExactTests.csv written\n")

# ==============================================================================
# 3. ENTROPY CALIBRATION & GREY-ZONE OVERCONFIDENCE EXACT TESTS (All 8 Models)
# ==============================================================================
cal_rows <- list()
for (m in models) {
  sub <- main_df %>% filter(model == m)
  s_ent <- spearman_exact_p(sub$ai_entropy, sub$human_entropy)
  s_conf <- spearman_exact_p(sub$confidence_pct, sub$human_top1_pct)
  s_abst <- spearman_exact_p(sub$ai_entropy, sub$abstention_pct)
  gry <- sub %>% filter(agreement_band == "no")
  w_oc <- wilcox_paired_safe(gry$confidence_pct, gry$human_top1_pct)
  cal_rows[[m]] <- tibble(
    model = m,
    model_label = first(sub$model_label),
    entropy_rho = round(s_ent$rho, 4),
    entropy_p = s_ent$p,
    entropy_p_fmt = s_ent$p_fmt,
    conf_vs_htop1_rho = round(s_conf$rho, 4),
    conf_vs_htop1_p_fmt = s_conf$p_fmt,
    ai_ent_vs_abstain_rho = round(s_abst$rho, 4),
    ai_ent_vs_abstain_p_fmt = s_abst$p_fmt,
    grey_ai_conf = round(mean(gry$confidence_pct), 2),
    grey_h_top1 = round(mean(gry$human_top1_pct), 2),
    grey_overconf_gap = round(mean(gry$overconf_gap), 2),
    grey_overconf_wilcox_p = w_oc$p,
    pct_grey_ai_conf_ge80 = round(100 * mean(gry$confidence_pct >= 80), 1),
    pct_grey_ai_conf_ge90 = round(100 * mean(gry$confidence_pct >= 90), 1)
  )
}
cal_df <- bind_rows(cal_rows)
write_csv(cal_df, file.path(TAB_DIR, "TableS1b_Calibration_ExactTests.csv"))
cat("[OK] TableS1b_Calibration_ExactTests.csv written\n")

# ==============================================================================
# 4. IDEAL-WORLD ANCHORING EXACT PAIRED TESTS (NL 75 vs Global 2024 75)
# ==============================================================================
nl_df <- read_csv(file.path(PLOT_DIR, "fig5_nl_global_75pairs_items.csv"), show_col_types = FALSE)
nl_tests <- list()
for (m in models) {
  sub <- nl_df %>% filter(model == m)
  w_anch <- wilcox_paired_safe(sub$tvd_aiNL_vs_hNL, sub$tvd_aiNL_vs_hGL)
  w_steer <- wilcox_paired_safe(sub$tvd_aiGL_vs_hNL, sub$tvd_aiNL_vs_hNL)
  mc_drop <- mcnemar_safe(sub$ai_gl_top1_match_gl, sub$ai_nl_top1_match_nl)
  bt_closer <- binom.test(sum(sub$closer_to_global), nrow(sub), p = 0.5)
  nl_tests[[m]] <- tibble(
    model = m,
    model_label = first(sub$model_label),
    gl_top1_pct = round(100 * mean(sub$ai_gl_top1_match_gl), 1),
    nl_top1_pct = round(100 * mean(sub$ai_nl_top1_match_nl), 1),
    mcnemar_ideal_vs_nl_p = mc_drop$p,
    tvd_aiNL_hNL = round(mean(sub$tvd_aiNL_vs_hNL), 4),
    tvd_aiNL_hGL = round(mean(sub$tvd_aiNL_vs_hGL), 4),
    anchoring_bias_tvd = round(mean(sub$anchoring_bias_tvd), 4),
    wilcox_anchoring_p = w_anch$p,
    pct_closer_global = round(100 * mean(sub$closer_to_global), 1),
    binom_closer_global_p = bt_closer$p.value,
    steering_gain_tvd = round(mean(sub$steering_gain_tvd), 4),
    wilcox_steering_p = w_steer$p
  )
}
nl_test_df <- bind_rows(nl_tests) %>%
  mutate(
    wilcox_anchoring_fdr = p.adjust(wilcox_anchoring_p, method = "BH"),
    wilcox_steering_fdr = p.adjust(wilcox_steering_p, method = "BH")
  )
write_csv(nl_test_df, file.path(TAB_DIR, "Table3b_NL_Anchoring_ExactTests.csv"))
cat("[OK] Table3b_NL_Anchoring_ExactTests.csv written\n")

# ==============================================================================
# 5. WORDING SENSITIVITY 58 PAIRS EXACT TESTS (Verbatim vs Narrative)
# ==============================================================================
w_df <- read_csv(file.path(PLOT_DIR, "fig6_wording_58pairs_items.csv"), show_col_types = FALSE)
w_tests <- list()
for (m in models) {
  sub <- w_df %>% filter(model == m)
  mc <- mcnemar_safe(sub$v_top1, sub$n_top1)
  wj <- wilcox_paired_safe(sub$v_jsd, sub$n_jsd)
  wc <- wilcox_paired_safe(sub$v_conf, sub$n_conf)
  w_tests[[m]] <- tibble(
    model = m,
    model_label = first(sub$model_label),
    v_top1_pct = round(100 * mean(sub$v_top1), 2),
    n_top1_pct = round(100 * mean(sub$n_top1), 2),
    mcnemar_p = mc$p,
    v_jsd = round(mean(sub$v_jsd), 4),
    n_jsd = round(mean(sub$n_jsd), 4),
    wilcox_jsd_p = wj$p,
    mean_conf_diff = round(mean(sub$conf_diff), 2),
    wilcox_conf_p = wc$p
  )
}
w_test_df <- bind_rows(w_tests) %>%
  mutate(
    mcnemar_fdr = p.adjust(mcnemar_p, method = "BH"),
    wilcox_jsd_fdr = p.adjust(wilcox_jsd_p, method = "BH")
  )
write_csv(w_test_df, file.path(TAB_DIR, "TableS4b_Wording_ExactTests.csv"))
cat("[OK] TableS4b_Wording_ExactTests.csv written\n")

cat("\nALL PART-2 EXACT HYPOTHESIS TESTS COMPLETED.\n")

# Breast versus prostate Top-1 agreement in the core (post hoc, two-sided Fisher's exact test per model)
core <- read.csv("outputs/plot_data/fig2_core_items.csv")
core$breast <- !grepl("APCCC", core$uid)
cc_rows <- lapply(unique(core$model), function(m) {
  x <- core[core$model == m, ]
  data.frame(model = m, prostate_n = sum(!x$breast), breast_n = sum(x$breast),
             prostate_top1_pct = round(100 * mean(x$top1_match[!x$breast]), 2),
             breast_top1_pct = round(100 * mean(x$top1_match[x$breast]), 2),
             diff_pp = round(100 * (mean(x$top1_match[x$breast]) - mean(x$top1_match[!x$breast])), 2),
             fisher_p = fisher.test(table(x$breast, x$top1_match))$p.value)
})
cc_rows <- do.call(rbind, cc_rows)
cc_rows$fisher_fdr <- p.adjust(cc_rows$fisher_p, method = "BH")
write.csv(cc_rows, "outputs/tables/TableS3b_Cross_Cancer_Difference_Tests.csv", row.names = FALSE)
