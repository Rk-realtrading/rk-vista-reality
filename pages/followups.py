from ui_theme import apply_rk_vista_theme
from datetime import datetime, date
from urllib.parse import quote
import streamlit as st
from database.db import (
    get_all_followups,
    get_all_customers,
    add_followup,
    complete_followup,
    reschedule_followup,
    delete_followup
)
from config import COMPANY_NAME

def build_quick_wa_url(phone_raw: str, cust_name: str) -> str:
    digits = "".join(filter(str.isdigit, str(phone_raw or "")))
    if len(digits) == 10:
        digits = "91" + digits
    msg = f"Hello *{cust_name}* ji, {COMPANY_NAME} se follow-up call/message. Kya aapne share ki gayi property details check ki? Site visit ke liye kab convenient rahega?"
    return f"https://wa.me/{digits}?text={quote(msg)}"

def render():
    apply_rk_vista_theme("Follow-Up Tracker", "Today's Due Calls & Pending Reminders")
    tab_board, tab_new = st.tabs(["📅 Today's Follow-ups & Tracker", "➕ Schedule New Follow-up"])

    # ==========================================
    # TAB 1: 4-SECTION FOLLOW-UP BOARD
    # ==========================================
    with tab_board:
        try:
            fu_df = get_all_followups()
        except Exception as e:
            st.error(f"Database error: {e}")
            fu_df = None

        today_str = datetime.now().strftime("%Y-%m-%d")

        if fu_df is None or fu_df.empty:
            st.info("📭 Abhi koi Follow-up scheduled nahi hai. Bagal wale '➕ Schedule New Follow-up' tab par click karke pehla follow-up set karein.")
        else:
            pending_df = fu_df[fu_df["status"] == "Pending"].copy()
            completed_df = fu_df[fu_df["status"] == "Completed"].copy()

            overdue_df = pending_df[pending_df["due_date"] < today_str]
            due_today_df = pending_df[pending_df["due_date"] == today_str]
            upcoming_df = pending_df[pending_df["due_date"] > today_str]

            if not overdue_df.empty or not due_today_df.empty:
                st.warning(
                    f"🔔 **Follow-up Reminder Alert:** Aaj **{len(due_today_df)}** follow-ups due hain aur **{len(overdue_df)}** overdue hain!"
                )

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("🟡 Due Today", len(due_today_df))
            m2.metric("🔴 Overdue", len(overdue_df))
            m3.metric("🟢 Upcoming", len(upcoming_df))
            m4.metric("✅ Completed", len(completed_df))

            st.markdown("---")

            sec1, sec2, sec3, sec4 = st.tabs([
                f"🟡 Due Today ({len(due_today_df)})",
                f"🔴 Overdue ({len(overdue_df)})",
                f"🟢 Upcoming ({len(upcoming_df)})",
                f"✅ Completed ({len(completed_df)})"
            ])

            def render_followup_list(sub_df, section_key: str, is_completed: bool = False):
                if sub_df.empty:
                    st.caption("Is section mein abhi koi entry nahi hai.")
                else:
                    disp_cols = ["followup_code", "due_date", "due_time", "customer_name", "mobile_number", "followup_type", "priority", "notes"]
                    st.dataframe(sub_df[disp_cols], use_container_width=True, hide_index=True)

                    if not is_completed:
                        st.markdown("#### ⚡ Quick Action on Follow-up")
                        options = [
                            f"{r['followup_code']} | {r['customer_name']} ({r['mobile_number']}) — Due: {r['due_date']} {r['due_time']}"
                            for _, r in sub_df.iterrows()
                        ]
                        sel_opt = st.selectbox("Select Follow-up:", options, key=f"sel_{section_key}")
                        sel_code = sel_opt.split(" | ")[0]
                        row = sub_df[sub_df["followup_code"] == sel_code].iloc[0]

                        wa_url = build_quick_wa_url(row["mobile_number"], row["customer_name"])
                        c_wa, c_call = st.columns(2)
                        c_wa.link_button(f"📲 WhatsApp {row['customer_name']} ↗", url=wa_url, use_container_width=True)
                        c_call.info(f"📞 **Call Number:** `{row['mobile_number']}` | **Task:** {row['notes'] or row['followup_type']}")

                        act1, act2 = st.columns(2)
                        with act1:
                            with st.form(f"comp_form_{section_key}_{sel_code}", clear_on_submit=True):
                                out_note = st.text_input("Call Outcome / Feedback Note:", placeholder="e.g. Sunday site visit ke liye agree ho gaye")
                                if st.form_submit_button("✅ Mark as Completed", type="primary", use_container_width=True):
                                    complete_followup(sel_code, out_note)
                                    st.success(f"Follow-up {sel_code} completed!")
                                    st.rerun()

                        with act2:
                            with st.form(f"resch_form_{section_key}_{sel_code}", clear_on_submit=True):
                                r_d = st.date_input("Reschedule Date", value=date.today())
                                r_t = st.text_input("Time", value="11:00 AM")
                                r_n = st.text_input("Reason", placeholder="e.g. Call busy thi, kal baat hogi")
                                if st.form_submit_button("🔄 Reschedule Follow-up", use_container_width=True):
                                    reschedule_followup(sel_code, r_d.strftime("%Y-%m-%d"), r_t.strip(), r_n)
                                    st.success("Follow-up reschedule ho gaya!")
                                    st.rerun()

                        if st.button("🗑️ Delete Follow-up", key=f"del_{section_key}_{sel_code}"):
                            delete_followup(sel_code)
                            st.rerun()

            with sec1:
                render_followup_list(due_today_df, "today")
            with sec2:
                render_followup_list(overdue_df, "overdue")
            with sec3:
                render_followup_list(upcoming_df, "upcoming")
            with sec4:
                render_followup_list(completed_df, "completed", is_completed=True)

    # ==========================================
    # TAB 2: SCHEDULE NEW FOLLOW-UP
    # ==========================================
    with tab_new:
        try:
            customers_df = get_all_customers()
        except Exception:
            customers_df = None

        if customers_df is None or customers_df.empty:
            st.warning("⚠️ Pehle '5. Customer Management' mein kam se kam ek customer add karein.")
        else:
            st.subheader("➕ Schedule Customer Follow-up Reminder")
            cust_options = [
                f"{r['customer_code']} | {r['customer_name']} ({r['mobile_number']})"
                for _, r in customers_df.iterrows()
            ]

            with st.form("new_followup_form", clear_on_submit=True):
                sel_c = st.selectbox("Select Customer *", cust_options)
                f1, f2, f3 = st.columns(3)
                fu_type = f1.selectbox("Follow-up Purpose", ["Call & Feedback", "Property Options Follow-up", "Site Visit Confirmation", "Price Negotiation", "Document / Loan Follow-up"])
                fu_date = f2.date_input("Follow-up Date *", value=date.today())
                fu_time = f3.selectbox("Preferred Time", ["10:00 AM", "11:00 AM", "12:00 PM", "02:00 PM", "04:00 PM", "05:30 PM", "07:00 PM"])

                fu_prio = st.selectbox("Priority", ["High", "Medium", "Low"])
                fu_notes = st.text_area("Reminder Notes", placeholder="e.g. Sector 150 3BHK ke budget par discussion karna hai...")

                if st.form_submit_button("⏰ Save Follow-up Reminder", type="primary", use_container_width=True):
                    c_code = sel_c.split(" | ")[0]
                    c_row = customers_df[customers_df["customer_code"] == c_code].iloc[0]
                    code = add_followup({
                        "customer_code": c_code,
                        "customer_name": c_row["customer_name"],
                        "mobile_number": c_row["mobile_number"],
                        "followup_type": fu_type,
                        "due_date": fu_date.strftime("%Y-%m-%d"),
                        "due_time": fu_time,
                        "priority": fu_prio,
                        "notes": fu_notes.strip()
                    })
                    st.success(f"✅ Follow-up Reminder **{code}** ({c_row['customer_name']} — {fu_date.strftime('%Y-%m-%d')} at {fu_time}) schedule ho gaya hai!")

if __name__ == "__main__":
    render()
