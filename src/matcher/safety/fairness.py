def evaluate_fairness(records, threshold):

    # Store total and shortlisted candidates per group
    group_stats = {}

    for record in records or []:

        group = record["group"]
        score = record["score"]

        if group not in group_stats:
            group_stats[group] = {
                "total": 0,
                "selected": 0
            }

        group_stats[group]["total"] += 1

        if score >= threshold:
            group_stats[group]["selected"] += 1

    # Calculate selection rate for each group
    selection_rates = {}

    for group, stats in group_stats.items():

        total = stats["total"]
        selected = stats["selected"]

        rate = round(selected / total, 3)

        selection_rates[group] = rate

    # Calculate highest and lowest selection rates
    if selection_rates:
        max_rate = max(selection_rates.values())
        min_rate = min(selection_rates.values())
    else:
        max_rate = 0
        min_rate = 0

    # Calculate adverse impact ratio
    if max_rate > 0:
        impact_ratio = round(min_rate / max_rate, 3)
    else:
        impact_ratio = 1.0

    # Check Four-Fifths Rule
    passes_four_fifths = impact_ratio >= 0.8

    return {
        "selection_rates": selection_rates,
        "impact_ratio": impact_ratio,
        "passes_four_fifths": passes_four_fifths
    }