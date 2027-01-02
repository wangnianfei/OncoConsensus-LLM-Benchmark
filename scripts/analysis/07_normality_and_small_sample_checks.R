#!/usr/bin/env Rscript
# Normality of tested variables, and a
# rank-based check of the cross-cancer correlation (n = 8 models).
d <- read.csv("outputs/plot_data/fig2_core_items.csv")
M <- unique(d$model); sh <- function(x) shapiro.test(x)$p.value
J <- sapply(M, function(m) { x <- d[d$model == m, ]; setNames(x$jsd, x$uid)[sort(unique(d$uid))] })
p <- combn(M, 2, function(k) sh(J[, k[1]] - J[, k[2]]))
cat("JSD paired differences, 28 pairs, largest Shapiro-Wilk P:", max(p), "\n")
g <- d[d$agreement_band == "no", ]
cat("Grey-zone overconfidence, Shapiro-Wilk P by model:\n"); print(sapply(M, function(m) sh(g$overconf_gap[g$model == m])))
k <- d[!is.na(d$reasoning_tokens) & d$reasoning_tokens > 0, ]
cat("Reasoning tokens:\n"); print(sapply(unique(k$model), function(m) sh(k$reasoning_tokens[k$model == m])))
d$breast <- !grepl("APCCC", d$uid); print(table(unique(d[c("uid", "breast")])$breast))
a <- tapply(d$top1_match, list(d$model, d$breast), mean) * 100; print(round(a, 1))
print(cor.test(a[, 1], a[, 2])); print(cor.test(a[, 1], a[, 2], method = "spearman", exact = TRUE))
cat("Shapiro-Wilk, prostate and breast agreement:", sh(a[, 1]), sh(a[, 2]), "\n")
