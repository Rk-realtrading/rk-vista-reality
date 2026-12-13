import os
import re
import json
import base64
import urllib.request
import urllib.error
import fitz  # PyMuPDF
from PIL import Image, ImageOps, ImageEnhance
import pytesseract

try:
    from config import GEMINI_API_KEY
except ImportError:
    GEMINI_API_KEY = ""

TESSERACT_PATHS = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe")
]
for p in TESSERACT_PATHS:
    if os.path.exists(p):
        pytesseract.pytesseract.tesseract_cmd = p
        break


def is_gemini_configured() -> bool:
    return bool(GEMINI_API_KEY and GEMINI_API_KEY.strip() and GEMINI_API_KEY != "YOUR_GEMINI_API_KEY")


def extract_properties_with_gemini(file_bytes: bytes, mime_type: str) -> tuple[list[dict], str]:
    """
    Sends an image (JPG/PNG) or PDF directly to Gemini Vision API and returns
    a structured list of property dictionaries.
    """
    if not is_gemini_configured():
        return [], "Gemini API Key config.py mein set nahi hai."

    b64_data = base64.b64encode(file_bytes).decode("utf-8")

    prompt = (
        "You are a real estate data extraction expert for Delhi NCR (Noida, Greater Noida, Greater Noida West, Ghaziabad). "
        "Extract ALL property listings/rows from this image or PDF document into a pure JSON array. "
        "Return ONLY valid JSON (no markdown fences, no commentary). "
        "Each object in the JSON array MUST have these exact keys:\n"
        "- project_name: string (Include project name and unit/tower if present, e.g., 'SG Grand (Pearl B-404)')\n"
        "- location: string (Sector/Area/City from section header or row, e.g., 'Sector 16B, Greater Noida West')\n"
        "- property_type: string (One of: 'Flat', 'Villa', 'Plot', 'Retail Shop', 'Office Space', 'Studio Apartment')\n"
        "- bhk: string (e.g., '2 BHK', '3 BHK + 2T', '4 BHK', or 'N/A (Commercial/Plot)')\n"
        "- size: number (Numeric area value, e.g., 1350)\n"
        "- size_unit: string ('Sq. Ft.' or 'Sq. Yards (Gaj)')\n"
        "- demand_price: number (Exact price in Indian Rupees, e.g., 1.20 Cr = 12000000, 69 Lacs = 6900000; 0 if not listed)\n"
        "- price_display: string (Formatted price like '₹1.20 Cr' or '₹69.00 Lac')\n"
        "- property_status: string ('Available', 'Sold', or 'On Hold'; treat 'Tenant' or 'Vacant' as 'Available')\n"
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_API_KEY.strip()}"
    payload = {
        "contents": [{
            "parts": [
                {"text": prompt},
                {
                    "inline_data": {
                        "mime_type": mime_type,
                        "data": b64_data
                    }
                }
            ]
        }],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json"
        }
    }

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            res_json = json.loads(resp.read().decode("utf-8"))

        raw_reply = res_json["candidates"][0]["content"]["parts"][0]["text"].strip()
        raw_reply = re.sub(r"^```(?:json)?|```$", "", raw_reply, flags=re.MULTILINE).strip()
        items = json.loads(raw_reply)

        if not isinstance(items, list):
            return [], "Gemini ne valid list format return nahi kiya."

        cleaned_rows = []
        for item in items:
            if not isinstance(item, dict) or not str(item.get("project_name") or "").strip():
                continue
            cleaned_rows.append({
                "property_type": str(item.get("property_type") or "Flat").strip(),
                "project_name": str(item.get("project_name")).strip(),
                "location": str(item.get("location") or "Greater Noida West").strip(),
                "bhk": str(item.get("bhk") or "3 BHK").strip(),
                "size": float(item.get("size") or 0),
                "size_unit": str(item.get("size_unit") or "Sq. Ft.").strip(),
                "demand_price": float(item.get("demand_price") or 0),
                "price_display": str(item.get("price_display") or "").strip(),
                "property_status": str(item.get("property_status") or "Available").strip(),
                "broker_mobile": "",
                "description": ""
            })

        return cleaned_rows, ""
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        return [], f"Gemini API HTTP Error {e.code}: {err_body[:200]}"
    except Exception as e:
        return [], f"Gemini Vision Error: {e}"


# ==========================================
# OFFLINE TESSERACT OCR & TEXT FALLBACKS
# ==========================================
def preprocess_image_for_ocr(img: Image.Image) -> Image.Image:
    gray = ImageOps.grayscale(img)
    w, h = gray.size
    if w < 2200:
        scale = 2200 / max(w, 1)
        gray = gray.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
    gray = ImageOps.autocontrast(gray, cutoff=2)
    gray = ImageEnhance.Sharpness(gray).enhance(2.0)
    return gray


def extract_text_from_pdf(file_bytes: bytes) -> str:
    text_chunks = []
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    for page in doc:
        txt = page.get_text("text")
        if txt.strip():
            text_chunks.append(txt)
        else:
            pix = page.get_pixmap(dpi=250)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            clean_img = preprocess_image_for_ocr(img)
            text_chunks.append(pytesseract.image_to_string(clean_img, config="--psm 6"))
    return "\n".join(text_chunks).strip()


def extract_text_from_image(uploaded_file) -> tuple[str, str]:
    try:
        img = Image.open(uploaded_file)
        clean_img = preprocess_image_for_ocr(img)
        text = pytesseract.image_to_string(clean_img, config="--psm 6")
        return text.strip(), ""
    except Exception as e:
        return "", f"OCR Error: {e}"


def parse_price_to_rupees(text: str) -> tuple[float, str]:
    m_cr = re.search(r"(\d+(?:\.\d+)?)\s*(?:cr|crore|crores)\b", text, re.IGNORECASE)
    if m_cr:
        val = float(m_cr.group(1))
        return val * 10000000, f"₹{val:.2f} Cr"

    m_lac = re.search(r"(\d+(?:\.\d+)?)\s*(?:lac|lacs|lakh|lakhs)\b", text, re.IGNORECASE)
    if m_lac:
        val = float(m_lac.group(1))
        return val * 100000, f"₹{val:.2f} Lac"

    return 0.0, ""


def parse_single_property_text(raw_text: str) -> dict:
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    full_lower = raw_text.lower()

    prop_type = "Flat"
    if "villa" in full_lower:
        prop_type = "Villa"
    elif "plot" in full_lower or "gaj" in full_lower:
        prop_type = "Plot"
    elif "shop" in full_lower or "retail" in full_lower:
        prop_type = "Retail Shop"
    elif "office" in full_lower:
        prop_type = "Office Space"
    elif "studio" in full_lower:
        prop_type = "Studio Apartment"

    bhk = "3 BHK"
    m_bhk = re.search(r"([1-5])\s*(?:bhk|bh|bk)(?:\s*\+\s*(study|servant|store))?", raw_text, re.IGNORECASE)
    if m_bhk:
        base_b = f"{m_bhk.group(1)} BHK"
        extra = m_bhk.group(2)
        bhk = f"{base_b} + {extra.capitalize()}" if extra else base_b
    elif prop_type in ["Plot", "Retail Shop", "Office Space"]:
        bhk = "N/A (Commercial/Plot)"

    size_val = 0.0
    size_unit = "Sq. Ft."
    m_size = re.search(r"(\d{3,5}(?:\.\d+)?)\s*(?:sq\.?\s*ft|sqft|sqt|sft|sqf|gaj|sq\.?\s*yd)", raw_text, re.IGNORECASE)
    if m_size:
        size_val = float(m_size.group(1))
        if "gaj" in m_size.group(0).lower() or "yd" in m_size.group(0).lower():
            size_unit = "Sq. Yards (Gaj)"

    demand_price, price_disp = parse_price_to_rupees(raw_text)

    location = "Greater Noida West"
    m_sec = re.search(r"(?:sector|sec)[\s\-]*(\d+[a-z]?)", raw_text, re.IGNORECASE)
    if m_sec:
        city = "Greater Noida" if "greater" in full_lower else "Noida"
        location = f"Sector {m_sec.group(1).upper()}, {city}"
    elif "central noida" in full_lower:
        location = "Central Noida"
    elif "raj nagar" in full_lower or "ghaziabad" in full_lower:
        location = "Ghaziabad"
    elif "noida extension" in full_lower or "greater noida west" in full_lower:
        location = "Greater Noida West"
    elif "greater noida" in full_lower:
        location = "Greater Noida"
    elif "noida" in full_lower:
        location = "Noida"

    project_name = lines[0][:50] if lines else ""

    broker_mobile = ""
    m_mob = re.search(r"(?:\+91[\-\s]?)?([6-9]\d{9})", raw_text)
    if m_mob:
        broker_mobile = m_mob.group(1)

    return {
        "property_type": prop_type,
        "project_name": project_name,
        "location": location,
        "bhk": bhk,
        "size": size_val,
        "size_unit": size_unit,
        "demand_price": demand_price,
        "price_display": price_disp,
        "broker_mobile": broker_mobile,
        "description": raw_text[:400]
    }


def parse_bulk_inventory_lines(raw_text: str) -> list[dict]:
    rows = []
    current_sector = "Greater Noida West"
    ignore_words = ("project name", "unit no", "unitno", "configuration", "last price", "lastprice", "old price", "key status", "proho units")

    for line in raw_text.splitlines():
        clean = line.strip()
        low = clean.lower()
        if not clean or len(clean) < 8:
            continue
        if any(hdr in low for hdr in ignore_words):
            continue

        if not re.search(r"\d{3,4}", clean) and any(k in low for k in ["sector", "noida", "ghaziabad", "techzone", "gaur city", "raj nagar"]):
            current_sector = clean.title()
            continue

        if "|" in clean:
            parts = [p.strip() for p in clean.split("|") if p.strip()]
            if len(parts) >= 4:
                parsed = parse_single_property_text(clean)
                parsed["project_name"] = f"{parts[0]} ({parts[1]})" if len(parts) >= 2 else parts[0]
                parsed["location"] = current_sector
                parsed["property_status"] = "Sold" if "sold" in low else ("On Hold" if "hold" in low else "Available")
                rows.append(parsed)
                continue

        clean_spaced = re.sub(r"([0-9])([A-Za-z])", r"\1 \2", clean)
        has_bhk = re.search(r"([1-5])\s*(?:bhk|bh|bk)", clean_spaced, re.IGNORECASE)
        has_size = re.search(r"\b(\d{3,5})\s*(?:sq|sft|gaj)", clean_spaced, re.IGNORECASE)
        price_val, price_disp = parse_price_to_rupees(clean_spaced)

        if has_bhk or has_size or price_val > 0:
            parsed = parse_single_property_text(clean_spaced)
            proj_part = re.split(r"[\|\[\]]|\b(?:[A-Z]?\-?\d{2,4}|\d{3,4}\s*sq|[1-5]\s*bhk)\b", clean_spaced, maxsplit=1, flags=re.IGNORECASE)[0]
            proj_clean = re.sub(r"^[^A-Za-z]+", "", proj_part).strip(" -|")
            if len(proj_clean) >= 3:
                parsed["project_name"] = proj_clean[:45]
            parsed["location"] = current_sector
            parsed["property_status"] = "Sold" if "sold" in low else ("On Hold" if "hold" in low else "Available")
            rows.append(parsed)

    return rows