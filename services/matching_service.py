import pandas as pd

def calculate_property_match(req_row: pd.Series, prop_row: pd.Series) -> tuple[int, list[str]]:
    """
    Calculates a 0-100 match score between a customer requirement and an available property.
    Returns (score_percentage, list_of_match_reasons)
    """
    score = 0
    reasons = []

    # 1. Property Type (25 pts)
    req_type = str(req_row.get("property_type", "")).strip().lower()
    prop_type = str(prop_row.get("property_type", "")).strip().lower()
    if req_type and prop_type:
        if req_type == prop_type:
            score += 25
            reasons.append("Exact Type")
        elif (req_type in ["flat", "penthouse"] and prop_type in ["flat", "penthouse"]) or \
             (req_type in ["retail shop", "office space"] and prop_type in ["retail shop", "office space"]):
            score += 15
            reasons.append("Similar Type")

    # 2. Location / Sector (30 pts)
    req_loc = str(req_row.get("preferred_location", "")).strip().lower()
    prop_loc = str(prop_row.get("location", "")).strip().lower()
    prop_proj = str(prop_row.get("project_name", "")).strip().lower()
    combined_prop_loc = f"{prop_loc} {prop_proj}"

    if req_loc and combined_prop_loc:
        if req_loc in combined_prop_loc or prop_loc in req_loc:
            score += 30
            reasons.append("Exact Location")
        else:
            # Check keyword overlap (e.g. "sector 150", "greater noida", "noida")
            req_tokens = [t.strip(",") for t in req_loc.split() if len(t.strip(",")) > 2]
            matched_tokens = [t for t in req_tokens if t in combined_prop_loc]
            if matched_tokens:
                ratio = len(matched_tokens) / max(len(req_tokens), 1)
                pts = max(12, int(25 * ratio))
                score += pts
                reasons.append(f"Area Match ({', '.join(matched_tokens)})")

    # 3. Budget Fit (25 pts)
    min_b = float(req_row.get("min_budget") or 0)
    max_b = float(req_row.get("max_budget") or 0)
    price = float(prop_row.get("demand_price") or 0)

    if price > 0 and max_b > 0:
        if min_b <= price <= max_b:
            score += 25
            reasons.append("Within Budget")
        elif price < min_b:
            score += 22
            reasons.append("Under Budget")
        elif price <= max_b * 1.15:
            score += 15
            reasons.append("Slightly Above Budget (+15%)")
        elif price <= max_b * 1.25:
            score += 8
            reasons.append("Stretch Budget (+25%)")

    # 4. BHK / Configuration (15 pts)
    req_bhk = str(req_row.get("bhk", "")).strip().lower()
    prop_bhk = str(prop_row.get("bhk", "")).strip().lower()
    if "n/a" in req_bhk or not req_bhk:
        score += 15
    elif req_bhk == prop_bhk:
        score += 15
        reasons.append("Exact BHK")
    elif req_bhk[:5] == prop_bhk[:5]:  # e.g. "3 bhk" vs "3 bhk + servant"
        score += 11
        reasons.append("BHK Variant")

    # 5. Minimum Size (5 pts)
    min_size = float(req_row.get("min_size") or 0)
    prop_size = float(prop_row.get("size") or 0)
    if min_size <= 0 or prop_size >= min_size:
        score += 5
        if min_size > 0:
            reasons.append("Size OK")
    elif prop_size >= min_size * 0.90:
        score += 3

    return min(score, 100), reasons


def find_matching_properties(req_row: pd.Series, props_df: pd.DataFrame, min_score: int = 40, include_hold: bool = False) -> pd.DataFrame:
    if props_df is None or props_df.empty:
        return pd.DataFrame()

    valid_statuses = ["Available"]
    if include_hold:
        valid_statuses.extend(["On Hold", "Under Negotiation"])

    avail_df = props_df[props_df["property_status"].isin(valid_statuses)].copy()
    if avail_df.empty:
        return pd.DataFrame()

    results = []
    for _, prop in avail_df.iterrows():
        score, reasons = calculate_property_match(req_row, prop)
        if score >= min_score:
            row_dict = prop.to_dict()
            row_dict["match_score"] = score
            row_dict["match_reasons"] = ", ".join(reasons) if reasons else "Partial Match"
            results.append(row_dict)

    if not results:
        return pd.DataFrame()

    res_df = pd.DataFrame(results)
    res_df = res_df.sort_values(by=["match_score", "demand_price"], ascending=[False, True])
    return res_df