"""Dial (getdial.ai) channel: signatures, media/status webhooks, transport fallback & 9:30 AM call nudge."""
import hashlib
import hmac
import json
import threading
from datetime import datetime
from types import SimpleNamespace

import httpx
import pytest

from src import agent, channels, clock, dial_channel, scheduler
from src.agent import ORDER_BUTTONS, Reply
from src.tools import ordering
from src.whatsapp import WAMessage
from src.worker import ChannelOps, Worker

from .fixtures import SHOP


def _sign(secret: str, ts: int, body: bytes) -> str:
    sig = hmac.new(secret.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={ts},v1={sig}"


def test_dial_signature_verification(monkeypatch):
    monkeypatch.setenv("DIAL_WEBHOOK_SECRET", "whsec_test")
    monkeypatch.delenv("MUNSHI_ALLOW_UNSIGNED", raising=False)
    body = b'{"type":"webhook.ping"}'
    assert dial_channel.valid_signature(body, _sign("whsec_test", 1000, body), now=1050)
    assert not dial_channel.valid_signature(b'{"tampered":1}', _sign("whsec_test", 1000, body), now=1050)
    assert not dial_channel.valid_signature(body, _sign("whsec_test", 1000, body), now=1400)  # >300s stale
    assert not dial_channel.valid_signature(body, None, now=1050)
    monkeypatch.delenv("DIAL_WEBHOOK_SECRET")
    monkeypatch.setenv("MUNSHI_ALLOW_UNSIGNED", "1")
    assert dial_channel.valid_signature(body, None)


def test_dial_parse_webhook_messages_and_statuses():
    msg, st = dial_channel.parse_webhook({
        "id": "evt_1", "type": "message.received", "createdAt": "2026-12-16T04:00:00Z",
        "data": {"messageId": "m1", "from": "+916300000001", "channel": "whatsapp",
                 "body": "Maggi khatam", "media": []},
    })
    assert st is None and (msg.channel, msg.type, msg.wa_id, msg.message_id, msg.text) == (
        "dial", "text", "916300000001", "m1", "Maggi khatam"
    )

    img, _ = dial_channel.parse_webhook({
        "id": "evt_2", "type": "message.received",
        "data": {"messageId": "m2", "from": "+916300000001", "channel": "whatsapp", "body": "",
                 "media": [{"id": "a1", "url": "https://getdial.ai/public-media/bill.jpg", "contentType": "image/jpeg"}]},
    })
    assert img.type == "image" and img.media_id == "https://getdial.ai/public-media/bill.jpg"

    voice, _ = dial_channel.parse_webhook({
        "id": "evt_3", "type": "message.received",
        "data": {"messageId": "m3", "from": "+916300000001", "channel": "whatsapp", "body": "",
                 "media": [{"id": "a2", "url": "https://getdial.ai/public-media/vn.ogg", "contentType": "audio/ogg"}]},
    })
    assert voice.type == "audio" and voice.mime_type == "audio/ogg"

    assert dial_channel.parse_webhook({
        "type": "message.received",
        "data": {"messageId": "m4", "from": "+916300000001", "groupId": "grp_1", "body": "hi"},
    }) == (None, None)

    msg2, st2 = dial_channel.parse_webhook({
        "id": "evt_4", "type": "message.status_changed",
        "data": {"messageId": "out_1", "to": "+916300000001", "changed": "read",
                 "deliveryState": "delivered", "readState": "read", "deliveryError": None},
    })
    assert msg2 is None and st2["read_state"] == "read" and st2["message_id"] == "out_1"


def test_dial_outbound_send_and_inbound_first_fallback(conn, monkeypatch):
    monkeypatch.setenv("DIAL_API_KEY", "sk_live_test")
    monkeypatch.setenv("DIAL_FROM_NUMBER", "+14155550100")
    monkeypatch.setenv("DIAL_API_BASE", "https://api.dial.test")
    posted = []

    def fake_post(url, headers=None, json=None, timeout=None):
        posted.append((url, headers, json))
        if json["to"] == "+919000000099":
            return httpx.Response(403, json={"code": "whatsapp_inbound_first",
                                             "error": "Can only message contacts who wrote first."})
        return httpx.Response(201, json={"message": {"id": "msg_dial_1"}})

    monkeypatch.setattr(dial_channel.httpx, "post", fake_post)
    mid = dial_channel.send_reply("916300000001", Reply("Order?", ORDER_BUTTONS))
    assert mid == "msg_dial_1"
    assert posted[0][0] == "https://api.dial.test/api/v1/messages"
    assert posted[0][2]["channel"] == "whatsapp" and "Reply OK or Edit." in posted[0][2]["body"]

    # When Dial blocks cold distributor outreach, send_order gracefully falls back to owner forwarding.
    channels.set_transport(dial_channel.Transport())
    try:
        conn.execute("UPDATE shop SET channel='dial' WHERE shop_id=?", (SHOP,))
        agent.handle(conn, SHOP, agent.Inbound("text", text="order"))
        o = ordering.open_order(conn, SHOP)
        ordering.approve_order(conn, o["order_id"], "ok")
        conn.execute("UPDATE distributor SET phone='919000000099' WHERE shop_id=?", (SHOP,))
        res = ordering.send_order(conn, o["order_id"])
        assert res["channel"] == "forward"
        outbox = conn.execute("SELECT status, error FROM outbox WHERE shop_id=?", (SHOP,)).fetchone()
        assert outbox["status"] == "handed_to_owner"
    finally:
        channels.set_transport(channels.NoTransport())


def test_worker_routes_replies_to_dial(conn):
    sent = {"meta": [], "dial": []}
    ops = {ch: ChannelOps(send=lambda to, r, ch=ch: sent[ch].append(str(r)) or "id",
                          download=lambda url: (b"", "image/jpeg"), mark_read=lambda mid: None) for ch in sent}
    w = Worker(conn, threading.Lock(), ops=ops)
    w.process(WAMessage("916300000009", "d1", "text", text="Hi", profile_name="Kiran", channel="dial"))
    assert sent["dial"] and not sent["meta"]
    assert conn.execute("SELECT channel FROM shop WHERE shop_id='916300000009'").fetchone()[0] == "dial"


def test_scheduler_places_dial_call_only_for_unread_morning_order(conn, monkeypatch):
    monkeypatch.setenv("DIAL_API_KEY", "sk_live_test")
    monkeypatch.setenv("DIAL_FROM_NUMBER", "+14155550100")
    monkeypatch.setenv("DIAL_CALL_FROM_NUMBER", "+16053185921")
    called = []
    monkeypatch.setattr(
        dial_channel.httpx, "post",
        lambda url, headers=None, json=None, timeout=None: (
            called.append((url, headers, json)) or httpx.Response(201, json={"call": {"id": "call_1"}})
        ),
    )

    # Set last_inbound_at recent so proactive 7 AM WhatsApp send is inside 24h window.
    clock.set_now(datetime(2026, 12, 3, 7, 0))  # Thursday (SHOP salesman_day)
    try:
        conn.execute("UPDATE shop SET channel='dial', last_inbound_at=? WHERE shop_id=?",
                     (clock.now().replace(hour=6, minute=30).isoformat(), SHOP))
        w = Worker(conn, threading.Lock(), ops={
            "dial": ChannelOps(send=lambda to, r: "msg_7am", download=lambda u: (b"", "image/jpeg"), mark_read=lambda m: None)
        })
        assert (SHOP, "morning_order") in scheduler.tick(w)
        assert not called

        # At 9:35 AM with 7 AM proposal still unread, Dial places 1 voice call nudge.
        clock.set_now(datetime(2026, 12, 3, 9, 35))
        ran = scheduler.tick(w)
        assert (SHOP, "order_call_nudge") in ran
        assert len(called) == 1
        assert called[0][0].endswith("/api/v1/calls")
        assert called[0][2]["fromNumber"] == "+16053185921"
        assert called[0][1].get("Idempotency-Key", "").startswith("munshi-order-nudge-")
        assert "Sharma Distributors" in called[0][2]["outboundInstruction"]

        # Subsequent tick does not double-ring.
        clock.set_now(datetime(2026, 12, 3, 9, 40))
        assert (SHOP, "order_call_nudge") not in scheduler.tick(w)
        assert len(called) == 1
    finally:
        clock.set_now(None)


def test_scheduler_skips_dial_call_when_owner_read_proposal(conn, monkeypatch):
    monkeypatch.setenv("DIAL_API_KEY", "sk_live_test")
    monkeypatch.setenv("DIAL_FROM_NUMBER", "+14155550100")
    called = []
    monkeypatch.setattr(dial_channel, "place_call", lambda *a, **kw: called.append(a) or "call_x")

    clock.set_now(datetime(2026, 12, 3, 7, 0))
    try:
        conn.execute("UPDATE shop SET channel='dial', last_inbound_at=? WHERE shop_id=?",
                     (clock.now().replace(hour=6, minute=30).isoformat(), SHOP))
        w = Worker(conn, threading.Lock(), ops={
            "dial": ChannelOps(send=lambda to, r: "msg_7am_read", download=lambda u: (b"", "image/jpeg"), mark_read=lambda m: None)
        })
        scheduler.tick(w)
        # Simulate Dial `message.status_changed` marking the proposal as read.
        conn.execute("UPDATE message SET delivery='read' WHERE wa_message_id='msg_7am_read'")

        clock.set_now(datetime(2026, 12, 3, 9, 35))
        assert (SHOP, "order_call_nudge") not in scheduler.tick(w)
        assert not called
    finally:
        clock.set_now(None)
