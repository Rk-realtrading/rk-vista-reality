from ui_theme import apply_rk_vista_theme
import streamlit as st
from database.db import (
    add_broker,
    get_all_brokers,
    update_broker,
    log_broker_contact,
    delete_broker,
    sync_brokers_from_inventory,
    get_all_properties
)

def render():
    apply_rk_vista_theme("Channel Partners & Brokers", "Associate Network & Commission Directory")
    tab_list, tab_add = st.tabs(["🤝 Broker Directory & Inventory", "➕ Add New Broker"])

    # ==========================================
    # TAB 1: BROKER DIRECTORY & BROKER-WISE INVENTORY
    # ==========================================
    with tab_list:
        col_top1, col_top2 = st.columns([3, 1])
        with col_top1:
            search_q = st.text_input("🔍 Search Broker (Name, Company, Mobile, Location)", placeholder="e.g. Sharma, Sector 150, 9811...")
        with col_top2:
            st.write("")
            st.write("")
            if st.button("🔄 Sync Brokers from Inventory", use_container_width=True):
                added_cnt = sync_brokers_from_inventory()
                if added_cnt > 0:
                    st.success(f"✅ {added_cnt} naye brokers Inventory se sync ho gaye!")
                    st.rerun()
                else:
                    st.info("Sabhi inventory brokers pehle se list mein maujood hain.")

        brokers_df = get_all_brokers()
        props_df = get_all_properties()

        if brokers_df.empty:
            st.info("📭 Abhi Broker Database khaali hai. '➕ Add New Broker' tab se broker add karein ya upar 'Sync Brokers' button dabayein.")
            return

        # Calculate property counts per broker (matching by mobile or name)
        total_list, avail_list, sold_list = [], [], []
        for _, b_row in brokers_df.iterrows():
            b_name = str(b_row["broker_name"] or "").strip().lower()
            b_mob = str(b_row["mobile_number"] or "").strip()

            if props_df.empty:
                matched = props_df
            else:
                cond_name = props_df["broker_name"].fillna("").str.strip().str.lower() == b_name if b_name else False
                cond_mob = (props_df["broker_mobile"].fillna("").str.strip() == b_mob) & (b_mob != "")
                matched = props_df[cond_name | cond_mob]

            total_list.append(len(matched))
            avail_list.append(len(matched[matched["property_status"] == "Available"]) if not matched.empty else 0)
            sold_list.append(len(matched[matched["property_status"] == "Sold"]) if not matched.empty else 0)

        brokers_df["Total Props"] = total_list
        brokers_df["Available"] = avail_list
        brokers_df["Sold"] = sold_list

        # Filter search
        filtered_brokers = brokers_df.copy()
        if search_q.strip():
            q = search_q.strip().lower()
            filtered_brokers = filtered_brokers[
                filtered_brokers["broker_name"].str.lower().str.contains(q, na=False) |
                filtered_brokers["company_name"].str.lower().str.contains(q, na=False) |
                filtered_brokers["mobile_number"].str.lower().str.contains(q, na=False) |
                filtered_brokers["location"].str.lower().str.contains(q, na=False)
            ]

        # Summary Metrics
        m1, m2, m3 = st.columns(3)
        m1.metric("Total Registered Brokers", len(brokers_df))
        m2.metric("Total Broker Properties", int(brokers_df["Total Props"].sum()))
        m3.metric("Available Broker Properties", int(brokers_df["Available"].sum()))

        display_cols = [
            "broker_code", "broker_name", "company_name", "mobile_number",
            "location", "Total Props", "Available", "Sold", "last_contacted"
        ]
        st.dataframe(filtered_brokers[display_cols], use_container_width=True, hide_index=True)

        if filtered_brokers.empty:
            return

        st.markdown("---")
        st.subheader("📋 Broker Profile, Inventory & Call Log")

        broker_options = [
            f"{r['broker_code']} | {r['broker_name']} ({r['company_name'] or 'Independent'}) - {r['mobile_number']}"
            for _, r in filtered_brokers.iterrows()
        ]
        sel_b_opt = st.selectbox("Select Broker to Inspect:", broker_options)
        sel_b_code = sel_b_opt.split(" | ")[0]
        b_data = filtered_brokers[filtered_brokers["broker_code"] == sel_b_code].iloc[0]

        btab1, btab2, btab3 = st.tabs(["🏠 Broker's Inventory & Call Log", "✏️ Edit Broker", "🗑️ Delete"])

        with btab1:
            c1, c2, c3 = st.columns(3)
            c1.write(f"**Broker ID:** {b_data['broker_code']}")
            c1.write(f"**Name:** {b_data['broker_name']}")
            c1.write(f"**Company:** {b_data['company_name'] or '-'}")

            c2.write(f"**Mobile:** {b_data['mobile_number'] or '-'}")
            c2.write(f"**WhatsApp:** {b_data['whatsapp_number'] or '-'}")
            wa_num = "".join(filter(str.isdigit, str(b_data["whatsapp_number"] or b_data["mobile_number"] or "")))
            if wa_num:
                if len(wa_num) == 10:
                    wa_num = "91" + wa_num
                c2.markdown(f"[📲 Chat on WhatsApp](https://wa.me/{wa_num})")

            c3.write(f"**Working Area:** {b_data['location'] or '-'}")
            c3.write(f"**Address:** {b_data['address'] or '-'}")
            c3.write(f"**Last Talked:** {b_data['last_contacted'] or '-'}")

            if b_data["remarks"]:
                st.info(f"**Conversation / Remarks History:**\n\n{b_data['remarks']}")

            # Log Call / Interaction
            with st.form(f"call_log_{sel_b_code}", clear_on_submit=True):
                call_note = st.text_input("📞 Log Today's Call / Discussion Note:", placeholder="e.g. Sector 150 3BHK ke liye baat hui, kal photos bhejenge")
                if st.form_submit_button("✅ Update Last Contacted & Save Note"):
                    log_broker_contact(sel_b_code, call_note)
                    st.success("Call log aur date update ho gayi!")
                    st.rerun()

            st.markdown("#### 🏢 Properties Listed by This Broker")
            b_name_clean = str(b_data["broker_name"] or "").strip().lower()
            b_mob_clean = str(b_data["mobile_number"] or "").strip()

            if not props_df.empty:
                c_name = props_df["broker_name"].fillna("").str.strip().str.lower() == b_name_clean if b_name_clean else False
                c_mob = (props_df["broker_mobile"].fillna("").str.strip() == b_mob_clean) & (b_mob_clean != "")
                b_props = props_df[c_name | c_mob]
            else:
                b_props = props_df

            if b_props.empty:
                st.caption("Is broker ke naam se abhi koi property inventory mein link nahi hai.")
            else:
                st.dataframe(
                    b_props[["property_code", "property_type", "project_name", "location", "bhk", "size", "price_display", "property_status"]],
                    use_container_width=True,
                    hide_index=True
                )

        with btab2:
            with st.form(f"edit_broker_{sel_b_code}"):
                e1, e2 = st.columns(2)
                eb_name = e1.text_input("Broker Name *", value=b_data["broker_name"])
                eb_comp = e1.text_input("Company / Agency Name", value=b_data["company_name"] or "")
                eb_loc = e1.text_input("Primary Location / Sectors", value=b_data["location"] or "")

                eb_mob = e2.text_input("Mobile Number *", value=b_data["mobile_number"] or "")
                eb_wa = e2.text_input("WhatsApp Number", value=b_data["whatsapp_number"] or "")
                eb_addr = e2.text_input("Office Address", value=b_data["address"] or "")

                eb_rem = st.text_area("Remarks", value=b_data["remarks"] or "")

                if st.form_submit_button("💾 Save Broker Changes", type="primary"):
                    update_broker(sel_b_code, {
                        "broker_name": eb_name.strip(),
                        "mobile_number": eb_mob.strip(),
                        "whatsapp_number": eb_wa.strip(),
                        "company_name": eb_comp.strip(),
                        "location": eb_loc.strip(),
                        "address": eb_addr.strip(),
                        "remarks": eb_rem.strip()
                    })
                    st.success("✅ Broker details updated!")
                    st.rerun()

        with btab3:
            st.warning(f"⚠️ Kya aap **{b_data['broker_name']} ({sel_b_code})** ko Broker Database se delete karna chahte hain?")
            if st.button("🗑️ Delete Broker", key=f"del_brk_{sel_b_code}", type="primary"):
                delete_broker(sel_b_code)
                st.success("Broker delete kar diya gaya hai.")
                st.rerun()

    # ==========================================
    # TAB 2: ADD NEW BROKER
    # ==========================================
    with tab_add:
        st.subheader("➕ Register New Broker / Channel Partner")
        with st.form("add_broker_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                b_name = st.text_input("Broker Name *", placeholder="e.g. Rajesh Sharma")
                b_mob = st.text_input("Mobile Number *", placeholder="e.g. 9811XXXXXX")
                b_wa = st.text_input("WhatsApp Number (Khali chhodein agar mobile jaisa hi hai)", placeholder="e.g. 9811XXXXXX")
            with c2:
                b_comp = st.text_input("Company / Agency Name", placeholder="e.g. Sharma Associates")
                b_loc = st.text_input("Working Location / Sectors", placeholder="e.g. Noida Expressway / Sector 150")
                b_addr = st.text_input("Office Address", placeholder="e.g. Ocean Complex, Sector 18, Noida")

            b_rem = st.text_area("Remarks / Specialization", placeholder="e.g. Direct kothi aur luxury flats mein deal karte hain")

            if st.form_submit_button("💾 Save Broker", type="primary", use_container_width=True):
                if not b_name.strip() or not b_mob.strip():
                    st.error("⚠️ Broker Name aur Mobile Number zaroor bharein.")
                else:
                    final_wa = b_wa.strip() if b_wa.strip() else b_mob.strip()
                    code = add_broker({
                        "broker_name": b_name.strip(),
                        "mobile_number": b_mob.strip(),
                        "whatsapp_number": final_wa,
                        "company_name": b_comp.strip(),
                        "location": b_loc.strip(),
                        "address": b_addr.strip(),
                        "remarks": b_rem.strip()
                    })
                    st.success(f"✅ Broker **{code} - {b_name}** successfully save ho gaye hain!")

if __name__ == "__main__":
    render()
