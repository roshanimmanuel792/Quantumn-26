from scipy.stats import binomtest


def wilson(k, n, level=0.95):
    ci = binomtest(int(k), int(n)).proportion_ci(level, method="wilson")
    return ci.low, ci.high


def mcnemar(ok_a, ok_b):
    """Exact McNemar test on paired shots: (only A fails, only B fails, two-sided p-value)."""
    a_only = int((~ok_a & ok_b).sum())
    b_only = int((ok_a & ~ok_b).sum())
    n = a_only + b_only
    p = binomtest(min(a_only, b_only), n, 0.5).pvalue if n else 1.0
    return a_only, b_only, p
