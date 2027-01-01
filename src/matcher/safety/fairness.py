from collections import defaultdict

def evaluate_fairness(records, threshold):

    group_totals = defaultdict(int)
    group_selected = defaultdict(int)

    # Aggregate candidate data by group
    for item in records or []:

        category = item["group"]
        candidate_score = item["score"]

        group_totals[category] += 1

        if candidate_score >= threshold:
            group_selected[category] += 1

    # Generate selection rates
    selection_rates = {
        category: round(
            group_selected[category] / total, 3
        )
        for category, total in group_totals.items()
    }

    # Determine minimum and maximum rates
    rates = list(selection_rates.values())

    highest = max(rates) if rates else 0.0
    lowest = min(rates) if rates else 0.0

    # Calculate impact ratio
    impact_ratio = (
        round(lowest / highest, 3)
        if highest != 0 else 1.0
    )

    # Evaluate fairness threshold
    fairness_status = impact_ratio >= 0.80

    return {
        "selection_rates": selection_rates,
        "impact_ratio": impact_ratio,
        "passes_four_fifths": fairness_status
    }