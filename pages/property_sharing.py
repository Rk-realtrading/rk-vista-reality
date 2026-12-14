from ui_theme import apply_rk_vista_theme
import os
from urllib.parse import quote
from datetime import datetime, timedelta
import streamlit as st
from database.db import (
    get_all_customers,
    get_customer_requirements,
    get_all_properties,
    get_property_media,
    add_sharing_record,
    get_all_sharing_history,
    log_customer_contact
)
from services.matching_service import find_matching_properties
from config import COMPANY_NAME

def build_whatsapp_url(phone_raw: str, message: str) -> str:
    digits = "".join(filter(str.isdigit, str(phone_raw or "")))
    if len(digits) == 10:
        digits = "91" + digits
    encoded_msg = quote(message)
    return f"https://wa.me/{digits}?text={encoded_msg}"

def render():
    apply_rk_vista_theme("Client WhatsApp Sharing", "Generate Clean Brochures & Listing Messages")
    tab_share, tab_history = st.tabs(["📲 Share Properties via WhatsApp", "📜 Property Sharing History"])

    # ==========================================
    # TAB 1: SHARE PROPERTIES (STEPS 13 & 14)
    # ==========================================
    with tab_share:
        customers_df = get_all_customers()
        props_df = get_all_properties()

        if customers_df is None or customers_df.empty:
            st.info("📭 Pehle '5. Customer Management' mein jakar kam se kam ek Customer add karein.")
            return
        if props_df is None or props_df.empty:
            st.info("📭 Pehle '3. Add Inventory' mein jakar properties add karein.")
            return

        # Step 1: Select Customer
        cust_options = [
            f"{r['customer_code']} | {r['customer_name']} ({r['whatsapp_number'] or r['mobile_number']})"
            for _, r in customers_df.iterrows()
        ]
        sel_cust_opt = st.selectbox("1️⃣ Select Customer to Share With:", cust_options)
        sel_cust_code = sel_cust_opt.split(" | ")[0]
        cust_row = customers_df[customers_df["customer_code"] == sel_cust_code].iloc[0]

        # Check if customer has requirements to auto-suggest matching properties
        cust_reqs = get_customer_requirements(sel_cust_code)
        suggested_codes = []
        if not cust_reqs.empty:
            latest_req = cust_reqs.iloc[0]
            st.caption(f"🎯 Customer Requirement: **{latest_req['bhk']} {latest_req['property_type']}** in **{latest_req['preferred_location']}** ({latest_req['budget_display']})")
            matched_df = find_matching_properties(latest_req, props_df, min_score=40, include_hold=True)
            if not matched_df.empty:
                suggested_codes = matched_df["property_code"].head(3).tolist()

        # Step 2: Select Properties
        avail_props = props_df[props_df["property_status"].isin(["Available", "On Hold", "Under Negotiation"])]
        target_props_df = avail_props if not avail_props.empty else props_df

        prop_label_map = {
            r["property_code"]: f"{r['property_code']} | {r['project_name']} ({r['location']}) - {r['bhk']} {r['property_type']} - {r['price_display']}"
            for _, r in target_props_df.iterrows()
        }

        valid_defaults = [c for c in suggested_codes if c in prop_label_map]
        if not valid_defaults and prop_label_map:
            valid_defaults = [list(prop_label_map.keys())[0]]

        selected_prop_codes = st.multiselect(
            "2️⃣ Select One or Multiple Properties to Share:",
            options=list(prop_label_map.keys()),
            default=valid_defaults,
            format_func=lambda x: prop_label_map[x]
        )

        if not selected_prop_codes:
            st.warning("Share karne ke liye kam se kam ek property select karein.")
            return

        sel_props_df = target_props_df[target_props_df["property_code"].isin(selected_prop_codes)]

        # Step 3: Message Style & Auto-Generated Text
        msg_style = st.radio(
            "3️⃣ Message Format:",
            ["Detailed Property Options", "Short & Crisp Summary", "Single Highlight Pitch"],
            horizontal=True
        )

        lines = [f"Hello *{cust_row['customer_name']}* ji,\n"]
        if msg_style == "Short & Crisp Summary":
            lines.append("Aapke liye shortlisted property options:")
            for idx, (_, p) in enumerate(sel_props_df.iterrows(), 1):
                lines.append(f"{idx}. *{p['project_name']}* ({p['location']}) — {p['bhk']}, {p['size']} {p['size_unit']} @ *{p['price_display']}* [ID: {p['property_code']}]")
        else:
            lines.append(f"*{COMPANY_NAME}* ki taraf se aapki requirement ke anusaar best property options:\n")
            for idx, (_, p) in enumerate(sel_props_df.iterrows(), 1):
                lines.append(
                    f"🏠 *Option {idx}: {p['project_name']}*\n"
                    f"📍 Location: {p['location']}\n"
                    f"📐 Config & Size: {p['bhk']} {p['property_type']} | {p['size']} {p['size_unit']}\n"
                    f"💰 Demand: *{p['price_display']}* ({p['registry_status']})\n"
                    f"🧭 Facing: {p['facing']} | Ref ID: {p['property_code']}"
                )
                if p["description"]:
                    lines.append(f"✨ Highlights: {p['description'][:120]}")
                lines.append("")

        lines.append(f"Site visit schedule karne ya photos/brochure ke liye reply karein.\nRegards,\n*{COMPANY_NAME}*")
        default_message = "\n".join(lines)

        final_msg = st.text_area("4️⃣ Review / Edit WhatsApp Message Before Sending:", value=default_message, height=240)

        # Next Follow-up Quick Selector
        f_col1, f_col2 = st.columns(2)
        followup_choice = f_col1.selectbox(
            "⏰ Set Next Follow-up Reminder:",
            ["Tomorrow (11:00 AM)", "After 2 Hours", "After 3 Days", "Next Week", "No Reminder"]
        )
        now = datetime.now()
        if followup_choice == "After 2 Hours":
            fu_date = (now + timedelta(hours=2)).strftime("%Y-%m-%d %I:%M %p")
        elif followup_choice == "Tomorrow (11:00 AM)":
            fu_date = (now + timedelta(days=1)).strftime("%Y-%m-%d 11:00 AM")
        elif followup_choice == "After 3 Days":
            fu_date = (now + timedelta(days=3)).strftime("%Y-%m-%d 11:00 AM")
        elif followup_choice == "Next Week":
            fu_date = (now + timedelta(days=7)).strftime("%Y-%m-%d 11:00 AM")
        else:
            fu_date = ""

        wa_target = cust_row["whatsapp_number"] or cust_row["mobile_number"]
        wa_link = build_whatsapp_url(wa_target, final_msg)

        st.markdown("---")
        b1, b2 = st.columns(2)
        with b1:
            if st.button("💾 Save to Sharing History & Log Activity", type="primary", use_container_width=True):
                prop_summary_str = ", ".join([f"{r['property_code']} ({r['project_name']})" for _, r in sel_props_df.iterrows()])
                s_code = add_sharing_record({
                    "customer_code": sel_cust_code,
                    "customer_name": cust_row["customer_name"],
                    "mobile_number": wa_target,
                    "property_codes": ", ".join(selected_prop_codes),
                    "property_summary": prop_summary_str,
                    "message_text": final_msg,
                    "shared_via": "WhatsApp Click-to-Chat",
                    "next_followup_date": fu_date
                })
                log_customer_contact(sel_cust_code, f"Shared properties ({prop_summary_str}) via WhatsApp [{s_code}]. Next follow-up: {fu_date or 'None'}")
                st.success(f"✅ Sharing History ({s_code}) save ho gayi hai! Ab bagal wale button se WhatsApp open karke Send dabayein.")

        with b2:
            st.link_button("📲 Open WhatsApp & Send Message ↗", url=wa_link, use_container_width=True)

        # Attached Media Quick Access (Photos / Videos / Brochures to attach manually in WhatsApp)
        st.markdown("---")
        st.subheader("📎 Attached Photos, Videos & Brochures (WhatsApp par attach karne ke liye)")
        has_any_media = False
        for _, p in sel_props_df.iterrows():
            m_df = get_property_media(p["property_code"])
            if not m_df.empty:
                has_any_media = True
                st.markdown(f"**{p['property_code']} — {p['project_name']}:**")
                m_cols = st.columns(4)
                for idx, (_, m_row) in enumerate(m_df.iterrows()):
                    if os.path.exists(m_row["file_path"]):
                        with open(m_row["file_path"], "rb") as f:
                            m_cols[idx % 4].download_button(
                                label=f"⬇️ {m_row['media_type']}: {m_row['file_name'][:18]}",
                                data=f,
                                file_name=m_row["file_name"],
                                key=f"shr_dl_{m_row['id']}"
                            )
        if not has_any_media:
            st.caption("Selected properties ke saath abhi koi photo/video/brochure upload nahi hai.")

    # ==========================================
    # TAB 2: SHARING HISTORY (STEP 15)
    # ==========================================
    with tab_history:
        st.subheader("📜 Complete Property Sharing Log")
        hist_df = get_all_sharing_history()
        if hist_df.empty:
            st.info("Abhi tak koi property share record nahi hui hai.")
            return

        search_h = st.text_input("🔍 Search History (Customer Name, Property ID, Project)", placeholder="e.g. Rahul, RKV-0001")
        filtered_h = hist_df.copy()
        if search_h.strip():
            q = search_h.strip().lower()
            filtered_h = filtered_h[
                filtered_h["customer_name"].str.lower().str.contains(q, na=False) |
                filtered_h["property_codes"].str.lower().str.contains(q, na=False) |
                filtered_h["property_summary"].str.lower().str.contains(q, na=False)
            ]

        disp_cols = [
            "share_code", "shared_at", "customer_name", "mobile_number",
            "property_summary", "shared_via", "next_followup_date"
        ]
        st.dataframe(filtered_h[disp_cols], use_container_width=True, hide_index=True)

        if not filtered_h.empty:
            sel_s_opt = st.selectbox(
                "Inspect Shared Message:",
                [f"{r['share_code']} | {r['customer_name']} ({r['shared_at']})" for _, r in filtered_h.iterrows()]
            )
            sel_s_code = sel_s_opt.split(" | ")[0]
            s_row = filtered_h[filtered_h["share_code"] == sel_s_code].iloc[0]
            st.text_area("Sent Message Content:", value=s_row["message_text"], height=160, disabled=True)

if __name__ == "__main__":
    render()
