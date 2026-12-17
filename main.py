from ui_theme import apply_rk_vista_theme
import streamlit as st
from config import COMPANY_NAME, TAGLINE
from services.sheets_sync import run_two_way_sync
from database.db import (
    init_db,
    get_property_count,
    get_broker_count,
    get_customer_count,
    get_today_due_followup_count
)
from pages import (
    add_inventory,
    inventory,
    brokers,
    customers,
    requirements,
    property_matching,
    property_sharing,
    followups,
    templates,
    site_visits,
    activity_history,
    reports,
    settings_ai
)
from services.telegram_service import send_daily_crm_briefing

init_db()

st.set_page_config(
    page_title=f"{COMPANY_NAME} - Real Estate CRM",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded"
)
apply_rk_vista_theme("Executive Dashboard", "Real Estate Inventory, Leads & Daily Operations")

st.sidebar.title(f"🏢 {COMPANY_NAME}")
st.sidebar.caption(TAGLINE)
st.sidebar.markdown("---")

MENU_ITEMS = [
    "1. Overview",
    "2. Property Inventory",
    "3. Add Inventory",
    "4. Broker Management",
    "5. Customer Management",
    "6. Customer Requirements",
    "7. Smart Property Matching",
    "8. Property Sharing",
    "9. Follow-up Management",
    "10. Message Templates",
    "11. Visit Management",
    "12. Activity History",
    "13. Reports",
    "14. Settings & AI Assistant"
]

selected_menu = st.sidebar.radio("📌 Navigation Menu", MENU_ITEMS)

st.sidebar.markdown("---")
if st.sidebar.button("📲 Send Telegram Briefing", use_container_width=True):
    ok, msg = send_daily_crm_briefing()
    if ok:
        st.sidebar.success("✅ Briefing Telegram par bhej di gayi!")
    else:
        st.sidebar.error(f"⚠️ {msg}")

st.sidebar.success("Status: All 11 Phases + Telegram Ready ✅")
st.sidebar.markdown("---")
st.sidebar.subheader("Google Sheet Sync")
if st.sidebar.button("🔄 Sync Google Sheet Now", use_container_width=True):
    with st.spinner("Google Sheet aur CRM sync ho rahe hain..."):
        try:
            res = run_two_way_sync()
            if res.get("status") == "ok":
                st.sidebar.success(
                    f"Sync Complete! Naye Leads: {res['imported_leads']} | "
                    f"Customers: {res['total_customers']} | Properties: {res['total_properties']}"
                )
            else:
                st.sidebar.error(res.get("message", "Sync mein error aaya."))
        except Exception as e:
            import json
            raw_json = st.secrets.get("GOOGLE_SERVICE_ACCOUNT_JSON", "{}")
            email = json.loads(raw_json).get("client_email", "unknown") if isinstance(raw_json, str) else raw_json.get("client_email", "unknown")
            st.sidebar.error(f"Error: {e} | Email: {email}")
st.title(selected_menu)
st.markdown("---")

if selected_menu == "1. Overview":
    total_props = get_property_count()
    total_brokers = get_broker_count()
    total_customers = get_customer_count()
    due_followups = get_today_due_followup_count()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Properties", str(total_props))
    col2.metric("Active Brokers", str(total_brokers))
    col3.metric("Active Customers", str(total_customers))
    col4.metric("Today's / Overdue Follow-ups", str(due_followups))

    if due_followups > 0:
        st.warning(f"🔔 Aapke **{due_followups}** follow-ups aaj due ya overdue hain! '9. Follow-up Management' check karein.")
    st.success(f"Welcome to **{COMPANY_NAME}** Complete Real Estate Management System!")

elif selected_menu == "2. Property Inventory":
    inventory.render()

elif selected_menu == "3. Add Inventory":
    add_inventory.render()

elif selected_menu == "4. Broker Management":
    brokers.render()

elif selected_menu == "5. Customer Management":
    customers.render()

elif selected_menu == "6. Customer Requirements":
    requirements.render()

elif selected_menu == "7. Smart Property Matching":
    property_matching.render()

elif selected_menu == "8. Property Sharing":
    property_sharing.render()

elif selected_menu == "9. Follow-up Management":
    followups.render()

elif selected_menu == "10. Message Templates":
    templates.render()

elif selected_menu == "11. Visit Management":
    site_visits.render()

elif selected_menu == "12. Activity History":
    activity_history.render()

elif selected_menu == "13. Reports":
    reports.render()

elif selected_menu == "14. Settings & AI Assistant":
    settings_ai.render()