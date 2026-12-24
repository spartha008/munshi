"""Tests for bug fixes and improvements: edit_order pricing/folding, outbound wa_message_id tracking,
bill-detected scheme tracking & warnings, multi-distributor preservation, UPI -> cash & admin endpoints."""
import os
import threading
from datetime import timedelta

from src import agent, clock, ledger
from src.tools import ordering
from src.whatsapp import WAMessage
from src.worker import Worker

from .fixtures import SHOP


def say(conn, text, kind="text"):
    return agent.handle(conn, SHOP, agent.Inbound(kind, text=text))


def test_edit_order_uses_paid_price_and_folds_repeated_edits(conn):
    # Shop paid ₹13.20 for Maggi 70g (seed 12.50) and ₹135 for Surf Excel 1kg (seed 120).
    conn.execute("""INSERT INTO purchase (shop_id, sku_id, printed_name, qty, unit_price, received_on)
                    VALUES (?,?,?,?,?,?)""", (SHOP, "MAG70", "MAGGI", 1, 13.20, "2026-11-24T11:00"))
    conn.execute("""INSERT INTO purchase (shop_id, sku_id, printed_name, qty, unit_price, received_on)
                    VALUES (?,?,?,?,?,?)""", (SHOP, "SURF1", "SURF", 1, 135.0, "2026-11-24T11:00"))
    conn.execute("UPDATE shop SET cash_budget=20000, cash_on_hand=20000 WHERE shop_id=?", (SHOP,))
    d = ordering.draft_order(conn, SHOP)
    oid = d["order_id"]
    # Remove Surf if already drafted so we test adding a line at the paid price.
    ordering.edit_order(conn, oid, [{"sku_id": "SURF1", "qty": 0}])
    base_total = ordering.order_total(conn, oid)
    mag_line = next(l for l in ordering.order_lines(conn, oid) if l["sku_id"] == "MAG70")

    res = ordering.edit_order(conn, oid, [
        {"sku_id": "MAG70", "qty": 10},
        {"sku_id": "MAG70", "qty": 5, "add": True},
        {"sku_id": "SURF1", "qty": 2},
    ])
    assert res["ok"] is True
    lines = {l["sku_id"]: l for l in ordering.order_lines(conn, oid)}
    assert lines["MAG70"]["qty"] == 15 and lines["MAG70"]["unit_cost"] == 13.20
    assert lines["SURF1"]["qty"] == 2 and lines["SURF1"]["unit_cost"] == 135.0
    expected = base_total - mag_line["qty"] * 13.20 + 15 * 13.20 + 2 * 135.0
    assert abs(ordering.order_total(conn, oid) - expected) < 0.01
    assert res["total"] == round(expected)


def test_edit_order_budget_check_rejects_using_paid_price(conn):
    conn.execute("""INSERT INTO purchase (shop_id, sku_id, printed_name, qty, unit_price, received_on)
                    VALUES (?,?,?,?,?,?)""", (SHOP, "SURF1", "SURF", 1, 150.0, "2026-11-24T11:00"))
    d = ordering.draft_order(conn, SHOP)
    oid = d["order_id"]
    ordering.edit_order(conn, oid, [{"sku_id": "SURF1", "qty": 0}])
    base = ordering.order_total(conn, oid)
    # Set budget_cap so 2 × seed(120)=240 would fit, but 2 × paid(150)=300 exceeds it.
    conn.execute("UPDATE orders SET budget_cap=? WHERE order_id=?", (base + 260, oid))
    res = ordering.edit_order(conn, oid, [{"sku_id": "SURF1", "qty": 2}])
    assert res["ok"] is False and res["total"] == round(base + 300)


def test_worker_records_outbound_wa_message_id_for_delivery_status(conn):
    w = Worker(conn, threading.Lock(), send=lambda to, r: "wamid.out.123", mark_read=lambda m: None)
    w.process(WAMessage(SHOP, "in.1", "text", text="settings"))
    out_row = conn.execute("SELECT id, wa_message_id, delivery FROM message WHERE shop_id=? AND direction='out' "
                           "ORDER BY id DESC LIMIT 1", (SHOP,)).fetchone()
    assert out_row["wa_message_id"] == "wamid.out.123"
    assert out_row["delivery"] is None

    # Simulates Meta's failed-status webhook matching by wa_message_id.
    conn.execute("UPDATE message SET delivery=? WHERE wa_message_id=?", ("failed: 131026", "wamid.out.123"))
    updated = conn.execute("SELECT delivery FROM message WHERE id=?", (out_row["id"],)).fetchone()
    assert updated["delivery"] == "failed: 131026"


def test_bill_scheme_is_recorded_warned_and_learned(conn, fake_llm):
    for item in fake_llm["bill"]["items"]:
        if item["name"] == "HLDRM ALOO BHJ 200G":
            item["qty"] = 12
            item["line_total"] = 600.0
            item["scheme"] = "12+1"
    fake_llm["bill"]["bill_total"] = sum(i["line_total"] for i in fake_llm["bill"]["items"])

    replies = agent.handle(conn, SHOP, agent.Inbound("image", image=b"bill-bytes", media_type="image/jpeg"))
    assert any("Scheme watch on this bill:" in r and "Haldiram" in r and "12+1" in r for r in replies)
    sc = conn.execute("SELECT verdict, sell_through FROM scheme WHERE shop_id=? AND sku_id='HAL200' "
                      "ORDER BY scheme_id DESC LIMIT 1", (SHOP,)).fetchone()
    assert sc["verdict"] == "SKIP" and sc["sell_through"] is None

    # 15 days later, sell-through is automatically learned for that bill-observed scheme.
    clock.set_now(clock.now() + timedelta(days=15))
    learned = ordering.learn_scheme_sell_through(conn, SHOP)
    assert any(l["sku_id"] == "HAL200" for l in learned)
    sc2 = conn.execute("SELECT sell_through FROM scheme WHERE shop_id=? AND sku_id='HAL200' "
                       "ORDER BY scheme_id DESC LIMIT 1", (SHOP,)).fetchone()
    assert sc2["sell_through"] is not None


def test_multiple_distributors_preserved_and_switchable(conn, fake_llm):
    fake_llm["bill"]["distributor"] = "Metro Cash & Carry"
    agent.handle(conn, SHOP, agent.Inbound("image", image=b"metro-bill", media_type="image/jpeg"))

    shop = conn.execute("SELECT distributor_id FROM shop WHERE shop_id=?", (SHOP,)).fetchone()
    primary = conn.execute("SELECT name FROM distributor WHERE distributor_id=?", (shop["distributor_id"],)).fetchone()
    assert primary["name"] == "Sharma Distributors"
    assert conn.execute("SELECT COUNT(*) FROM distributor WHERE shop_id=?", (SHOP,)).fetchone()[0] == 2
    assert "Metro Cash & Carry" in say(conn, "settings")[0]

    # Switching primary distributor updates shop.distributor_id without losing Sharma Distributors.
    r = say(conn, "distributor Metro Cash & Carry 9876543210")[0]
    assert "Saved distributor: Metro Cash & Carry, 919876543210" in r
    assert conn.execute("SELECT COUNT(*) FROM distributor WHERE shop_id=?", (SHOP,)).fetchone()[0] == 2
    assert "Sharma Distributors" in say(conn, "settings")[0]


def test_upi_inflow_updates_cash_and_appears_in_settings_and_admin(conn, monkeypatch):
    say(conn, "cash 3800")
    r = say(conn, "Rs.250.00 credited to your a/c XX1234 by UPI ref 6123 from RAVI KUMAR")[0]
    assert "₹250" in r and "₹4,050" in r
    assert ordering.budget_for(conn, SHOP).cash_on_hand == 4050
    assert "UPI received today: ₹250" in say(conn, "settings")[0]

    from src import server
    monkeypatch.setattr(server, "_web_conn", conn)
    data = server.admin_shop(SHOP)
    assert data["upi"] == {"today_count": 1, "today_total": 250, "week_count": 1, "week_total": 250}
    assert len(data["distributors"]) >= 1
    assert server.admin_demand_report()["min_shops"] == 3


def test_estimated_expiry_fallback_flags_slow_short_shelf_life_batch(conn):
    from src.db import iso
    from src.tools.stock import score_expiry

    # Replace HAL200 buys with a bill batch that has no printed expiry, bought 25 days ago (60d shelf life -> 35d left).
    conn.execute("DELETE FROM purchase WHERE shop_id=? AND sku_id='HAL200'", (SHOP,))
    conn.execute("""INSERT INTO purchase (shop_id, sku_id, printed_name, qty, unit_price, expiry, received_on)
                    VALUES (?,?,?,?,?,?,?)""",
                 (SHOP, "HAL200", "HLDRM BHUJIA", 12, 50.0, None, iso(clock.now() - timedelta(days=25))))
    # Keep shelf count high so cover_days > 35.
    conn.execute("DELETE FROM shelf_check WHERE shop_id=? AND sku_id='HAL200'", (SHOP,))
    for d_ago, cnt in [(21, 12), (14, 11), (1, 10)]:
        conn.execute("INSERT INTO shelf_check (shop_id, sku_id, count, status, checked_on) VALUES (?,?,?,?,?)",
                     (SHOP, "HAL200", cnt, "count", iso(clock.now() - timedelta(days=d_ago))))
    ledger.recompute(conn, SHOP)

    risks = [r for r in score_expiry(conn, SHOP) if r["sku_id"] == "HAL200"]
    assert risks and risks[0]["estimated"] is True and risks[0]["at_risk_units"] > 0
    reply = say(conn, "expiry")[0]
    assert "Haldiram" in reply and "(estimated)" in reply


def test_whatsapp_set_expiry_commands_and_year_rollout(conn):
    # Before a bill exists for RJ1L, Munshi asks for the bill first instead of inventing a purchase.
    no_bill = say(conn, "expiry juice 10 dec")[0]
    assert "send its bill photo first" in no_bill

    # Send bill so RJ1L has a purchase batch; NOW is 2026-11-25
    agent.handle(conn, SHOP, agent.Inbound("image", image=b"bill-bytes", media_type="image/jpeg"))
    r1 = say(conn, "expiry juice 10 dec")[0]
    assert "Real Mixed Fruit Juice" in r1 and "10 Dec" in r1
    exp1 = conn.execute("SELECT expiry FROM purchase WHERE shop_id=? AND sku_id='RJ1L' ORDER BY id DESC LIMIT 1",
                        (SHOP,)).fetchone()[0]
    assert exp1 == "2026-12-10"

    # "15 jan" in Nov 2026 rolls forward to 2027-01-15
    r2 = say(conn, "atta expires 15 jan")[0]
    assert "Aashirvaad Atta" in r2 and "15 Jan" in r2
    exp2 = conn.execute("SELECT expiry FROM purchase WHERE shop_id=? AND sku_id='ASH5' ORDER BY id DESC LIMIT 1",
                        (SHOP,)).fetchone()[0]
    assert exp2 == "2027-01-15"

    # MM/YY pack format
    say(conn, "expiry parle 03/27")
    exp3 = conn.execute("SELECT expiry FROM purchase WHERE shop_id=? AND sku_id='PG5' ORDER BY id DESC LIMIT 1",
                        (SHOP,)).fetchone()[0]
    assert exp3 == "2027-03"

    # Unparseable date gives a helpful hint instead of falling through to shelf check
    bad = say(conn, "atta expires someday")[0]
    assert "couldn't read an expiry date" in bad

    # Ambiguous item asks once and applies on yes (clear bill_alias question from bill() first)
    say(conn, "yes")
    conn.execute("DELETE FROM alias WHERE shop_id=? AND phrase='maggi'", (SHOP,))
    q = say(conn, "expiry maggi 25 dec")[0]
    assert "Maggi 2-Minute Noodles 70g" in q and q.buttons == agent.YES_NO
    done = say(conn, "yes")[0]
    assert "Noted: Maggi 2-Minute Noodles 70g expires 25 Dec" in done


def test_seed_demo_populates_empty_db_idempotently_and_enables_k3_demand(monkeypatch):
    from src import db, insights, seed

    monkeypatch.delenv("MUNSHI_LLM", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-unused")
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.delenv("MUNSHI_SEED_DEMO", raising=False)
    assert seed.should_seed() is False
    monkeypatch.setenv("RENDER", "true")
    assert seed.should_seed() is True
    monkeypatch.setenv("MUNSHI_SEED_DEMO", "0")
    assert seed.should_seed() is False
    monkeypatch.setenv("MUNSHI_SEED_DEMO", "1")
    assert seed.should_seed() is True

    c = db.connect(":memory:")
    assert seed.maybe_seed_demo(c) is True
    assert os.environ.get("MUNSHI_LLM") is None
    assert seed.maybe_seed_demo(c) is False  # idempotent on non-empty DB

    assert c.execute("SELECT COUNT(*) FROM shop").fetchone()[0] == 3
    assert c.execute("SELECT COUNT(*) FROM message WHERE shop_id=?", (seed.DEMO_SHOP,)).fetchone()[0] >= 8
    assert c.execute("SELECT COUNT(*) FROM trace WHERE shop_id=?", (seed.DEMO_SHOP,)).fetchone()[0] >= 8
    kpis = insights.shop_kpis(c, seed.DEMO_SHOP)
    assert kpis["orders_approved"] == 1 and kpis["median_minutes_to_ok"] == 2.0
    assert kpis["expiring_stock_caught_rupees"] > 0
    demand = insights.demand_report(c)
    assert any(r["sku_id"] == "SURF1" and r["shops"] == 3 for r in demand)


def test_normalise_item_only_prefers_unique_catalogue_match_over_flaky_llm(conn, monkeypatch):
    from src import llm
    from src.tools.names import normalise_item

    monkeypatch.setattr(llm, "enabled", lambda: True)
    monkeypatch.setattr(llm, "normalise", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("LLM should not be called")))
    for phrase, expected, via_ok in [
        ("haldiram bhujia", "HAL200", {"catalogue"}),
        ("haldiram aloo bhujia 200g", "HAL200", {"catalogue"}),
        ("namkeen", "HAL200", {"alias", "catalogue"}),
        ("aashirvaad atta", "ASH5", {"alias", "catalogue"}),
    ]:
        r = normalise_item(conn, SHOP, phrase, item_only=True)
        assert r["sku_id"] == expected and r["via"] in via_ok and r["confidence"] >= 0.8


def test_distributor_reply_routes_to_owner_instead_of_language_prompt(conn):
    dist_phone = "919876543210"
    conn.execute("""INSERT INTO outbox (shop_id, to_name, to_phone, body, channel, status, created_at)
                    VALUES (?,?,?,?,?,?,?)""",
                 (SHOP, "Start Agency", dist_phone, "Order x3", "whatsapp", "accepted", clock.now().isoformat()))
    # Simulate distributor having previously sent "Hi" to open Meta's 24h window.
    conn.execute("""INSERT INTO shop (shop_id, owner_phone, onboarding_step, channel, created_at)
                    VALUES (?,?,?,?,?)""", (dist_phone, dist_phone, "language", "meta", clock.now().isoformat()))

    sent = []
    w = Worker(conn, threading.Lock(), send=lambda to, r: sent.append((to, str(r))) or f"wamid.{len(sent)}",
               mark_read=lambda mid: None)
    w.process(WAMessage(dist_phone, "d_ok_1", "text", text="Ok"))

    # Owner receives the forwarded confirmation; distributor gets a clean ack (no language menu).
    assert any(to == SHOP and "Start Agency replied to your order" in body and "Ok" in body for to, body in sent)
    assert any(to == dist_phone and "Passed your reply" in body for to, body in sent)
    assert not any("language" in body.lower() for to, body in sent if to == dist_phone)
    assert conn.execute("SELECT status FROM outbox WHERE to_phone=?", (dist_phone,)).fetchone()[0] == "confirmed"
    assert conn.execute("SELECT COUNT(*) FROM trace WHERE shop_id=? AND tool='distributor_reply'",
                        (SHOP,)).fetchone()[0] == 1


def test_draft_order_handles_custom_items_missing_mrp_and_cost(conn):
    conn.execute("""INSERT INTO item (sku_id, shop_id, canonical_name, category, shelf_life_days, unit_cost, mrp, case_qty)
                    VALUES ('9001-MOMSMAGIC', ?, 'Mom''s Magic', 'other', NULL, NULL, NULL, NULL)""", (SHOP,))
    conn.execute("""INSERT INTO purchase (shop_id, sku_id, printed_name, qty, unit_price, received_on, status)
                    VALUES (?, '9001-MOMSMAGIC', 'Mom''s Magic', 2, 18.0, ?, 'ok')""", (SHOP, clock.now().isoformat()))
    res = ordering.draft_order(conn, SHOP)
    assert isinstance(res, dict) and "lines" in res

