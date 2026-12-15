import os
import sqlite3
import streamlit as st
try:
    import libsql_client
except ImportError:
    libsql_client = None

class _TursoCursor:
    def __init__(self, client):
        self._client = client
        self._rows = []
        self.lastrowid = None
        self.rowcount = -1
        self.description = None

    def execute(self, sql, params=None):
        p = list(params) if params is not None else []
        rs = self._client.execute(sql, p)
        self._rows = [tuple(r) for r in rs.rows]
        self.lastrowid = rs.last_insert_rowid
        self.rowcount = rs.rows_affected
        cols = getattr(rs, "columns", None)
        if cols:
            self.description = [(c, None, None, None, None, None, None) for c in cols]
        else:
            self.description = None
        return self

    def executemany(self, sql, seq_of_params):
        stmts = [libsql_client.Statement(sql, list(p)) for p in seq_of_params]
        if stmts:
            self._client.batch(stmts)
        return self

    def fetchall(self):
        return self._rows

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def close(self):
        pass

class _TursoConnection:
    def __init__(self, url, token):
        clean_url = url.replace("libsql://", "https://")
        self._client = libsql_client.create_client_sync(url=clean_url, auth_token=token)
        self.row_factory = None

    def cursor(self):
        return _TursoCursor(self._client)

    def execute(self, sql, params=None):
        return self.cursor().execute(sql, params)

    def executemany(self, sql, seq_of_params):
        return self.cursor().executemany(sql, seq_of_params)

    def commit(self):
        pass

    def close(self):
        self._client.close()

def _get_turso_conn(fallback_path):
    url = st.secrets.get("TURSO_DATABASE_URL") if hasattr(st, "secrets") else os.getenv("TURSO_DATABASE_URL")
    token = st.secrets.get("TURSO_AUTH_TOKEN") if hasattr(st, "secrets") else os.getenv("TURSO_AUTH_TOKEN")
    if url and token and libsql_client is not None:
        return _TursoConnection(url, token)
    return sqlite3.connect(fallback_path, check_same_thread=False)

import sqlite3
import os
import shutil
from datetime import datetime
import pandas as pd
from config import DB_PATH, COMPANY_NAME

def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = _get_turso_conn(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Properties Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS properties (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            property_code TEXT UNIQUE,
            property_type TEXT,
            project_name TEXT,
            location TEXT,
            bhk TEXT,
            size REAL,
            size_unit TEXT,
            floor_no TEXT,
            total_floors TEXT,
            tower_unit TEXT,
            demand_price REAL,
            price_display TEXT,
            facing TEXT,
            registry_status TEXT,
            property_status TEXT,
            source_type TEXT,
            broker_name TEXT,
            broker_mobile TEXT,
            reference_details TEXT,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 2. Property Media Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS property_media (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            property_code TEXT,
            media_type TEXT,
            file_name TEXT,
            file_path TEXT,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 3. Brokers Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS brokers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            broker_code TEXT UNIQUE,
            broker_name TEXT,
            mobile_number TEXT,
            whatsapp_number TEXT,
            company_name TEXT,
            location TEXT,
            address TEXT,
            remarks TEXT,
            last_contacted TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 4. Customers Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_code TEXT UNIQUE,
            customer_name TEXT,
            mobile_number TEXT,
            whatsapp_number TEXT,
            email TEXT,
            lead_source TEXT,
            lead_status TEXT,
            remarks TEXT,
            last_contacted TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 5. Customer Requirements Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS customer_requirements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            req_code TEXT UNIQUE,
            customer_code TEXT,
            preferred_location TEXT,
            property_type TEXT,
            bhk TEXT,
            min_budget REAL,
            max_budget REAL,
            budget_display TEXT,
            min_size REAL,
            purpose TEXT,
            purchase_timeline TEXT,
            loan_required TEXT,
            req_status TEXT,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 6. Property Sharing History Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sharing_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            share_code TEXT UNIQUE,
            customer_code TEXT,
            customer_name TEXT,
            mobile_number TEXT,
            property_codes TEXT,
            property_summary TEXT,
            message_text TEXT,
            shared_via TEXT,
            next_followup_date TEXT,
            shared_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 7. Follow-ups Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS followups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            followup_code TEXT UNIQUE,
            customer_code TEXT,
            customer_name TEXT,
            mobile_number TEXT,
            followup_type TEXT,
            due_date TEXT,
            due_time TEXT,
            priority TEXT,
            notes TEXT,
            status TEXT,
            completed_at TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 8. Message Templates Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS message_templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            template_code TEXT UNIQUE,
            template_name TEXT,
            category TEXT,
            body_text TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 9. Site Visits Table (Phase 9)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS site_visits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            visit_code TEXT UNIQUE,
            customer_code TEXT,
            customer_name TEXT,
            mobile_number TEXT,
            property_code TEXT,
            project_name TEXT,
            property_location TEXT,
            visit_date TEXT,
            visit_time TEXT,
            meeting_location TEXT,
            visit_status TEXT,
            interest_level TEXT,
            feedback TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Seed 8 default templates if table is empty
    cursor.execute("SELECT COUNT(*) FROM message_templates")
    if cursor.fetchone()[0] == 0:
        default_templates = [
            ("TPL-01", "Welcome Message", "Onboarding",
             "Hello *{Customer_Name}* ji,\n\n*{Company_Name}* mein aapka swagat hai! Aapki property requirement ({Location} - {BHK}) note kar li gayi hai. Hum jald hi aapke budget ke anusaar best verified options share karenge.\n\nRegards,\n*{Company_Name}*"),
            ("TPL-02", "Inventory Shared Message", "Inventory",
             "Hello *{Customer_Name}* ji,\n\nAapke budget aur requirement ke anusaar *{Project_Name}* ({Location}) mein ek behtareen {BHK} option shortlisted kiya gaya hai:\n• Size: {Size}\n• Demand: *{Price}*\n\nKripya details check karke apna feedback batayein.\nRegards,\n*{Company_Name}*"),
            ("TPL-03", "Feedback Request", "Follow-up",
             "Hello *{Customer_Name}* ji,\n\nAapko jo property options (*{Project_Name}*, {Location}) share kiye gaye the, kya aapne unhe check kiya? Aapko kaunsa option zyada pasand aaya? Kripya apna feedback share karein.\n\nRegards,\n*{Company_Name}*"),
            ("TPL-04", "No Response Reminder", "Follow-up",
             "Hello *{Customer_Name}* ji,\n\nHumne aapse sampark karne ki koshish ki thi. Kya aap abhi bhi {Location} mein property dekh rahe hain? Jab bhi aap free hon, ek chhoti call par discuss kar sakte hain.\n\nRegards,\n*{Company_Name}*"),
            ("TPL-05", "Site Visit Confirmation", "Site Visit",
             "Hello *{Customer_Name}* ji,\n\n*{Project_Name}* ({Location}) ki aapki Site Visit confirm ho gayi hai. Hamare representative time par location par milenge. Kisi bhi sahayata ke liye isi number par call karein.\n\nRegards,\n*{Company_Name}*"),
            ("TPL-06", "Post Site Visit Thank You", "Site Visit",
             "Hello *{Customer_Name}* ji,\n\nAaj *{Project_Name}* ({Location}) ki site visit ke liye aapka bahut-bahut dhanyavaad! Umeed hai aapko location aur project pasand aaya hoga. Aapke vichar aur agle step ka intezaar rahega.\n\nRegards,\n*{Company_Name}*"),
            ("TPL-07", "Decision Follow-up", "Closing",
             "Hello *{Customer_Name}* ji,\n\n*{Project_Name}* ({Location} - {Price}) par aapne family ke saath kya final vichar banaya? Abhi inventory mein yeh unit available hai—agar aap chahein toh hum owner/builder ke saath final meeting arrange kar sakte hain.\n\nRegards,\n*{Company_Name}*"),
            ("TPL-08", "Future Follow-up", "Nurturing",
             "Hello *{Customer_Name}* ji,\n\nNamaskar! {Location} real estate market mein kuch naye aur attractive deals aaye hain. Jab bhi aap apna purchase plan aage badhayein, humein zaroor batayein.\n\nRegards,\n*{Company_Name}*")
        ]
        cursor.executemany(
            "INSERT INTO message_templates (template_code, template_name, category, body_text) VALUES (?, ?, ?, ?)",
            default_templates
        )

    conn.commit()
    conn.close()

# ==========================================
# PROPERTY FUNCTIONS
# ==========================================
def generate_property_code():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT MAX(id) FROM properties")
    max_id = cursor.fetchone()[0]
    conn.close()
    next_num = 1 if max_id is None else max_id + 1
    return f"RKV-{next_num:04d}"

def add_property(data: dict):
    conn = get_connection()
    cursor = conn.cursor()
    prop_code = generate_property_code()

    cursor.execute('''
        INSERT INTO properties (
            property_code, property_type, project_name, location, bhk,
            size, size_unit, floor_no, total_floors, tower_unit,
            demand_price, price_display, facing, registry_status, property_status,
            source_type, broker_name, broker_mobile, reference_details, description
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        prop_code,
        data["property_type"],
        data["project_name"],
        data["location"],
        data["bhk"],
        data["size"],
        data["size_unit"],
        data["floor_no"],
        data["total_floors"],
        data["tower_unit"],
        data["demand_price"],
        data["price_display"],
        data["facing"],
        data["registry_status"],
        data["property_status"],
        data["source_type"],
        data["broker_name"],
        data["broker_mobile"],
        data["reference_details"],
        data["description"]
    ))

    conn.commit()
    conn.close()
    return prop_code

def save_property_media(property_code: str, media_type: str, uploaded_files):
    if not uploaded_files:
        return 0
    folder_map = {
        "Photo": "uploads/photos",
        "Video": "uploads/videos",
        "Brochure": "uploads/brochures",
        "Document": "uploads/documents"
    }
    base_dir = os.path.join(folder_map.get(media_type, "uploads/documents"), property_code)
    os.makedirs(base_dir, exist_ok=True)

    conn = get_connection()
    cursor = conn.cursor()
    saved_count = 0

    for file in uploaded_files:
        file_path = os.path.join(base_dir, file.name)
        with open(file_path, "wb") as f:
            f.write(file.getbuffer())

        cursor.execute('''
            INSERT INTO property_media (property_code, media_type, file_name, file_path)
            VALUES (?, ?, ?, ?)
        ''', (property_code, media_type, file.name, file_path))
        saved_count += 1

    conn.commit()
    conn.close()
    return saved_count

def get_property_media(property_code: str):
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM property_media WHERE property_code = ? ORDER BY id DESC",
        conn,
        params=(property_code,)
    )
    conn.close()
    return df

def get_all_properties():
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM properties ORDER BY id DESC", conn)
    conn.close()
    return df

def update_property_status(property_code: str, new_status: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE properties SET property_status = ? WHERE property_code = ?", (new_status, property_code))
    conn.commit()
    conn.close()

def update_property_details(property_code: str, data: dict):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE properties SET
            property_type = ?, project_name = ?, location = ?, bhk = ?,
            size = ?, size_unit = ?, floor_no = ?, total_floors = ?, tower_unit = ?,
            demand_price = ?, price_display = ?, facing = ?, registry_status = ?,
            property_status = ?, source_type = ?, broker_name = ?, broker_mobile = ?,
            reference_details = ?, description = ?
        WHERE property_code = ?
    ''', (
        data["property_type"], data["project_name"], data["location"], data["bhk"],
        data["size"], data["size_unit"], data["floor_no"], data["total_floors"], data["tower_unit"],
        data["demand_price"], data["price_display"], data["facing"], data["registry_status"],
        data["property_status"], data["source_type"], data["broker_name"], data["broker_mobile"],
        data["reference_details"], data["description"], property_code
    ))
    conn.commit()
    conn.close()

def delete_property(property_code: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM properties WHERE property_code = ?", (property_code,))
    cursor.execute("DELETE FROM property_media WHERE property_code = ?", (property_code,))
    conn.commit()
    conn.close()

    for folder in ["uploads/photos", "uploads/videos", "uploads/brochures", "uploads/documents"]:
        prop_folder = os.path.join(folder, property_code)
        if os.path.exists(prop_folder):
            shutil.rmtree(prop_folder, ignore_errors=True)

def get_property_count():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM properties")
    count = cursor.fetchone()[0]
    conn.close()
    return count

# ==========================================
# BROKER FUNCTIONS
# ==========================================
def generate_broker_code():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT MAX(id) FROM brokers")
    max_id = cursor.fetchone()[0]
    conn.close()
    next_num = 1 if max_id is None else max_id + 1
    return f"BRK-{next_num:03d}"

def add_broker(data: dict):
    conn = get_connection()
    cursor = conn.cursor()
    b_code = generate_broker_code()
    today_str = datetime.now().strftime("%Y-%m-%d %I:%M %p")

    cursor.execute('''
        INSERT INTO brokers (
            broker_code, broker_name, mobile_number, whatsapp_number,
            company_name, location, address, remarks, last_contacted
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        b_code,
        data["broker_name"],
        data["mobile_number"],
        data["whatsapp_number"],
        data["company_name"],
        data["location"],
        data["address"],
        data["remarks"],
        data.get("last_contacted") or today_str
    ))
    conn.commit()
    conn.close()
    return b_code

def get_all_brokers():
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM brokers ORDER BY id DESC", conn)
    conn.close()
    return df

def get_broker_count():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM brokers")
    count = cursor.fetchone()[0]
    conn.close()
    return count

def update_broker(broker_code: str, data: dict):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE brokers SET
            broker_name = ?, mobile_number = ?, whatsapp_number = ?,
            company_name = ?, location = ?, address = ?, remarks = ?
        WHERE broker_code = ?
    ''', (
        data["broker_name"], data["mobile_number"], data["whatsapp_number"],
        data["company_name"], data["location"], data["address"],
        data["remarks"], broker_code
    ))
    conn.commit()
    conn.close()

def log_broker_contact(broker_code: str, note: str = ""):
    conn = get_connection()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %I:%M %p")
    if note.strip():
        cursor.execute("SELECT remarks FROM brokers WHERE broker_code = ?", (broker_code,))
        old_rem = cursor.fetchone()[0] or ""
        new_rem = f"[{now_str}] {note.strip()}\n{old_rem}".strip()
        cursor.execute("UPDATE brokers SET last_contacted = ?, remarks = ? WHERE broker_code = ?", (now_str, new_rem, broker_code))
    else:
        cursor.execute("UPDATE brokers SET last_contacted = ? WHERE broker_code = ?", (now_str, broker_code))
    conn.commit()
    conn.close()

def delete_broker(broker_code: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM brokers WHERE broker_code = ?", (broker_code,))
    conn.commit()
    conn.close()

def sync_brokers_from_inventory():
    conn = get_connection()
    props_df = pd.read_sql_query(
        "SELECT DISTINCT broker_name, broker_mobile, location FROM properties WHERE broker_name IS NOT NULL AND TRIM(broker_name) != ''",
        conn
    )
    existing_df = pd.read_sql_query("SELECT broker_name, mobile_number FROM brokers", conn)
    conn.close()

    existing_names = set(existing_df["broker_name"].str.strip().str.lower().tolist()) if not existing_df.empty else set()
    existing_mobiles = set(existing_df["mobile_number"].str.strip().tolist()) if not existing_df.empty else set()

    added = 0
    for _, row in props_df.iterrows():
        b_name = str(row["broker_name"]).strip()
        b_mob = str(row["broker_mobile"] or "").strip()
        b_loc = str(row["location"] or "").strip()

        if b_name.lower() not in existing_names and (not b_mob or b_mob not in existing_mobiles):
            add_broker({
                "broker_name": b_name,
                "mobile_number": b_mob,
                "whatsapp_number": b_mob,
                "company_name": "",
                "location": b_loc,
                "address": "",
                "remarks": "Synced from Property Inventory"
            })
            existing_names.add(b_name.lower())
            if b_mob:
                existing_mobiles.add(b_mob)
            added += 1
    return added

# ==========================================
# CUSTOMER & REQUIREMENT FUNCTIONS
# ==========================================
def generate_customer_code():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT MAX(id) FROM customers")
    max_id = cursor.fetchone()[0]
    conn.close()
    next_num = 1 if max_id is None else max_id + 1
    return f"CUST-{next_num:04d}"

def generate_req_code():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT MAX(id) FROM customer_requirements")
    max_id = cursor.fetchone()[0]
    conn.close()
    next_num = 1 if max_id is None else max_id + 1
    return f"REQ-{next_num:04d}"

def add_customer(data: dict):
    conn = get_connection()
    cursor = conn.cursor()
    c_code = generate_customer_code()
    now_str = datetime.now().strftime("%Y-%m-%d %I:%M %p")

    cursor.execute('''
        INSERT INTO customers (
            customer_code, customer_name, mobile_number, whatsapp_number,
            email, lead_source, lead_status, remarks, last_contacted
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        c_code,
        data["customer_name"],
        data["mobile_number"],
        data["whatsapp_number"],
        data["email"],
        data["lead_source"],
        data["lead_status"],
        data["remarks"],
        now_str
    ))
    conn.commit()
    conn.close()
    return c_code

def add_customer_requirement(data: dict):
    conn = get_connection()
    cursor = conn.cursor()
    r_code = generate_req_code()

    cursor.execute('''
        INSERT INTO customer_requirements (
            req_code, customer_code, preferred_location, property_type, bhk,
            min_budget, max_budget, budget_display, min_size, purpose,
            purchase_timeline, loan_required, req_status, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        r_code,
        data["customer_code"],
        data["preferred_location"],
        data["property_type"],
        data["bhk"],
        data["min_budget"],
        data["max_budget"],
        data["budget_display"],
        data["min_size"],
        data["purpose"],
        data["purchase_timeline"],
        data["loan_required"],
        data.get("req_status", "Open"),
        data["notes"]
    ))
    conn.commit()
    conn.close()
    return r_code

def get_all_customers():
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM customers ORDER BY id DESC", conn)
    conn.close()
    return df

def get_customer_count():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM customers")
    count = cursor.fetchone()[0]
    conn.close()
    return count

def get_all_requirements():
    conn = get_connection()
    query = '''
        SELECT r.*, c.customer_name, c.mobile_number, c.whatsapp_number, c.lead_status
        FROM customer_requirements r
        LEFT JOIN customers c ON r.customer_code = c.customer_code
        ORDER BY r.id DESC
    '''
    df = pd.read_sql_query(query, conn)
    conn.close()
    return df

def get_customer_requirements(customer_code: str):
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM customer_requirements WHERE customer_code = ? ORDER BY id DESC",
        conn,
        params=(customer_code,)
    )
    conn.close()
    return df

def update_customer(customer_code: str, data: dict):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE customers SET
            customer_name = ?, mobile_number = ?, whatsapp_number = ?,
            email = ?, lead_source = ?, lead_status = ?, remarks = ?
        WHERE customer_code = ?
    ''', (
        data["customer_name"], data["mobile_number"], data["whatsapp_number"],
        data["email"], data["lead_source"], data["lead_status"],
        data["remarks"], customer_code
    ))
    conn.commit()
    conn.close()

def log_customer_contact(customer_code: str, note: str = "", new_status: str = None):
    conn = get_connection()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %I:%M %p")
    cursor.execute("SELECT remarks, lead_status FROM customers WHERE customer_code = ?", (customer_code,))
    row = cursor.fetchone()
    if row:
        old_rem = row[0] or ""
        curr_status = new_status if new_status else row[1]
        new_rem = f"[{now_str}] {note.strip()}\n{old_rem}".strip() if note.strip() else old_rem
        cursor.execute(
            "UPDATE customers SET last_contacted = ?, remarks = ?, lead_status = ? WHERE customer_code = ?",
            (now_str, new_rem, curr_status, customer_code)
        )
    conn.commit()
    conn.close()

def update_requirement_status(req_code: str, new_status: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE customer_requirements SET req_status = ? WHERE req_code = ?", (new_status, req_code))
    conn.commit()
    conn.close()

def delete_requirement(req_code: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM customer_requirements WHERE req_code = ?", (req_code,))
    conn.commit()
    conn.close()

def delete_customer(customer_code: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM customers WHERE customer_code = ?", (customer_code,))
    cursor.execute("DELETE FROM customer_requirements WHERE customer_code = ?", (customer_code,))
    conn.commit()
    conn.close()

# ==========================================
# PROPERTY SHARING & FOLLOW-UP FUNCTIONS
# ==========================================
def generate_share_code():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT MAX(id) FROM sharing_history")
    max_id = cursor.fetchone()[0]
    conn.close()
    next_num = 1 if max_id is None else max_id + 1
    return f"SHR-{next_num:04d}"

def generate_followup_code():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT MAX(id) FROM followups")
    max_id = cursor.fetchone()[0]
    conn.close()
    next_num = 1 if max_id is None else max_id + 1
    return f"FU-{next_num:04d}"

def add_followup(data: dict):
    conn = get_connection()
    cursor = conn.cursor()
    f_code = generate_followup_code()

    cursor.execute('''
        INSERT INTO followups (
            followup_code, customer_code, customer_name, mobile_number,
            followup_type, due_date, due_time, priority, notes, status, completed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        f_code,
        data["customer_code"],
        data["customer_name"],
        data["mobile_number"],
        data.get("followup_type", "Call & Feedback"),
        data["due_date"],
        data.get("due_time", "11:00 AM"),
        data.get("priority", "High"),
        data.get("notes", ""),
        "Pending",
        ""
    ))
    conn.commit()
    conn.close()
    return f_code

def add_sharing_record(data: dict):
    conn = get_connection()
    cursor = conn.cursor()
    s_code = generate_share_code()
    now_str = datetime.now().strftime("%Y-%m-%d %I:%M %p")
    next_fu = data.get("next_followup_date", "").strip()

    cursor.execute('''
        INSERT INTO sharing_history (
            share_code, customer_code, customer_name, mobile_number,
            property_codes, property_summary, message_text, shared_via,
            next_followup_date, shared_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        s_code,
        data["customer_code"],
        data["customer_name"],
        data["mobile_number"],
        data["property_codes"],
        data["property_summary"],
        data["message_text"],
        data.get("shared_via", "WhatsApp"),
        next_fu,
        now_str
    ))
    conn.commit()
    conn.close()

    if next_fu:
        parts = next_fu.split(" ", 1)
        d_part = parts[0]
        t_part = parts[1] if len(parts) > 1 else "11:00 AM"
        add_followup({
            "customer_code": data["customer_code"],
            "customer_name": data["customer_name"],
            "mobile_number": data["mobile_number"],
            "followup_type": "Property Feedback Follow-up",
            "due_date": d_part,
            "due_time": t_part,
            "priority": "High",
            "notes": f"Feedback on shared properties: {data['property_summary']} [{s_code}]"
        })

    return s_code

def get_all_sharing_history():
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM sharing_history ORDER BY id DESC", conn)
    conn.close()
    return df

def get_all_followups():
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM followups ORDER BY due_date ASC, id DESC", conn)
    conn.close()
    return df

def get_today_due_followup_count():
    conn = get_connection()
    cursor = conn.cursor()
    today_str = datetime.now().strftime("%Y-%m-%d")
    cursor.execute("SELECT COUNT(*) FROM followups WHERE status = 'Pending' AND due_date <= ?", (today_str,))
    count = cursor.fetchone()[0]
    conn.close()
    return count

def complete_followup(followup_code: str, outcome_note: str = ""):
    conn = get_connection()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %I:%M %p")
    cursor.execute("SELECT customer_code, notes FROM followups WHERE followup_code = ?", (followup_code,))
    row = cursor.fetchone()
    if row:
        c_code, old_notes = row[0], row[1] or ""
        updated_notes = f"{old_notes}\n[Completed {now_str}]: {outcome_note}".strip() if outcome_note.strip() else old_notes
        cursor.execute(
            "UPDATE followups SET status = 'Completed', completed_at = ?, notes = ? WHERE followup_code = ?",
            (now_str, updated_notes, followup_code)
        )
        conn.commit()
        conn.close()
        if c_code and outcome_note.strip():
            log_customer_contact(c_code, f"Follow-up {followup_code} completed: {outcome_note}")
    else:
        conn.close()

def reschedule_followup(followup_code: str, new_date: str, new_time: str, note: str = ""):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT notes FROM followups WHERE followup_code = ?", (followup_code,))
    row = cursor.fetchone()
    old_notes = row[0] if row and row[0] else ""
    upd_notes = f"{old_notes}\n[Rescheduled to {new_date} {new_time}]: {note}".strip() if note.strip() else old_notes
    cursor.execute(
        "UPDATE followups SET due_date = ?, due_time = ?, notes = ?, status = 'Pending' WHERE followup_code = ?",
        (new_date, new_time, upd_notes, followup_code)
    )
    conn.commit()
    conn.close()

def delete_followup(followup_code: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM followups WHERE followup_code = ?", (followup_code,))
    conn.commit()
    conn.close()

# ==========================================
# MESSAGE TEMPLATES FUNCTIONS
# ==========================================
def generate_template_code():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT MAX(id) FROM message_templates")
    max_id = cursor.fetchone()[0]
    conn.close()
    next_num = 1 if max_id is None else max_id + 1
    return f"TPL-{next_num:02d}"

def get_all_templates():
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM message_templates ORDER BY id ASC", conn)
    conn.close()
    return df

def add_template(name: str, category: str, body_text: str):
    conn = get_connection()
    cursor = conn.cursor()
    t_code = generate_template_code()
    cursor.execute(
        "INSERT INTO message_templates (template_code, template_name, category, body_text) VALUES (?, ?, ?, ?)",
        (t_code, name, category, body_text)
    )
    conn.commit()
    conn.close()
    return t_code

def update_template(template_code: str, name: str, category: str, body_text: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE message_templates SET template_name = ?, category = ?, body_text = ? WHERE template_code = ?",
        (name, category, body_text, template_code)
    )
    conn.commit()
    conn.close()

def delete_template(template_code: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM message_templates WHERE template_code = ?", (template_code,))
    conn.commit()
    conn.close()

# ==========================================
# SITE VISIT FUNCTIONS (PHASE 9)
# ==========================================
def generate_visit_code():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT MAX(id) FROM site_visits")
    max_id = cursor.fetchone()[0]
    conn.close()
    next_num = 1 if max_id is None else max_id + 1
    return f"VIS-{next_num:04d}"

def add_site_visit(data: dict):
    conn = get_connection()
    cursor = conn.cursor()
    v_code = generate_visit_code()

    cursor.execute('''
        INSERT INTO site_visits (
            visit_code, customer_code, customer_name, mobile_number,
            property_code, project_name, property_location, visit_date,
            visit_time, meeting_location, visit_status, interest_level, feedback
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        v_code,
        data["customer_code"],
        data["customer_name"],
        data["mobile_number"],
        data["property_code"],
        data["project_name"],
        data["property_location"],
        data["visit_date"],
        data["visit_time"],
        data["meeting_location"],
        data.get("visit_status", "Visit Scheduled"),
        data.get("interest_level", "Warm"),
        data.get("feedback", "")
    ))
    conn.commit()
    conn.close()

    # Log in customer CRM & update status
    log_customer_contact(
        data["customer_code"],
        f"Site Visit scheduled [{v_code}] for {data['project_name']} ({data['property_code']}) on {data['visit_date']} at {data['visit_time']}.",
        new_status="Site Visit Scheduled"
    )
    return v_code

def get_all_site_visits():
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM site_visits ORDER BY visit_date DESC, id DESC", conn)
    conn.close()
    return df

def update_site_visit(visit_code: str, new_status: str, interest_level: str, feedback: str, new_date: str = None, new_time: str = None):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT customer_code, project_name, visit_date, visit_time FROM site_visits WHERE visit_code = ?", (visit_code,))
    row = cursor.fetchone()
    if row:
        c_code, proj, old_d, old_t = row[0], row[1], row[2], row[3]
        final_d = new_date if new_date else old_d
        final_t = new_time if new_time else old_t

        cursor.execute('''
            UPDATE site_visits SET
                visit_status = ?, interest_level = ?, feedback = ?, visit_date = ?, visit_time = ?
            WHERE visit_code = ?
        ''', (new_status, interest_level, feedback, final_d, final_t, visit_code))
        conn.commit()
        conn.close()

        cust_stat = "Site Visit Done" if new_status == "Visit Completed" else ("Site Visit Scheduled" if new_status in ["Visit Scheduled", "Visit Confirmed", "Rescheduled"] else None)
        log_customer_contact(
            c_code,
            f"Site Visit [{visit_code}] ({proj}) updated to '{new_status}' (Interest: {interest_level}). Feedback: {feedback}",
            new_status=cust_stat
        )
    else:
        conn.close()

def delete_site_visit(visit_code: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM site_visits WHERE visit_code = ?", (visit_code,))
    conn.commit()
    conn.close()
def delete_properties_by_codes(property_codes: list[str]) -> int:
    """Deletes properties matching the given list of property_code strings."""
    if not property_codes:
        return 0
    conn = _get_turso_conn(DB_PATH)
    cur = conn.cursor()
    placeholders = ",".join(["?"] * len(property_codes))
    cur.execute(f"DELETE FROM properties WHERE property_code IN ({placeholders})", property_codes)
    deleted_count = cur.rowcount
    conn.commit()
    conn.close()
    return deleted_count