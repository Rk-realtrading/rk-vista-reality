from ui_theme import apply_rk_vista_theme
import os
import shutil
from datetime import datetime
import streamlit as st
from config import COMPANY_NAME, TAGLINE, DB_PATH
from database.db import (
    get_all_properties,
    get_all_customers,
    get_all_requirements,
    get_all_followups,
    get_all_site_visits,
    delete_properties_by_codes
)
from services.ai_assistant_service import (
    audit_inventory_ai,
    find_smart_duplicates,
    compute_followup_priorities
)
from services.matching_service import find_matching_properties

def render():
    apply_rk_vista_theme("Settings, Backup & AI Assistant", "Database Restore, API Keys & Smart Cleanup")
    tab_ai, tab_backup = st.tabs(["🤖 AI Real Estate Assistant (Phase 11)", "🛡️ Database Backup, Restore & Settings"])

    # ==========================================
    # TAB 1: AI REAL ESTATE ASSISTANT (STEPS 25, 26, 27)
    # ==========================================
    with tab_ai:
        st.subheader("🤖 AI Real Estate Business Co-Pilot")
        st.caption("Aapke database ke live records ka smart analysis — kisko pehle call karna hai, kaunsi inventory mein kami hai, aur best deal suggestions.")

        props_df = get_all_properties()
        cust_df = get_all_customers()
        reqs_df = get_all_requirements()
        fu_df = get_all_followups()
        visits_df = get_all_site_visits()

        ai_sec1, ai_sec2, ai_sec3 = st.tabs([
            "🔥 Step 27: AI Follow-up Priority List",
            "🔍 Step 25: AI Inventory Audit & Duplicates",
            "💡 Step 26: AI Customer Deal Pitch"
        ])

        # --- Step 27: AI Follow-up Priority ---
        with ai_sec1:
            st.markdown("#### 🎯 Today's AI-Ranked Call Priority List")
            prio_df = compute_followup_priorities(cust_df, reqs_df, fu_df, visits_df)
            if prio_df.empty:
                st.info("Priority ranking ke liye abhi active customers available nahi hain.")
            else:
                st.dataframe(prio_df, use_container_width=True, hide_index=True)

        # --- Step 25: Smart Duplicate Cleaner + Missing Info Audit ---
        with ai_sec2:
            st.markdown("#### 🧹 Smart Duplicate Cleaner (Society + Unit/Flat No. Based)")
            if props_df is None or props_df.empty:
                st.info("Audit karne ke liye abhi inventory mein koi property nahi hai.")
            else:
                dup_df, extra_codes = find_smart_duplicates(props_df)
                _, miss_df = audit_inventory_ai(props_df)

                c1, c2 = st.columns(2)
                c1.metric("Extra / Incomplete Duplicates", len(extra_codes))
                c2.metric("Properties with Missing Info", len(miss_df))

                if not dup_df.empty:
                    st.warning("⚠️ **Same Society + Unit/Flat No. wali Duplicate Entries Mili Hain (Sabse Complete Entry Safe Rakhi Jayegi):**")
                    st.dataframe(dup_df, use_container_width=True, hide_index=True)

                    if extra_codes:
                        st.info(f"💡 System ne **{len(extra_codes)} incomplete / extra duplicate copies** select ki hain. Jin entries mein Price aur details poori hain unhe `✅ Keep` mark kiya gaya hai.")
                        selected_to_del = st.multiselect(
                            "Delete karne ke liye Incomplete/Extra Duplicate IDs verify karein:",
                            options=extra_codes,
                            default=extra_codes
                        )
                        if st.button(f"🗑️ Delete {len(selected_to_del)} Incomplete/Extra Duplicates", type="primary"):
                            deleted = delete_properties_by_codes(selected_to_del)
                            st.success(f"✅ **{deleted} incomplete/extra duplicate entries** delete ho gayi hain aur complete entries surakshit hain!")
                            st.rerun()
                else:
                    st.success("✅ Inventory mein koi duplicate flat/unit nahi mila!")

                st.markdown("---")
                if not miss_df.empty:
                    st.info("📋 **Properties Missing Critical Details (Price / Broker Mobile / Floor):**")
                    st.dataframe(miss_df, use_container_width=True, hide_index=True)
                else:
                    st.success("✅ Sabhi properties ki jankari complete hai!")

        # --- Step 26: AI Customer Deal Pitch ---
        with ai_sec3:
            st.markdown("#### 💡 AI Smart Customer Recommendation & Sales Pitch")
            if reqs_df is None or reqs_df.empty or props_df is None or props_df.empty:
                st.info("Is feature ke liye kam se kam ek Customer Requirement aur ek Property Inventory mein honi chahiye.")
            else:
                open_r = reqs_df[reqs_df["req_status"] == "Open"]
                target_r = open_r if not open_r.empty else reqs_df
                r_opts = [
                    f"{r['req_code']} | {r['customer_name']} — {r['bhk']} {r['property_type']} in {r['preferred_location']} ({r['budget_display']})"
                    for _, r in target_r.iterrows()
                ]
                sel_r = st.selectbox("Select Customer Requirement:", r_opts)
                r_code = sel_r.split(" | ")[0]
                r_row = target_r[target_r["req_code"] == r_code].iloc[0]

                matched = find_matching_properties(r_row, props_df, min_score=40, include_hold=False)
                if matched.empty:
                    st.warning("Is customer ke budget/location ke hisab se abhi exact matching property available nahi hai.")
                else:
                    top_p = matched.iloc[0]
                    st.success(f"🏆 **AI Top Pick:** {top_p['project_name']} ({top_p['location']}) — Match Score: **{top_p['match_score']}%**")

                    pitch = (
                        f"📞 **Call Talking Points for {r_row['customer_name']}:**\n"
                        f"1. **Best Fit:** Unki {r_row['purpose']} requirement ({r_row['purchase_timeline']}) ke liye **{top_p['project_name']}** ({top_p['location']}) sabse upyukt hai ({top_p['match_score']}% match).\n"
                        f"2. **Value & Config:** {top_p['bhk']} ({top_p['size']} {top_p['size_unit']}) ki demand **{top_p['price_display']}** hai, jo unke {r_row['budget_display']} ke budget mein fit baithti hai.\n"
                        f"3. **Next Action:** Unhe aaj hi is unit ki photos bhej kar is weekend site visit ke liye invite karein."
                    )
                    st.info(pitch)

    # ==========================================
    # TAB 2: DATABASE BACKUP, RESTORE & SETTINGS (RULE 3)
    # ==========================================
    with tab_backup:
        st.subheader("🏢 Company Profile")
        st.write(f"**Company Name:** {COMPANY_NAME}")
        st.write(f"**Operating Regions:** {TAGLINE}")
        st.write(f"**Database Location:** `{DB_PATH}`")

        st.markdown("---")
        st.subheader("🛡️ Data Safety — Backup & Restore (Rule 3)")
        st.caption("Apni poori Inventory, Brokers, Customers, Follow-ups aur Site Visits ka safe backup download karein.")

        b_col1, b_col2 = st.columns(2)

        with b_col1:
            st.markdown("#### 1️⃣ Download Full Database Backup")
            if os.path.exists(DB_PATH):
                timestamp = datetime.now().strftime("%Y%m%d_%H%M")
                with open(DB_PATH, "rb") as f:
                    st.download_button(
                        label="⬇️ Download Backup (.db file)",
                        data=f,
                        file_name=f"RK_Vista_CRM_Backup_{timestamp}.db",
                        mime="application/octet-stream",
                        type="primary",
                        use_container_width=True
                    )
            else:
                st.error("Database file nahi mili.")

        with b_col2:
            st.markdown("#### 2️⃣ Restore Database from Backup")
            uploaded_db = st.file_uploader("Upload previously saved .db backup file:", type=["db"])
            if uploaded_db is not None:
                st.warning("⚠️ Restore karne par current database backup file se replace ho jayega (purane data ki ek safety copy `.bak` ban jayegi).")
                if st.button("🔄 Confirm & Restore Database", use_container_width=True):
                    if os.path.exists(DB_PATH):
                        shutil.copy2(DB_PATH, f"{DB_PATH}.bak")
                    with open(DB_PATH, "wb") as f:
                        f.write(uploaded_db.getbuffer())
                    st.success("✅ Database successfully restore ho gaya hai! Page refresh ho raha hai...")
                    st.rerun()

if __name__ == "__main__":
    render()
