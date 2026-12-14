from ui_theme import apply_rk_vista_theme
from datetime import datetime, date, timedelta
from urllib.parse import quote
import streamlit as st
from database.db import (
    get_all_site_visits,
    get_all_customers,
    get_all_properties,
    add_site_visit,
    update_site_visit,
    delete_site_visit,
    add_followup
)
from config import COMPANY_NAME

def build_visit_wa_url(phone_raw: str, msg: str) -> str:
    digits = "".join(filter(str.isdigit, str(phone_raw or "")))
    if len(digits) == 10:
        digits = "91" + digits
    return f"https://wa.me/{digits}?text={quote(msg)}"

def render():
    apply_rk_vista_theme("Site Visit Scheduler", "Upcoming & Completed Property Visits")
    tab_list, tab_new = st.tabs(["🚗 Site Visits Tracker & Post-Visit Follow-up", "➕ Schedule New Site Visit"])

    # ==========================================
    # TAB 1: SITE VISITS TRACKER (STEP 22)
    # ==========================================
    with tab_list:
        try:
            visits_df = get_all_site_visits()
        except Exception as e:
            st.error(f"Database error: {e}")
            visits_df = None

        if visits_df is None or visits_df.empty:
            st.info("📭 Abhi koi Site Visit scheduled nahi hai. Bagal wale '➕ Schedule New Site Visit' tab par click karke pehli site visit book karein.")
        else:
            today_str = datetime.now().strftime("%Y-%m-%d")
            today_visits = visits_df[(visits_df["visit_date"] == today_str) & (visits_df["visit_status"].isin(["Visit Scheduled", "Visit Confirmed", "Rescheduled"]))]

            if not today_visits.empty:
                st.info(f"🚗 **Today's Site Visits:** Aaj **{len(today_visits)}** site visits scheduled hain!")

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Total Visits", len(visits_df))
            m2.metric("Scheduled / Confirmed", len(visits_df[visits_df["visit_status"].isin(["Visit Scheduled", "Visit Confirmed", "Rescheduled"])]))
            m3.metric("Completed", len(visits_df[visits_df["visit_status"] == "Visit Completed"]))
            m4.metric("Cancelled", len(visits_df[visits_df["visit_status"] == "Visit Cancelled"]))

            st.markdown("---")

            f1, f2 = st.columns([3, 1])
            search_v = f1.text_input("🔍 Search Visit (Customer, Project, Visit ID)", placeholder="e.g. Rahul, Godrej, VIS-0001")
            stat_filter = f2.selectbox("Filter Status", ["All", "Visit Scheduled", "Visit Confirmed", "Visit Completed", "Rescheduled", "Visit Cancelled"])

            filt_df = visits_df.copy()
            if search_v.strip():
                q = search_v.strip().lower()
                filt_df = filt_df[
                    filt_df["visit_code"].str.lower().str.contains(q, na=False) |
                    filt_df["customer_name"].str.lower().str.contains(q, na=False) |
                    filt_df["project_name"].str.lower().str.contains(q, na=False)
                ]
            if stat_filter != "All":
                filt_df = filt_df[filt_df["visit_status"] == stat_filter]

            disp_cols = [
                "visit_code", "visit_date", "visit_time", "customer_name",
                "mobile_number", "project_name", "meeting_location",
                "visit_status", "interest_level", "feedback"
            ]
            st.dataframe(filt_df[disp_cols], use_container_width=True, hide_index=True)

            if not filt_df.empty:
                st.markdown("---")
                st.subheader("🛠️ Update Visit Status, Feedback & WhatsApp Messages")

                v_opts = [
                    f"{r['visit_code']} | {r['customer_name']} -> {r['project_name']} ({r['visit_date']} {r['visit_time']}) [{r['visit_status']}]"
                    for _, r in filt_df.iterrows()
                ]
                sel_v_opt = st.selectbox("Select Site Visit:", v_opts)
                sel_v_code = sel_v_opt.split(" | ")[0]
                v_row = filt_df[filt_df["visit_code"] == sel_v_code].iloc[0]

                # Instant WhatsApp Buttons for Confirmation & Post-Visit Thank You
                confirm_msg = (
                    f"Hello *{v_row['customer_name']}* ji,\n\n"
                    f"*{v_row['project_name']}* ({v_row['property_location']}) ki aapki Site Visit *{v_row['visit_date']}* ko *{v_row['visit_time']}* par confirm hai.\n"
                    f"📍 Meeting Point: {v_row['meeting_location'] or v_row['project_name']}\n\n"
                    f"Regards,\n*{COMPANY_NAME}*"
                )
                thankyou_msg = (
                    f"Hello *{v_row['customer_name']}* ji,\n\n"
                    f"Aaj *{v_row['project_name']}* ({v_row['property_location']}) ki site visit ke liye aapka bahut-bahut dhanyavaad! "
                    f"Umeed hai aapko property aur location pasand aayi hogi. Apna feedback aur agle step ke vichar zaroor share karein.\n\n"
                    f"Regards,\n*{COMPANY_NAME}*"
                )

                w1, w2 = st.columns(2)
                w1.link_button("📲 Send Visit Confirmation on WhatsApp ↗", url=build_visit_wa_url(v_row["mobile_number"], confirm_msg), use_container_width=True)
                w2.link_button("🙏 Send Post-Visit Thank You on WhatsApp ↗", url=build_visit_wa_url(v_row["mobile_number"], thankyou_msg), use_container_width=True)

                with st.form(f"upd_visit_{sel_v_code}"):
                    u1, u2, u3 = st.columns(3)
                    v_statuses = ["Visit Scheduled", "Visit Confirmed", "Visit Completed", "Rescheduled", "Visit Cancelled"]
                    curr_v_idx = v_statuses.index(v_row["visit_status"]) if v_row["visit_status"] in v_statuses else 0
                    upd_v_stat = u1.selectbox("Visit Status", v_statuses, index=curr_v_idx)

                    int_levels = ["Hot (Ready to Book)", "Warm (Interested)", "Cold (Exploring)", "Not Interested"]
                    curr_i_idx = int_levels.index(v_row["interest_level"]) if v_row["interest_level"] in int_levels else 1
                    upd_interest = u2.selectbox("Customer Interest Level", int_levels, index=curr_i_idx)

                    try:
                        parsed_d = datetime.strptime(str(v_row["visit_date"]), "%Y-%m-%d").date()
                    except Exception:
                        parsed_d = date.today()
                    upd_date = u3.date_input("Visit Date (If Rescheduled)", value=parsed_d)

                    upd_feedback = st.text_area("Post-Visit Customer Feedback / Notes", value=v_row["feedback"] or "", placeholder="e.g. Floor layout pasand aaya, family ke saath budget discuss karke kal batayenge...")
                    create_next_fu = st.checkbox("Automatically schedule Decision Follow-up for Tomorrow (11:00 AM)", value=False)

                    if st.form_submit_button("💾 Save Visit Update & Feedback", type="primary", use_container_width=True):
                        update_site_visit(
                            sel_v_code,
                            upd_v_stat,
                            upd_interest,
                            upd_feedback.strip(),
                            new_date=upd_date.strftime("%Y-%m-%d"),
                            new_time=v_row["visit_time"]
                        )
                        if create_next_fu:
                            tmrw = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
                            add_followup({
                                "customer_code": v_row["customer_code"],
                                "customer_name": v_row["customer_name"],
                                "mobile_number": v_row["mobile_number"],
                                "followup_type": "Post Site Visit Decision Follow-up",
                                "due_date": tmrw,
                                "due_time": "11:00 AM",
                                "priority": "High",
                                "notes": f"Post visit follow-up for {v_row['project_name']} [{sel_v_code}]. Feedback: {upd_feedback.strip()}"
                            })
                        st.success(f"✅ Site Visit {sel_v_code} update ho gayi hai!")
                        st.rerun()

                if st.button("🗑️ Delete Site Visit", key=f"del_vis_{sel_v_code}"):
                    delete_site_visit(sel_v_code)
                    st.rerun()

    # ==========================================
    # TAB 2: SCHEDULE NEW SITE VISIT (STEP 21)
    # ==========================================
    with tab_new:
        try:
            customers_df = get_all_customers()
            props_df = get_all_properties()
        except Exception:
            customers_df, props_df = None, None

        if customers_df is None or customers_df.empty:
            st.warning("⚠️ Pehle '5. Customer Management' mein kam se kam ek customer add karein.")
        elif props_df is None or props_df.empty:
            st.warning("⚠️ Pehle '3. Add Inventory' mein kam se kam ek property add karein.")
        else:
            st.subheader("➕ Schedule New Site Visit")
            cust_opts = [f"{r['customer_code']} | {r['customer_name']} ({r['mobile_number']})" for _, r in customers_df.iterrows()]
            prop_opts = [f"{r['property_code']} | {r['project_name']} ({r['location']}) - {r['price_display']}" for _, r in props_df.iterrows()]

            with st.form("new_visit_form", clear_on_submit=True):
                c1, c2 = st.columns(2)
                sel_c = c1.selectbox("Select Customer *", cust_opts)
                sel_p = c2.selectbox("Select Property *", prop_opts)

                v1, v2, v3 = st.columns(3)
                v_date = v1.date_input("Visit Date *", value=date.today())
                v_time = v2.selectbox("Visit Time *", ["10:00 AM", "11:00 AM", "12:00 PM", "02:00 PM", "03:30 PM", "05:00 PM", "06:00 PM"])
                v_stat = v3.selectbox("Initial Status", ["Visit Scheduled", "Visit Confirmed"])

                meet_loc = st.text_input("Meeting Location / Landmark *", placeholder="e.g. Project Main Gate / Sector 137 Metro Station")
                init_notes = st.text_area("Visit Notes / Preparation", placeholder="e.g. Keys broker Rajesh se leni hain, brochure saath rakhna hai...")

                if st.form_submit_button("🚗 Confirm & Schedule Site Visit", type="primary", use_container_width=True):
                    c_code = sel_c.split(" | ")[0]
                    c_row = customers_df[customers_df["customer_code"] == c_code].iloc[0]

                    p_code = sel_p.split(" | ")[0]
                    p_row = props_df[props_df["property_code"] == p_code].iloc[0]

                    vis_code = add_site_visit({
                        "customer_code": c_code,
                        "customer_name": c_row["customer_name"],
                        "mobile_number": c_row["whatsapp_number"] or c_row["mobile_number"],
                        "property_code": p_code,
                        "project_name": p_row["project_name"],
                        "property_location": p_row["location"],
                        "visit_date": v_date.strftime("%Y-%m-%d"),
                        "visit_time": v_time,
                        "meeting_location": meet_loc.strip() or p_row["project_name"],
                        "visit_status": v_stat,
                        "interest_level": "Warm (Interested)",
                        "feedback": init_notes.strip()
                    })
                    st.success(f"✅ Site Visit **{vis_code}** ({c_row['customer_name']} -> {p_row['project_name']} on {v_date.strftime('%Y-%m-%d')} at {v_time}) schedule ho gayi hai!")

if __name__ == "__main__":
    render()
