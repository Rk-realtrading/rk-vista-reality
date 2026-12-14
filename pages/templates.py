from ui_theme import apply_rk_vista_theme
from urllib.parse import quote
import streamlit as st
from database.db import (
    get_all_templates,
    add_template,
    update_template,
    delete_template,
    get_all_customers,
    get_customer_requirements,
    get_all_properties,
    log_customer_contact
)
from config import COMPANY_NAME

def build_wa_link(phone_raw: str, message: str) -> str:
    digits = "".join(filter(str.isdigit, str(phone_raw or "")))
    if len(digits) == 10:
        digits = "91" + digits
    return f"https://wa.me/{digits}?text={quote(message)}"

def render():
    apply_rk_vista_theme("WhatsApp & Message Templates", "Ready-to-Use Client Communication Scripts")
    tab_use, tab_manage = st.tabs(["⚡ Quick Auto-Fill & Send Template", "📝 Manage & Create Templates"])

    templates_df = get_all_templates()

    # ==========================================
    # TAB 1: LEVEL 2 AUTOMATION — AUTO-FILL & SEND
    # ==========================================
    with tab_use:
        st.subheader("⚡ Smart Template Auto-Fill (Level 2 Automation)")
        st.caption("Customer aur Property select karein—template mein saare placeholders apne aap fill ho jayenge.")

        if templates_df is None or templates_df.empty:
            st.warning("Abhi koi template maujood nahi hai. 'Manage & Create Templates' tab se naya template banayein.")
        else:
            customers_df = get_all_customers()
            props_df = get_all_properties()

            c1, c2, c3 = st.columns(3)

            # 1. Select Template
            tpl_options = [f"{r['template_code']} | {r['template_name']} [{r['category']}]" for _, r in templates_df.iterrows()]
            sel_tpl_opt = c1.selectbox("1️⃣ Select Message Template:", tpl_options)
            sel_tpl_code = sel_tpl_opt.split(" | ")[0]
            tpl_row = templates_df[templates_df["template_code"] == sel_tpl_code].iloc[0]

            # 2. Select Customer
            cust_name = "Valued Customer"
            cust_mobile = ""
            sel_cust_code = None
            cust_loc = "Noida / Greater Noida"
            cust_bhk = "3 BHK"

            if customers_df is not None and not customers_df.empty:
                cust_opts = [f"{r['customer_code']} | {r['customer_name']} ({r['mobile_number']})" for _, r in customers_df.iterrows()]
                sel_c_opt = c2.selectbox("2️⃣ Select Customer:", cust_opts)
                sel_cust_code = sel_c_opt.split(" | ")[0]
                c_row = customers_df[customers_df["customer_code"] == sel_cust_code].iloc[0]
                cust_name = c_row["customer_name"]
                cust_mobile = c_row["whatsapp_number"] or c_row["mobile_number"]

                reqs = get_customer_requirements(sel_cust_code)
                if not reqs.empty:
                    cust_loc = reqs.iloc[0]["preferred_location"] or cust_loc
                    cust_bhk = reqs.iloc[0]["bhk"] or cust_bhk
            else:
                c2.info("Koi customer nahi hai (Default name use hoga)")

            # 3. Select Property (Optional context)
            proj_name = "Premium Project"
            prop_loc = cust_loc
            prop_bhk = cust_bhk
            prop_size = "1500 Sq. Ft."
            prop_price = "On Request"

            if props_df is not None and not props_df.empty:
                prop_opts = ["None (General Message)"] + [
                    f"{r['property_code']} | {r['project_name']} ({r['location']}) - {r['price_display']}"
                    for _, r in props_df.iterrows()
                ]
                sel_p_opt = c3.selectbox("3️⃣ Select Property (Optional):", prop_opts)
                if sel_p_opt != "None (General Message)":
                    p_code = sel_p_opt.split(" | ")[0]
                    p_row = props_df[props_df["property_code"] == p_code].iloc[0]
                    proj_name = p_row["project_name"]
                    prop_loc = p_row["location"]
                    prop_bhk = p_row["bhk"]
                    prop_size = f"{p_row['size']} {p_row['size_unit']}"
                    prop_price = p_row["price_display"]
            else:
                c3.info("Koi property nahi hai")

            # Auto-replace placeholders
            filled_text = tpl_row["body_text"]
            replacements = {
                "{Customer_Name}": str(cust_name),
                "{Project_Name}": str(proj_name),
                "{Location}": str(prop_loc),
                "{BHK}": str(prop_bhk),
                "{Size}": str(prop_size),
                "{Price}": str(prop_price),
                "{Company_Name}": str(COMPANY_NAME)
            }
            for k, v in replacements.items():
                filled_text = filled_text.replace(k, v)

            st.markdown("---")
            final_msg = st.text_area("✉️ Prepared Message Preview (Edit kar sakte hain):", value=filled_text, height=220)

            b1, b2 = st.columns(2)
            with b1:
                if sel_cust_code and st.button("📝 Log Template Sent in Customer History", use_container_width=True):
                    log_customer_contact(sel_cust_code, f"Sent WhatsApp template '{tpl_row['template_name']}' ({sel_tpl_code}).")
                    st.success(f"✅ Customer {cust_name} ki history mein log save ho gaya hai!")

            with b2:
                if cust_mobile:
                    wa_url = build_wa_link(cust_mobile, final_msg)
                    st.link_button(f"📲 Open WhatsApp ({cust_name}) & Send ↗", url=wa_url, use_container_width=True)
                else:
                    st.caption("WhatsApp link ke liye Customer select karein.")

    # ==========================================
    # TAB 2: MANAGE & CREATE TEMPLATES
    # ==========================================
    with tab_manage:
        st.subheader("📚 All Saved Message Templates")
        st.info("Supported Placeholders: `{Customer_Name}`, `{Project_Name}`, `{Location}`, `{BHK}`, `{Size}`, `{Price}`, `{Company_Name}`")

        if templates_df is not None and not templates_df.empty:
            st.dataframe(templates_df[["template_code", "template_name", "category", "body_text"]], use_container_width=True, hide_index=True)

            st.markdown("#### ✏️ Edit or Delete Existing Template")
            edit_opts = [f"{r['template_code']} | {r['template_name']}" for _, r in templates_df.iterrows()]
            sel_edit = st.selectbox("Select Template to Edit:", edit_opts)
            e_code = sel_edit.split(" | ")[0]
            e_row = templates_df[templates_df["template_code"] == e_code].iloc[0]

            with st.form(f"edit_tpl_{e_code}"):
                ec1, ec2 = st.columns(2)
                en_name = ec1.text_input("Template Name", value=e_row["template_name"])
                en_cat = ec2.text_input("Category", value=e_row["category"])
                en_body = st.text_area("Message Body", value=e_row["body_text"], height=160)
                if st.form_submit_button("💾 Update Template", type="primary"):
                    update_template(e_code, en_name.strip(), en_cat.strip(), en_body.strip())
                    st.success("✅ Template updated!")
                    st.rerun()

            if st.button("🗑️ Delete Selected Template", key=f"del_tpl_{e_code}"):
                delete_template(e_code)
                st.success("Template deleted!")
                st.rerun()

        st.markdown("---")
        st.subheader("➕ Create New Custom Template")
        with st.form("create_tpl_form", clear_on_submit=True):
            nc1, nc2 = st.columns(2)
            new_t_name = nc1.text_input("Template Title *", placeholder="e.g. Festive Offer / New Launch Alert")
            new_t_cat = nc2.selectbox("Category", ["Onboarding", "Inventory", "Follow-up", "Site Visit", "Closing", "Nurturing", "Offer / Launch"])
            new_t_body = st.text_area(
                "Template Message *",
                placeholder="Hello *{Customer_Name}* ji,\n\n{Location} mein ek naya launch aaya hai...",
                height=150
            )
            if st.form_submit_button("💾 Save New Template", type="primary", use_container_width=True):
                if not new_t_name.strip() or not new_t_body.strip():
                    st.error("⚠️ Template Title aur Message Body dono zaroor bharein.")
                else:
                    code = add_template(new_t_name.strip(), new_t_cat, new_t_body.strip())
                    st.success(f"✅ Naya template **{code} - {new_t_name}** save ho gaya hai!")
                    st.rerun()

if __name__ == "__main__":
    render()
