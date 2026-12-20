"""Conservative one-sided bound on paired success loss by task."""
from math import comb, exp, fsum, log, log1p


def upper_loss_probability(losses, count, alpha):
    """Exact one-sided Clopper–Pearson upper bound for a binomial proportion."""
    if losses == count:
        return 1.0
    if losses == 0:
        return 1.0 - alpha ** (1.0 / count)
    # Invert the binomial CDF at the observed number of tasks with a loss.
    log_coefficients = [log(comb(count, j)) for j in range(losses + 1)]
    lo, hi = 0.0, 1.0
    for _ in range(48):
        p = (lo + hi) / 2
        less_or_equal = fsum(
            exp(coeff + j * log(p) + (count - j) * log1p(-p))
            for j, coeff in enumerate(log_coefficients)
        )
        if less_or_equal > alpha:
            lo = p
        else:
            hi = p
    return hi


def bound(pairs, alpha, margin_pp, min_tasks):
    tasks = {task["id"] for task, _, _ in pairs}
    losses = {task["id"] for task, a, b in pairs if a["success"] and not b["success"]}
    known = len(tasks) >= min_tasks
    upper = 100 * upper_loss_probability(len(losses), len(tasks), alpha) if known else None
    return {
        "tasks": len(tasks),
        "tasks_with_baseline_only_success": len(losses),
        "observed_candidate_minus_baseline_pp": 100 * sum(
            int(b["success"]) - int(a["success"]) for _, a, b in pairs
        ) / len(pairs),
        "conservative_lower_bound_pp": -upper if known else None,
        "within_margin": upper <= margin_pp if known else None,
    }


def analyze(strata, pairs, margin_pp, min_tasks):
    alpha = 0.05 / (1 + len(strata))
    return {
        "method": "one-sided exact binomial bound on task downgrade probability",
        "familywise_confidence": 0.95,
        "margin_pp": margin_pp,
        "min_tasks_per_scope": min_tasks,
        "pooled_requires_representative_independent_tasks": bound(pairs, alpha, margin_pp, min_tasks),
        "families": {name: bound(group, alpha, margin_pp, min_tasks)
                     for name, group in strata.items()},
    }
