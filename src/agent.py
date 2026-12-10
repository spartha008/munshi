"""The agent loop: Observe -> Normalise -> Reason -> Propose -> (owner OK) -> Act -> Learn.

Every inbound WhatsApp message from an onboarded shop goes through handle(). Replies are
built from the ledger and the rules; nothing is ordered unless the owner's own message says OK.
"""
from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from . import channels, clock, forecast, ledger, trace
from .db import iso, row, rows
from .tools import ordering
from .tools.bill import BillUnreadable, parse_bill
from .tools.names import learn_alias, new_item_from_bill, normalise_item, split_note
from .tools.owner import (ask_owner, close_question, open_question, promote_next, queued_count,
                          schedule_reminder, yes_no)
from .tools.stock import recent_bill_lines_expiring, score_expiry, update_stock


class Reply(str):
    """A text reply, optionally with up to three WhatsApp reply buttons: [(id, title), ...]."""
    buttons: list[tuple[str, str]] | None

    def __new__(cls, text: str, buttons: list[tuple[str, str]] | None = None):
        obj = super().__new__(cls, text)
        obj.buttons = buttons
        return obj


YES_NO = [("yes", "Yes"), ("no", "No")]
ORDER_BUTTONS = [("ok", "OK, send ✅"), ("edit", "Edit ✏️")]

# Words that approve an open order. Deliberately narrow: "done" or "sari" after a shelf walk must not
# send last week's list, and a bare "yes" counts only right after the proposal (see _last_out_is_order).
OK_WORDS = {"ok", "okay", "ok send", "send", "send it", "send order", "approve", "approved", "theek hai",
            "thik hai", "👍", "ok.", "ok!", "yes send", "haan bhejo", "bhejo", "kalisi"}
CANCEL_WORDS = {"cancel order", "cancel the order", "order cancel", "no order", "drop the order"}
# A forwarded bank / UPI message: an amount plus payment vocabulary. Never a shelf check.
AMOUNT_RE = re.compile(r"(?:rs\.?|inr|₹)\s*([\d,]+(?:\.\d{1,2})?)", re.I)
PAYMENT_RE = re.compile(r"\b(upi|imps|neft|credited|debited|paid to|received from|transaction id|txn|"
                        r"payment (?:successful|received|done)|ref(?:erence)? no)\b", re.I)
OUTGOING_RE = re.compile(r"\b(paid to|debited|sent to|payment (?:successful|done))\b", re.I)
INCOMING_RE = re.compile(r"\b(credited|received from|payment received)\b", re.I)
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

HELP = ("Send me:\n"
        "• a photo of each distributor bill\n"
        "• a voice note or text of what ran out (\"Maggi khatam, Parle-G do bache\")\n"
        "• forwarded UPI payment SMS\n"
        "Type:\n"
        "• \"order\" for this week's order, \"expiry\" for stock at risk, \"stock\" for what's low\n"
        "• \"scheme namkeen 12+1\" to check a salesman's offer\n"
        "• \"udhaar Ramesh 500\" / \"Ramesh paid 300\" for customer credit\n"
        "• \"cash 3800\", \"budget 5000\", \"dues 400\", \"settings\"\n"
        "Nothing is ordered without your OK.")


@dataclass
class Inbound:
    kind: str                       # text | voice | image | upi
    text: str = ""
    image: bytes | None = None
    media_type: str | None = None
    media_path: str | None = None
    wa_message_id: str | None = None


def log_message(conn, shop_id, direction, kind, body, media_path=None, wa_message_id=None) -> int:
    cur = conn.execute("INSERT INTO message (shop_id, direction, kind, body, media_path, wa_message_id, created_at) "
                       "VALUES (?,?,?,?,?,?,?)",
                       (shop_id, direction, kind, body, media_path, wa_message_id, iso(clock.now())))
    return cur.lastrowid


def _last_out_is_order(conn, shop_id: str) -> bool:
    """True when Munshi's latest message to this owner was an order proposal or an edit of one."""
    last = row(conn, "SELECT body FROM message WHERE shop_id=? AND direction='out' ORDER BY id DESC LIMIT 1", shop_id)
    body = (last or {}).get("body") or ""
    return "order ready" in body or body.startswith("Updated:")


def _logged_body(msg: Inbound) -> str:
    """What the message log keeps. A forwarded payment SMS is reduced to its amount: no payer names."""
    if msg.kind == "image":
        return msg.text or "[bill photo]"
    text = msg.text or ""
    if msg.kind == "upi" or (PAYMENT_RE.search(text) and AMOUNT_RE.search(text)):
        m = AMOUNT_RE.search(text)
        direction = "paid out" if (OUTGOING_RE.search(text) and not INCOMING_RE.search(text)) else "received"
        return f"[payment SMS: ₹{m.group(1)} {direction}]" if m else "[payment SMS]"
    return text


def handle(conn, shop_id: str, msg: Inbound) -> list[Reply]:
    body = _logged_body(msg)
    mid = log_message(conn, shop_id, "in", msg.kind, body, msg.media_path, msg.wa_message_id)
    token = trace.bind(conn, shop_id, mid)
    if msg.kind == "voice":
        trace.log("speech_to_text", {"source": "voice note"}, {"transcript": msg.text})
    try:
        replies = [r if isinstance(r, Reply) else Reply(r) for r in _route(conn, shop_id, msg)]
    except Exception as e:  # noqa: BLE001 - the owner gets a plain reply, the trace gets the detail
        trace.log("agent.error", {"text": msg.text}, {"error": f"{type(e).__name__}: {e}"})
        replies = [Reply("Sorry, something went wrong on my side. Please try again.")]
    finally:
        trace.unbind(token)
    for r in replies:
        log_message(conn, shop_id, "out", "text", str(r))
    return replies


def run_job(conn, shop_id: str, label: str, fn) -> list[Reply]:
    """Scheduled work (no inbound message): traced and logged like a turn."""
    mid = log_message(conn, shop_id, "in", "system", label)
    token = trace.bind(conn, shop_id, mid)
    try:
        replies = [r if isinstance(r, Reply) else Reply(r) for r in fn()]
    finally:
        trace.unbind(token)
    for r in replies:
        log_message(conn, shop_id, "out", "text", str(r))
    return replies


def morning(conn, shop_id: str) -> list[Reply]:
    """Salesman-day morning: propose the order."""
    return run_job(conn, shop_id, "⏰ Salesman day, morning", lambda: on_order(conn, shop_id))


# --------------------------------------------------------------------------- #
# Routing
# --------------------------------------------------------------------------- #
def _route(conn, shop_id: str, msg: Inbound) -> list:
    if msg.kind == "image":
        return on_bill(conn, shop_id, msg)
    text = (msg.text or "").strip()
    if not text:
        return [HELP]
    if msg.kind == "upi" or (PAYMENT_RE.search(text) and AMOUNT_RE.search(text)):
        return on_upi(conn, shop_id, text)

    low = text.lower().strip()
    q = open_question(conn, shop_id)
    order = ordering.open_order(conn, shop_id)
    yn = yes_no(text)

    if order and low in CANCEL_WORDS:
        conn.execute("UPDATE orders SET status='cancelled', summary='cancelled by owner' WHERE order_id=?",
                     (order["order_id"],))
        return ["Cancelled. Nothing was sent. Say \"order\" whenever you want a fresh list."]
    if order and low in OK_WORDS:
        return on_approve(conn, shop_id, order, text)
    if q and yn:
        return on_answer(conn, shop_id, q, yn)
    if order and yn == "yes" and _last_out_is_order(conn, shop_id):
        return on_approve(conn, shop_id, order, text)
    if order and (yn == "no" or low == "edit"):
        return ["Okay, nothing is sent. Tell me the change, like \"maggi 36\", \"remove lays\" or "
                "\"add surf 3\". Say \"cancel order\" to drop it, or \"order\" for a fresh list."]

    m = re.match(r"^salesman\s+(?:day\s+)?(\w+)$", low)
    if m and m.group(1)[:3] in {d[:3] for d in DAYS}:
        return on_salesman_day(conn, shop_id, m.group(1))
    if re.match(r"^(order|aaj ka order|nale order|salesman|order ready|new order)\b", low):
        return on_order(conn, shop_id)
    m = re.match(r"^scheme\s+(.+?)\s+(\d+)\s*\+\s*(\d+)$", low)
    if m:
        return on_scheme(conn, shop_id, m.group(1), int(m.group(2)), int(m.group(3)))
    m = re.match(r"^(budget|cash|dues)\s*(?:is|=)?\s*₹?\s*([\d,]+)$", low)
    if m:
        return on_money(conn, shop_id, m.group(1), float(m.group(2).replace(",", "")))
    m = (re.match(r"^(?:udhaar|udhar|credit|saala|khata)\s+([a-z][\w .]*?)\s+₹?\s*([\d,]+)$", low)
         or re.match(r"^([a-z][\w .]*?)\s+(?:udhaar|udhar|credit)\s+₹?\s*([\d,]+)$", low))
    if m:
        return on_udhaar(conn, shop_id, m.group(1), float(m.group(2).replace(",", "")))
    m = re.match(r"^([a-z][\w .]*?)\s+(?:paid|ne|diya|ne diya|kotta|kottaru|returned)\s*₹?\s*([\d,]+)"
                 r"(?:\s*(?:diya|kotta|kottaru|paid))?$", low)
    if m and row(conn, "SELECT 1 FROM udhaar WHERE shop_id=? AND lower(customer)=? AND status='open'",
                 shop_id, m.group(1).strip()):
        return on_paid(conn, shop_id, m.group(1), float(m.group(2).replace(",", "")))
    if low in {"udhaar", "udhar", "khata", "credit"}:
        return on_udhaar_list(conn, shop_id)
    m = re.match(r"^distributor\s+(.+?)(?:\s+(\+?[\d ]{10,15}))?$", text, re.I)
    if m:
        return on_distributor(conn, shop_id, m.group(1), m.group(2))
    m = re.match(r"^(?:language|bhasha|bhashe)\s+(\w+)$", low)
    if m:
        return on_language(conn, shop_id, m.group(1))
    if low in {"settings", "setting", "profile"}:
        return on_settings(conn, shop_id)
    if low in {"expiry", "expiry risk", "risk", "returns"}:
        return on_expiry(conn, shop_id)
    m = (re.match(r"^(?:expiry|exp)\s+(.+?)\s+(?:on\s+)?(\d{1,2}(?:st|nd|rd|th)?\s+[a-z]{3,9}(?:\s+\d{2,4})?|[a-z]{3,9}\s+\d{1,4}(?:\s+\d{2,4})?|\d{4}-\d{2}(?:-\d{2})?|\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?)$", low)
         or re.match(r"^(.+?)\s+(?:expires?|expiry|exp)\s+(?:on\s+)?(.+)$", low))
    if m:
        return on_set_expiry(conn, shop_id, m.group(1), m.group(2))
    if low in {"stock", "low stock", "what's low", "kam"}:
        return on_stock(conn, shop_id)
    m = re.match(r"^(festival|christmas|new year|sankranti|ugadi|eid|varamahalakshmi|ganesha|dasara|deepavali|diwali)"
                 r"\b", low)
    if m:
        name = {"diwali": "deepavali"}.get(m.group(1), m.group(1))
        return on_festival(conn, shop_id, None if name == "festival" else name)
    if low == "pool":
        return on_pool(conn, shop_id)
    if low in {"help", "?", "hi", "hello", "namaskara", "namaste", "menu", "start"}:
        return [HELP]
    m = re.match(r"^(.+?)\s+(?:is|=|matlab)\s+(.+)$", text, re.I)
    if m and _is_pending_bill_name(conn, shop_id, m.group(1)):
        return on_teach(conn, shop_id, m.group(1), m.group(2))
    if order:
        edits = _parse_edits(conn, shop_id, text)
        if edits is not None:
            return on_edit(conn, shop_id, order, edits)
    return on_shelf_check(conn, shop_id, text, msg.kind)


# --------------------------------------------------------------------------- #
# Formatting helpers
# --------------------------------------------------------------------------- #
def _r(x: float) -> str:
    return f"₹{x:,.0f}"


def _d(s: str) -> str:
    return datetime.fromisoformat(s[:10]).strftime("%d %b").lstrip("0")


def _expiry_label(r: dict) -> str:
    when = _d(r["expiry"])
    return f"~{when} (estimated)" if r.get("estimated") else when


_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
    "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


def _smart_year_date(m: int, d: int, today: date) -> date | None:
    for y in (today.year, today.year + 1):
        try:
            cand = date(y, m, d)
        except ValueError:
            return None
        if y == today.year and cand < today - timedelta(days=7):
            continue
        return cand
    return None


def _parse_owner_date(text: str, today: date | None = None) -> str | None:
    """Parse '25 dec', '15 jan 2027', '12/26', '25/12/2026', '2026-12-25' into YYYY-MM-DD or YYYY-MM."""
    today = today or clock.today()
    s = re.sub(r"\b(\d{1,2})(?:st|nd|rd|th)\b", r"\1", text.strip().lower()).strip(".,")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        try:
            date.fromisoformat(s)
            return s
        except ValueError:
            return None
    if re.fullmatch(r"\d{4}-\d{2}", s):
        y, m = int(s[:4]), int(s[5:7])
        return s if 1 <= m <= 12 else None
    m_num = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?", s)
    if m_num:
        a, b, c = int(m_num.group(1)), int(m_num.group(2)), m_num.group(3)
        if c is not None:
            y = int(c) + (2000 if len(c) == 2 else 0)
            try:
                return date(y, b, a).isoformat()
            except ValueError:
                return None
        if 1 <= a <= 12 and b >= 24:  # MM/YY printed on packs
            return f"{2000 + b:04d}-{a:02d}"
        if 1 <= a <= 12 and b >= 2024:  # MM/YYYY
            return f"{b:04d}-{a:02d}"
        cand = _smart_year_date(b, a, today)
        return cand.isoformat() if cand else None
    m_dmy = re.fullmatch(r"(\d{1,2})\s+([a-z]+)(?:\s+(\d{2,4}))?", s)
    if m_dmy and m_dmy.group(2) in _MONTHS:
        d, mo, y_s = int(m_dmy.group(1)), _MONTHS[m_dmy.group(2)], m_dmy.group(3)
        if y_s:
            y = int(y_s) + (2000 if len(y_s) == 2 else 0)
            try:
                return date(y, mo, d).isoformat()
            except ValueError:
                return None
        cand = _smart_year_date(mo, d, today)
        return cand.isoformat() if cand else None
    m_mdy = re.fullmatch(r"([a-z]+)\s+(\d{1,4})(?:\s+(\d{2,4}))?", s)
    if m_mdy and m_mdy.group(1) in _MONTHS:
        mo, n, y_s = _MONTHS[m_mdy.group(1)], int(m_mdy.group(2)), m_mdy.group(3)
        if y_s is None and n >= 24:
            y = n + (2000 if n < 100 else 0)
            return f"{y:04d}-{mo:02d}"
        if y_s:
            y = int(y_s) + (2000 if len(y_s) == 2 else 0)
            try:
                return date(y, mo, n).isoformat()
            except ValueError:
                return None
        cand = _smart_year_date(mo, n, today)
        return cand.isoformat() if cand else None
    return None


def _cover_text(cover: float) -> str:
    if math.isinf(cover):
        return "no recent sales"
    if cover <= 0.05:
        return "out of stock"
    if cover < 1:
        hours = max(1, round(cover * 12))  # a shop day is ~12 hours
        return f"about {hours} hour{'s' if hours != 1 else ''} of stock"
    return f"about {cover:.0f} day{'s' if round(cover) != 1 else ''} of stock"


def _short(name: str) -> str:
    return re.sub(r"\s+\d+\s*(g|kg|ml|l|L)$", "", name).replace("2-Minute Noodles ", "")


def _question_reply(q: dict | None, prefix: str = "") -> list[Reply]:
    return [Reply(prefix + q["text"], YES_NO)] if q else []


# --------------------------------------------------------------------------- #
# Observe: bill photo
# --------------------------------------------------------------------------- #
def on_bill(conn, shop_id: str, msg: Inbound) -> list:
    # The same photo sent twice (a retry, a nervous owner) must not double the stock.
    digest = hashlib.sha256(msg.image or b"").hexdigest() if msg.image else None
    if digest:
        seen = row(conn, "SELECT bill_date, bill_total, created_at FROM bill WHERE shop_id=? AND image_hash=? "
                         "ORDER BY bill_id DESC LIMIT 1", shop_id, digest)
        if seen:
            when = f" of {_d(seen['bill_date'])}" if seen["bill_date"] else ""
            return [f"I've already read this bill{when} ({_r(seen['bill_total'] or 0)}), so I haven't added it again."]
    try:
        data = parse_bill(msg.image or b"", msg.media_type or "image/jpeg")
    except BillUnreadable as e:
        return [str(e)]

    now = clock.now()
    received = iso(now)
    if data.get("bill_date"):
        try:
            d = datetime.fromisoformat(data["bill_date"]).replace(hour=11)
            if d <= now and (now - d).days <= 120:
                received = iso(d)
        except ValueError:
            pass

    cur = conn.execute("""INSERT INTO bill (shop_id, distributor, bill_date, bill_total, lines_total, reconciled,
                          extractor, image_path, image_hash, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                       (shop_id, data.get("distributor"), data.get("bill_date"), data.get("bill_total"),
                        data.get("lines_total"), int(bool(data.get("reconciled"))), data.get("extractor"),
                        msg.media_path, digest, iso(now)))
    bill_id = cur.lastrowid

    events, pending, new_items, bill_schemes = [], [], [], []
    for it in data.get("items", []):
        if not it.get("name") or not it.get("qty"):
            continue
        r = normalise_item(conn, shop_id, it["name"], item_only=True)
        sku = r["sku_id"]
        if not sku and not r.get("guess"):
            sku = new_item_from_bill(conn, shop_id, it, data.get("bill_date"))
            new_items.append(it["name"])
        elif not sku:
            pending.append((it, r))
        free = 0
        m = re.match(r"^\s*(\d+)\s*\+\s*(\d+)\s*$", it.get("scheme") or "")
        if m and int(m.group(1)):
            buy_n, free_m = int(m.group(1)), int(m.group(2))
            free = (int(it["qty"]) // buy_n) * free_m
            if sku and free_m > 0:
                bill_schemes.append((sku, buy_n, free_m))
        events.append({"type": "purchase", "bill_id": bill_id, "sku_id": sku, "printed_name": it["name"],
                       "qty": it["qty"], "free_qty": free, "unit_price": it.get("unit_price"),
                       "batch": it.get("batch"), "expiry": it.get("expiry"), "scheme_terms": it.get("scheme"),
                       "received_on": received})
        if sku and it.get("mrp"):
            conn.execute("UPDATE item SET mrp=? WHERE sku_id=? AND shop_id=?", (it["mrp"], sku, shop_id))
    update_stock(conn, shop_id, events)
    dist_id = _remember_distributor(conn, shop_id, data.get("distributor"))

    scheme_notes = []
    for sku, buy_n, free_m in bill_schemes:
        res = _record_bill_scheme(conn, shop_id, dist_id, sku, buy_n, free_m, received)
        if res and res["verdict"].verdict in ("SKIP", "POOL"):
            v = res["verdict"]
            tag = "skip next time" if v.verdict == "SKIP" else "consider splitting"
            scheme_notes.append(f"• {_short(res['name'])} {buy_n}+{free_m} ({tag}): {v.reason}.")

    near = recent_bill_lines_expiring(conn, bill_id, within_days=20)
    n = len(events)
    total = data.get("bill_total") or data.get("lines_total") or 0
    head = f"Got it: {n} items from {data.get('distributor') or 'the distributor'}"
    if data.get("bill_date"):
        head += f", bill of {_d(data['bill_date'])}"
    head += f", {_r(total)}."
    if near:
        parts = [f"{_short(p['canonical_name'] or p['printed_name'])} ×{p['qty']:.0f}" for p in near]
        head += f" {len(near)} expire within 20 days — " + ", ".join(parts) + "."
    if new_items:
        head += f" {len(new_items)} new item{'s' if len(new_items) > 1 else ''} added to your list."
    replies: list = [head]

    risks = [r for r in score_expiry(conn, shop_id) if r["days_to_expiry"] <= 30]
    if risks:
        lines = [f"• {_short(r['name'])}: {r['at_risk_units']:.0f} won't sell before {_expiry_label(r)} "
                 f"({_r(r['rupees_at_risk'])}) → {r['text']}" for r in risks]
        replies.append(f"{_r(sum(r['rupees_at_risk'] for r in risks))} may expire on the shelf:\n" + "\n".join(lines))
        _schedule_returns(conn, shop_id, risks, data.get("distributor") or "the distributor")
    if scheme_notes:
        replies.append("Scheme watch on this bill:\n" + "\n".join(scheme_notes))

    asked = None
    if not data.get("reconciled") and data.get("bill_total"):
        asked = ask_owner(conn, shop_id, f"The lines add up to {_r(data['lines_total'])} but the bill says "
                                         f"{_r(data['bill_total'])}. Is {_r(data['bill_total'])} right?",
                          "bill_total", {"bill_id": bill_id}) or asked
    for it, r in pending:
        ids = [p["id"] for p in rows(conn, "SELECT id FROM purchase WHERE bill_id=? AND printed_name=? "
                                           "AND status='pending'", bill_id, it["name"])]
        asked = ask_owner(conn, shop_id, r["question"], "bill_alias",
                          {"printed_name": it["name"], "guess": r.get("guess"), "purchase_ids": ids,
                           "line": it, "bill_date": data.get("bill_date")}) or asked
    replies += _question_reply(asked, "One question: ")
    waiting = queued_count(conn, shop_id)
    if waiting:
        replies.append(f"({waiting} more question{'s' if waiting > 1 else ''} saved for later — "
                       "I ask at most three a day.)")
    return replies


def _schedule_returns(conn, shop_id: str, risks: list[dict], distributor: str) -> list[str]:
    """Return-window reminders for stock that will expire on the shelf. Set as soon as the risk is seen,
    so a shop that never approves an order still gets them."""
    out = []
    for r in risks:
        if r["action"] == "return" and r["return_by"]:
            reason = f"return {r['at_risk_units']:.0f} {_short(r['name'])} to {distributor}"
            schedule_reminder(conn, shop_id, r["sku_id"], r["return_by"], reason, r["rupees_at_risk"])
            when = "today" if r["return_by"] == clock.today().isoformat() else f"before {_d(r['return_by'])}"
            out.append(f"{reason} {when}, when the return window closes")
    return out


def _remember_distributor(conn, shop_id: str, name: str | None) -> int | None:
    if not name or not name.strip():
        return None
    clean = name.strip()
    shop = row(conn, "SELECT * FROM shop WHERE shop_id=?", shop_id)
    existing = row(conn, "SELECT distributor_id FROM distributor WHERE shop_id=? AND lower(trim(name))=?",
                   shop_id, clean.lower())
    if existing:
        dist_id = existing["distributor_id"]
    else:
        cur = conn.execute("INSERT INTO distributor (shop_id, name) VALUES (?,?)", (shop_id, clean))
        dist_id = cur.lastrowid
    if shop and not shop["distributor_id"]:
        conn.execute("UPDATE shop SET distributor_id=? WHERE shop_id=?", (dist_id, shop_id))
    return dist_id


def _record_bill_scheme(conn, shop_id: str, dist_id: int | None, sku_id: str,
                        buy_n: int, free_m: int, offered_on: str) -> dict | None:
    """Record a scheme seen on a bill so 14-day sell-through learning and warnings cover it too."""
    if buy_n <= 0 or free_m <= 0:
        return None
    existing = row(conn, """SELECT scheme_id FROM scheme WHERE shop_id=? AND sku_id=? AND buy_n=? AND free_m=?
                            AND offered_on=? LIMIT 1""", shop_id, sku_id, buy_n, free_m, offered_on)
    if existing:
        return None
    cur = conn.execute("""INSERT INTO scheme (shop_id, distributor_id, sku_id, buy_n, free_m, offered_on)
                          VALUES (?,?,?,?,?,?)""", (shop_id, dist_id, sku_id, buy_n, free_m, offered_on))
    sc = row(conn, "SELECT * FROM scheme WHERE scheme_id=?", cur.lastrowid)
    s = ledger.item_state(conn, shop_id, ledger.item_by_sku(conn, sku_id))
    if s.velocity > 0:
        v = ordering.evaluate_scheme(conn, shop_id, sc, s)
        return {"name": s.name, "buy_n": buy_n, "free_m": free_m, "verdict": v}
    return None


# --------------------------------------------------------------------------- #
# Observe: voice / text shelf check
# --------------------------------------------------------------------------- #
def on_shelf_check(conn, shop_id: str, text: str, kind: str) -> list:
    events, done, unknown = [], [], []
    asked = None
    # A shelf note names a handful of items; anything longer is not a shelf note.
    phrases = [p for p in split_note(text) if re.search(r"[A-Za-zऀ-෿]", p)][:8]
    for phrase in phrases:
        r = normalise_item(conn, shop_id, phrase)
        if r["sku_id"] and r["action"] in {"sold_out", "count", "running_low"}:
            events.append({"type": "shelf_check", "sku_id": r["sku_id"], "status": r["action"],
                           "count": 0 if r["action"] == "sold_out" else r["qty"], "source": kind, "raw": phrase})
            done.append(r)
        elif not r["sku_id"] and r.get("guess") and r["action"] != "unknown":
            asked = ask_owner(conn, shop_id, r["question"], "shelf_alias",
                              {"phrase": r["phrase"], "guess": r.get("guess"), "action": r["action"],
                               "qty": r["qty"]}) or asked
        elif not r["sku_id"] and r["action"] != "unknown" and r["phrase"]:
            unknown.append(r["phrase"])
    replies: list = []
    if events:
        update_stock(conn, shop_id, events)
        lines = []
        for r in done:
            s = ledger.item_state(conn, shop_id, ledger.item_by_sku(conn, r["sku_id"]))
            if r["action"] == "sold_out":
                lines.append(f"• {s.name}: sold out." + (f" Sells ~{s.velocity:.1f}/day, so it goes first on "
                                                         "the next order." if s.velocity > 0 else ""))
            elif r["action"] == "running_low":
                lines.append(f"• {s.name}: running low, {_cover_text(s.cover_days)}.")
            else:
                lines.append(f"• {s.name}: {r['qty']:.0f} left, {_cover_text(s.cover_days)}"
                             + (f" at ~{s.velocity:.1f}/day." if s.velocity > 0 else "."))
        replies.append("Noted:\n" + "\n".join(lines))
    if unknown:
        replies.append(f"I don't know '{unknown[0]}' yet. Say it with the brand and size, "
                       "e.g. \"Good Day 100g khatam\" — or send the bill it came on.")
    replies += _question_reply(asked)
    if not replies:
        replies = ["I didn't catch an item there. Try \"Maggi khatam, Parle-G do bache\", or say \"help\"."]
    return replies


# --------------------------------------------------------------------------- #
# Learn: answers to yes/no questions
# --------------------------------------------------------------------------- #
def _learned_item_for(conn, shop_id: str, name: str) -> str | None:
    """The SKU of an item Munshi created from this shop's bill for `name`, if any."""
    r = row(conn, """SELECT a.sku_id FROM alias a JOIN item i ON i.sku_id = a.sku_id
                     WHERE a.shop_id=? AND a.phrase=? AND i.shop_id=?""", shop_id, name.strip().lower(), shop_id)
    return r["sku_id"] if r else None


def _is_pending_bill_name(conn, shop_id: str, name: str) -> bool:
    """A name the owner can teach: a bill line waiting for an answer, or an item Munshi made up from a bill."""
    pending = row(conn, "SELECT 1 FROM purchase WHERE shop_id=? AND status='pending' AND lower(printed_name)=?",
                  shop_id, name.strip().lower())
    return bool(pending) or _learned_item_for(conn, shop_id, name) is not None


def _merge_learned_item(conn, shop_id: str, learned_sku: str, target_sku: str) -> None:
    """'Maggi Noodles (Pack) is Maggi 70g': fold a bill-made item into the real SKU, history included."""
    for table in ("purchase", "shelf_check", "order_line"):
        conn.execute(f"UPDATE {table} SET sku_id=? WHERE sku_id=?", (target_sku, learned_sku))
    conn.execute("UPDATE alias SET sku_id=? WHERE sku_id=?", (target_sku, learned_sku))
    conn.execute("UPDATE scheme SET sku_id=? WHERE sku_id=?", (target_sku, learned_sku))
    conn.execute("DELETE FROM sales_estimate WHERE sku_id=?", (learned_sku,))
    conn.execute("DELETE FROM item WHERE sku_id=? AND shop_id=?", (learned_sku, shop_id))
    trace.log("merge_item", {"from": learned_sku}, {"into": target_sku})


def _confirm_bill_alias(conn, shop_id: str, printed: str, sku_id: str) -> str:
    learn_alias(conn, shop_id, printed, sku_id, "bill")
    pending_rows = rows(conn, """SELECT p.*, b.distributor FROM purchase p LEFT JOIN bill b ON b.bill_id=p.bill_id
                                 WHERE p.shop_id=? AND p.status='pending' AND lower(p.printed_name)=?""",
                        shop_id, printed.lower())
    conn.execute("UPDATE purchase SET sku_id=?, status='ok' WHERE shop_id=? AND status='pending' "
                 "AND lower(printed_name)=?", (sku_id, shop_id, printed.lower()))
    update_stock(conn, shop_id, [])
    shop = row(conn, "SELECT distributor_id FROM shop WHERE shop_id=?", shop_id)
    for p in pending_rows:
        m = re.match(r"^\s*(\d+)\s*\+\s*(\d+)\s*$", p.get("scheme_terms") or "")
        if m and int(m.group(1)) > 0 and int(m.group(2)) > 0:
            dist_id = _remember_distributor(conn, shop_id, p.get("distributor")) or (shop and shop["distributor_id"])
            _record_bill_scheme(conn, shop_id, dist_id, sku_id, int(m.group(1)), int(m.group(2)), p["received_on"])
    item = ledger.item_by_sku(conn, sku_id)
    return f"Saved: '{printed}' = {item['canonical_name']}. Counted in stock, and I won't ask again."


def on_answer(conn, shop_id: str, q: dict, yn: str) -> list:
    p = q["payload"]
    close_question(conn, q["id"], yn)
    replies: list = []
    if q["kind"] == "bill_alias":
        if yn == "yes" and p.get("guess"):
            replies.append(_confirm_bill_alias(conn, shop_id, p["printed_name"], p["guess"]))
        else:
            sku = new_item_from_bill(conn, shop_id, p.get("line") or {"name": p["printed_name"]}, p.get("bill_date"))
            conn.execute("UPDATE purchase SET sku_id=?, status='ok' WHERE shop_id=? AND status='pending' "
                         "AND lower(printed_name)=?", (sku, shop_id, p["printed_name"].lower()))
            update_stock(conn, shop_id, [])
            replies.append(f"Okay, I've added '{p['printed_name']}' as a new item.")
    elif q["kind"] == "shelf_alias":
        if yn == "yes" and p.get("guess"):
            learn_alias(conn, shop_id, p["phrase"], p["guess"], "voice")
            word = ("khatam" if p["action"] == "sold_out" else "kam" if p["action"] == "running_low"
                    else f"{p['qty']:.0f} left")
            replies += on_shelf_check(conn, shop_id, f"{p['phrase']} {word}", "voice")
        else:
            replies.append("Okay, ignored. Say it again with the brand name and I'll learn it.")
    elif q["kind"] == "pool_offer":
        other = row(conn, "SELECT * FROM shop WHERE shop_id=?", p["from_shop"])
        me = row(conn, "SELECT * FROM shop WHERE shop_id=?", shop_id)
        sc = row(conn, "SELECT s.*, i.canonical_name AS name FROM scheme s JOIN item i ON i.sku_id=s.sku_id "
                       "WHERE scheme_id=?", p["scheme_id"])
        if yn == "yes" and other and sc:
            replies.append(f"Great. {other['name']} ({other['locality']}) will split {sc['name']} "
                           f"{sc['buy_n']}+{sc['free_m']} with you. Their WhatsApp: +{other['owner_phone']}.")
            try:
                from . import channels
                channels.get_transport().send_text(
                    other["owner_phone"],
                    f"{me['name']} ({me['locality']}) agreed to split {sc['name']} {sc['buy_n']}+{sc['free_m']}. "
                    f"Their WhatsApp: +{me['owner_phone']}.",
                    channel=other.get("channel"))
            except Exception as e:  # noqa: BLE001 - best effort; the trace shows it
                trace.log("pool_notify.failed", {"to": "requesting shop"}, {"error": str(e)})
        else:
            replies.append("Okay, I'll let them know it's a no.")
            if other and sc:
                try:
                    from . import channels
                    channels.get_transport().send_text(
                        other["owner_phone"],
                        f"The nearby shop can't split {sc['name']} {sc['buy_n']}+{sc['free_m']} this time. "
                        "Buy only what you'll sell, or skip the scheme.", channel=other.get("channel"))
                except Exception as e:  # noqa: BLE001
                    trace.log("pool_notify.failed", {"to": "requesting shop"}, {"error": str(e)})
    elif q["kind"] == "expiry_alias":
        if yn == "yes" and p.get("guess"):
            learn_alias(conn, shop_id, p["phrase"], p["guess"], "text")
            replies += _apply_expiry(conn, shop_id, p["guess"], p["expiry"])
        else:
            replies.append("Okay, ignored. Say it with the brand name, e.g. \"expiry real juice 25 dec\".")
    elif q["kind"] == "bill_total":
        if yn == "yes":
            conn.execute("UPDATE bill SET reconciled=1 WHERE bill_id=?", (p["bill_id"],))
            replies.append("Thanks, total confirmed.")
        else:
            replies.append("Okay. Please send a clearer photo of the bill and I'll read it again.")
    replies += _question_reply(promote_next(conn, shop_id), "Next question: ")
    return replies


def on_teach(conn, shop_id: str, printed: str, item_text: str) -> list:
    r = normalise_item(conn, shop_id, item_text, item_only=True)
    sku = r["sku_id"] or r.get("guess")
    if not sku:
        return [f"I couldn't find '{item_text}'. Try the brand and pack size."]
    learned = _learned_item_for(conn, shop_id, printed)
    if learned and learned != sku:
        _merge_learned_item(conn, shop_id, learned, sku)
    for q in rows(conn, "SELECT id FROM question WHERE shop_id=? AND status IN ('open','queued') "
                        "AND kind='bill_alias' AND payload LIKE ?", shop_id, f'%{printed.strip()}%'):
        close_question(conn, q["id"], f"taught: {sku}")
    return [_confirm_bill_alias(conn, shop_id, printed.strip(), sku)] + _question_reply(promote_next(conn, shop_id))


# --------------------------------------------------------------------------- #
# Reason + Propose: the order
# --------------------------------------------------------------------------- #
def _format_order(conn, shop_id: str, d: dict) -> list:
    shop = row(conn, "SELECT * FROM shop WHERE shop_id=?", shop_id)
    b = d["budget"]
    if not d["lines"]:
        msg = "Nothing needs ordering this week — every item has enough stock."
        if not ledger.stocked_items(conn, shop_id):
            msg = ("I don't know your stock yet. Send me photos of your recent distributor bills and a voice note "
                   "of what's on the shelf, and I'll have an order ready.")
        return [msg]
    slow = [s for s in d["skipped"] if s["why"] == "slow"]
    day = shop["salesman_day"] or "This week's"
    head = f"{day} order ready: {_r(d['total'])} of your {_r(b['owner_cap'])} budget."
    if b["cap"] < b["owner_cap"]:
        head = (f"{day} order ready: {_r(d['total'])}. You can spend {_r(b['cap'])} this week "
                f"({_r(b['cash_on_hand'])} cash + {_r(b['expected_udhaar'])} likely udhaar back − "
                f"{_r(b['commitments'])} dues), under your {_r(b['owner_cap'])} cap.")
    if d.get("festivals"):
        head += f" Includes extra stock for {' and '.join(d['festivals'])}."
    if slow:
        head += f" {len(slow)} slow mover{'s' if len(slow) > 1 else ''} skipped."
    if d["refused"]:
        r0 = d["refused"][0]
        head += (f" {len(d['refused'])} scheme{'s' if len(d['refused']) > 1 else ''} refused — "
                 f"{_short(r0['name'])} {r0['buy_n']}+{r0['free_m']} "
                 f"would lock {_r(r0['cash_locked'])} for {r0['cover_days']} days.")
    head += " Reply OK or edit."

    lines = []
    for i, l in enumerate(d["lines"], 1):
        free = f" + {l['free_qty']} free" if l["free_qty"] else ""
        lines.append(f"{i}. {l['name']} ×{l['qty']}{free} — {_r(l['cost'])}\n    {l['reason']}")
    extra = []
    if slow:
        extra.append("Skipped (slow): " + "; ".join(f"{s['name']} ({s['detail']})" for s in slow))
    for s in d["skipped"]:
        if s["why"] == "budget":
            extra.append(f"Left out (cash): {s['name']} — {s['detail']}")
    for r in d["refused"]:
        extra.append(f"Scheme refused: {r['name']} {r['buy_n']}+{r['free_m']} — {r['reason']}")
    for p in d["pools"]:
        extra.append(f"Scheme to share: {p['name']} {p['buy_n']}+{p['free_m']} — {p['reason']}. You take "
                     f"{p['you_take']}, a nearby Munshi shop takes {p['they_take']}. Reply \"pool\" to ask them.")
    extra.append("To change it, type like \"maggi 36\" or \"remove lays\".")
    return ["\n".join(lines) + "\n\n" + "\n".join(extra), Reply(head, ORDER_BUTTONS)]


def on_order(conn, shop_id: str) -> list:
    return _format_order(conn, shop_id, ordering.draft_order(conn, shop_id))


def _parse_edits(conn, shop_id: str, text: str) -> list[dict] | None:
    edits = []
    for seg in split_note(text):
        s = seg.strip().lower()
        m = (re.match(r"^(?:remove|cancel|delete|hatao|no)\s+(.+)$", s)
             or re.match(r"^(.+?)\s+(?:nahi|nahin|beda|remove|cancel|hatao|mat|venda)$", s))
        add = s.startswith("add ")
        if m:
            qty, phrase = 0, m.group(1)
        else:
            m = re.match(r"^(?:add\s+)?(.+?)\s+(?:x\s*)?(\d+)$", s) or re.match(r"^(?:add\s+)?(\d+)\s+(.+)$", s)
            if not m:
                return None
            a, b = m.groups()
            qty, phrase = (int(b), a) if b.isdigit() else (int(a), b)
        r = normalise_item(conn, shop_id, phrase, item_only=True)
        if not r["sku_id"]:
            return None
        edits.append({"sku_id": r["sku_id"], "qty": qty, "add": add})
    return edits or None


def on_edit(conn, shop_id: str, order: dict, edits: list[dict]) -> list:
    res = ordering.edit_order(conn, order["order_id"], edits)
    if not res["ok"]:
        return [f"That would make the order {_r(res['total'])}, over your {_r(res['cap'])} limit. Remove something "
                f"or raise the cap (\"budget {int(math.ceil(res['total'] / 100) * 100)}\")."]
    lines = ordering.order_lines(conn, order["order_id"])
    body = "\n".join(f"{i}. {l['name']} ×{l['qty']}" + (f" + {l['free_qty']} free" if l["free_qty"] else "")
                     for i, l in enumerate(lines, 1))
    return [Reply(f"Updated: {_r(res['total'])} of {_r(res['cap'])}.\n{body}", ORDER_BUTTONS)]


# --------------------------------------------------------------------------- #
# Owner approves -> Act
# --------------------------------------------------------------------------- #
def on_approve(conn, shop_id: str, order: dict, owner_text: str) -> list:
    ordering.approve_order(conn, order["order_id"], owner_text)
    sent = ordering.send_order(conn, order["order_id"])
    n = len(ordering.order_lines(conn, order["order_id"]))
    if sent["channel"] == "whatsapp":
        replies: list = [f"Sent to {sent['sent_to']} on WhatsApp: {n} items, {_r(sent['total'])}."]
    else:
        if not sent["has_phone"]:
            why = "I don't have their WhatsApp number yet (type \"distributor <name> <number>\")"
        elif sent["error_code"] in channels.OUTSIDE_WINDOW_ERRORS:
            why = "WhatsApp only lets me message them after they've messaged this number in the last 24 hours"
        else:
            why = "WhatsApp didn't deliver it just now"
        replies = [f"Order approved: {n} items, {_r(sent['total'])}. I couldn't send it to {sent['sent_to']} myself "
                   f"({why}), so here it is to forward:", sent["body"]]
    reminders = []
    for r in score_expiry(conn, shop_id):
        if r["action"] == "return" and r["return_by"]:
            reason = f"return {r['at_risk_units']:.0f} {_short(r['name'])} to {sent['sent_to']}"
            schedule_reminder(conn, shop_id, r["sku_id"], r["return_by"], reason, r["rupees_at_risk"])
            when = "today" if r["return_by"] == clock.today().isoformat() else f"before {_d(r['return_by'])}"
            reminders.append(f"{reason} {when}, when the return window closes")
    if reminders:
        replies.append("Reminder: " + "; ".join(reminders) + ". Hand them back with this delivery.")
    return replies


# --------------------------------------------------------------------------- #
# Money, settings, other intents
# --------------------------------------------------------------------------- #
def on_upi(conn, shop_id: str, text: str) -> list:
    m = AMOUNT_RE.search(text)
    if not m:
        return ["I couldn't read an amount in that SMS."]
    amount = float(m.group(1).replace(",", ""))
    if OUTGOING_RE.search(text) and not INCOMING_RE.search(text):
        # Money the shop paid out (e.g. to the distributor) is not a sale.
        payee = re.search(r"(?:paid|sent) to\s+([A-Za-z][A-Za-z .&]{1,40}?)(?:[.\n|]|$)", text, re.I)
        who = f" to {payee.group(1).strip().title()}" if payee else ""
        trace.log("read_payment_sms", {"sms": "<redacted>"}, {"amount": amount, "direction": "out"})
        return [f"That's a payment you made ({_r(amount)}{who}), not a sale, so I haven't counted it. "
                "Forward the SMS you get when a customer pays you, and I'll count those."]
    conn.execute("INSERT INTO upi_sale (shop_id, amount, received_at, raw) VALUES (?,?,?,?)",
                 (shop_id, amount, iso(clock.now()), None))  # amounts only, never sender names
    shop = row(conn, "SELECT cash_on_hand FROM shop WHERE shop_id=?", shop_id)
    cash_note = ""
    if shop and shop["cash_on_hand"] is not None:
        new_cash = shop["cash_on_hand"] + amount
        conn.execute("UPDATE shop SET cash_on_hand=? WHERE shop_id=?", (new_cash, shop_id))
        cash_note = f" Cash + UPI now: {_r(new_cash)}."
    trace.log("read_upi_sms", {"sms": "<redacted>"}, {"amount": amount})
    tot = conn.execute("SELECT COUNT(*), COALESCE(SUM(amount),0) FROM upi_sale WHERE shop_id=? "
                       "AND substr(received_at,1,10)=?", (shop_id, clock.today().isoformat())).fetchone()
    return [f"✓ {_r(amount)} UPI payment noted. Today so far: {_r(tot[1])} from {tot[0]} payment"
            f"{'s' if tot[0] != 1 else ''}.{cash_note} (Only amounts are kept, never names.)"]


def on_money(conn, shop_id: str, which: str, amount: float) -> list:
    col = {"budget": "cash_budget", "cash": "cash_on_hand", "dues": "commitments"}[which]
    conn.execute(f"UPDATE shop SET {col}=? WHERE shop_id=?", (amount, shop_id))
    trace.log(f"set_{col}", {"owner_said": amount}, {col: amount})
    msg = {"budget": f"Done: your order cap is now {_r(amount)}.",
           "cash": f"Noted: {_r(amount)} cash in the galla.",
           "dues": f"Noted: {_r(amount)} of bills to pay this week."}[which]
    order = ordering.open_order(conn, shop_id)
    if not order:
        return [msg]
    if order["status"] == "edited":
        # Keep the owner's edits; only re-check them against the new limit.
        cap = ordering.budget_for(conn, shop_id).cap
        conn.execute("UPDATE orders SET budget_cap=? WHERE order_id=?", (cap, order["order_id"]))
        if order["budget_used"] > cap + 0.01:
            return [msg + f" Your edited order is {_r(order['budget_used'])}, over this week's limit of {_r(cap)}. "
                          "Remove something, or say \"order\" for a fresh list."]
        return [Reply(msg + f" Your edited order ({_r(order['budget_used'])}) still fits within {_r(cap)}.",
                      ORDER_BUTTONS)]
    return [msg + " Here's the order again:"] + on_order(conn, shop_id)


def on_udhaar(conn, shop_id: str, customer: str, amount: float) -> list:
    name = customer.strip().title()
    conn.execute("INSERT INTO udhaar (shop_id, customer, amount, given_on) VALUES (?,?,?,?)",
                 (shop_id, name, amount, clock.today().isoformat()))
    trace.log("udhaar_given", {"customer": name}, {"amount": amount})
    total = conn.execute("SELECT COALESCE(SUM(amount),0) FROM udhaar WHERE shop_id=? AND status='open' "
                         "AND customer=?", (shop_id, name)).fetchone()[0]
    return [f"Noted: {_r(amount)} udhaar to {name}. {name} now owes {_r(total)}."]


def on_paid(conn, shop_id: str, customer: str, amount: float) -> list:
    left = amount
    entries = rows(conn, "SELECT * FROM udhaar WHERE shop_id=? AND lower(customer)=? AND status='open' "
                         "ORDER BY given_on", shop_id, customer.strip().lower())
    for u in entries:
        if left <= 0:
            break
        pay = min(left, u["amount"])
        rest = u["amount"] - pay
        conn.execute("UPDATE udhaar SET amount=?, status=? WHERE id=?", (rest, "open" if rest > 0.5 else "paid", u["id"]))
        left -= pay
    name = entries[0]["customer"] if entries else customer.title()
    owes = conn.execute("SELECT COALESCE(SUM(amount),0) FROM udhaar WHERE shop_id=? AND status='open' "
                        "AND lower(customer)=?", (shop_id, customer.strip().lower())).fetchone()[0]
    trace.log("udhaar_paid", {"customer": name}, {"amount": amount, "still_owes": owes})
    return [f"Noted: {name} paid {_r(amount)}." + (f" Still owes {_r(owes)}." if owes > 0.5 else " All clear now.")]


def on_udhaar_list(conn, shop_id: str) -> list:
    entries = rows(conn, "SELECT customer, SUM(amount) AS amt, MIN(given_on) AS since FROM udhaar WHERE shop_id=? "
                         "AND status='open' GROUP BY customer ORDER BY amt DESC", shop_id)
    if not entries:
        return ["No udhaar outstanding. Add one with \"udhaar Ramesh 500\"."]
    b = ordering.budget_for(conn, shop_id)
    lines = [f"• {e['customer']}: {_r(e['amt'])} (since {_d(e['since'])})" for e in entries]
    return [f"Udhaar outstanding: {_r(sum(e['amt'] for e in entries))}. About {_r(b.expected_udhaar)} is likely "
            f"back this week.\n" + "\n".join(lines)]


def on_salesman_day(conn, shop_id: str, day: str) -> list:
    full = next(d for d in DAYS if d.startswith(day[:3])).title()
    conn.execute("UPDATE shop SET salesman_day=? WHERE shop_id=?", (full, shop_id))
    return [f"Done: I'll have the order ready on {full} mornings."]


def on_distributor(conn, shop_id: str, name: str, phone: str | None) -> list:
    from .onboarding import clean_phone
    clean = name.strip()
    shop = row(conn, "SELECT * FROM shop WHERE shop_id=?", shop_id)
    ph = clean_phone(phone) if phone else None
    existing = row(conn, "SELECT * FROM distributor WHERE shop_id=? AND lower(trim(name))=?", shop_id, clean.lower())
    if existing:
        conn.execute("UPDATE distributor SET name=?, phone=COALESCE(?, phone) WHERE distributor_id=?",
                     (clean, ph, existing["distributor_id"]))
        dist_id = existing["distributor_id"]
        ph = ph or existing["phone"]
    else:
        cur = conn.execute("INSERT INTO distributor (shop_id, name, phone) VALUES (?,?,?)", (shop_id, clean, ph))
        dist_id = cur.lastrowid
    conn.execute("UPDATE shop SET distributor_id=? WHERE shop_id=?", (dist_id, shop_id))
    return [f"Saved distributor: {clean}" + (f", {ph}." if ph else ".")]


def on_language(conn, shop_id: str, lang: str) -> list:
    code = {"kannada": "kn", "ಕನ್ನಡ": "kn", "kn": "kn", "hindi": "hi", "हिंदी": "hi", "hi": "hi",
            "english": "en", "en": "en"}.get(lang.lower())
    if not code:
        return ["I can reply in English, Kannada or Hindi. Type \"language kannada\", \"language hindi\" or "
                "\"language english\"."]
    conn.execute("UPDATE shop SET language=? WHERE shop_id=?", (code, shop_id))
    return [f"Done: I'll reply in {dict(kn='Kannada', hi='Hindi', en='English')[code]}."]


def on_settings(conn, shop_id: str) -> list:
    s = row(conn, "SELECT * FROM shop WHERE shop_id=?", shop_id)
    d = row(conn, "SELECT * FROM distributor WHERE distributor_id=?", s["distributor_id"]) if s["distributor_id"] else None
    others = rows(conn, "SELECT name FROM distributor WHERE shop_id=? AND distributor_id!=? ORDER BY distributor_id",
                  shop_id, s["distributor_id"] or 0)
    upi_today = conn.execute("SELECT COUNT(*), COALESCE(SUM(amount),0) FROM upi_sale WHERE shop_id=? "
                             "AND substr(received_at,1,10)=?", (shop_id, clock.today().isoformat())).fetchone()
    b = ordering.budget_for(conn, shop_id)
    extra = []
    if others:
        extra.append(f"• Other distributors seen: {', '.join(o['name'] for o in others)}")
    if upi_today[0]:
        extra.append(f"• UPI received today: {_r(upi_today[1])} ({upi_today[0]} payment{'s' if upi_today[0] != 1 else ''})")
    extra_txt = ("\n" + "\n".join(extra)) if extra else ""
    return [f"{s['name']} · {s['locality'] or 'area not set'}\n"
            f"• Salesman day: {s['salesman_day']}\n"
            f"• Distributor: {(d['name'] + (', ' + d['phone'] if d['phone'] else ', no number')) if d else 'not set'}\n"
            f"• Order cap: {_r(s['cash_budget'])} · cash: "
            f"{_r(s['cash_on_hand']) if s['cash_on_hand'] is not None else 'not told'} · dues: {_r(s['commitments'])}\n"
            f"• Likely udhaar back this week: {_r(b.expected_udhaar)}\n"
            f"• Language: {dict(kn='Kannada', hi='Hindi', en='English').get(s['language'], 'English')}"
            f"{extra_txt}\n"
            "Change with \"budget 5000\", \"cash 3800\", \"dues 400\", \"salesman friday\", "
            "\"distributor Sharma 9876543210\", \"language kannada\"."]


def on_scheme(conn, shop_id: str, phrase: str, buy: int, free: int) -> list:
    r = normalise_item(conn, shop_id, phrase, item_only=True)
    if not r["sku_id"]:
        return [f"Which item is '{phrase}'? Say it with the brand, e.g. \"scheme haldiram bhujia 12+1\"."]
    shop = row(conn, "SELECT * FROM shop WHERE shop_id=?", shop_id)
    s = ledger.item_state(conn, shop_id, ledger.item_by_sku(conn, r["sku_id"]))
    if s.velocity <= 0:
        return [f"I haven't seen {s.name} sell at your shop yet, so I can't judge {buy}+{free}. "
                "Send a bill and a shelf count first — until then, skip schemes on items you don't know."]
    cur = conn.execute("""INSERT INTO scheme (shop_id, distributor_id, sku_id, buy_n, free_m, valid_till, offered_on)
                          VALUES (?,?,?,?,?,?,?)""", (shop_id, shop["distributor_id"], r["sku_id"], buy, free,
                                                      clock.today().isoformat(), iso(clock.now())))
    sc = row(conn, "SELECT * FROM scheme WHERE scheme_id=?", cur.lastrowid)
    v = ordering.evaluate_scheme(conn, shop_id, sc, s)
    head = f"{s.name} {buy}+{free}: "
    if v.verdict == "TAKE":
        return [head + f"TAKE. It {v.reason}."]
    if v.verdict == "POOL":
        p = ordering.pool_with_neighbour(conn, shop_id, r["sku_id"], buy, free) or {}
        return [head + f"SHARE IT. {v.reason.capitalize()}. You'd take {p.get('you_take')}, a nearby Munshi shop "
                       f"{p.get('they_take')}. Reply \"pool\" to ask them."]
    return [head + f"SKIP. It {v.reason}. You sell ~{s.velocity * 30:.0f} a month; buy normally instead."]


def _apply_expiry(conn, shop_id: str, sku_id: str, exp_str: str) -> list:
    item = ledger.item_by_sku(conn, sku_id)
    p = row(conn, """SELECT id FROM purchase WHERE shop_id=? AND sku_id=? AND status='ok'
                     ORDER BY (expiry IS NULL) DESC, received_on DESC, id DESC LIMIT 1""", shop_id, sku_id)
    if not p:
        return [f"I don't have a bill for {item['canonical_name']} yet — send its bill photo first, "
                "then tell me the expiry date."]
    conn.execute("UPDATE purchase SET expiry=? WHERE id=?", (exp_str, p["id"]))
    ledger.recompute(conn, shop_id)
    trace.log("set_expiry", {"sku_id": sku_id, "purchase_id": p["id"]}, {"expiry": exp_str})

    exp_date = ledger.parse_expiry(exp_str)
    days_left = (exp_date - clock.today()).days if exp_date else 0
    when = _d(exp_date.isoformat()) if exp_date else exp_str
    risks = [rk for rk in score_expiry(conn, shop_id) if rk["sku_id"] == sku_id]
    if risks:
        shop = row(conn, "SELECT distributor_id FROM shop WHERE shop_id=?", shop_id)
        dist = row(conn, "SELECT name FROM distributor WHERE distributor_id=?", shop["distributor_id"]) if shop and shop["distributor_id"] else None
        _schedule_returns(conn, shop_id, risks, (dist or {}).get("name") or "the distributor")
        rk = risks[0]
        return [f"Noted: {item['canonical_name']} expires {when} ({days_left} days left). "
                f"{rk['at_risk_units']:.0f} of {rk['units']:.0f} won't sell in time ({_r(rk['rupees_at_risk'])}) → {rk['text']}."]
    s = ledger.item_state(conn, shop_id, item)
    rate = f" At ~{s.velocity:.1f}/day it should sell through in time." if s.velocity > 0 else ""
    return [f"Noted: {item['canonical_name']} expires {when} ({days_left} days left).{rate}"]


def on_set_expiry(conn, shop_id: str, item_phrase: str, date_text: str) -> list:
    exp_str = _parse_owner_date(date_text)
    if not exp_str:
        return [f"I couldn't read an expiry date in '{date_text}'. Try like \"expiry juice 25 dec\" or \"atta expires 15 jan\"."]
    r = normalise_item(conn, shop_id, item_phrase, item_only=True)
    if not r["sku_id"]:
        if r.get("guess"):
            q = ask_owner(conn, shop_id,
                          f"Did you mean {r['sku_name']} expires {date_text.strip()}? (yes/no)",
                          "expiry_alias", {"phrase": r["phrase"], "guess": r["guess"], "expiry": exp_str})
            return _question_reply(q) or ["Please reply to my open question first, then tell me the expiry date."]
        return [f"Which item is '{item_phrase.strip()}'? Say it with the brand, e.g. \"expiry real juice 25 dec\"."]
    return _apply_expiry(conn, shop_id, r["sku_id"], exp_str)


def on_expiry(conn, shop_id: str) -> list:
    risks = score_expiry(conn, shop_id)
    if not risks:
        return ["Nothing looks likely to expire on the shelf right now."]
    lines = [f"• {r['name']}: {r['at_risk_units']:.0f} of {r['units']:.0f} expire {_expiry_label(r)} "
             f"({_r(r['rupees_at_risk'])}) → {r['text']}" for r in risks]
    return [f"{_r(sum(r['rupees_at_risk'] for r in risks))} at risk:\n" + "\n".join(lines)]


def on_stock(conn, shop_id: str) -> list:
    states = [s for s in ledger.all_states(conn, shop_id) if s.velocity > 0]
    if not states:
        return ["I don't have enough to go on yet. Send your distributor bills and a shelf voice note."]
    low = sorted(states, key=lambda s: s.cover_days)[:8]
    lines = [f"• {s.name}: {s.on_hand:.0f} left, {_cover_text(s.cover_days)}" for s in low]
    return ["Lowest cover first:\n" + "\n".join(lines)]


def on_festival(conn, shop_id: str, name: str | None = None) -> list:
    f = forecast.festival_forecast(conn, shop_id, name)
    if not f:
        return [f"I don't have {name.title()} in my calendar yet." if name else "No festival in my calendar yet."]
    if not f["lines"]:
        return [f"{f['festival']} is in {f['days_away']} days. Once I've seen a couple of weeks of your sales, "
                "I'll tell you how much extra to stock."]
    cats = ", ".join(f"{k} +{v['uplift_pct']:.0f}% ({v['low_pct']:.0f}–{v['high_pct']:.0f}%)"
                     for k, v in f["categories"].items())
    lines = [f"• {l['name']}: ~{l['festival_week']} that week (range {l['low']}–{l['high']}; normal "
             f"{l['normal_week']})" for l in f["lines"]]
    src = ("from Munshi shops near you" if f["source"] == "cohort" else
           "starting estimates — they sharpen as shops near you build history")
    return [f"{f['festival']} is in {f['days_away']} days. Typical rise ({src}): {cats}.\n" + "\n".join(lines)
            + "\nThe order for festival week will include this extra automatically."]


def on_pool(conn, shop_id: str) -> list:
    pools = rows(conn, "SELECT s.*, i.canonical_name AS name FROM scheme s JOIN item i ON i.sku_id=s.sku_id "
                       "WHERE s.shop_id=? AND s.verdict='POOL' ORDER BY s.scheme_id DESC LIMIT 1", shop_id)
    if not pools:
        return ["There's no scheme to share right now."]
    p = pools[0]
    shop = row(conn, "SELECT * FROM shop WHERE shop_id=?", shop_id)
    nb = row(conn, """SELECT s.* FROM sales_estimate se JOIN shop s ON s.shop_id=se.shop_id
                      WHERE se.sku_id=? AND s.shop_id!=? AND s.locality_key IS NOT NULL AND s.locality_key=?
                      AND s.onboarding_step IS NULL ORDER BY se.velocity_per_day DESC LIMIT 1""",
             p["sku_id"], shop_id, shop["locality_key"])
    if not nb:
        return ["No other Munshi shop near you stocks it yet, so there's no one to split with. Skip this scheme."]
    text = (f"A Munshi shop near you wants to split {p['name']} {p['buy_n']}+{p['free_m']} from the distributor. "
            "Interested? (Your names are shared only if you both say yes.)")
    q = ask_owner(conn, nb["shop_id"], text, "pool_offer", {"from_shop": shop_id, "scheme_id": p["scheme_id"]})
    delivered = False
    if q:  # it is the neighbour's open question only if it actually reaches them
        try:
            from . import channels
            channels.get_transport().send_text(nb["owner_phone"] or nb["shop_id"], text + " Reply yes or no.",
                                               channel=nb.get("channel"))
            delivered = True
        except Exception as e:  # noqa: BLE001
            trace.log("pool_notify.failed", {"to": "neighbour"}, {"error": str(e)})
            conn.execute("UPDATE question SET status='queued', asked_on=NULL WHERE id=?", (q["id"],))
    trace.log("pool_request", {"sku_id": p["sku_id"]}, {"neighbour_asked_now": delivered})
    return [f"Asked a nearby Munshi shop about splitting {p['name']} {p['buy_n']}+{p['free_m']}. "
            "I'll tell you when they reply; your shop's name is shared only if they agree."]
