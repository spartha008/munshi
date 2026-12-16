"""Time-based work, checked every minute (India time):

  07:00 on the shop's salesman day  -> propose the order (Reason + Propose)
  08:00 daily                       -> send reminders that fall due (return windows)
  09:30 on salesman day             -> if Dial is on & 7 AM order is unread, ring the shop owner
  10:00 daily                       -> ask the next queued yes/no question (max three a day)

Each job runs once per shop per day (job_run table), so restarts don't repeat messages.
"""
from __future__ import annotations

import logging
import threading
import time

from . import agent, clock, dial_channel, ledger
from .agent import YES_NO, Reply
from .db import row, rows
from .tools.owner import promote_next

log = logging.getLogger("munshi.scheduler")


def _claim(conn, shop_id: str, job: str) -> bool:
    cur = conn.execute("INSERT OR IGNORE INTO job_run VALUES (?,?,?)", (shop_id, job, clock.today().isoformat()))
    return cur.rowcount == 1


def tick(worker) -> list[tuple[str, str]]:
    """Run whatever is due now. Returns (shop_id, job) pairs that ran, for logs and tests."""
    conn, lock = worker.conn, worker.lock
    now = clock.now()
    ran = []
    with lock:
        shops = rows(conn, "SELECT * FROM shop WHERE onboarding_step IS NULL")
    for shop in shops:
        sid = shop["shop_id"]
        if now.strftime("%A") == (shop["salesman_day"] or "") and now.hour >= 7:
            with lock:
                # A shop with no bills or counts yet has nothing to order from; don't nag it weekly.
                due = bool(ledger.stocked_items(conn, sid)) and _claim(conn, sid, "morning_order")
                replies = agent.morning(conn, sid) if due else []
            if due:
                if not worker.proactive(shop, replies):
                    # The owner never saw this proposal: an "ok" later must not send it.
                    with lock:
                        conn.execute("UPDATE orders SET status='cancelled', summary='not delivered' "
                                     "WHERE shop_id=? AND status='proposed'", (sid,))
                ran.append((sid, "morning_order"))
        if (now.strftime("%A") == (shop["salesman_day"] or "") and (now.hour, now.minute) >= (9, 30)
                and dial_channel.configured()):
            if _nudge_unread_order(worker, shop, now):
                ran.append((sid, "order_call_nudge"))
        if now.hour >= 8:
            with lock:
                due = _claim(conn, sid, "reminders")
                rem = rows(conn, "SELECT * FROM reminder WHERE shop_id=? AND status='scheduled' AND due_on<=?",
                           sid, now.date().isoformat()) if due else []
                replies = agent.run_job(conn, sid, "⏰ Reminders", lambda: [
                    "Reminder: " + "; ".join(r["reason"] for r in rem) + " — the return window closes today."
                ]) if rem else []
            if replies:
                if worker.proactive(shop, replies):
                    with lock:
                        for r in rem:
                            conn.execute("UPDATE reminder SET status='sent' WHERE id=?", (r["id"],))
                else:  # try again tomorrow; the job claim is per day
                    with lock:
                        conn.execute("DELETE FROM job_run WHERE shop_id=? AND job='reminders' AND run_date=?",
                                     (sid, now.date().isoformat()))
                ran.append((sid, "reminders"))
        if now.hour >= 10:
            with lock:
                due = _claim(conn, sid, "questions")
                q = promote_next(conn, sid) if due else None
                replies = agent.run_job(conn, sid, "⏰ Today's question", lambda: [Reply(q["text"], YES_NO)]) if q else []
            if replies:
                if not worker.proactive(shop, replies):
                    # Not delivered: back to the queue, so a later "yes" can't answer a question never seen.
                    with lock:
                        conn.execute("UPDATE question SET status='queued', asked_on=NULL WHERE id=?", (q["id"],))
                        conn.execute("DELETE FROM job_run WHERE shop_id=? AND job='questions' AND run_date=?",
                                     (sid, now.date().isoformat()))
                ran.append((sid, "questions"))
    return ran


def _unread_order_for_call(conn, shop_id: str, today_str: str) -> dict | None:
    """Return today's proposed order if the owner hasn't read the proposal or replied since."""
    order = row(conn, """SELECT * FROM orders WHERE shop_id=? AND status='proposed'
                         AND substr(proposed_on,1,10)=? ORDER BY order_id DESC LIMIT 1""", shop_id, today_str)
    if not order:
        return None
    shop = row(conn, "SELECT last_inbound_at FROM shop WHERE shop_id=?", shop_id)
    if shop and shop["last_inbound_at"] and order["proposed_on"] and shop["last_inbound_at"] > order["proposed_on"]:
        return None
    read_msg = row(conn, """SELECT 1 FROM message WHERE shop_id=? AND direction='out'
                            AND delivery='read' AND created_at>=? LIMIT 1""", shop_id, order["proposed_on"] or today_str)
    return None if read_msg else order


def _nudge_unread_order(worker, shop: dict, now) -> bool:
    """Place one short Dial voice call when a 7 AM order proposal is still unread near salesman time."""
    conn, lock, sid = worker.conn, worker.lock, shop["shop_id"]
    today_str = now.date().isoformat()
    with lock:
        order = _unread_order_for_call(conn, sid, today_str)
        if not order or not _claim(conn, sid, "order_call_nudge"):
            return False
        dist = row(conn, "SELECT name FROM distributor WHERE distributor_id=?", shop["distributor_id"]) if shop["distributor_id"] else None
    lang = shop.get("language") or "en"
    lang_name = {"kn": "Kannada", "hi": "Hindi"}.get(lang, "English")
    dist_name = (dist or {}).get("name") or "your distributor"
    shop_name = shop.get("name") or "your shop"
    amt = float(order.get("budget_used") or 0)
    instruction = (
        f"You are Munshi, calling {shop_name}. Speak politely in {lang_name} for under 30 seconds: "
        f"tell the owner their order for ₹{amt:.0f} ({dist_name}) has been waiting on WhatsApp since morning "
        f"and the salesman arrives soon. Ask them to open WhatsApp and reply OK to send it or Edit to change it — "
        f"do not take order changes on this call, just wrap up warmly and hang up."
    )
    try:
        call_id = dial_channel.place_call(
            sid, instruction, language=lang, idempotency_key=f"munshi-order-nudge-{order['order_id']}"
        )
        with lock:
            agent.run_job(conn, sid, "📞 Unread order call nudge",
                          lambda: [f"Called shop owner on {sid} (call {call_id}): ₹{amt:.0f} order still unread on WhatsApp."])
        return True
    except Exception as e:  # noqa: BLE001 - retry cleanly next tick if Dial call failed
        log.warning("Dial nudge call to %s failed: %s", sid, e)
        with lock:
            conn.execute("DELETE FROM job_run WHERE shop_id=? AND job='order_call_nudge' AND run_date=?",
                         (sid, today_str))
        return False


def start(worker, interval: int = 60) -> threading.Thread:
    def loop():
        while True:
            try:
                tick(worker)
            except Exception:  # noqa: BLE001 - keep the scheduler alive
                log.exception("scheduler tick failed")
            time.sleep(interval)

    t = threading.Thread(target=loop, name="munshi-scheduler", daemon=True)
    t.start()
    return t

