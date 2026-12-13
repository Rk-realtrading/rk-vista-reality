import re
from datetime import datetime
import pandas as pd


def _extract_unit_key(row: pd.Series) -> str:
    """Builds a normalized key combining society/project + unit/flat number (if present)."""
    proj = str(row.get("project_name") or "").strip().lower()
    tower = str(row.get("tower_unit") or "").strip().lower()
    combined = f"{proj} {tower}".strip()
    # Normalize spaces, brackets, and hyphens so 'Pearl (B)-404' and 'Pearl B-404' match
    norm = re.sub(r"[\(\)\[\]\-\s_]+", "", combined)
    return norm


def _completeness_score(row: pd.Series) -> int:
    """Scores a property row higher when price, size, unit, floor, and broker details are complete."""
    score = 0
    if float(row.get("demand_price") or 0) > 0:
        score += 50  # Highest priority to entries that have a valid price
    disp = str(row.get("price_display") or "").strip().lower()
    if disp and "request" not in disp:
        score += 20
    if float(row.get("size") or 0) > 0:
        score += 15
    if str(row.get("bhk") or "").strip():
        score += 10
    if str(row.get("floor_no") or "").strip():
        score += 5
    if str(row.get("tower_unit") or "").strip():
        score += 5
    if str(row.get("broker_name") or "").strip():
        score += 5
    if str(row.get("broker_mobile") or "").strip():
        score += 5
    if str(row.get("description") or "").strip():
        score += 5
    return score


def find_smart_duplicates(props_df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """
    Finds duplicate properties matching by Society + Unit/Flat No. (and type/size),
    keeps the MOST COMPLETE entry (with price & full details), and returns
    (all_duplicates_display_df, extra_incomplete_codes_to_delete).
    """
    if props_df is None or props_df.empty:
        return pd.DataFrame(), []

    df = props_df.copy()
    df["unit_key"] = df.apply(_extract_unit_key, axis=1)
    df["type_norm"] = df["property_type"].fillna("").str.strip().str.lower()
    df["size_norm"] = df["size"].fillna(0).astype(float)
    df["completeness"] = df.apply(_completeness_score, axis=1)

    # Sort so the MOST COMPLETE entry (highest completeness score, then newest ID) comes FIRST
    df = df.sort_values(by=["unit_key", "completeness", "property_code"], ascending=[True, False, False])

    # Identify duplicate groups on (unit_key + property_type)
    dup_all_mask = df.duplicated(subset=["unit_key", "type_norm"], keep=False)
    dup_extra_mask = df.duplicated(subset=["unit_key", "type_norm"], keep="first")

    all_dups_df = df[dup_all_mask].copy()
    if not all_dups_df.empty:
        all_dups_df["Action"] = dup_extra_mask[dup_all_mask].map(
            lambda is_extra: "🗑️ Delete (Incomplete/Extra)" if is_extra else "✅ Keep (Most Complete)"
        )
        display_cols = [
            "Action", "property_code", "project_name", "location",
            "bhk", "size", "price_display", "completeness", "property_status"
        ]
        all_dups_df = all_dups_df[display_cols]

    extra_codes = df[dup_extra_mask]["property_code"].tolist()
    return all_dups_df, extra_codes


def audit_inventory_ai(props_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Step 25: Smart duplicate detection (keeping most complete entry) + missing info audit.
    """
    if props_df is None or props_df.empty:
        return pd.DataFrame(), pd.DataFrame()

    duplicates_df, _ = find_smart_duplicates(props_df)

    missing_rows = []
    for _, r in props_df.iterrows():
        missing_fields = []
        if float(r.get("demand_price") or 0) <= 0:
            missing_fields.append("Demand Price")
        if not str(r.get("broker_mobile") or "").strip():
            missing_fields.append("Broker/Owner Mobile")
        if not str(r.get("broker_name") or "").strip():
            missing_fields.append("Broker/Owner Name")
        if not str(r.get("floor_no") or "").strip() and str(r.get("property_type")) in ["Flat", "Office Space", "Retail Shop"]:
            missing_fields.append("Floor No.")

        if missing_fields:
            missing_rows.append({
                "Property ID": r["property_code"],
                "Project": r["project_name"],
                "Location": r["location"],
                "Price": r["price_display"],
                "Missing Details": ", ".join(missing_fields)
            })

    missing_df = pd.DataFrame(missing_rows)
    return duplicates_df, missing_df


def compute_followup_priorities(
    cust_df: pd.DataFrame,
    reqs_df: pd.DataFrame,
    fu_df: pd.DataFrame,
    visits_df: pd.DataFrame
) -> pd.DataFrame:
    """
    Step 27: Ranks customers by urgency & conversion probability (0-100 Priority Score).
    """
    if cust_df is None or cust_df.empty:
        return pd.DataFrame()

    today_str = datetime.now().strftime("%Y-%m-%d")
    priority_list = []

    for _, c in cust_df.iterrows():
        status = str(c.get("lead_status") or "")
        if status in ["Converted", "Dropped"]:
            continue

        c_code = c["customer_code"]
        score = 20
        reasons = []

        if status == "Negotiation":
            score += 35
            reasons.append("In Negotiation")
        elif status in ["Site Visit Done", "Site Visit Scheduled"]:
            score += 25
            reasons.append(status)
        elif status == "Active":
            score += 15
            reasons.append("Active Lead")
        elif status == "New Lead":
            score += 20
            reasons.append("Fresh New Lead")

        if reqs_df is not None and not reqs_df.empty:
            c_reqs = reqs_df[(reqs_df["customer_code"] == c_code) & (reqs_df["req_status"] == "Open")]
            if not c_reqs.empty:
                tl = str(c_reqs.iloc[0].get("purchase_timeline") or "")
                if "Immediate" in tl:
                    score += 25
                    reasons.append("Immediate Buyer (15 Days)")
                elif "1 Month" in tl:
                    score += 18
                    reasons.append("Buying Within 1 Month")
                elif "3 Months" in tl:
                    score += 10

        if visits_df is not None and not visits_df.empty:
            c_vis = visits_df[visits_df["customer_code"] == c_code]
            if not c_vis.empty:
                latest_int = str(c_vis.iloc[0].get("interest_level") or "")
                if "Hot" in latest_int:
                    score += 25
                    reasons.append("Hot Visit Feedback")
                elif "Warm" in latest_int:
                    score += 12
                    reasons.append("Warm Visit Feedback")

        if fu_df is not None and not fu_df.empty:
            c_fu = fu_df[(fu_df["customer_code"] == c_code) & (fu_df["status"] == "Pending")]
            if not c_fu.empty:
                earliest_due = str(c_fu.iloc[0]["due_date"])
                if earliest_due < today_str:
                    score += 20
                    reasons.append("Overdue Follow-up!")
                elif earliest_due == today_str:
                    score += 15
                    reasons.append("Follow-up Due Today")

        final_score = min(score, 100)
        badge = "🔥 Urgent / Hot" if final_score >= 75 else ("⚡ High Priority" if final_score >= 50 else "📅 Normal")

        priority_list.append({
            "Priority Score": final_score,
            "Priority Tag": badge,
            "Customer ID": c_code,
            "Customer Name": c["customer_name"],
            "Mobile": c["mobile_number"],
            "Current Stage": status,
            "AI Reasoning": " | ".join(reasons) if reasons else "Regular Check-in"
        })

    if not priority_list:
        return pd.DataFrame()

    return pd.DataFrame(priority_list).sort_values(by="Priority Score", ascending=False)