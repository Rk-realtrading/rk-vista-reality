from datetime import datetime
import urllib.request
import urllib.parse
import json
from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, COMPANY_NAME
from database.db import get_all_followups, get_all_site_visits

def is_telegram_configured() -> bool:
    return bool(
        TELEGRAM_BOT_TOKEN and TELEGRAM_BOT_TOKEN != "YOUR_TELEGRAM_BOT_TOKEN" and
        TELEGRAM_CHAT_ID and TELEGRAM_CHAT_ID != "YOUR_TELEGRAM_CHAT_ID"
    )

def send_telegram_message(text: str) -> tuple[bool, str]:
    """Sends a formatted message to Telegram using built-in urllib (no extra library needed)."""
    if not is_telegram_configured():
        return False, "config.py mein TELEGRAM_BOT_TOKEN aur TELEGRAM_CHAT_ID set nahi hai."

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = urllib.parse.urlencode({
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "Markdown"
    }).encode("utf-8")

    try:
        req = urllib.request.Request(url, data=payload, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            if result.get("ok"):
                return True, "Telegram alert sent successfully!"
            return False, f"Telegram API error: {result}"
    except Exception as e:
        return False, f"Connection error: {e}"

def send_daily_crm_briefing() -> tuple[bool, str]:
    """Compiles Today's Follow-ups, Overdue Follow-ups, and Today's Site Visits and sends to Telegram."""
    today_str = datetime.now().strftime("%Y-%m-%d")
    fu_df = get_all_followups()
    vis_df = get_all_site_visits()

    lines = [
        f"🏢 *{COMPANY_NAME} — Daily CRM Briefing*",
        f"📅 Date: *{today_str}*\n"
    ]

    # 1. Follow-ups
    due_today = []
    overdue = []
    if fu_df is not None and not fu_df.empty:
        pend = fu_df[fu_df["status"] == "Pending"]
        due_today = pend[pend["due_date"] == today_str].to_dict("records")
        overdue = pend[pend["due_date"] < today_str].to_dict("records")

    lines.append(f"🔔 *Follow-ups Summary:* {len(due_today)} Due Today | {len(overdue)} Overdue")
    if due_today:
        lines.append("\n🟡 *Due Today:*")
        for f in due_today:
            lines.append(f"• {f['customer_name']} ({f['mobile_number']}) @ {f['due_time']} — {f['followup_type']}")
    if overdue:
        lines.append("\n🔴 *Overdue:*")
        for f in overdue[:5]:
            lines.append(f"• {f['customer_name']} ({f['mobile_number']}) [Due: {f['due_date']}]")

    # 2. Today's Site Visits
    today_visits = []
    if vis_df is not None and not vis_df.empty:
        today_visits = vis_df[
            (vis_df["visit_date"] == today_str) &
            (vis_df["visit_status"].isin(["Visit Scheduled", "Visit Confirmed", "Rescheduled"]))
        ].to_dict("records")

    lines.append(f"\n🚗 *Today's Site Visits:* {len(today_visits)}")
    for v in today_visits:
        lines.append(f"• {v['visit_time']} — *{v['customer_name']}* at {v['project_name']} ({v['meeting_location']})")

    if not due_today and not overdue and not today_visits:
        lines.append("\n✅ Aaj koi pending follow-up ya site visit scheduled nahi hai.")

    return send_telegram_message("\n".join(lines))