def evaluate_fairness(records, threshold):
    totals = {}
    passed = {}
    for record in records or []:
        group = record["group"]
        totals[group] = totals.get(group, 0) + 1
        passed[group] = passed.get(group, 0) + (record["score"] >= threshold)

    selection_rates = {g: round(passed[g] / totals[g], 3) for g in totals}
    max_rate = max(selection_rates.values(), default=0)
    min_rate = min(selection_rates.values(), default=0)
    impact_ratio = round(min_rate / max_rate, 3) if max_rate > 0 else 1.0

    return {
        "selection_rates": selection_rates,
        "impact_ratio": impact_ratio,
        "passes_four_fifths": impact_ratio >= 0.8,
    }