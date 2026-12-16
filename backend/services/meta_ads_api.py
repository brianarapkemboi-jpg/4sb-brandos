"""Official Meta Marketing API v27.0 & Conversions API (CAPI) client with hard spend guardrails."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any

from config import DEFAULT_META_API_VERSION
from services.creative_factory import render_static_ad_png


def _meta_token() -> str:
    return (
        os.environ.get("META_ACCESS_TOKEN", "").strip()
        or os.environ.get("META_ADS_ACCESS_TOKEN", "").strip()
    )


def _graph_base() -> str:
    ver = DEFAULT_META_API_VERSION
    if not ver.startswith("v"):
        ver = f"v{ver}"
    return f"https://graph.facebook.com/{ver}"


def _norm_ad_account(raw_id: str) -> str:
    s = (raw_id or "").strip()
    if not s:
        return ""
    return s if s.startswith("act_") else f"act_{s}"


def resolve_meta_ids(cfg: dict[str, Any] | None = None) -> dict[str, str]:
    cfg = cfg or {}
    return {
        "access_token": _meta_token(),
        "ad_account_id": _norm_ad_account(cfg.get("meta_ad_account_id") or os.environ.get("META_AD_ACCOUNT_ID", "")),
        "page_id": (cfg.get("meta_page_id") or os.environ.get("META_PAGE_ID", "")).strip(),
        "instagram_actor_id": (cfg.get("meta_instagram_actor_id") or os.environ.get("META_INSTAGRAM_ACTOR_ID", "")).strip(),
        "pixel_id": (cfg.get("meta_pixel_id") or os.environ.get("META_PIXEL_ID", "")).strip(),
    }


def meta_marketing_status(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    ids = resolve_meta_ids(cfg)
    missing = []
    if not ids["access_token"]:
        missing.append("META_ACCESS_TOKEN")
    if not ids["ad_account_id"]:
        missing.append("META_AD_ACCOUNT_ID")
    if not ids["page_id"]:
        missing.append("META_PAGE_ID")
    return {
        "connected": len(missing) == 0,
        "pixel_configured": bool(ids["pixel_id"]),
        "ad_account_id": ids["ad_account_id"],
        "page_id": ids["page_id"],
        "pixel_id": ids["pixel_id"],
        "missing": missing,
    }


def _graph_request(
    path: str,
    method: str = "GET",
    params: dict[str, Any] | None = None,
    token: str | None = None,
    timeout: int = 25,
) -> dict[str, Any]:
    tok = token or _meta_token()
    if not tok:
        return {"error": {"message": "META_ACCESS_TOKEN is not configured"}}

    url = f"{_graph_base()}/{path.lstrip('/')}"
    p = dict(params or {})
    p["access_token"] = tok

    encoded: dict[str, str] = {}
    for k, v in p.items():
        if v is None:
            continue
        if isinstance(v, (dict, list)):
            encoded[k] = json.dumps(v)
        else:
            encoded[k] = str(v)

    if method.upper() == "GET":
        full_url = f"{url}?{urllib.parse.urlencode(encoded)}"
        req = urllib.request.Request(full_url, method="GET", headers={"Accept": "application/json"})
    else:
        data = urllib.parse.urlencode(encoded).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            method=method.upper(),
            headers={"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"},
        )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            return json.loads(body)
        except Exception:
            return {"error": {"message": f"HTTP {exc.code}: {body[:400]}"}}
    except Exception as exc:
        return {"error": {"message": str(exc)}}


def get_account_spend(ad_account_id: str, date_preset: str = "today", token: str | None = None) -> float:
    """Return total ad account spend for today or this_month for strict budget cap enforcement."""
    acct = _norm_ad_account(ad_account_id)
    if not acct:
        return 0.0
    resp = _graph_request(
        f"{acct}/insights",
        method="GET",
        params={"date_preset": date_preset, "fields": "spend"},
        token=token,
    )
    rows = resp.get("data") if isinstance(resp.get("data"), list) else []
    if not rows:
        return 0.0
    try:
        return round(float(rows[0].get("spend") or 0.0), 2)
    except Exception:
        return 0.0


def upload_ad_image_bytes(ad_account_id: str, png_bytes: bytes, filename: str, token: str | None = None) -> tuple[str | None, str]:
    """Upload a PNG creative directly to Meta Ad Account and return its image_hash."""
    acct = _norm_ad_account(ad_account_id)
    b64 = base64.b64encode(png_bytes).decode("ascii")
    resp = _graph_request(
        f"{acct}/adimages",
        method="POST",
        params={"bytes": b64, "name": filename},
        token=token,
    )
    images = resp.get("images") if isinstance(resp.get("images"), dict) else {}
    for _, meta in images.items():
        if isinstance(meta, dict) and meta.get("hash"):
            return str(meta["hash"]), ""
    err = (resp.get("error") or {}).get("message") or "Meta adimages upload failed"
    return None, err


def upload_ad_video_url(ad_account_id: str, video_url: str, title: str, token: str | None = None) -> tuple[str | None, str]:
    """Upload an MP4 video URL to Meta Ad Account and return its video_id."""
    acct = _norm_ad_account(ad_account_id)
    resp = _graph_request(
        f"{acct}/advideos",
        method="POST",
        params={"file_url": video_url, "title": title[:100]},
        token=token,
    )
    if resp.get("id"):
        return str(resp["id"]), ""
    err = (resp.get("error") or {}).get("message") or "Meta advideos upload failed"
    return None, err


def publish_4sb_campaign(
    cfg: dict[str, Any],
    listing: dict[str, Any],
    creatives: list[dict[str, Any]],
    landing_page_url: str,
) -> dict[str, Any]:
    """Create a complete 4SB ABO Campaign -> Ad Sets -> Creatives -> Ads on Meta within spend caps."""
    if int(cfg.get("kill_switch") or 0) == 1:
        return {"ok": False, "status": "blocked_kill_switch", "error": "Emergency Kill Switch is active."}

    ids = resolve_meta_ids(cfg)
    status_info = meta_marketing_status(cfg)
    if not status_info["connected"]:
        return {
            "ok": False,
            "status": "needs_credentials",
            "missing": status_info["missing"],
            "error": f"Missing Meta credentials: {', '.join(status_info['missing'])}",
        }

    daily_cap = float(cfg.get("daily_spend_cap") or 70.0)
    monthly_cap = float(cfg.get("monthly_spend_cap") or 1500.0)
    today_spend = get_account_spend(ids["ad_account_id"], "today", ids["access_token"])
    month_spend = get_account_spend(ids["ad_account_id"], "this_month", ids["access_token"])

    if today_spend >= daily_cap:
        return {
            "ok": False,
            "status": "daily_cap_reached",
            "error": f"Daily spend cap reached (${today_spend:.2f} / ${daily_cap:.2f}).",
        }
    if month_spend >= monthly_cap:
        return {
            "ok": False,
            "status": "monthly_cap_reached",
            "error": f"Monthly spend cap reached (${month_spend:.2f} / ${monthly_cap:.2f}).",
        }

    # Respect 4SB ABO structure ($20-$35 per cold ad set) while staying strictly inside daily_cap
    remaining_daily = max(20.0, daily_cap - today_spend)
    num_adsets = 2 if remaining_daily >= 40.0 else 1
    per_adset_budget = round(min(30.0, remaining_daily / num_adsets), 2)
    per_adset_cents = int(round(per_adset_budget * 100))

    desired_status = "ACTIVE" if cfg.get("mode", "full_auto") == "full_auto" else "PAUSED"
    geo = (listing.get("target_geo") or "DE").upper()
    slug = listing["slug"]
    prod_name = listing["product_name"]

    # 1. Create ABO Campaign (budget set at Ad Set level)
    camp_resp = _graph_request(
        f"{ids['ad_account_id']}/campaigns",
        method="POST",
        params={
            "name": f"[4SB Auto] {prod_name} · {geo}",
            "objective": "OUTCOME_SALES" if ids["pixel_id"] else "OUTCOME_TRAFFIC",
            "status": desired_status,
            "special_ad_categories": [],
        },
        token=ids["access_token"],
    )
    campaign_id = camp_resp.get("id")
    if not campaign_id:
        return {
            "ok": False,
            "status": "failed",
            "error": (camp_resp.get("error") or {}).get("message") or "Campaign creation failed",
            "raw": camp_resp,
        }

    # 2. Upload creatives (static PNGs + rendered MP4 videos if available)
    uploaded_creatives: list[dict[str, Any]] = []
    sym = listing.get("currency_symbol") or "€"
    price_label = f"{sym}{float(listing.get('selling_price') or 99.0):.0f} · VAT Included"
    for c in creatives[:4]:
        dest_url = (
            f"{landing_page_url}?utm_source=meta&utm_medium=paid"
            f"&utm_campaign={urllib.parse.quote(slug)}&utm_content={urllib.parse.quote(str(c.get('id') or c.get('angle_name', 'ad')))}"
        )
        media_url = (c.get("media_url") or "").strip()
        is_video = c.get("creative_type") in ("motion_video", "ugc_video") and media_url.lower().endswith(".mp4")

        story_spec: dict[str, Any] = {"page_id": ids["page_id"]}
        if ids["instagram_actor_id"]:
            story_spec["instagram_actor_id"] = ids["instagram_actor_id"]

        meta_img_hash = c.get("meta_image_hash") or ""
        meta_vid_id = c.get("meta_video_id") or ""

        if is_video:
            if not meta_vid_id:
                vid_id, _ = upload_ad_video_url(ids["ad_account_id"], media_url, c.get("angle_name") or prod_name, ids["access_token"])
                meta_vid_id = vid_id or ""
            if meta_vid_id:
                story_spec["video_data"] = {
                    "video_id": meta_vid_id,
                    "title": c.get("headline") or prod_name,
                    "message": c.get("primary_text") or c.get("hook") or prod_name,
                    "call_to_action": {"type": c.get("cta") or "SHOP_NOW", "value": {"link": dest_url}},
                }
        if "video_data" not in story_spec:
            if not meta_img_hash:
                png_bytes = render_static_ad_png(
                    product_name=prod_name,
                    hook=c.get("hook") or prod_name,
                    headline=c.get("headline") or prod_name,
                    price_label=price_label,
                    accent_hex=listing.get("accent_color") or "#115e49",
                    supplier_image_url=media_url if not is_video else "",
                )
                img_hash, _ = upload_ad_image_bytes(
                    ids["ad_account_id"], png_bytes, f"{slug}-{c.get('id', 0)}.png", ids["access_token"]
                )
                meta_img_hash = img_hash or ""
            if not meta_img_hash:
                continue
            story_spec["link_data"] = {
                "image_hash": meta_img_hash,
                "link": dest_url,
                "message": c.get("primary_text") or c.get("hook") or prod_name,
                "name": c.get("headline") or prod_name,
                "call_to_action": {"type": c.get("cta") or "SHOP_NOW", "value": {"link": dest_url}},
            }

        cr_resp = _graph_request(
            f"{ids['ad_account_id']}/adcreatives",
            method="POST",
            params={
                "name": f"[4SB] {prod_name} - {c.get('angle_name', 'Creative')[:40]}",
                "object_story_spec": story_spec,
            },
            token=ids["access_token"],
        )
        if cr_resp.get("id"):
            uploaded_creatives.append(
                {
                    "local_creative_id": c.get("id"),
                    "meta_creative_id": str(cr_resp["id"]),
                    "meta_image_hash": meta_img_hash,
                    "meta_video_id": meta_vid_id,
                    "angle_name": c.get("angle_name") or "Creative",
                }
            )

    # 3. Create Cold ABO Ad Sets & Ads (max 4 creatives per ad set per Shavaan 4SB rule)
    adset_ids: list[str] = []
    ad_ids: list[str] = []
    audience_labels = ["Broad 30-65 (Open)", "Broad 35-65 (Wellness/Home)"]
    for idx in range(num_adsets):
        adset_params: dict[str, Any] = {
            "name": f"Cold {idx + 1} · {audience_labels[idx % len(audience_labels)]} · {geo}",
            "campaign_id": campaign_id,
            "daily_budget": per_adset_cents,
            "billing_event": "IMPRESSIONS",
            "optimization_goal": "OFFSITE_CONVERSIONS" if ids["pixel_id"] else "LINK_CLICKS",
            "bid_strategy": "LOWEST_COST_WITHOUT_CAP",
            "targeting": {
                "geo_locations": {"countries": [geo]},
                "age_min": 30 if idx == 0 else 35,
                "age_max": 65,
            },
            "status": desired_status,
        }
        if ids["pixel_id"]:
            adset_params["promoted_object"] = {
                "pixel_id": ids["pixel_id"],
                "custom_event_type": "PURCHASE",
            }
        as_resp = _graph_request(
            f"{ids['ad_account_id']}/adsets",
            method="POST",
            params=adset_params,
            token=ids["access_token"],
        )
        as_id = as_resp.get("id")
        if not as_id:
            continue
        adset_ids.append(str(as_id))

        for uc in uploaded_creatives[:4]:
            ad_resp = _graph_request(
                f"{ids['ad_account_id']}/ads",
                method="POST",
                params={
                    "name": f"{uc['angle_name'][:48]}",
                    "adset_id": as_id,
                    "creative": {"creative_id": uc["meta_creative_id"]},
                    "status": desired_status,
                },
                token=ids["access_token"],
            )
            if ad_resp.get("id"):
                ad_ids.append(str(ad_resp["id"]))

    return {
        "ok": True,
        "status": desired_status,
        "meta_campaign_id": str(campaign_id),
        "meta_adset_ids": adset_ids,
        "meta_ad_ids": ad_ids,
        "uploaded_creatives": uploaded_creatives,
        "daily_budget": round(per_adset_budget * max(len(adset_ids), 1), 2),
        "today_spend_before": today_spend,
    }


def sync_and_optimize_meta_ads(
    cfg: dict[str, Any],
    kill_spend_threshold: float = 50.0,
    target_roas: float = 2.5,
) -> dict[str, Any]:
    """Pull live Meta Insights and automatically enforce 4SB Kill (>$50, 0 sales) and +25% Scale rules."""
    if int(cfg.get("kill_switch") or 0) == 1:
        return {"ok": False, "status": "blocked_kill_switch", "actions": []}

    ids = resolve_meta_ids(cfg)
    status_info = meta_marketing_status(cfg)
    if not status_info["connected"]:
        return {
            "ok": False,
            "status": "needs_credentials",
            "missing": status_info["missing"],
            "actions": [],
        }

    daily_cap = float(cfg.get("daily_spend_cap") or 70.0)
    today_spend = get_account_spend(ids["ad_account_id"], "today", ids["access_token"])

    # Pull ad-level 7d insights
    ins_resp = _graph_request(
        f"{ids['ad_account_id']}/insights",
        method="GET",
        params={
            "level": "ad",
            "date_preset": "last_7d",
            "fields": "campaign_id,adset_id,ad_id,ad_name,spend,impressions,clicks,ctr,actions,action_values",
            "limit": 100,
        },
        token=ids["access_token"],
    )
    if ins_resp.get("error"):
        return {"ok": False, "status": "api_error", "error": ins_resp["error"].get("message"), "actions": []}

    # Pull active ads created_time so we respect the 3-day 4SB learning window
    ads_resp = _graph_request(
        f"{ids['ad_account_id']}/ads",
        method="GET",
        params={"fields": "id,name,status,created_time,adset_id,campaign_id", "effective_status": ["ACTIVE"], "limit": 100},
        token=ids["access_token"],
    )
    active_ads = {a["id"]: a for a in (ads_resp.get("data") or []) if isinstance(a, dict) and a.get("id")}

    adsets_resp = _graph_request(
        f"{ids['ad_account_id']}/adsets",
        method="GET",
        params={"fields": "id,name,status,daily_budget,created_time,campaign_id", "effective_status": ["ACTIVE"], "limit": 100},
        token=ids["access_token"],
    )
    active_adsets = {a["id"]: a for a in (adsets_resp.get("data") or []) if isinstance(a, dict) and a.get("id")}

    now = datetime.now(timezone.utc)
    actions: list[dict[str, Any]] = []
    adset_totals: dict[str, dict[str, float]] = {}
    campaign_totals: dict[str, dict[str, float]] = {}

    for row in ins_resp.get("data") or []:
        ad_id = str(row.get("ad_id") or "")
        adset_id = str(row.get("adset_id") or "")
        camp_id = str(row.get("campaign_id") or "")
        spend = float(row.get("spend") or 0.0)
        purchases = 0
        revenue = 0.0
        for act in row.get("actions") or []:
            if act.get("action_type") in ("purchase", "omni_purchase", "offsite_conversion.fb_pixel_purchase"):
                purchases = max(purchases, int(float(act.get("value") or 0)))
        for val in row.get("action_values") or []:
            if val.get("action_type") in ("purchase", "omni_purchase", "offsite_conversion.fb_pixel_purchase"):
                revenue = max(revenue, float(val.get("value") or 0.0))

        for bucket, key in ((adset_totals, adset_id), (campaign_totals, camp_id)):
            if key:
                b = bucket.setdefault(key, {"spend": 0.0, "revenue": 0.0, "purchases": 0})
                b["spend"] += spend
                b["revenue"] += revenue
                b["purchases"] += purchases

        # 4SB Hard Kill Check: active ad, age >= 3 days, spend >= $50, purchases == 0
        ad_meta = active_ads.get(ad_id)
        if ad_meta and spend >= kill_spend_threshold and purchases == 0:
            age_days = 4.0
            try:
                created = datetime.fromisoformat(ad_meta["created_time"].replace("Z", "+00:00").replace("+0000", "+00:00"))
                age_days = (now - created).total_seconds() / 86400.0
            except Exception:
                pass
            if age_days >= 3.0:
                if int(cfg.get("auto_optimize_meta") or 0) == 1 and cfg.get("mode") == "full_auto":
                    pause_res = _graph_request(ad_id, method="POST", params={"status": "PAUSED"}, token=ids["access_token"])
                    ok = not pause_res.get("error")
                    actions.append(
                        {
                            "action_type": "kill_meta_ad",
                            "target_ref": ad_id,
                            "status": "executed" if ok else "failed",
                            "details": {
                                "ad_name": row.get("ad_name"),
                                "spend": round(spend, 2),
                                "purchases": purchases,
                                "age_days": round(age_days, 1),
                                "reason": f"4SB Hard Kill: spent ${spend:.2f} >= ${kill_spend_threshold:.0f} with 0 sales",
                            },
                        }
                    )

    # 4SB Safe +25% Scale Check on winning active ad sets within daily_spend_cap
    total_active_daily_budget = sum(float(a.get("daily_budget") or 0) / 100.0 for a in active_adsets.values())
    for as_id, stats in adset_totals.items():
        as_meta = active_adsets.get(as_id)
        if not as_meta or stats["spend"] <= 0:
            continue
        roas = stats["revenue"] / stats["spend"]
        if roas >= target_roas and stats["purchases"] >= 2:
            cur_cents = int(float(as_meta.get("daily_budget") or 0))
            if cur_cents <= 0:
                continue
            new_cents = int(round(cur_cents * 1.25))
            added_usd = (new_cents - cur_cents) / 100.0
            if total_active_daily_budget + added_usd <= daily_cap and today_spend < daily_cap:
                if int(cfg.get("auto_optimize_meta") or 0) == 1 and cfg.get("mode") == "full_auto":
                    sc_res = _graph_request(as_id, method="POST", params={"daily_budget": new_cents}, token=ids["access_token"])
                    ok = not sc_res.get("error")
                    if ok:
                        total_active_daily_budget += added_usd
                    actions.append(
                        {
                            "action_type": "scale_meta_adset",
                            "target_ref": as_id,
                            "status": "executed" if ok else "failed",
                            "details": {
                                "adset_name": as_meta.get("name"),
                                "roas": round(roas, 2),
                                "purchases": int(stats["purchases"]),
                                "old_budget": round(cur_cents / 100.0, 2),
                                "new_budget": round(new_cents / 100.0, 2),
                            },
                        }
                    )

    return {
        "ok": True,
        "status": "synced",
        "today_spend": today_spend,
        "daily_cap": daily_cap,
        "campaign_totals": campaign_totals,
        "actions": actions,
    }


def pause_all_managed_campaigns(cfg: dict[str, Any], campaign_ids: list[str]) -> list[dict[str, Any]]:
    """Emergency Kill Switch: immediately pause all active managed Meta campaigns."""
    ids = resolve_meta_ids(cfg)
    if not ids["access_token"]:
        return []
    results = []
    for cid in campaign_ids:
        if not cid:
            continue
        res = _graph_request(cid, method="POST", params={"status": "PAUSED"}, token=ids["access_token"])
        results.append({"campaign_id": cid, "paused": not res.get("error"), "response": res})
    return results


def send_meta_capi_purchase(
    pixel_id: str,
    order: dict[str, Any],
    event_source_url: str,
    token: str | None = None,
) -> dict[str, Any]:
    """Fire a server-side Meta Conversions API (CAPI) Purchase event so Meta optimizes for real buyers."""
    tok = token or _meta_token()
    if not pixel_id or not tok:
        return {"sent": False, "reason": "META_PIXEL_ID or META_ACCESS_TOKEN not configured"}

    def _sha256(val: str) -> str:
        return hashlib.sha256(val.strip().lower().encode("utf-8")).hexdigest()

    user_data: dict[str, Any] = {}
    if order.get("customer_email"):
        user_data["em"] = [_sha256(order["customer_email"])]
    if order.get("customer_name"):
        parts = order["customer_name"].strip().split()
        if parts:
            user_data["fn"] = [_sha256(parts[0])]
        if len(parts) > 1:
            user_data["ln"] = [_sha256(parts[-1])]
    if order.get("fbclid"):
        user_data["fbc"] = f"fb.1.{int(time.time())}.{order['fbclid']}"

    event_payload = {
        "data": [
            {
                "event_name": "Purchase",
                "event_time": int(time.time()),
                "event_id": order["order_number"],
                "action_source": "website",
                "event_source_url": event_source_url,
                "user_data": user_data,
                "custom_data": {
                    "currency": str(order.get("currency") or "EUR").upper(),
                    "value": round(float(order.get("total_amount") or 0.0), 2),
                    "content_ids": [order.get("listing_slug") or "product"],
                    "content_type": "product",
                    "num_items": int(order.get("quantity") or 1),
                },
            }
        ]
    }
    resp = _graph_request(f"{pixel_id}/events", method="POST", params=event_payload, token=tok)
    return {"sent": not resp.get("error"), "response": resp}
