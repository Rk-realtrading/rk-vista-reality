from ui_theme import apply_rk_vista_theme
import pandas as pd
import streamlit as st
from database.db import (
    get_all_customers,
    get_customer_requirements,
    get_all_sharing_history,
    get_all_followups,
    get_all_site_visits
)

def render():
    apply_rk_vista_theme("Customer 360° Timeline", "Complete Interaction & Visit Audit Log")
    tab_cust, tab_global = st.tabs(["👤 Customer 360° Activity Timeline", "🌐 Global Recent Activity Log"])

    customers_df = get_all_customers()
    sharing_df = get_all_sharing_history()
    followups_df = get_all_followups()
    visits_df = get_all_site_visits()

    # ==========================================
    # TAB 1: CUSTOMER 360° TIMELINE
    # ==========================================
    with tab_cust:
        if customers_df is None or customers_df.empty:
            st.info("📭 Abhi koi customer record nahi hai.")
        else:
            cust_opts = [
                f"{r['customer_code']} | {r['customer_name']} ({r['mobile_number']}) - [{r['lead_status']}]"
                for _, r in customers_df.iterrows()
            ]
            sel_c_opt = st.selectbox("Select Customer to View Complete Journey:", cust_opts)
            sel_c_code = sel_c_opt.split(" | ")[0]
            c_row = customers_df[customers_df["customer_code"] == sel_c_code].iloc[0]

            # Customer Top Summary Card
            with st.container(border=True):
                c1, c2, c3, c4 = st.columns(4)
                c1.write(f"**Customer:** {c_row['customer_name']}")
                c2.write(f"**Mobile:** {c_row['mobile_number']}")
                c3.write(f"**Source:** {c_row['lead_source']}")
                c4.write(f"**Current Status:** `{c_row['lead_status']}`")

            # Build Unified Chronological Events List
            timeline_events = []

            # 1. Lead Created
            timeline_events.append({
                "Timestamp": str(c_row["created_at"]),
                "Stage": "🆕 Lead Received",
                "Details": f"Customer registered via {c_row['lead_source']} ({sel_c_code})"
            })

            # 2. Requirements
            reqs_df = get_customer_requirements(sel_c_code)
            if reqs_df is not None and not reqs_df.empty:
                for _, r in reqs_df.iterrows():
                    timeline_events.append({
                        "Timestamp": str(r["created_at"]),
                        "Stage": "🎯 Requirement Added",
                        "Details": f"[{r['req_code']}] {r['bhk']} {r['property_type']} in {r['preferred_location']} | Budget: {r['budget_display']} ({r['purpose']})"
                    })

            # 3. Properties Shared
            if sharing_df is not None and not sharing_df.empty:
                c_shares = sharing_df[sharing_df["customer_code"] == sel_c_code]
                for _, s in c_shares.iterrows():
                    timeline_events.append({
                        "Timestamp": str(s["shared_at"]),
                        "Stage": "📲 Properties Shared",
                        "Details": f"[{s['share_code']}] Shared {s['property_summary']} via {s['shared_via']}"
                    })

            # 4. Site Visits
            if visits_df is not None and not visits_df.empty:
                c_visits = visits_df[visits_df["customer_code"] == sel_c_code]
                for _, v in c_visits.iterrows():
                    timeline_events.append({
                        "Timestamp": f"{v['visit_date']} {v['visit_time']}",
                        "Stage": f"🚗 Site Visit ({v['visit_status']})",
                        "Details": f"[{v['visit_code']}] {v['project_name']} ({v['property_location']}) | Interest: {v['interest_level']} | Feedback: {v['feedback'] or '-'}"
                    })

            # 5. Follow-ups
            if followups_df is not None and not followups_df.empty:
                c_fus = followups_df[followups_df["customer_code"] == sel_c_code]
                for _, f in c_fus.iterrows():
                    timeline_events.append({
                        "Timestamp": f"{f['due_date']} {f['due_time']}",
                        "Stage": f"⏰ Follow-up ({f['status']})",
                        "Details": f"[{f['followup_code']}] {f['followup_type']} — {f['notes']}"
                    })

            # 6. Manual Call / Interaction Remarks
            if c_row["remarks"]:
                for line in str(c_row["remarks"]).split("\n"):
                    if line.strip():
                        timeline_events.append({
                            "Timestamp": str(c_row["last_contacted"] or ""),
                            "Stage": "📞 Call / CRM Note",
                            "Details": line.strip()
                        })

            st.subheader(f"📜 Complete Activity Timeline ({len(timeline_events)} Events)")
            tl_df = pd.DataFrame(timeline_events)
            st.dataframe(tl_df, use_container_width=True, hide_index=True)

    # ==========================================
    # TAB 2: GLOBAL RECENT ACTIVITY FEED
    # ==========================================
    with tab_global:
        st.subheader("🌐 Latest Business Activities Across All Customers")
        global_events = []

        if sharing_df is not None and not sharing_df.empty:
            for _, s in sharing_df.head(15).iterrows():
                global_events.append({
                    "When": s["shared_at"],
                    "Category": "📲 Property Share",
                    "Customer": s["customer_name"],
                    "Summary": f"Shared {s['property_summary']}"
                })

        if visits_df is not None and not visits_df.empty:
            for _, v in visits_df.head(15).iterrows():
                global_events.append({
                    "When": f"{v['visit_date']} {v['visit_time']}",
                    "Category": f"🚗 Site Visit ({v['visit_status']})",
                    "Customer": v["customer_name"],
                    "Summary": f"{v['project_name']} — {v['interest_level']}"
                })

        if followups_df is not None and not followups_df.empty:
            for _, f in followups_df.head(15).iterrows():
                global_events.append({
                    "When": f"{f['due_date']} {f['due_time']}",
                    "Category": f"⏰ Follow-up ({f['status']})",
                    "Customer": f["customer_name"],
                    "Summary": f"{f['followup_type']}: {f['notes']}"
                })

        if not global_events:
            st.info("Abhi koi activity record nahi hui hai.")
        else:
            st.dataframe(pd.DataFrame(global_events), use_container_width=True, hide_index=True)

if __name__ == "__main__":
    render()
