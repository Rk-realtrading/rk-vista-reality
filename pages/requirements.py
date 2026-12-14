from ui_theme import apply_rk_vista_theme
import streamlit as st
from database.db import (
    get_all_customers,
    get_all_requirements,
    add_customer_requirement,
    update_requirement_status,
    delete_requirement
)
from pages.add_inventory import format_indian_price

def render():
    apply_rk_vista_theme("Client Requirements", "Active Buyer & Tenant Search Criteria")
    tab_all, tab_new = st.tabs(["🎯 All Customer Requirements", "➕ Add Requirement to Existing Customer"])

    # ==========================================
    # TAB 1: ALL REQUIREMENTS LIST
    # ==========================================
    with tab_all:
        try:
            reqs_df = get_all_requirements()
        except Exception as e:
            st.error(f"Database error: {e}")
            reqs_df = None

        if reqs_df is None or reqs_df.empty:
            st.info("📭 Abhi koi Customer Requirement save nahi hai. Bagal wale '➕ Add Requirement' tab ya '5. Customer Management' se add karein.")
        else:
            m1, m2, m3 = st.columns(3)
            m1.metric("Total Requirements", len(reqs_df))
            m2.metric("Open / Active Requirements", len(reqs_df[reqs_df["req_status"] == "Open"]))
            m3.metric("Fulfilled / Closed", len(reqs_df[reqs_df["req_status"] != "Open"]))

            st.markdown("---")

            f1, f2, f3 = st.columns(3)
            search_loc = f1.text_input("🔍 Filter by Location / Customer", placeholder="e.g. Noida, Sector 150, Amit")
            type_opts = ["All"] + sorted(reqs_df["property_type"].dropna().unique().tolist())
            sel_type = f2.selectbox("Property Type", type_opts)
            stat_opts = ["All", "Open", "Fulfilled", "Closed"]
            sel_stat = f3.selectbox("Requirement Status", stat_opts)

            filtered_req = reqs_df.copy()
            if search_loc.strip():
                q = search_loc.strip().lower()
                filtered_req = filtered_req[
                    filtered_req["preferred_location"].str.lower().str.contains(q, na=False) |
                    filtered_req["customer_name"].str.lower().str.contains(q, na=False) |
                    filtered_req["req_code"].str.lower().str.contains(q, na=False)
                ]
            if sel_type != "All":
                filtered_req = filtered_req[filtered_req["property_type"] == sel_type]
            if sel_stat != "All":
                filtered_req = filtered_req[filtered_req["req_status"] == sel_stat]

            disp_cols = [
                "req_code", "customer_name", "mobile_number", "preferred_location",
                "property_type", "bhk", "budget_display", "purpose",
                "purchase_timeline", "loan_required", "req_status"
            ]
            st.dataframe(filtered_req[disp_cols], use_container_width=True, hide_index=True)

            if not filtered_req.empty:
                st.markdown("---")
                st.subheader("⚙️ Manage Requirement Status")

                req_options = [
                    f"{r['req_code']} | {r['customer_name']} -> {r['bhk']} {r['property_type']} in {r['preferred_location']} ({r['budget_display']})"
                    for _, r in filtered_req.iterrows()
                ]
                sel_r_opt = st.selectbox("Select Requirement:", req_options)
                sel_r_code = sel_r_opt.split(" | ")[0]
                r_row = filtered_req[filtered_req["req_code"] == sel_r_code].iloc[0]

                c1, c2, c3 = st.columns([2, 1, 1])
                r_statuses = ["Open", "Fulfilled", "Closed"]
                curr_idx = r_statuses.index(r_row["req_status"]) if r_row["req_status"] in r_statuses else 0
                new_r_stat = c1.selectbox("Requirement Status:", r_statuses, index=curr_idx, key=f"rstat_{sel_r_code}")

                c2.write("")
                c2.write("")
                if c2.button("Update Status", key=f"upd_r_{sel_r_code}", use_container_width=True):
                    update_requirement_status(sel_r_code, new_r_stat)
                    st.success(f"Requirement {sel_r_code} ka status **{new_r_stat}** kar diya gaya hai!")
                    st.rerun()

                c3.write("")
                c3.write("")
                if c3.button("🗑️ Delete Requirement", key=f"del_r_{sel_r_code}", use_container_width=True):
                    delete_requirement(sel_r_code)
                    st.success("Requirement delete ho gayi!")
                    st.rerun()

                if r_row["notes"]:
                    st.caption(f"📝 **Notes:** {r_row['notes']}")

    # ==========================================
    # TAB 2: ADD REQUIREMENT TO EXISTING CUSTOMER
    # ==========================================
    with tab_new:
        try:
            customers_df = get_all_customers()
        except Exception:
            customers_df = None

        if customers_df is None or customers_df.empty:
            st.warning("⚠️ Pehle '5. Customer Management' mein jakar kam se kam ek Customer add karein.")
        else:
            st.subheader("➕ Add New Property Requirement")
            cust_list = [
                f"{r['customer_code']} | {r['customer_name']} ({r['mobile_number']})"
                for _, r in customers_df.iterrows()
            ]

            with st.form("add_req_only_form", clear_on_submit=True):
                selected_cust = st.selectbox("Select Customer *", cust_list)

                r1, r2, r3 = st.columns(3)
                with r1:
                    req_loc = st.text_input("Preferred Location / Sector *", placeholder="e.g. Sector 137, Noida / Greater Noida West")
                    req_type = st.selectbox("Property Type *", ["Flat", "Villa", "Plot", "Retail Shop", "Office Space", "Studio Apartment", "Penthouse"])
                with r2:
                    req_bhk = st.selectbox("BHK / Config", ["3 BHK", "2 BHK", "2 BHK + Study", "3 BHK + Servant", "4 BHK", "4 BHK + Servant", "1 BHK", "N/A (Commercial/Plot)"])
                    req_min_size = st.number_input("Minimum Size (Sq. Ft. / Gaj, 0 = Any)", min_value=0.0, step=50.0)
                with r3:
                    min_b_lakhs = st.number_input("Min Budget (in Lakhs ₹) *", min_value=0.0, value=100.0, step=5.0)
                    max_b_lakhs = st.number_input("Max Budget (in Lakhs ₹) *", min_value=0.0, value=150.0, step=5.0)

                r4, r5, r6 = st.columns(3)
                req_purpose = r4.selectbox("Purpose", ["Self Use", "Investment", "Rental Income"])
                req_timeline = r5.selectbox("Purchase Timeline", ["Immediate (15 Days)", "Within 1 Month", "1 - 3 Months", "3 - 6 Months", "Just Exploring"])
                req_loan = r6.selectbox("Home Loan Requirement", ["Self Funded", "Loan Required", "Partially Loan"])

                req_notes = st.text_area("Specific Preferences (Floor, Facing, Possession, etc.)", placeholder="e.g. Park facing, lower floor preferred, ready to move...")

                if st.form_submit_button("💾 Save Customer Requirement", type="primary", use_container_width=True):
                    if not req_loc.strip() or max_b_lakhs <= 0:
                        st.error("⚠️ Preferred Location aur Max Budget zaroor bharein.")
                    else:
                        c_code = selected_cust.split(" | ")[0]
                        min_r = min_b_lakhs * 100000
                        max_r = max_b_lakhs * 100000 if max_b_lakhs >= min_b_lakhs else min_r
                        b_disp = f"{format_indian_price(min_r)} - {format_indian_price(max_r)}"

                        new_req = add_customer_requirement({
                            "customer_code": c_code,
                            "preferred_location": req_loc.strip(),
                            "property_type": req_type,
                            "bhk": req_bhk,
                            "min_budget": min_r,
                            "max_budget": max_r,
                            "budget_display": b_disp,
                            "min_size": req_min_size,
                            "purpose": req_purpose,
                            "purchase_timeline": req_timeline,
                            "loan_required": req_loan,
                            "req_status": "Open",
                            "notes": req_notes.strip()
                        })
                        st.success(f"✅ Requirement **{new_req}** ({req_bhk} {req_type} in {req_loc}, {b_disp}) save ho gayi hai!")

if __name__ == "__main__":
    render()
