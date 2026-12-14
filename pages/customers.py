from ui_theme import apply_rk_vista_theme
import streamlit as st
from database.db import (
    add_customer,
    add_customer_requirement,
    get_all_customers,
    get_customer_requirements,
    update_customer,
    log_customer_contact,
    delete_customer
)
from pages.add_inventory import format_indian_price

def render():
    apply_rk_vista_theme("Customer & Lead CRM", "Magicbricks, Direct & Referral Buyer Pipeline")
    tab_dir, tab_add = st.tabs(["👥 Customer Directory & Profiles", "➕ Add New Customer & Lead"])

    # ==========================================
    # TAB 1: CUSTOMER DIRECTORY
    # ==========================================
    with tab_dir:
        try:
            customers_df = get_all_customers()
        except Exception as e:
            st.error(f"Database error: {e}")
            customers_df = None

        if customers_df is None or customers_df.empty:
            st.info("📭 Abhi koi customer registered nahi hai. Bagal wale '➕ Add New Customer & Lead' tab par click karke pehla customer add karein.")
        else:
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Total Leads / Customers", len(customers_df))
            m2.metric("New Leads", len(customers_df[customers_df["lead_status"] == "New Lead"]))
            m3.metric("Active / Site Visit", len(customers_df[customers_df["lead_status"].isin(["Active", "Site Visit Scheduled", "Site Visit Done"])]))
            m4.metric("Converted", len(customers_df[customers_df["lead_status"] == "Converted"]))

            st.markdown("---")

            f1, f2 = st.columns([3, 1])
            search_q = f1.text_input("🔍 Search Customer (Name, Mobile, ID)", placeholder="e.g. Amit, 9811..., CUST-0001")
            status_opts = ["All"] + sorted(customers_df["lead_status"].dropna().unique().tolist())
            sel_stat = f2.selectbox("Filter by Lead Status", status_opts)

            filtered_df = customers_df.copy()
            if search_q.strip():
                q = search_q.strip().lower()
                filtered_df = filtered_df[
                    filtered_df["customer_code"].str.lower().str.contains(q, na=False) |
                    filtered_df["customer_name"].str.lower().str.contains(q, na=False) |
                    filtered_df["mobile_number"].str.lower().str.contains(q, na=False)
                ]
            if sel_stat != "All":
                filtered_df = filtered_df[filtered_df["lead_status"] == sel_stat]

            disp_cols = [
                "customer_code", "customer_name", "mobile_number",
                "lead_source", "lead_status", "last_contacted"
            ]
            st.dataframe(filtered_df[disp_cols], use_container_width=True, hide_index=True)

            if not filtered_df.empty:
                st.markdown("---")
                st.subheader("📋 Customer Profile, Requirements & Call Log")

                cust_options = [
                    f"{r['customer_code']} | {r['customer_name']} ({r['mobile_number']}) - [{r['lead_status']}]"
                    for _, r in filtered_df.iterrows()
                ]
                sel_c_opt = st.selectbox("Select Customer to Manage:", cust_options)
                sel_c_code = sel_c_opt.split(" | ")[0]
                c_data = filtered_df[filtered_df["customer_code"] == sel_c_code].iloc[0]

                ctab1, ctab2, ctab3 = st.tabs(["👤 Profile, Requirements & Call Log", "✏️ Edit Customer", "🗑️ Delete"])

                with ctab1:
                    c1, c2, c3 = st.columns(3)
                    c1.write(f"**Customer ID:** {c_data['customer_code']}")
                    c1.write(f"**Name:** {c_data['customer_name']}")
                    c1.write(f"**Email:** {c_data['email'] or '-'}")

                    c2.write(f"**Mobile:** {c_data['mobile_number']}")
                    c2.write(f"**WhatsApp:** {c_data['whatsapp_number'] or '-'}")
                    wa_num = "".join(filter(str.isdigit, str(c_data["whatsapp_number"] or c_data["mobile_number"] or "")))
                    if wa_num:
                        if len(wa_num) == 10:
                            wa_num = "91" + wa_num
                        c2.markdown(f"[📲 Open WhatsApp Chat](https://wa.me/{wa_num})")

                    c3.write(f"**Lead Source:** {c_data['lead_source']}")
                    c3.write(f"**Lead Status:** {c_data['lead_status']}")
                    c3.write(f"**Last Contacted:** {c_data['last_contacted'] or '-'}")

                    if c_data["remarks"]:
                        st.info(f"**Interaction / Remarks History:**\n\n{c_data['remarks']}")

                    with st.form(f"cust_log_{sel_c_code}", clear_on_submit=True):
                        lc1, lc2 = st.columns([3, 1])
                        note_txt = lc1.text_input("📞 Log Call / Discussion Note:", placeholder="e.g. 3BHK Greater Noida West ke options bhejne hain")
                        statuses = ["New Lead", "Active", "Site Visit Scheduled", "Site Visit Done", "Negotiation", "Converted", "Dropped"]
                        curr_s_idx = statuses.index(c_data["lead_status"]) if c_data["lead_status"] in statuses else 0
                        upd_stat = lc2.selectbox("Update Lead Status", statuses, index=curr_s_idx)
                        if st.form_submit_button("✅ Save Note & Update Status"):
                            log_customer_contact(sel_c_code, note_txt, upd_stat)
                            st.success("Customer note aur status update ho gaya!")
                            st.rerun()

                    st.markdown("#### 🎯 Saved Property Requirements for This Customer")
                    reqs_df = get_customer_requirements(sel_c_code)
                    if reqs_df.empty:
                        st.caption("Is customer ki koi requirement abhi save nahi hai.")
                    else:
                        st.dataframe(
                            reqs_df[["req_code", "preferred_location", "property_type", "bhk", "budget_display", "purpose", "purchase_timeline", "req_status"]],
                            use_container_width=True,
                            hide_index=True
                        )

                with ctab2:
                    with st.form(f"edit_cust_{sel_c_code}"):
                        e1, e2 = st.columns(2)
                        ec_name = e1.text_input("Customer Name *", value=c_data["customer_name"])
                        ec_mob = e1.text_input("Mobile Number *", value=c_data["mobile_number"])
                        ec_wa = e1.text_input("WhatsApp Number", value=c_data["whatsapp_number"] or "")

                        ec_email = e2.text_input("Email", value=c_data["email"] or "")
                        ec_source = e2.text_input("Lead Source", value=c_data["lead_source"] or "")
                        statuses = ["New Lead", "Active", "Site Visit Scheduled", "Site Visit Done", "Negotiation", "Converted", "Dropped"]
                        s_idx = statuses.index(c_data["lead_status"]) if c_data["lead_status"] in statuses else 0
                        ec_stat = e2.selectbox("Lead Status", statuses, index=s_idx)

                        ec_rem = st.text_area("Remarks", value=c_data["remarks"] or "")

                        if st.form_submit_button("💾 Save Customer Changes", type="primary"):
                            update_customer(sel_c_code, {
                                "customer_name": ec_name.strip(),
                                "mobile_number": ec_mob.strip(),
                                "whatsapp_number": ec_wa.strip(),
                                "email": ec_email.strip(),
                                "lead_source": ec_source.strip(),
                                "lead_status": ec_stat,
                                "remarks": ec_rem.strip()
                            })
                            st.success("✅ Customer details updated!")
                            st.rerun()

                with ctab3:
                    st.warning(f"⚠️ Kya aap **{c_data['customer_name']} ({sel_c_code})** aur unki saari requirements delete karna chahte hain?")
                    if st.button("🗑️ Delete Customer", key=f"del_cust_{sel_c_code}", type="primary"):
                        delete_customer(sel_c_code)
                        st.success("Customer delete kar diya gaya hai.")
                        st.rerun()

    # ==========================================
    # TAB 2: ADD NEW CUSTOMER + REQUIREMENT
    # ==========================================
    with tab_add:
        st.subheader("➕ Add New Customer Lead")
        with st.form("add_customer_form", clear_on_submit=True):
            st.markdown("### 1️⃣ Customer Contact Details")
            c1, c2 = st.columns(2)
            with c1:
                c_name = st.text_input("Customer Name *", placeholder="e.g. Amit Verma")
                c_mob = st.text_input("Mobile Number *", placeholder="e.g. 9811XXXXXX")
                c_wa = st.text_input("WhatsApp Number (Khali chhodein agar mobile jaisa hi hai)", placeholder="e.g. 9811XXXXXX")
            with c2:
                c_email = st.text_input("Email ID", placeholder="e.g. amit@email.com")
                c_source = st.selectbox("Lead Source", ["Magicbricks", "99acres", "WhatsApp / Direct Call", "Walk-in", "Reference", "Meta / Instagram Ad", "Broker Reference", "Other"])
                c_status = st.selectbox("Initial Lead Status", ["New Lead", "Active", "Site Visit Scheduled"])

            c_remarks = st.text_area("Initial Remarks / Notes", placeholder="Customer ke baare mein koi vishesh jankari...")

            st.markdown("---")
            st.markdown("### 2️⃣ Property Requirement (Saath hi save karein)")
            add_req_now = st.checkbox("Is customer ki Property Requirement abhi saath mein save karein", value=True)

            r1, r2, r3 = st.columns(3)
            with r1:
                req_loc = st.text_input("Preferred Location / Sector", placeholder="e.g. Noida / Sector 150 / Greater Noida West")
                req_type = st.selectbox("Property Type", ["Flat", "Villa", "Plot", "Retail Shop", "Office Space", "Studio Apartment", "Penthouse"])
            with r2:
                req_bhk = st.selectbox("BHK / Config", ["3 BHK", "2 BHK", "2 BHK + Study", "3 BHK + Servant", "4 BHK", "4 BHK + Servant", "1 BHK", "N/A (Commercial/Plot)"])
                req_min_size = st.number_input("Minimum Size (Sq. Ft. / Gaj, 0 = Any)", min_value=0.0, step=50.0)
            with r3:
                min_b_lakhs = st.number_input("Min Budget (in Lakhs ₹)", min_value=0.0, value=80.0, step=5.0)
                max_b_lakhs = st.number_input("Max Budget (in Lakhs ₹)", min_value=0.0, value=150.0, step=5.0)

            r4, r5, r6 = st.columns(3)
            req_purpose = r4.selectbox("Purpose", ["Self Use", "Investment", "Rental Income"])
            req_timeline = r5.selectbox("Purchase Timeline", ["Immediate (15 Days)", "Within 1 Month", "1 - 3 Months", "3 - 6 Months", "Just Exploring"])
            req_loan = r6.selectbox("Home Loan Requirement", ["Self Funded", "Loan Required", "Partially Loan"])

            if st.form_submit_button("💾 Save Customer & Requirement", type="primary", use_container_width=True):
                if not c_name.strip() or not c_mob.strip():
                    st.error("⚠️ Customer Name aur Mobile Number zaroor bharein.")
                else:
                    final_wa = c_wa.strip() if c_wa.strip() else c_mob.strip()
                    new_cust_code = add_customer({
                        "customer_name": c_name.strip(),
                        "mobile_number": c_mob.strip(),
                        "whatsapp_number": final_wa,
                        "email": c_email.strip(),
                        "lead_source": c_source,
                        "lead_status": c_status,
                        "remarks": c_remarks.strip()
                    })

                    msg = f"✅ Customer **{new_cust_code} ({c_name})** save ho gaya hai!"

                    if add_req_now and req_loc.strip():
                        min_r = min_b_lakhs * 100000
                        max_r = max_b_lakhs * 100000 if max_b_lakhs >= min_b_lakhs else min_r
                        b_disp = f"{format_indian_price(min_r)} - {format_indian_price(max_r)}"
                        new_req_code = add_customer_requirement({
                            "customer_code": new_cust_code,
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
                            "notes": c_remarks.strip()
                        })
                        msg += f" Saath hi Requirement **{new_req_code}** bhi save ho gayi hai!"

                    st.success(msg)

if __name__ == "__main__":
    render()
