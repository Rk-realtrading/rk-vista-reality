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
    gc = _get_gspread_client()
    sh = gc.open_by_url("https://docs.google.com/spreadsheets/d/1OeAOQ3jneANM6XA2urD8RI_iAcuO8xNgtwGvFWcH2b4/edit?gid=0#gid=0")
    conn = get_connection()
    cur = conn.cursor()

    # 1. Customers टेबल के असली कॉलम अपने-आप निकालना
    cur.execute("PRAGMA table_info(customers)")
    cust_headers = [c[1] for c in cur.fetchall()]
    ws_cust = _get_or_create_worksheet(sh, "Customers", cust_headers)

    phone_col = next((c for c in cust_headers if c.lower() in ("phone", "mobile", "phone_number", "contact", "mobile_number")), None)
    name_col = next((c for c in cust_headers if c.lower() in ("name", "customer_name", "full_name", "client_name")), None)

    imported_count = 0
    if phone_col and name_col:
        sheet_customers = ws_cust.get_all_records()
        cur.execute(f"SELECT {phone_col} FROM customers")
        existing_phones = {_clean_indian_phone(row[0]) for row in cur.fetchall() if row[0]}

        for row in sheet_customers:
            name = str(row.get(name_col, row.get("name", ""))).strip()
            phone = _clean_indian_phone(row.get(phone_col, row.get("phone", "")))
            if not name or not phone or phone in existing_phones:
                continue
            insert_cols = [c for c in cust_headers if c.lower() != "id" and c in row and str(row[c]).strip() != ""]
            if not insert_cols:
                continue
            placeholders = ", ".join(["?"] * len(insert_cols))
            col_names = ", ".join(insert_cols)
            values = [phone if c == phone_col else str(row[c]).strip() for c in insert_cols]
            cur.execute(f"INSERT INTO customers ({col_names}) VALUES ({placeholders})", values)
            existing_phones.add(phone)
            imported_count += 1
        conn.commit()

    # 2. CRM Customers -> Google Sheet
    cur.execute("SELECT * FROM customers")
    db_customers = cur.fetchall()
    cust_rows = [cust_headers] + [["" if v is None else str(v) for v in r] for r in db_customers]
    ws_cust.clear()
    ws_cust.update("A1", cust_rows)

    # 3. Properties/Inventory टेबल के असली कॉलम अपने-आप निकालना -> Google Sheet
    cur.execute("PRAGMA table_info(properties)")
    prop_headers = [c[1] for c in cur.fetchall()]
    ws_inv = _get_or_create_worksheet(sh, "Inventory", prop_headers)
    cur.execute("SELECT * FROM properties")
    prop_rows_raw = cur.fetchall()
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