from ui_theme import apply_rk_vista_theme
import os
import streamlit as st
from database.db import (
    get_all_properties,
    get_property_media,
    save_property_media,
    update_property_status,
    update_property_details,
    delete_property
)
from pages.add_inventory import format_indian_price

def render():
    apply_rk_vista_theme("Property Inventory Vault", "Filter, Smart Duplicate Cleaner & Client Sharing")
    df = get_all_properties()

    if df.empty:
        st.info("📭 Abhi Inventory mein koi property nahi hai. '3. Add Inventory' mein jakar pehli property add karein.")
        return

    # --- Summary Metrics ---
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Inventory", len(df))
    m2.metric("Available", len(df[df["property_status"] == "Available"]))
    m3.metric("On Hold / Negotiation", len(df[df["property_status"].isin(["On Hold", "Under Negotiation"])]))
    m4.metric("Sold", len(df[df["property_status"] == "Sold"]))

    st.markdown("---")

    # --- Filters Section ---
    with st.expander("🔍 Search & Filter Properties", expanded=True):
        f1, f2, f3, f4 = st.columns(4)
        with f1:
            search_text = st.text_input("Search Project / Location / ID", placeholder="e.g. Sector 150, Godrej, RKV-0001")
        with f2:
            type_options = ["All"] + sorted(df["property_type"].dropna().unique().tolist())
            sel_type = st.selectbox("Property Type", type_options)
        with f3:
            bhk_options = ["All"] + sorted(df["bhk"].dropna().unique().tolist())
            sel_bhk = st.selectbox("BHK / Config", bhk_options)
        with f4:
            status_options = ["All"] + sorted(df["property_status"].dropna().unique().tolist())
            sel_status = st.selectbox("Availability Status", status_options)

        f5, f6, f7 = st.columns(3)
        with f5:
            source_options = ["All"] + sorted(df["source_type"].dropna().unique().tolist())
            sel_source = st.selectbox("Source Type", source_options)
        with f6:
            max_budget_lakhs = st.number_input("Max Budget (in Lakhs ₹, 0 = No Limit)", min_value=0.0, step=10.0)
        with f7:
            min_size = st.number_input("Min Size (0 = No Limit)", min_value=0.0, step=50.0)

    # Apply Filters
    filtered_df = df.copy()
    if search_text.strip():
        q = search_text.strip().lower()
        filtered_df = filtered_df[
            filtered_df["property_code"].str.lower().str.contains(q, na=False) |
            filtered_df["project_name"].str.lower().str.contains(q, na=False) |
            filtered_df["location"].str.lower().str.contains(q, na=False) |
            filtered_df["broker_name"].str.lower().str.contains(q, na=False)
        ]
    if sel_type != "All":
        filtered_df = filtered_df[filtered_df["property_type"] == sel_type]
    if sel_bhk != "All":
        filtered_df = filtered_df[filtered_df["bhk"] == sel_bhk]
    if sel_status != "All":
        filtered_df = filtered_df[filtered_df["property_status"] == sel_status]
    if sel_source != "All":
        filtered_df = filtered_df[filtered_df["source_type"] == sel_source]
    if max_budget_lakhs > 0:
        filtered_df = filtered_df[filtered_df["demand_price"] <= (max_budget_lakhs * 100000)]
    if min_size > 0:
        filtered_df = filtered_df[filtered_df["size"] >= min_size]

    st.subheader(f"📋 Matching Properties ({len(filtered_df)})")

    if filtered_df.empty:
        st.warning("Is filter ke hisab se koi property nahi mili.")
        return

    # Display Clean Table
    display_cols = [
        "property_code", "property_type", "project_name", "location",
        "bhk", "size", "size_unit", "price_display", "floor_no",
        "facing", "property_status", "source_type", "broker_name"
    ]
    st.dataframe(filtered_df[display_cols], use_container_width=True, hide_index=True)

    st.markdown("---")

    # --- Property Details, Media Gallery, Edit & Status Management ---
    st.subheader("🛠️ Inspect, Media Gallery, Edit or Change Status")
    prop_options = [
        f"{row['property_code']} | {row['project_name']} ({row['location']}) - {row['price_display']}"
        for _, row in filtered_df.iterrows()
    ]
    selected_option = st.selectbox("Select Property to Manage:", prop_options)
    selected_code = selected_option.split(" | ")[0]
    prop_row = filtered_df[filtered_df["property_code"] == selected_code].iloc[0]

    tab1, tab2, tab3, tab4 = st.tabs(["📄 Full Details & Quick Status", "🖼️ Media Gallery & Upload", "✏️ Edit Property", "🗑️ Delete"])

    with tab1:
        c1, c2, c3 = st.columns(3)
        c1.write(f"**Property ID:** {prop_row['property_code']}")
        c1.write(f"**Type:** {prop_row['property_type']} ({prop_row['bhk']})")
        c1.write(f"**Project:** {prop_row['project_name']}")
        c1.write(f"**Location:** {prop_row['location']}")

        c2.write(f"**Size:** {prop_row['size']} {prop_row['size_unit']}")
        c2.write(f"**Demand:** {prop_row['price_display']}")
        c2.write(f"**Tower/Unit:** {prop_row['tower_unit'] or '-'}")
        c2.write(f"**Floor:** {prop_row['floor_no'] or '-'} / {prop_row['total_floors'] or '-'}")

        c3.write(f"**Facing:** {prop_row['facing']}")
        c3.write(f"**Registry:** {prop_row['registry_status']}")
        c3.write(f"**Source:** {prop_row['source_type']}")
        c3.write(f"**Broker/Owner:** {prop_row['broker_name'] or '-'} ({prop_row['broker_mobile'] or '-'})")

        if prop_row["description"]:
            st.info(f"**Remarks:** {prop_row['description']}")

        st.markdown("#### ⚡ Quick Status Change")
        q_col1, q_col2 = st.columns([2, 1])
        statuses = ["Available", "On Hold", "Sold", "Under Negotiation", "Archived"]
        curr_idx = statuses.index(prop_row["property_status"]) if prop_row["property_status"] in statuses else 0
        new_stat = q_col1.selectbox("Update Status:", statuses, index=curr_idx, key=f"stat_{selected_code}")
        if q_col2.button("Update Status", key=f"btn_stat_{selected_code}"):
            update_property_status(selected_code, new_stat)
            st.success(f"Status updated to **{new_stat}**!")
            st.rerun()

    with tab2:
        media_df = get_property_media(selected_code)
        if media_df.empty:
            st.info("Is property ke saath abhi koi photo, video ya brochure attach nahi hai.")
        else:
            photos_df = media_df[media_df["media_type"] == "Photo"]
            if not photos_df.empty:
                st.markdown("#### 📸 Photos")
                p_cols = st.columns(3)
                for idx, (_, m_row) in enumerate(photos_df.iterrows()):
                    if os.path.exists(m_row["file_path"]):
                        p_cols[idx % 3].image(m_row["file_path"], caption=m_row["file_name"], use_container_width=True)

            videos_df = media_df[media_df["media_type"] == "Video"]
            if not videos_df.empty:
                st.markdown("#### 🎥 Videos")
                for _, m_row in videos_df.iterrows():
                    if os.path.exists(m_row["file_path"]):
                        st.video(m_row["file_path"])

            docs_df = media_df[media_df["media_type"].isin(["Brochure", "Document"])]
            if not docs_df.empty:
                st.markdown("#### 📕 Brochures & Documents")
                for _, m_row in docs_df.iterrows():
                    if os.path.exists(m_row["file_path"]):
                        with open(m_row["file_path"], "rb") as f:
                            st.download_button(
                                label=f"⬇️ Download {m_row['media_type']}: {m_row['file_name']}",
                                data=f,
                                file_name=m_row["file_name"],
                                key=f"dl_{m_row['id']}"
                            )

        st.markdown("---")
        st.markdown("#### ➕ Add More Media to This Property")
        with st.form(f"add_more_media_{selected_code}", clear_on_submit=True):
            up_photos = st.file_uploader("Add Photos", type=["jpg", "jpeg", "png", "webp"], accept_multiple_files=True)
            up_videos = st.file_uploader("Add Videos", type=["mp4", "mov", "avi"], accept_multiple_files=True)
            up_brochures = st.file_uploader("Add Brochures (PDF)", type=["pdf"], accept_multiple_files=True)
            up_docs = st.file_uploader("Add Other Docs", type=["pdf", "xlsx", "xls", "docx"], accept_multiple_files=True)
            if st.form_submit_button("Upload Media"):
                cnt = (
                    save_property_media(selected_code, "Photo", up_photos) +
                    save_property_media(selected_code, "Video", up_videos) +
                    save_property_media(selected_code, "Brochure", up_brochures) +
                    save_property_media(selected_code, "Document", up_docs)
                )
                if cnt > 0:
                    st.success(f"✅ {cnt} files uploaded!")
                    st.rerun()

    with tab3:
        with st.form(f"edit_form_{selected_code}"):
            e1, e2, e3 = st.columns(3)
            with e1:
                e_project = st.text_input("Project Name", value=prop_row["project_name"])
                e_location = st.text_input("Location", value=prop_row["location"])
                e_type = st.text_input("Property Type", value=prop_row["property_type"])
            with e2:
                e_bhk = st.text_input("BHK", value=prop_row["bhk"])
                e_size = st.number_input("Size", value=float(prop_row["size"]), step=10.0)
                e_unit = st.text_input("Size Unit", value=prop_row["size_unit"])
            with e3:
                e_lakhs = st.number_input("Demand (in Lakhs ₹)", value=float(prop_row["demand_price"]) / 100000.0, step=1.0)
                e_status = st.text_input("Status", value=prop_row["property_status"])
                e_registry = st.text_input("Registry Status", value=prop_row["registry_status"])

            e4, e5, e6, e7 = st.columns(4)
            e_tower = e4.text_input("Tower/Unit", value=prop_row["tower_unit"] or "")
            e_floor = e5.text_input("Floor", value=prop_row["floor_no"] or "")
            e_tfloors = e6.text_input("Total Floors", value=prop_row["total_floors"] or "")
            e_facing = e7.text_input("Facing", value=prop_row["facing"] or "")

            e8, e9, e10 = st.columns(3)
            e_source = e8.text_input("Source", value=prop_row["source_type"] or "")
            e_bname = e9.text_input("Broker/Owner Name", value=prop_row["broker_name"] or "")
            e_bmobile = e10.text_input("Mobile", value=prop_row["broker_mobile"] or "")

            e_ref = st.text_input("Reference", value=prop_row["reference_details"] or "")
            e_desc = st.text_area("Description", value=prop_row["description"] or "")

            if st.form_submit_button("💾 Update Property Details", type="primary"):
                new_rupees = e_lakhs * 100000
                update_property_details(selected_code, {
                    "property_type": e_type, "project_name": e_project, "location": e_location,
                    "bhk": e_bhk, "size": e_size, "size_unit": e_unit,
                    "floor_no": e_floor, "total_floors": e_tfloors, "tower_unit": e_tower,
                    "demand_price": new_rupees, "price_display": format_indian_price(new_rupees),
                    "facing": e_facing, "registry_status": e_registry, "property_status": e_status,
                    "source_type": e_source, "broker_name": e_bname, "broker_mobile": e_bmobile,
                    "reference_details": e_ref, "description": e_desc
                })
                st.success("✅ Property details updated!")
                st.rerun()

    with tab4:
        st.warning(f"⚠️ Kya aap waqai **{selected_code} ({prop_row['project_name']})** aur uski saari photos/videos permanently delete karna chahte hain?")
        if st.button("🗑️ Yes, Permanently Delete Property", key=f"del_{selected_code}", type="primary"):
            delete_property(selected_code)
            st.success(f"Property {selected_code} delete kar di gayi hai.")
            st.rerun()

if __name__ == "__main__":
    render()
