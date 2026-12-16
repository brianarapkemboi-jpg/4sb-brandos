"""Official CJ Dropshipping Open API v2 client for automated sourcing & fulfillment."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any

from config import save_runtime_setting
from database import utc_now

CJ_API_BASE = "https://developers.cjdropshipping.com/api2.0/v1"


def cj_is_configured() -> bool:
    return bool(os.environ.get("CJ_API_KEY", "").strip())


def _http_json(
    url: str,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    payload: dict[str, Any] | None = None,
    timeout: int = 20,
) -> dict[str, Any]:
    req_headers = {"Accept": "application/json", "User-Agent": "4SB-BrandOS/2.0"}
    if headers:
        req_headers.update(headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(body)
        except Exception:
            parsed = {"message": body[:400]}
        return {"result": False, "code": exc.code, "message": parsed.get("message") or str(exc), "raw": parsed}
    except Exception as exc:
        return {"result": False, "code": 500, "message": str(exc)}


def get_cj_access_token(conn: Any | None = None) -> tuple[str | None, str]:
    """Fetch or return cached CJ Dropshipping access token (respects CJ's auth rate limit)."""
    api_key = os.environ.get("CJ_API_KEY", "").strip()
    if not api_key:
        return None, "CJ_API_KEY environment variable is not configured."

    if conn is not None:
        try:
            rows = conn.execute(
                "SELECT key, value FROM system_settings WHERE key IN ('cj_access_token', 'cj_access_token_expiry')"
            ).fetchall()
            cached = {r["key"]: r["value"] for r in rows}
            tok = cached.get("cj_access_token", "").strip()
            exp = cached.get("cj_access_token_expiry", "").strip()
            if tok and exp:
                exp_dt = datetime.fromisoformat(exp.replace("Z", "+00:00"))
                if exp_dt > datetime.now(timezone.utc) + timedelta(hours=6):
                    return tok, ""
        except Exception:
            pass

    resp = _http_json(
        f"{CJ_API_BASE}/authentication/getAccessToken",
        method="POST",
        payload={"apiKey": api_key},
    )
    data = resp.get("data") or {}
    token = data.get("accessToken")
    if not token:
        return None, resp.get("message") or "Failed to obtain CJ Dropshipping access token."

    expiry = data.get("accessTokenExpiryDate") or (
        datetime.now(timezone.utc) + timedelta(days=13)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")
    if conn is not None:
        try:
            now = utc_now()
            save_runtime_setting(conn, "cj_access_token", token, now)
            save_runtime_setting(conn, "cj_access_token_expiry", expiry, now)
        except Exception:
            pass
    return token, ""


def _parse_cj_price(raw_price: Any) -> float:
    if isinstance(raw_price, (int, float)):
        return float(raw_price)
    text = str(raw_price or "0").replace("$", "").strip()
    if "--" in text:
        text = text.split("--")[0].strip()
    elif "-" in text and not text.startswith("-"):
        text = text.split("-")[0].strip()
    try:
        return round(float(text), 2)
    except Exception:
        return 0.0


def search_cj_products(
    keyword: str,
    target_geo: str = "DE",
    limit: int = 5,
    conn: Any | None = None,
) -> dict[str, Any]:
    """Search CJ Dropshipping catalog for real supplier SKUs, photos, pricing, and EU/US freight."""
    token, err = get_cj_access_token(conn)
    if not token:
        return {
            "connected": False,
            "status": "needs_credentials" if not cj_is_configured() else "auth_error",
            "error": err,
            "matches": [],
        }

    headers = {"CJ-Access-Token": token}
    q = urllib.parse.urlencode({"keyWord": keyword.strip(), "page": 1, "size": max(1, min(limit, 10))})
    resp = _http_json(f"{CJ_API_BASE}/product/listV2?{q}", headers=headers)
    items: list[dict[str, Any]] = []
    if resp.get("result") and isinstance(resp.get("data"), dict):
        content = resp["data"].get("content") or []
        if content and isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and isinstance(block.get("productList"), list):
                    items.extend(block["productList"])
        if not items and isinstance(resp["data"].get("list"), list):
            items = resp["data"]["list"]

    if not items:
        q2 = urllib.parse.urlencode({"productNameEn": keyword.strip(), "pageNum": 1, "pageSize": max(1, min(limit, 10))})
        resp2 = _http_json(f"{CJ_API_BASE}/product/list?{q2}", headers=headers)
        if resp2.get("result") and isinstance(resp2.get("data"), dict):
            items = resp2["data"].get("list") or []

    matches: list[dict[str, Any]] = []
    for raw in items[:limit]:
        pid = str(raw.get("id") or raw.get("pid") or "").strip()
        name = str(raw.get("nameEn") or raw.get("productNameEn") or keyword).strip()
        image = str(raw.get("bigImage") or raw.get("productImage") or "").strip()
        unit_price = _parse_cj_price(raw.get("sellPrice") or raw.get("nowPrice") or 0)
        vid = ""
        warehouse = str(raw.get("warehouseInventoryNum") or "CN")
        shipping_cost = 8.0
        shipping_days = "7-12 days"

        # Fetch first variant VID for fulfillment readiness
        if pid:
            detail = _http_json(
                f"{CJ_API_BASE}/product/query?{urllib.parse.urlencode({'pid': pid})}",
                headers=headers,
                timeout=12,
            )
            d_data = detail.get("data") if isinstance(detail.get("data"), dict) else {}
            variants = d_data.get("variants") or []
            if variants and isinstance(variants, list):
                first_v = variants[0]
                vid = str(first_v.get("vid") or "").strip()
                if first_v.get("variantSellPrice"):
                    unit_price = _parse_cj_price(first_v.get("variantSellPrice")) or unit_price
                if first_v.get("variantImage") and not image:
                    image = str(first_v.get("variantImage"))

            if vid:
                freight = _http_json(
                    f"{CJ_API_BASE}/logistic/freightCalculate",
                    method="POST",
                    headers=headers,
                    payload={
                        "startCountryCode": "CN",
                        "endCountryCode": target_geo.upper(),
                        "products": [{"quantity": 1, "vid": vid}],
                    },
                    timeout=12,
                )
                f_list = freight.get("data") if isinstance(freight.get("data"), list) else []
                if f_list:
                    best = min(f_list, key=lambda x: _parse_cj_price(x.get("logisticPrice", 999)))
                    shipping_cost = _parse_cj_price(best.get("logisticPrice", 8.0)) or 8.0
                    shipping_days = str(best.get("logisticAging") or "7-12 days")

        matches.append(
            {
                "cj_pid": pid,
                "cj_vid": vid,
                "supplier_product_name": name,
                "product_image_url": image,
                "cj_unit_price": unit_price,
                "shipping_cost": shipping_cost,
                "shipping_days": shipping_days,
                "warehouse_country": "EU/CN" if warehouse else "CN",
                "target_geo": target_geo.upper(),
                "raw": raw,
            }
        )

    return {
        "connected": True,
        "status": "ok" if matches else "no_matches",
        "matches": matches,
    }


def create_cj_fulfillment_order(
    order: dict[str, Any],
    cj_vid: str,
    conn: Any | None = None,
) -> dict[str, Any]:
    """Automatically place a tracked dropshipping order with CJ Dropshipping after customer payment."""
    token, err = get_cj_access_token(conn)
    if not token:
        return {"ok": False, "status": "needs_credentials", "error": err}
    if not cj_vid:
        return {"ok": False, "status": "missing_cj_vid", "error": "No CJ variant ID (cj_vid) mapped to this product."}

    addr = order.get("shipping_address") or {}
    country_code = str(addr.get("country") or "DE").upper()
    payload = {
        "orderNumber": order["order_number"],
        "shippingZip": str(addr.get("postal_code") or ""),
        "shippingCountryCode": country_code,
        "shippingCountry": country_code,
        "shippingProvince": str(addr.get("state") or addr.get("city") or ""),
        "shippingCity": str(addr.get("city") or ""),
        "shippingAddress": str(addr.get("line1") or ""),
        "shippingAddress2": str(addr.get("line2") or ""),
        "shippingCustomerName": str(order.get("customer_name") or "Customer"),
        "shippingPhone": str(addr.get("phone") or "0000000000"),
        "email": str(order.get("customer_email") or ""),
        "logisticName": "CJPacket Ordinary",
        "fromCountryCode": "CN",
        "products": [
            {
                "vid": cj_vid,
                "quantity": int(order.get("quantity") or 1),
            }
        ],
    }
    resp = _http_json(
        f"{CJ_API_BASE}/shopping/order/createOrderV2",
        method="POST",
        headers={"CJ-Access-Token": token},
        payload=payload,
    )
    if resp.get("result") and resp.get("data"):
        cj_order_id = str(resp["data"].get("orderId") or resp["data"].get("cjOrderId") or "")
        return {"ok": True, "status": "submitted_cj", "cj_order_id": cj_order_id, "raw": resp["data"]}
    return {"ok": False, "status": "failed", "error": resp.get("message") or "CJ order creation failed", "raw": resp}
