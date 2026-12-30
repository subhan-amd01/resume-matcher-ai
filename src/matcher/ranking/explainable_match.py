def compute_explainable_match(candidate_skills, required_skills, preferred_skills):
    def normalize(skills):
        cleaned = (str(s).strip().lower() for s in (skills or []))
        return {s for s in cleaned if s}

    candidate = normalize(candidate_skills)
    required = normalize(required_skills)
    preferred = normalize(preferred_skills)

    matched_required = required & candidate
    matched_preferred = preferred & candidate

    req_ratio = len(matched_required) / len(required) if required else 1.0
    pref_ratio = len(matched_preferred) / len(preferred) if preferred else 1.0

    return {
        "score": round(req_ratio * 75.0 + pref_ratio * 25.0, 1),
        "matched_required": sorted(matched_required),
        "missing_required": sorted(required - candidate),
    }