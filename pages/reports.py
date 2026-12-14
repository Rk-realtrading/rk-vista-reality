from ui_theme import apply_rk_vista_theme
from datetime import datetime
import pandas as pd
import streamlit as st
from database.db import (
    get_all_properties,
    get_all_brokers,
    get_all_customers,
    get_all_followups,
    get_all_site_visits,
    get_all_sharing_history
)

def render():
    apply_rk_vista_theme("Business & Inventory Analytics", "Sector-wise Stock & Lead Conversion Charts")
    props_df = get_all_properties()
    brokers_df = get_all_brokers()
    cust_df = get_all_customers()
    fu_df = get_all_followups()
    visits_df = get_all_site_visits()
    share_df = get_all_sharing_history()

    tab_inv, tab_cust, tab_ops = st.tabs(["🏢 Inventory Reports", "👥 Customer & Lead Reports", "⏰ Follow-up & Site Visit Reports"])

    # ==========================================
    # TAB 1: INVENTORY REPORTS
    # ==========================================
    with tab_inv:
        st.subheader("🏢 Property Inventory Analytics")
        if props_df is None or props_df.empty:
            st.info("Inventory report ke liye abhi data available nahi hai.")
        else:
            total_p = len(props_df)
            avail_p = len(props_df[props_df["property_status"] == "Available"])
            sold_p = len(props_df[props_df["property_status"] == "Sold"])
            hold_p = len(props_df[props_df["property_status"].isin(["On Hold", "Under Negotiation"])])

            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Total Properties", total_p)
            c2.metric("Available", avail_p)
            c3.metric("Sold", sold_p)
            c4.metric("On Hold / Negotiation", hold_p)

            st.markdown("---")
            col_l, col_r = st.columns(2)

            with col_l:
                st.markdown("#### 📍 Location-wise Inventory")
                loc_summary = (
                    props_df.groupby("location")
                    .agg(
                        Total=("property_code", "count"),
                        Available=("property_status", lambda x: (x == "Available").sum()),
                        Sold=("property_status", lambda x: (x == "Sold").sum())
                    )
                    .reset_index()
                    .sort_values(by="Total", ascending=False)
                )
                st.dataframe(loc_summary, use_container_width=True, hide_index=True)

            with col_r:
                st.markdown("#### 🏗️ Property Type Breakdown")
                type_summary = (
                    props_df.groupby("property_type")
                    .agg(
                        Total=("property_code", "count"),
                        Available=("property_status", lambda x: (x == "Available").sum())
                    )
                    .reset_index()
                    .sort_values(by="Total", ascending=False)
                )
                st.dataframe(type_summary, use_container_width=True, hide_index=True)

            st.markdown("#### 🤝 Broker-wise Inventory Contribution")
            broker_props = props_df[props_df["broker_name"].fillna("").str.strip() != ""]
            if broker_props.empty:
                st.caption("Abhi kisi property mein broker ka naam darj nahi hai.")
            else:
                brk_summary = (
                    broker_props.groupby("broker_name")
                    .agg(
                        Total_Listed=("property_code", "count"),
                        Available=("property_status", lambda x: (x == "Available").sum()),
                        Sold=("property_status", lambda x: (x == "Sold").sum())
                    )
                    .reset_index()
                    .sort_values(by="Total_Listed", ascending=False)
                )
                st.dataframe(brk_summary, use_container_width=True, hide_index=True)

            csv_inv = props_df.to_csv(index=False).encode("utf-8")
            st.download_button("⬇️ Download Complete Inventory Report (CSV)", data=csv_inv, file_name="RK_Vista_Inventory_Report.csv", mime="text/csv")

    # ==========================================
    # TAB 2: CUSTOMER & LEAD REPORTS
    # ==========================================
    with tab_cust:
        st.subheader("👥 Customer & Lead Conversion Report")
        if cust_df is None or cust_df.empty:
            st.info("Customer report ke liye abhi data available nahi hai.")
        else:
            c1, c2, c3, c4, c5 = st.columns(5)
            c1.metric("Total Leads", len(cust_df))
            c2.metric("New Leads", len(cust_df[cust_df["lead_status"] == "New Lead"]))
            c3.metric("Active / Visit", len(cust_df[cust_df["lead_status"].isin(["Active", "Site Visit Scheduled", "Site Visit Done", "Negotiation"])]))
            c4.metric("Converted", len(cust_df[cust_df["lead_status"] == "Converted"]))
            c5.metric("Dropped", len(cust_df[cust_df["lead_status"] == "Dropped"]))

            st.markdown("---")
            col_s1, col_s2 = st.columns(2)
            with col_s1:
                st.markdown("#### 📊 Lead Status Distribution")
                stat_df = cust_df["lead_status"].value_counts().reset_index()
                stat_df.columns = ["Lead Status", "Count"]
                st.dataframe(stat_df, use_container_width=True, hide_index=True)

            with col_s2:
                st.markdown("#### 📣 Lead Source Performance")
                src_df = cust_df["lead_source"].value_counts().reset_index()
                src_df.columns = ["Lead Source", "Leads Count"]
                st.dataframe(src_df, use_container_width=True, hide_index=True)

            csv_cust = cust_df.to_csv(index=False).encode("utf-8")
            st.download_button("⬇️ Download Customer Leads Report (CSV)", data=csv_cust, file_name="RK_Vista_Customers_Report.csv", mime="text/csv")

    # ==========================================
    # TAB 3: FOLLOW-UP & SITE VISIT REPORTS
    # ==========================================
    with tab_ops:
        st.subheader("⏰ Follow-up & Site Visit Performance")
        today_str = datetime.now().strftime("%Y-%m-%d")

        if fu_df is not None and not fu_df.empty:
            pend = fu_df[fu_df["status"] == "Pending"]
            due_t = len(pend[pend["due_date"] == today_str])
            over_d = len(pend[pend["due_date"] < today_str])
            up_c = len(pend[pend["due_date"] > today_str])
            comp_c = len(fu_df[fu_df["status"] == "Completed"])

            f1, f2, f3, f4 = st.columns(4)
            f1.metric("Today's Follow-ups", due_t)
            f2.metric("Overdue Follow-ups", over_d)
            f3.metric("Upcoming Pending", up_c)
            f4.metric("Completed Follow-ups", comp_c)
        else:
            st.caption("Abhi koi follow-up data nahi hai.")

        st.markdown("---")
        st.markdown("#### 🚗 Site Visits & Sharing Summary")
        v1, v2, v3 = st.columns(3)
        v1.metric("Total Site Visits", len(visits_df) if visits_df is not None else 0)
        v2.metric("Completed Site Visits", len(visits_df[visits_df["visit_status"] == "Visit Completed"]) if visits_df is not None and not visits_df.empty else 0)
        v3.metric("Total Property Shares Sent", len(share_df) if share_df is not None else 0)

if __name__ == "__main__":
    render()
