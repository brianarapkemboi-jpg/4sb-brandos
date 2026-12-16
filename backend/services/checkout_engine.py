"""Real Stripe Checkout Sessions & Webhook signature verification for autonomous /store and /lp/{slug} orders."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

SUPPORTED_SHIPPING_COUNTRIES = [
    "DE", "GB", "FR", "NL", "ES", "IT", "SE", "PL", "AT", "BE", "IE", "DK", "FI", "PT", "US", "CA",
]

CURRENCY_BY_SYMBOL = {
    "€": "eur",
    "£": "gbp",
    "$": "usd",
}


def stripe_status() -> dict[str, bool]:
    return {
        "checkout_configured": bool(os.environ.get("STRIPE_SECRET_KEY", "").strip()),
        "webhook_configured": bool(os.environ.get("STRIPE_WEBHOOK_SECRET", "").strip()),
    }


def create_stripe_checkout_session(
    listing: dict[str, Any],
    order_number: str,
    quantity: int,
    base_url: str,
    utm: dict[str, str] | None = None,
    product_image_url: str = "",
) -> dict[str, Any]:
    """Create a real hosted Stripe Checkout Session with EU/UK/US shipping address collection."""
    secret_key = os.environ.get("STRIPE_SECRET_KEY", "").strip()
    if not secret_key:
        return {
            "ok": False,
            "status": "needs_credentials",
            "error": "STRIPE_SECRET_KEY is not configured yet. Add it in Vercel Environment Variables to accept live payments.",
        }

    qty = max(1, min(int(quantity), 10))
    unit_price = float(listing.get("selling_price") or 99.0)
    unit_cents = int(round(unit_price * 100))
    currency = CURRENCY_BY_SYMBOL.get(listing.get("currency_symbol") or "€", "eur")
    utm = utm or {}

    base = base_url.rstrip("/")
    slug = listing["slug"]
    fields: list[tuple[str, str]] = [
        ("mode", "payment"),
        ("client_reference_id", order_number),
        ("success_url", f"{base}/store/order-success?order={urllib.parse.quote(order_number)}&session_id={{CHECKOUT_SESSION_ID}}"),
        ("cancel_url", f"{base}/lp/{urllib.parse.quote(slug)}?cancelled=1"),
        ("line_items[0][quantity]", str(qty)),
        ("line_items[0][price_data][currency]", currency),
        ("line_items[0][price_data][unit_amount]", str(unit_cents)),
        ("line_items[0][price_data][product_data][name]", listing["product_name"][:120]),
        (
            "line_items[0][price_data][product_data][description]",
            f"VAT-inclusive tracked delivery + 60-day home trial ({listing.get('target_geo', 'DE')})",
        ),
        ("phone_number_collection[enabled]", "true"),
        ("metadata[order_number]", order_number),
        ("metadata[listing_slug]", slug),
        ("metadata[utm_source]", utm.get("utm_source", "")),
        ("metadata[utm_campaign]", utm.get("utm_campaign", "")),
        ("metadata[utm_content]", utm.get("utm_content", "")),
        ("metadata[fbclid]", utm.get("fbclid", "")),
    ]
    if product_image_url and product_image_url.startswith("https://"):
        fields.append(("line_items[0][price_data][product_data][images][0]", product_image_url))

    for idx, cc in enumerate(SUPPORTED_SHIPPING_COUNTRIES):
        fields.append((f"shipping_address_collection[allowed_countries][{idx}]", cc))

    auth = base64.b64encode(f"{secret_key}:".encode("utf-8")).decode("ascii")
    body = urllib.parse.urlencode(fields).encode("utf-8")
    req = urllib.request.Request(
        "https://api.stripe.com/v1/checkout/sessions",
        data=body,
        method="POST",
        headers={
            "Authorization": f"Basic {auth}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            return {
                "ok": True,
                "session_id": data.get("id", ""),
                "checkout_url": data.get("url", ""),
                "currency": currency.upper(),
            }
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        try:
            msg = (json.loads(err_body).get("error") or {}).get("message") or err_body[:300]
        except Exception:
            msg = err_body[:300]
        return {"ok": False, "status": "stripe_error", "error": msg}
    except Exception as exc:
        return {"ok": False, "status": "stripe_error", "error": str(exc)}


def verify_stripe_webhook_signature(payload_bytes: bytes, sig_header: str, webhook_secret: str) -> bool:
    """Verify Stripe-Signature header using constant-time HMAC-SHA256."""
    if not sig_header or not webhook_secret:
        return False
    parts: dict[str, list[str]] = {}
    for item in sig_header.split(","):
        if "=" in item:
            k, v = item.split("=", 1)
            parts.setdefault(k.strip(), []).append(v.strip())
    ts_list = parts.get("t") or []
    v1_list = parts.get("v1") or []
    if not ts_list or not v1_list:
        return False
    timestamp = ts_list[0]
    try:
        if abs(time.time() - int(timestamp)) > 300:
            return False
    except Exception:
        return False
    signed_payload = f"{timestamp}.".encode("utf-8") + payload_bytes
    expected = hmac.new(webhook_secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, sig) for sig in v1_list)
