"""Optional demo data seeder for ephemeral/Render Free deployments.

Runs only when the shop table is empty AND MUNSHI_SEED_DEMO=1 (auto-enabled on Render via
RENDER=true unless MUNSHI_SEED_DEMO=0). Never overwrites real shop data or runs in local tests.
"""
from __future__ import annotations

import os
from datetime import timedelta

from . import agent, channels, clock, ledger
from .db import init_db, iso, load_catalogue_csv, locality_key
from .tools import ordering

DEMO_SHOP = "919000000001"
NEIGHBOURS = {
    "919000000002": ("Kaveri Mart", {"SURF1": 0.40, "HAL200": 0.15, "PG5": 7.0, "MAG70": 4.2}),
    "919000000003": ("Annapurna Provision", {"SURF1": 0.25, "HAL200": 0.10, "PG5": 5.5, "MAG70": 3.8}),
}

HISTORY = {
    "PG5": (30, 39, 24, 72, 48), "MAG70": (20, 26, 8, 48, 24), "MAG140": (10, 3, 8, 0, 12),
    "YIP70": (4, 4, 3, 0, 0), "TSALT1": (12, 11, 10, 10, 10), "ASH5": (6, 6, 3, 4, 0),
    "FSO1": (8, 8, 8, 6, 6), "SUG1": (15, 11, 7, 10, 10), "TUR1": (5, 6, 6, 5, 4),
    "RL250": (4, 7, 5, 6, 0), "BRU50": (3, 2, 2, 0, 0), "RJ1L": (3, 3, 2, 0, 0),
    "HAL200": (8, 7, 5, 0, 0), "LAY52": (20, 23, 26, 24, 24), "DM13": (30, 38, 10, 36, 0),
    "SURF1": (5, 8, 5, 6, 0), "VIM200": (15, 7, 23, 0, 24), "COL100": (6, 14, 10, 12, 0),
    "LB125": (10, 5, 12, 0, 12), "GDC100": (8, 4, 12, 0, 12), "BRB150": (10, 16, 10, 12, 0),
    "HOR500": (1, 1, 0, 0, 0), "KJ200": (1, 1, 0, 0, 0),
}

ALIASES = {
    "parle g 5rs": "PG5", "biscuit chhota": "PG5", "parle-g": "PG5", "parle": "PG5",
    "maggi ndl 70g": "MAG70", "maggi": "MAG70", "maggi bada": "MAG140",
    "uppu packet": "TSALT1", "tata salt": "TSALT1", "aashirvaad atta": "ASH5",
    "fortune oil": "FSO1", "namkeen": "HAL200", "hldrm aloo bhj 200g": "HAL200",
    "juice": "RJ1L", "real jce mxd frt 1l": "RJ1L", "gd cshw 100g": "GDC100",
    "surf excel": "SURF1", "surf": "SURF1", "brit bourbon 150g": "BRB150",
}


class _DemoTransport:
    def send_order_to_distributor(self, to: str, shop_name: str, text: str, channel: str | None = None) -> str:
        return "wamid.demo.order.1"

    def send_text(self, to: str, text: str, channel: str | None = None) -> str:
        return "wamid.demo.text.1"


def should_seed() -> bool:
    val = os.environ.get("MUNSHI_SEED_DEMO")
    if val is not None:
        return val.strip() == "1"
    return bool(os.environ.get("RENDER"))


def seed_demo(conn) -> bool:
    """Populate a realistic demo shop and 2 locality neighbours if the shop table is empty."""
    init_db(conn)
    if conn.execute("SELECT COUNT(*) FROM shop").fetchone()[0] > 0:
        return False

    now = clock.now()
    key = locality_key("Kuvempunagar, Mysuru")
    cur = conn.execute("INSERT INTO distributor (shop_id, name, phone) VALUES (?,?,?)",
                       (DEMO_SHOP, "Sharma Distributors", "919000000099"))
    conn.execute("""INSERT INTO shop (shop_id, name, owner_name, owner_phone, language, cash_budget,
                    cash_on_hand, commitments, locality, locality_key, salesman_day, distributor_id,
                    created_at, last_inbound_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                 (DEMO_SHOP, "Sri Lakshmi Stores", "Ravi", DEMO_SHOP, "en", 5000, 4150, 400,
                  "Kuvempunagar, Mysuru", key, "Thursday", cur.lastrowid,
                  iso(now - timedelta(days=30)), iso(now - timedelta(minutes=15))))

    for sid, (sname, vels) in NEIGHBOURS.items():
        conn.execute("""INSERT INTO shop (shop_id, name, owner_phone, locality, locality_key,
                        onboarding_step, last_inbound_at) VALUES (?,?,?,?,?,NULL,?)""",
                     (sid, sname, sid, "Kuvempunagar, Mysuru", key, iso(now - timedelta(hours=2))))
        for sku, v in vels.items():
            conn.execute("INSERT INTO sales_estimate VALUES (?,?,?,?,?,'high',NULL,NULL,0,?)",
                         (sid, sku, v, round(v * 0.85, 2), round(v * 1.15, 2), iso(now)))

    learned = iso(now - timedelta(days=14))
    for phrase, sku in ALIASES.items():
        conn.execute("INSERT OR IGNORE INTO alias VALUES (?,?,?,?,?,?)",
                     (DEMO_SHOP, phrase, sku, 0.95, "seed", learned))

    cat = {c["sku_id"]: c for c in load_catalogue_csv()}
    near_expiry = (("RJ1L", 6, 18), ("HAL200", 8, 17), ("BRB150", 16, 19))
    deliveries = [now - timedelta(days=16), now - timedelta(days=9)]
    walks = [now - timedelta(days=17), now - timedelta(days=10), now - timedelta(days=3)]

    for sku, (c21, c14, c7, q20, q13) in HISTORY.items():
        for when, count in zip(walks, (c21, c14, c7)):
            conn.execute("""INSERT INTO shelf_check (shop_id, sku_id, count, status, source, checked_on)
                            VALUES (?,?,?,?,?,?)""", (DEMO_SHOP, sku, count, "count", "voice", iso(when)))
        for when, qty in zip(deliveries, (q20, q13)):
            if not qty:
                continue
            exp = (when + timedelta(days=int(cat[sku]["shelf_life_days"]) - 20)).date().isoformat()
            conn.execute("""INSERT INTO purchase (shop_id, sku_id, printed_name, qty, unit_price, expiry, received_on)
                            VALUES (?,?,?,?,?,?,?)""",
                         (DEMO_SHOP, sku, sku, qty, float(cat[sku]["unit_cost"]), exp, iso(when)))

    # Add recent near-expiry batches with enough excess over velocity * days_to_expiry to flag for return.
    recent_delivery = iso(now - timedelta(days=2))
    for sku, qty, days_left in near_expiry:
        exp = (now + timedelta(days=days_left)).date().isoformat()
        conn.execute("""INSERT INTO purchase (shop_id, sku_id, printed_name, qty, unit_price, expiry, received_on)
                        VALUES (?,?,?,?,?,?,?)""",
                     (DEMO_SHOP, sku, sku, qty, float(cat[sku]["unit_cost"]), exp, recent_delivery))

    for customer, amount, days_ago in [("Ramesh", 800, 5), ("Lakshmamma", 600, 25), ("Manju", 1200, 50)]:
        conn.execute("INSERT INTO udhaar (shop_id, customer, amount, given_on) VALUES (?,?,?,?)",
                     (DEMO_SHOP, customer, amount, (now - timedelta(days=days_ago)).date().isoformat()))

    conn.execute("INSERT INTO scheme (shop_id, sku_id, buy_n, free_m, valid_till, offered_on) VALUES (?,?,?,?,?,?)",
                 (DEMO_SHOP, "SURF1", 10, 1, (now + timedelta(days=3)).date().isoformat(), iso(now)))
    conn.execute("INSERT INTO scheme (shop_id, sku_id, buy_n, free_m, valid_till, offered_on) VALUES (?,?,?,?,?,?)",
                 (DEMO_SHOP, "PG5", 24, 2, (now + timedelta(days=3)).date().isoformat(), iso(now)))

    # Generate realistic conversation, traces, approved order, UPI receipt & reminders using the real
    # agent loop, with LLM forced off so cold-start seeding stays offline and sub-second.
    prev_transport = channels.get_transport()
    prev_llm = os.environ.get("MUNSHI_LLM")
    os.environ["MUNSHI_LLM"] = "off"
    channels.set_transport(_DemoTransport())
    try:
        agent.handle(conn, DEMO_SHOP, agent.Inbound("voice", text="Maggi khatam, Parle-G do bache"))
        agent.handle(conn, DEMO_SHOP, agent.Inbound("text", text="Rs.350.00 credited to your a/c XX1234 by UPI ref 8192 from CUSTOMER"))
        agent.handle(conn, DEMO_SHOP, agent.Inbound("text", text="scheme namkeen 12+1"))
        agent.handle(conn, DEMO_SHOP, agent.Inbound("text", text="order"))
        o = ordering.open_order(conn, DEMO_SHOP)
        if o:
            conn.execute("UPDATE orders SET proposed_on=? WHERE order_id=?",
                         (iso(now - timedelta(minutes=2)), o["order_id"]))
            agent.handle(conn, DEMO_SHOP, agent.Inbound("text", text="ok"))
            conn.execute("UPDATE outbox SET status='delivered' WHERE shop_id=?", (DEMO_SHOP,))
        ledger.recompute(conn, DEMO_SHOP, now)
    finally:
        channels.set_transport(prev_transport)
        if prev_llm is None:
            os.environ.pop("MUNSHI_LLM", None)
        else:
            os.environ["MUNSHI_LLM"] = prev_llm
    return True


def maybe_seed_demo(conn) -> bool:
    if not should_seed():
        return False
    return seed_demo(conn)
