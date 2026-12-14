from ui_theme import apply_rk_vista_theme
import streamlit as st
from database.db import get_all_requirements, get_all_properties
from services.matching_service import find_matching_properties
from config import COMPANY_NAME

def render():
    apply_rk_vista_theme("Smart Property Matching", "AI-Powered Inventory to Client Matcher")
    reqs_df = get_all_requirements()
    props_df = get_all_properties()

    if reqs_df is None or reqs_df.empty:
        st.info("📭 Abhi koi Customer Requirement maujood nahi hai. Pehle '5. Customer Management' ya '6. Customer Requirements' mein requirement add karein.")
        return

    if props_df is None or props_df.empty:
        st.info("📭 Abhi Inventory mein koi property nahi hai. Pehle '3. Add Inventory' se properties add karein.")
        return

    tab_single, tab_bulk = st.tabs(["🎯 Match by Customer Requirement", "📊 All Open Leads Match Overview"])

    # ==========================================
    # TAB 1: SINGLE CUSTOMER SMART MATCHING
    # ==========================================
    with tab_single:
        open_reqs = reqs_df[reqs_df["req_status"] == "Open"]
        target_reqs = open_reqs if not open_reqs.empty else reqs_df

        req_options = [
            f"{r['req_code']} | {r['customer_name']} ({r['mobile_number']}) — Looking for: {r['bhk']} {r['property_type']} in {r['preferred_location']} [{r['budget_display']}]"
            for _, r in target_reqs.iterrows()
        ]

        sel_opt = st.selectbox("Select Customer Requirement to Match:", req_options)
        sel_req_code = sel_opt.split(" | ")[0]
        req_row = target_reqs[target_reqs["req_code"] == sel_req_code].iloc[0]

        # Display Selected Requirement Card
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns(4)
            c1.write(f"**Customer:** {req_row['customer_name']}")
            c1.write(f"**Mobile:** {req_row['mobile_number']}")
            c2.write(f"**Location:** {req_row['preferred_location']}")
            c2.write(f"**Type / BHK:** {req_row['property_type']} ({req_row['bhk']})")
            c3.write(f"**Budget:** {req_row['budget_display']}")
            c3.write(f"**Min Size:** {req_row['min_size'] or 'Any'}")
            c4.write(f"**Purpose:** {req_row['purpose']}")
            c4.write(f"**Timeline:** {req_row['purchase_timeline']}")

        # Matching Controls
        ctrl1, ctrl2 = st.columns([2, 1])
        min_score = ctrl1.slider("Minimum Match Score (%)", min_value=20, max_value=95, value=45, step=5)
        include_hold = ctrl2.checkbox("Include 'On Hold / Negotiation' Properties", value=False)

        matched_df = find_matching_properties(req_row, props_df, min_score=min_score, include_hold=include_hold)

        st.markdown("---")
        if matched_df.empty:
            st.warning(f"Is requirement ke liye {min_score}% ya usse zyada match karne wali koi property nahi mili. Niche slider ko thoda kam karke check karein.")
        else:
            st.success(f"🎉 **{len(matched_df)} Matching Properties** mili hain!")

            disp_cols = [
                "match_score", "property_code", "project_name", "location",
                "property_type", "bhk", "size", "size_unit", "price_display",
                "facing", "property_status", "match_reasons"
            ]
            st.dataframe(
                matched_df[disp_cols].rename(columns={"match_score": "Match %", "match_reasons": "Why Matched"}),
                use_container_width=True,
                hide_index=True
            )

            # Quick Preview of Ready-to-Share Summary
            st.markdown("### 📲 Quick Property Options Preview (For Customer)")
            selected_codes = st.multiselect(
                "Select Properties to Preview WhatsApp Message:",
                options=matched_df["property_code"].tolist(),
                default=matched_df["property_code"].head(3).tolist()
            )

            if selected_codes:
                sel_props = matched_df[matched_df["property_code"].isin(selected_codes)]
                lines = [
                    f"Hello *{req_row['customer_name']}* ji,",
                    f"Aapki *{req_row['bhk']} {req_row['property_type']}* ({req_row['preferred_location']}) ki requirement ke hisab se best options:\n"
                ]
                for idx, (_, p) in enumerate(sel_props.iterrows(), 1):
                    lines.append(
                        f"*{idx}. {p['project_name']}* ({p['location']})\n"
                        f"   • Config: {p['bhk']} {p['property_type']} | Size: {p['size']} {p['size_unit']}\n"
                        f"   • Demand: *{p['price_display']}* | Facing: {p['facing']}\n"
                        f"   • Ref ID: {p['property_code']}\n"
                    )
                lines.append(f"Site visit ya details ke liye reply karein.\nRegards,\n*{COMPANY_NAME}*")
                msg_preview = "\n".join(lines)

                st.text_area("Prepared Message Preview (Next Phase mein 1-Click WhatsApp & History log judega):", value=msg_preview, height=220)

    # ==========================================
    # TAB 2: ALL OPEN LEADS MATCH OVERVIEW
    # ==========================================
    with tab_bulk:
        st.subheader("📊 All Open Customer Requirements — Match Summary")
        open_reqs = reqs_df[reqs_df["req_status"] == "Open"]
        if open_reqs.empty:
            st.info("Abhi koi 'Open' requirement nahi hai.")
        else:
            summary_rows = []
            for _, r in open_reqs.iterrows():
                m_df = find_matching_properties(r, props_df, min_score=50, include_hold=False)
                top_match = f"{m_df.iloc[0]['project_name']} ({m_df.iloc[0]['match_score']}%)" if not m_df.empty else "No Match >= 50%"
                summary_rows.append({
                    "Req ID": r["req_code"],
                    "Customer": r["customer_name"],
                    "Mobile": r["mobile_number"],
                    "Requirement": f"{r['bhk']} {r['property_type']}",
                    "Location": r["preferred_location"],
                    "Budget": r["budget_display"],
                    "Matches Found": len(m_df),
                    "Best Match": top_match
                })
            st.dataframe(summary_rows, use_container_width=True, hide_index=True)

if __name__ == "__main__":
    render()
