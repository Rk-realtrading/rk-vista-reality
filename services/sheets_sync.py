import json
import re
import gspread
import streamlit as st
from database.db import get_connection


def _get_gspread_client():
    raw_json = st.secrets.get("GOOGLE_SERVICE_ACCOUNT_JSON", "")
    if not raw_json:
        raise ValueError("GOOGLE_SERVICE_ACCOUNT_JSON secrets mein nahi mila.")
    creds_dict = json.loads(raw_json) if isinstance(raw_json, str) else dict(raw_json)
    return gspread.service_account_from_dict(creds_dict)


def _clean_indian_phone(phone_raw):
    digits = re.sub(r"\D", "", str(phone_raw or ""))
    if len(digits) == 10 and digits[0] in "6789":
        return "91" + digits
    if len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
        return digits
    if len(digits) == 11 and digits.startswith("0") and digits[1] in "6789":
        return "91" + digits[1:]
    return digits


def _get_or_create_worksheet(spreadsheet, title, headers):
    try:
        ws = spreadsheet.worksheet(title)
    except gspread.WorksheetNotFound:
        ws = spreadsheet.add_worksheet(title=title, rows=1000, cols=len(headers) + 2)
        ws.append_row(headers)
    return ws


def run_two_way_sync():
    sheet_url = st.secrets.get("GOOGLE_SHEET_URL", "")
    if not sheet_url:
        return {"status": "error", "message": "GOOGLE_SHEET_URL secrets mein set nahi hai."}

    gc = _get_gspread_client()
    sh = gc.open_by_url("https://docs.google.com/spreadsheets/d/1OeAOQ3jneANM6XA2urD8RI_iAcuO8xNgtwGvFWcH2b4/edit?gid=0#gid=0")
    conn = get_connection()
    cur = conn.cursor()

    # 1. Sheet -> CRM (Naye Customers / Leads ko CRM mein lana)
    cust_headers = ["id", "name", "phone", "email", "customer_type", "budget", "preferred_location", "notes", "source"]
    ws_cust = _get_or_create_worksheet(sh, "Customers", cust_headers)
    sheet_customers = ws_cust.get_all_records()

    cur.execute("PRAGMA table_info(customers)")
    cols = [c[1] for c in cur.fetchall()]
    phone_col = next((c for c in cols if c.lower() in ("phone", "mobile", "phone_number", "contact", "mobile_number")), None)
    if not phone_col:
        return {"status": "error", "message": f"customers table columns: {cols}"}
    cur.execute(f"SELECT {phone_col} FROM customers")
    existing_phones = {_clean_indian_phone(row[0]) for row in cur.fetchall() if row[0]}

    imported_count = 0
    for row in sheet_customers:
        name = str(row.get("name", "")).strip()
        phone = _clean_indian_phone(row.get("phone", ""))
        if not name or not phone or phone in existing_phones:
            continue
        cur.execute(
            """
            INSERT INTO customers (name, phone, email, customer_type, budget, preferred_location, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                phone,
                str(row.get("email", "")).strip(),
                str(row.get("customer_type", "Buyer")).strip() or "Buyer",
                str(row.get("budget", "")).strip(),
                str(row.get("preferred_location", "")).strip(),
                str(row.get("notes", "Synced from Google Sheet")).strip(),
            ),
        )
        existing_phones.add(phone)
        imported_count += 1
    conn.commit()

    # 2. CRM -> Sheet (Customers update karna)
    cur.execute("SELECT id, name, phone, email, customer_type, budget, preferred_location, notes FROM customers ORDER BY id DESC")
    db_customers = cur.fetchall()
    cust_rows = [cust_headers]
    for r in db_customers:
        cust_rows.append([
            r[0],
            r[1] or "",
            _clean_indian_phone(r[2]),
            r[3] or "",
            r[4] or "",
            r[5] or "",
            r[6] or "",
            r[7] or "",
            "CRM",
        ])
    ws_cust.clear()
    ws_cust.update("A1", cust_rows)

    # 3. CRM -> Sheet (Inventory / Properties update karna)
    cur.execute("SELECT * FROM properties ORDER BY id DESC")
    prop_rows_raw = cur.fetchall()
    prop_headers = [d[0] for d in cur.description] if cur.description else ["id", "title", "location", "price", "status"]
    ws_inv = _get_or_create_worksheet(sh, "Inventory", prop_headers)
    inv_rows = [prop_headers] + [["" if v is None else str(v) for v in r] for r in prop_rows_raw]
    ws_inv.clear()
    ws_inv.update("A1", inv_rows)

    conn.close()
    return {
        "status": "ok",
        "imported_leads": imported_count,
        "total_customers": len(db_customers),
        "total_properties": len(prop_rows_raw),
    }