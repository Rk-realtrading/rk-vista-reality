from ui_theme import apply_rk_vista_theme
import pandas as pd
import streamlit as st
from database.db import add_property, save_property_media
from services.import_service import (
    is_gemini_configured,
    extract_properties_with_gemini,
    extract_text_from_pdf,
    extract_text_from_image,
    parse_single_property_text,
    parse_bulk_inventory_lines
)

def format_indian_price(rupees: float) -> str:
    if rupees <= 0:
        return "Price on Request"
    if rupees >= 10000000:
        return f"₹{rupees / 10000000:.2f} Cr"
    if rupees >= 100000:
        return f"₹{rupees / 100000:.2f} Lac"
    return f"₹{rupees:,.0f}"

def render():
    apply_rk_vista_theme("Add & Bulk Import Inventory", "Single Entry & Gemini AI JPG/PDF Extractor")
    tab_smart, tab_manual = st.tabs(["⚡ Smart Import (JPG / PDF / WhatsApp Auto-Feed)", "📝 Manual Property Entry"])

    # ==========================================
    # TAB 1: SMART IMPORT (GEMINI VISION + OCR)
    # ==========================================
    with tab_smart:
        ai_badge = "🤖 Gemini Vision AI Active" if is_gemini_configured() else "⚙️ Offline OCR Mode"
        st.subheader(f"⚡ Upload Inventory Image / PDF or Paste Text ({ai_badge})")
        st.caption("Koi bhi JPG, PNG photo ya PDF rate-sheet upload karein—saari properties automatically extract hokar niche table mein aa jayengi.")

        imp_col1, imp_col2 = st.columns(2)
        with imp_col1:
            uploaded_doc = st.file_uploader(
                "Upload Property Sheet (JPG, PNG, PDF):",
                type=["jpg", "jpeg", "png", "pdf"],
                key="smart_imp_file"
            )
        with imp_col2:
            raw_paste = st.text_area(
                "Ya WhatsApp / Excel Text Yahan Paste Karein:",
                height=130,
                placeholder="e.g. Gaur City 2, 3 BHK 1450 sqft, 95 Lac, Greater Noida West..."
            )

        bulk_rows = []
        extracted_text = ""

        if uploaded_doc is not None:
            file_bytes = uploaded_doc.getvalue()
            fname_low = uploaded_doc.name.lower()

            if not fname_low.endswith(".pdf"):
                st.image(uploaded_doc, caption="Uploaded Inventory Image", width=420)

            if is_gemini_configured():
                mime = "application/pdf" if fname_low.endswith(".pdf") else ("image/png" if fname_low.endswith(".png") else "image/jpeg")
                with st.spinner("🤖 Gemini Vision AI poori sheet padh kar properties nikal raha hai..."):
                    ai_rows, ai_err = extract_properties_with_gemini(file_bytes, mime)
                    if ai_rows:
                        bulk_rows = ai_rows
                    elif ai_err:
                        st.warning(f"⚠️ Gemini AI fallback ({ai_err}) — Offline OCR se try kiya ja raha hai...")

            if not bulk_rows:
                if fname_low.endswith(".pdf"):
                    extracted_text = extract_text_from_pdf(file_bytes)
                else:
                    with st.spinner("🔍 OCR se image ka text padha ja raha hai..."):
                        extracted_text, err_msg = extract_text_from_image(uploaded_doc)
                        if err_msg:
                            st.error(f"⚠️ {err_msg}")

        if raw_paste.strip():
            combined_text = (extracted_text + "\n" + raw_paste).strip()
        else:
            combined_text = extracted_text.strip()

        if not bulk_rows and combined_text:
            with st.expander("📄 View Extracted Raw Text", expanded=False):
                st.text_area("Extracted Text:", value=combined_text, height=150)
            bulk_rows = parse_bulk_inventory_lines(combined_text)

        if len(bulk_rows) >= 1:
            st.success(f"🎉 **{len(bulk_rows)} Properties** detect hui hain! Niche table check karke ek click mein sabhi ko Inventory mein save karein:")

            df_bulk = pd.DataFrame(bulk_rows)
            for col_req, default_v in [
                ("project_name", ""), ("location", "Greater Noida West"), ("property_type", "Flat"),
                ("bhk", "3 BHK"), ("size", 0.0), ("size_unit", "Sq. Ft."),
                ("price_display", ""), ("demand_price", 0.0), ("property_status", "Available")
            ]:
                if col_req not in df_bulk.columns:
                    df_bulk[col_req] = default_v

            edited_df = st.data_editor(
                df_bulk[["project_name", "location", "property_type", "bhk", "size", "size_unit", "price_display", "demand_price", "property_status"]],
                num_rows="dynamic",
                use_container_width=True,
                key="bulk_editor"
            )

            b_col1, b_col2 = st.columns(2)
            def_source = b_col1.selectbox("Source Type (Sabhi ke liye):", ["Builder", "Broker", "Direct Owner", "Reference"], key="bulk_src")
            def_brk_name = b_col2.text_input("Builder / Broker / Sender Name (Optional):", key="bulk_bname")

            if st.button(f"💾 Save All {len(edited_df)} Properties to Inventory", type="primary", use_container_width=True):
                saved_codes = []
                for _, row in edited_df.iterrows():
                    if str(row.get("project_name") or "").strip():
                        p_val = float(row.get("demand_price") or 0)
                        p_disp = str(row.get("price_display") or "").strip() or format_indian_price(p_val)
                        code = add_property({
                            "property_type": row.get("property_type") or "Flat",
                            "project_name": str(row.get("project_name")).strip(),
                            "location": str(row.get("location") or "Greater Noida West").strip(),
                            "bhk": str(row.get("bhk") or "3 BHK").strip(),
                            "size": float(row.get("size") or 0),
                            "size_unit": str(row.get("size_unit") or "Sq. Ft.").strip(),
                            "floor_no": "",
                            "total_floors": "",
                            "tower_unit": "",
                            "demand_price": p_val,
                            "price_display": p_disp,
                            "facing": "North-East",
                            "registry_status": "Registry Open",
                            "property_status": str(row.get("property_status") or "Available").strip(),
                            "source_type": def_source,
                            "broker_name": def_brk_name.strip(),
                            "broker_mobile": "",
                            "reference_details": f"Imported from {uploaded_doc.name if uploaded_doc else 'Text'}",
                            "description": ""
                        })
                        saved_codes.append(code)
                st.success(f"✅ **{len(saved_codes)} Properties** successfully Inventory mein save ho gayi hain! ({', '.join(saved_codes[:5])}...)")

    # ==========================================
    # TAB 2: MANUAL PROPERTY ENTRY
    # ==========================================
    with tab_manual:
        st.subheader("📝 Add New Property Manually")
        with st.form("manual_add_prop_form", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            p_type = c1.selectbox("Property Type *", ["Flat", "Villa", "Plot", "Retail Shop", "Office Space", "Studio Apartment", "Penthouse"])
            proj_name = c2.text_input("Project / Society Name *", placeholder="e.g. Gaur City 2 / Godrej Majesty")
            loc = c3.text_input("Location / Sector *", placeholder="e.g. Sector 16C, Greater Noida West")

            c4, c5, c6 = st.columns(3)
            bhk = c4.selectbox("BHK / Configuration", ["3 BHK", "2 BHK", "2 BHK + Study", "3 BHK + Servant", "4 BHK", "4 BHK + Servant", "1 BHK", "N/A (Commercial/Plot)"])
            size = c5.number_input("Area / Size *", min_value=0.0, value=1450.0, step=25.0)
            size_unit = c6.selectbox("Size Unit", ["Sq. Ft.", "Sq. Yards (Gaj)", "Sq. Meters"])

            c7, c8, c9 = st.columns(3)
            floor_no = c7.text_input("Floor No.", placeholder="e.g. 8th")
            total_floors = c8.text_input("Total Floors", placeholder="e.g. 22")
            tower_unit = c9.text_input("Tower / Unit No.", placeholder="e.g. Tower B / 804")

            c10, c11, c12 = st.columns(3)
            price_lakhs = c10.number_input("Demand Price (in Lakhs ₹) *", min_value=0.0, value=95.0, step=1.0)
            facing = c11.selectbox("Facing", ["North-East", "East", "North", "Park Facing", "Road Facing", "West", "South"])
            reg_status = c12.selectbox("Registry / Possession", ["Registry Open", "Ready to Move", "Under Construction", "Transfer Case"])

            c13, c14, c15 = st.columns(3)
            prop_status = c13.selectbox("Availability Status", ["Available", "On Hold", "Under Negotiation", "Sold"])
            source_type = c14.selectbox("Source Type", ["Direct Owner", "Broker", "Builder", "Reference"])
            brk_name = c15.text_input("Broker / Owner Name", placeholder="e.g. Sharma Properties")

            c16, c17 = st.columns(2)
            brk_mob = c16.text_input("Broker / Owner Mobile", placeholder="e.g. 9811XXXXXX")
            ref_det = c17.text_input("Reference / Key Details", placeholder="e.g. Keys with guard")

            desc = st.text_area("Property Highlights / Description", placeholder="e.g. Sun-facing, modular kitchen, covered parking...")

            st.markdown("#### 📎 Upload Photos, Videos, Brochures (Optional)")
            m1, m2, m3 = st.columns(3)
            up_photos = m1.file_uploader("Photos", type=["jpg", "jpeg", "png"], accept_multiple_files=True)
            up_videos = m2.file_uploader("Videos", type=["mp4", "mov"], accept_multiple_files=True)
            up_docs = m3.file_uploader("Brochure / PDF", type=["pdf"], accept_multiple_files=True)

            if st.form_submit_button("💾 Save Property to Inventory", type="primary", use_container_width=True):
                if not proj_name.strip() or not loc.strip():
                    st.error("⚠️ Project Name aur Location zaroor bharein.")
                else:
                    rupees = price_lakhs * 100000
                    p_code = add_property({
                        "property_type": p_type,
                        "project_name": proj_name.strip(),
                        "location": loc.strip(),
                        "bhk": bhk,
                        "size": size,
                        "size_unit": size_unit,
                        "floor_no": floor_no.strip(),
                        "total_floors": total_floors.strip(),
                        "tower_unit": tower_unit.strip(),
                        "demand_price": rupees,
                        "price_display": format_indian_price(rupees),
                        "facing": facing,
                        "registry_status": reg_status,
                        "property_status": prop_status,
                        "source_type": source_type,
                        "broker_name": brk_name.strip(),
                        "broker_mobile": brk_mob.strip(),
                        "reference_details": ref_det.strip(),
                        "description": desc.strip()
                    })
                    save_property_media(p_code, "Photo", up_photos)
                    save_property_media(p_code, "Video", up_videos)
                    save_property_media(p_code, "Brochure", up_docs)
                    st.success(f"✅ Property **{p_code} ({proj_name})** successfully save ho gayi hai!")

if __name__ == "__main__":
    render()
