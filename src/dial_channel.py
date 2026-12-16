"""Dial (getdial.ai) channel: WhatsApp messaging, read receipts, and voice-call nudges on one number.

Env:
  DIAL_API_KEY            sk_live_... API key from Dial (`dial auth login`)
  DIAL_FROM_NUMBER        E.164 phone number or Dial phoneNumberId for WhatsApp/SMS (and default for calls)
  DIAL_CALL_FROM_NUMBER   optional voice-capable E.164/ID if WhatsApp line has no call capability
  DIAL_WEBHOOK_SECRET     signing secret from `dial webhook secret <id>` (verifies X-Dial-Signature)
  DIAL_MESSAGING_CHANNEL  whatsapp (default) | sms
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import time

import httpx

from . import twilio_wa
from .channels import DeliveryError
from .whatsapp import WAMessage

log = logging.getLogger("munshi.dial")

TEXT_LIMIT = 4000
MAX_SIGNATURE_AGE = 300


def _cfg(name: str, default: str | None = None) -> str | None:
    return os.environ.get(name, default)


def _base() -> str:
    return (_cfg("DIAL_API_BASE") or "https://api.getdial.ai").rstrip("/")


def configured() -> bool:
    return bool(_cfg("DIAL_API_KEY") and (_cfg("DIAL_FROM_NUMBER") or _cfg("DIAL_CALL_FROM_NUMBER")))


def _call_from_number() -> str | None:
    return _cfg("DIAL_CALL_FROM_NUMBER") or _cfg("DIAL_FROM_NUMBER")


def _headers(idempotency_key: str | None = None) -> dict[str, str]:
    h = {"Authorization": f"Bearer {_cfg('DIAL_API_KEY')}", "Content-Type": "application/json"}
    if idempotency_key:
        h["Idempotency-Key"] = idempotency_key
    return h


def _e164(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    return f"+{digits}" if digits else phone


# --------------------------------------------------------------------------- #
# Inbound webhooks
# --------------------------------------------------------------------------- #
def valid_signature(raw_body: bytes, header: str | None, now: float | None = None) -> bool:
    """X-Dial-Signature: t=<unix-seconds>,v1=<hex-hmac-sha256> over `{t}.{rawBody}`."""
    secret = _cfg("DIAL_WEBHOOK_SECRET")
    if not secret:
        return os.environ.get("MUNSHI_ALLOW_UNSIGNED") == "1"
    if not header:
        return False
    parts = dict(p.split("=", 1) for p in header.split(",") if "=" in p)
    t_str, sig = parts.get("t", "").strip(), parts.get("v1", "").strip()
    if not t_str or not sig:
        return False
    try:
        ts = float(t_str)
    except ValueError:
        return False
    cur = time.time() if now is None else now
    if abs(cur - ts) >= MAX_SIGNATURE_AGE:
        return False
    payload = t_str.encode() + b"." + raw_body
    expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig.lower(), expected.lower())


def parse_webhook(payload: dict) -> tuple[WAMessage | None, dict | None]:
    """Returns (inbound_message, status_update) for a Dial webhook event envelope."""
    etype = payload.get("type")
    data = payload.get("data") or {}
    if etype == "message.received":
        if data.get("groupId"):
            return None, None  # Munshi is 1-to-1 per shop owner; skip group chats
        wa_id = re.sub(r"\D", "", data.get("from") or "")
        mid = data.get("messageId")
        if not wa_id or not mid:
            return None, None
        body = (data.get("body") or "").strip()
        msg = WAMessage(wa_id=wa_id, message_id=mid, type="text", text=body,
                        timestamp=payload.get("createdAt"), channel="dial")
        media = data.get("media") or []
        if media:
            first = media[0]
            ctype = (first.get("contentType") or "").lower()
            msg.media_id = first.get("url")
            msg.mime_type = ctype
            if ctype.startswith("image/"):
                msg.type = "image"
            elif ctype.startswith("audio/"):
                msg.type = "audio"
            else:
                msg.type = "other"
        return msg, None
    if etype == "message.status_changed":
        mid = data.get("messageId")
        if not mid:
            return None, None
        return None, {
            "message_id": mid,
            "changed": data.get("changed"),
            "delivery_state": data.get("deliveryState"),
            "read_state": data.get("readState"),
            "error": data.get("deliveryError"),
            "recipient": re.sub(r"\D", "", data.get("to") or ""),
        }
    return None, None


def download_media(url: str) -> tuple[bytes, str]:
    r = httpx.get(url, follow_redirects=True, timeout=60)
    r.raise_for_status()
    return r.content, (r.headers.get("content-type") or "application/octet-stream").split(";")[0]


# --------------------------------------------------------------------------- #
# Outbound messages & voice calls
# --------------------------------------------------------------------------- #
def _raise_for_error(r: httpx.Response) -> None:
    try:
        err = r.json()
    except ValueError:
        err = {}
    code = err.get("code")
    msg = err.get("error") or r.text[:200]
    detail = f"{code}: {msg}" if code else str(msg)
    raise DeliveryError(f"Dial error {r.status_code}: {detail}", code=r.status_code)


def _post_message(to: str, body: str, channel: str | None = None) -> str:
    if not configured():
        raise DeliveryError("Dial is not configured")
    payload = {
        "to": _e164(to),
        "fromNumber": _cfg("DIAL_FROM_NUMBER"),
        "channel": channel or _cfg("DIAL_MESSAGING_CHANNEL") or "whatsapp",
        "body": body,
    }
    try:
        # WhatsApp sends on Dial simulate natural typing latency (up to ~30s), so allow 60s.
        r = httpx.post(f"{_base()}/api/v1/messages", headers=_headers(), json=payload, timeout=60)
    except httpx.HTTPError as e:
        raise DeliveryError(f"network error: {e}") from e
    if r.status_code >= 400:
        _raise_for_error(r)
    return ((r.json().get("message") or {}).get("id")) or ""


def send_text(to: str, text: str, channel: str | None = None) -> str:
    mid = ""
    for part in twilio_wa._chunks(text, TEXT_LIMIT):
        mid = _post_message(to, part, channel)
    return mid


def send_reply(to: str, reply) -> str:
    buttons = getattr(reply, "buttons", None)
    text = str(reply) + ("\n\n" + twilio_wa.buttons_as_text(buttons) if buttons else "")
    return send_text(to, text)


def mark_read(message_id: str) -> None:
    return None  # Dial handles WhatsApp read state server-side


def place_call(to: str, instruction: str, language: str = "en",
               idempotency_key: str | None = None, max_duration: int = 120) -> str:
    """Place an outbound AI voice call using Dial's managed voice runtime."""
    from_num = _call_from_number()
    if not (_cfg("DIAL_API_KEY") and from_num):
        raise DeliveryError("Dial is not configured")
    lang_tag = {"kn": "kn-IN", "hi": "hi-IN"}.get((language or "en").lower(), "en-IN")
    payload = {
        "to": _e164(to),
        "fromNumber": from_num,
        "outboundInstruction": instruction,
        "language": lang_tag,
        "maxCallDurationSeconds": max_duration,
    }
    try:
        r = httpx.post(f"{_base()}/api/v1/calls", headers=_headers(idempotency_key), json=payload, timeout=30)
    except httpx.HTTPError as e:
        raise DeliveryError(f"network error: {e}") from e
    if r.status_code >= 400:
        _raise_for_error(r)
    return ((r.json().get("call") or {}).get("id")) or ""


class Transport:
    """channels.Transport for proactive orders and inter-shop notes sent over Dial."""

    def send_order_to_distributor(self, to: str, shop_name: str, text: str, channel: str | None = None) -> str:
        return send_text(to, text)

    def send_text(self, to: str, text: str, channel: str | None = None) -> str:
        return send_text(to, text)
