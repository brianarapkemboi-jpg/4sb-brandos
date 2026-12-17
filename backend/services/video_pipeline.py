"""Pay-as-you-go AI Video Ad Pipeline: fal.ai (AI Product Motion B-Roll) + Shotstack (Voiceover, Synced Captions & 9:16 MP4 Assembly)."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


DEFAULT_FAL_I2V_MODEL = "minimax/h3-max/image-to-video"
DEFAULT_FAL_T2V_MODEL = "minimax/h3-max/text-to-video"

VOICE_BY_GEO = {
    "GB": "George",
    "US": "Rachel",
    "DE": "Daniel",
    "FR": "Charlotte",
    "NL": "George",
    "ES": "Matilda",
    "IT": "Aria",
    "SE": "George",
    "PL": "George",
}


def video_pipeline_status() -> dict[str, Any]:
    fal_ok = bool(os.environ.get("FAL_KEY", "").strip())
    shotstack_ok = bool(os.environ.get("SHOTSTACK_API_KEY", "").strip())
    return {
        "fal_ai_video": fal_ok,
        "shotstack_assembly": shotstack_ok,
        "shotstack_env": (os.environ.get("SHOTSTACK_ENV", "v1").strip() or "v1"),
        "fal_model": (os.environ.get("FAL_VIDEO_MODEL", DEFAULT_FAL_I2V_MODEL).strip() or DEFAULT_FAL_I2V_MODEL),
        "option_a_ready": fal_ok or shotstack_ok,
        "full_chain_ready": fal_ok and shotstack_ok,
        "missing": [k for k, ok in (("FAL_KEY", fal_ok), ("SHOTSTACK_API_KEY", shotstack_ok)) if not ok],
    }


def make_webhook_token(creative_id: int) -> str:
    """Derive a deterministic HMAC token so fal.ai / Shotstack callbacks cannot be spoofed."""
    secret = (
        os.environ.get("CRON_SECRET", "").strip()
        or os.environ.get("SHOTSTACK_API_KEY", "").strip()
        or os.environ.get("FAL_KEY", "").strip()
        or "4sb-brandos-video-webhook"
    )
    return hmac.new(secret.encode("utf-8"), f"creative:{creative_id}".encode("utf-8"), hashlib.sha256).hexdigest()[:24]


def verify_webhook_token(creative_id: int, token: str) -> bool:
    if not token:
        return False
    return hmac.compare_digest(make_webhook_token(creative_id), token.strip())


def _http_json(
    url: str,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    payload: dict[str, Any] | None = None,
    timeout: int = 25,
) -> dict[str, Any]:
    req_headers = {"Accept": "application/json", "User-Agent": "4SB-BrandOS/2.0"}
    if headers:
        req_headers.update(headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(body)
        except Exception:
            parsed = {"raw": body[:400]}
        return {"_error": f"HTTP {exc.code}", "status_code": exc.code, "details": parsed}
    except Exception as exc:
        return {"_error": str(exc)}


def build_product_motion_prompt(product_name: str, keyword: str, hook: str) -> str:
    return (
        f"Vertical 9:16 commercial product B-roll showcase for {product_name} ({keyword}). "
        f"Clean modern European home studio lighting, smooth slow 30-degree orbital camera push-in revealing crisp product details, "
        f"premium materials, natural depth of field, high-converting D2C e-commerce visual style. "
        f"No garbled text or watermarks. Theme: {hook[:120]}"
    )


def submit_fal_video_job(
    product_name: str,
    keyword: str,
    hook: str,
    image_url: str = "",
    webhook_url: str = "",
    duration_seconds: int = 5,
) -> dict[str, Any]:
    """Queue an async AI product B-roll video generation job on fal.ai (pay-per-second, no monthly fee)."""
    fal_key = os.environ.get("FAL_KEY", "").strip()
    if not fal_key:
        return {"ok": False, "status": "needs_credentials", "error": "FAL_KEY environment variable is not set."}

    custom_model = os.environ.get("FAL_VIDEO_MODEL", "").strip()
    has_image = bool(image_url and image_url.startswith("https://"))
    model_id = custom_model or (DEFAULT_FAL_I2V_MODEL if has_image else DEFAULT_FAL_T2V_MODEL)

    prompt = build_product_motion_prompt(product_name, keyword, hook)
    payload: dict[str, Any] = {
        "prompt": prompt,
        "duration": int(duration_seconds),
    }
    if "minimax/h3-max" in model_id:
        payload["resolution"] = os.environ.get("FAL_VIDEO_RESOLUTION", "768P").strip() or "768P"
        payload["prompt_expansion_mode"] = "balanced"
        if has_image:
            payload["image_url"] = image_url
        else:
            payload["aspect_ratio"] = "9:16"
    else:
        payload["aspect_ratio"] = "9:16"
        if has_image:
            payload["image_url"] = image_url

    endpoint = f"https://queue.fal.run/{model_id.lstrip('/')}"
    if webhook_url:
        endpoint = f"{endpoint}?{urllib.parse.urlencode({'fal_webhook': webhook_url})}"

    resp = _http_json(
        endpoint,
        method="POST",
        headers={"Authorization": f"Key {fal_key}"},
        payload=payload,
        timeout=25,
    )
    if resp.get("_error") or not resp.get("request_id"):
        return {
            "ok": False,
            "status": "failed",
            "error": resp.get("_error") or "fal.ai queue submission failed",
            "details": resp,
        }

    return {
        "ok": True,
        "provider": "fal_ai",
        "model": model_id,
        "request_id": str(resp["request_id"]),
        "status_url": str(resp.get("status_url") or f"https://queue.fal.run/{model_id}/requests/{resp['request_id']}/status"),
        "response_url": str(resp.get("response_url") or f"https://queue.fal.run/{model_id}/requests/{resp['request_id']}"),
    }


def poll_fal_video_job(status_url: str, response_url: str) -> dict[str, Any]:
    """Check fal.ai queue status and fetch the finished MP4 URL when COMPLETED."""
    fal_key = os.environ.get("FAL_KEY", "").strip()
    if not fal_key or not status_url:
        return {"state": "unknown", "video_url": ""}

    headers = {"Authorization": f"Key {fal_key}"}
    st = _http_json(status_url, method="GET", headers=headers, timeout=15)
    state = str(st.get("status") or "").upper()
    if state in ("IN_QUEUE", "IN_PROGRESS"):
        return {"state": "rendering", "fal_status": state, "video_url": ""}
    if state == "COMPLETED":
        res = _http_json(response_url, method="GET", headers=headers, timeout=20)
        video_obj = res.get("video") or (res.get("data") or {}).get("video") or {}
        video_url = str(video_obj.get("url") or "")
        return {"state": "done" if video_url else "failed", "video_url": video_url, "raw": res}
    if state in ("FAILED", "CANCELLED") or st.get("_error"):
        return {"state": "failed", "video_url": "", "error": st.get("_error") or state}
    return {"state": "rendering", "fal_status": state, "video_url": ""}


def build_shotstack_edit_payload(
    product_name: str,
    hook: str,
    script_text: str,
    price_label: str,
    target_geo: str = "DE",
    accent_hex: str = "#115e49",
    broll_video_url: str = "",
    fallback_image_url: str = "",
    callback_url: str = "",
) -> dict[str, Any]:
    """Build a 9:16 (1080x1920) Shotstack Edit v1 JSON timeline with AI voiceover, synced word-highlight captions, and B-roll."""
    voice = os.environ.get("SHOTSTACK_VOICE", "").strip() or VOICE_BY_GEO.get(target_geo.upper(), "George")
    speech_model = os.environ.get("SHOTSTACK_TTS_MODEL", "elevenlabs-multilingual-v2").strip() or "elevenlabs-multilingual-v2"

    # Track 1: Word-by-word yellow highlighted captions synced automatically to the AI voiceover
    captions_track = {
        "clips": [
            {
                "asset": {
                    "type": "rich-caption",
                    "src": "alias://voiceover",
                    "font": {
                        "family": "Montserrat",
                        "size": 44,
                        "weight": 700,
                        "color": "#ffffff",
                    },
                    "stroke": {
                        "width": 4,
                        "color": "#000000",
                    },
                    "active": {
                        "font": {
                            "color": "#fcba03",
                        }
                    },
                    "animation": {
                        "style": "highlight",
                    },
                },
                "start": 0,
                "length": "end",
                "width": 960,
                "height": 240,
                "position": "bottom",
                "offset": {"y": 0.14},
                "fit": "none",
            }
        ]
    }

    # Track 2: Top scroll-stopper hook banner (first 3.5s) + closing CTA offer card
    safe_hook = hook.replace('"', "'")[:72]
    safe_cta = f"{product_name[:38]} · {price_label} · 60-Day Trial"
    overlay_track = {
        "clips": [
            {
                "asset": {
                    "type": "html",
                    "html": (
                        f"<div style='width:960px;padding:22px 28px;background:rgba(17,24,21,0.88);"
                        f"border:3px solid {accent_hex};border-radius:20px;color:#ffffff;"
                        f"font-family:Montserrat,Arial,sans-serif;font-size:38px;font-weight:700;"
                        f"text-align:center;line-height:1.25;'>{safe_hook}</div>"
                    ),
                    "width": 980,
                    "height": 220,
                },
                "start": 0,
                "length": 3.5,
                "position": "top",
                "offset": {"y": -0.08},
                "transition": {"in": "fade", "out": "fade"},
            },
            {
                "asset": {
                    "type": "html",
                    "html": (
                        f"<div style='width:960px;padding:24px 28px;background:{accent_hex};"
                        f"border-radius:22px;color:#ffffff;font-family:Montserrat,Arial,sans-serif;"
                        f"font-size:34px;font-weight:700;text-align:center;'>"
                        f"{safe_cta}<div style='font-size:24px;margin-top:8px;opacity:0.92;'>TAP SHOP NOW →</div></div>"
                    ),
                    "width": 980,
                    "height": 180,
                },
                "start": 8.0,
                "length": 4.5,
                "position": "top",
                "offset": {"y": -0.08},
                "transition": {"in": "slideUp", "out": "fade"},
            },
        ]
    }

    # Track 3: Built-in Shotstack AI Voiceover (ElevenLabs Multilingual v2 — zero extra account needed)
    voiceover_track = {
        "clips": [
            {
                "alias": "voiceover",
                "asset": {
                    "type": "audio",
                    "prompt": script_text[:550],
                    "model": speech_model,
                    "options": {"voice": voice},
                },
                "start": 0,
                "length": "auto",
            }
        ]
    }

    # Track 4: Base Visual — fal.ai AI Motion B-Roll MP4 (looped/matched to voiceover) OR Ken Burns product image
    if broll_video_url and broll_video_url.startswith("https://"):
        visual_clip: dict[str, Any] = {
            "asset": {
                "type": "video",
                "src": broll_video_url,
                "volume": 0,
            },
            "start": 0,
            "length": "alias://voiceover",
            "fit": "cover",
            "transition": {"in": "fade", "out": "fade"},
        }
    else:
        visual_clip = {
            "asset": {
                "type": "image",
                "src": fallback_image_url,
            },
            "start": 0,
            "length": "alias://voiceover",
            "fit": "cover",
            "effect": "zoomIn",
            "transition": {"in": "fade", "out": "fade"},
        }

    visual_track = {"clips": [visual_clip]}

    payload: dict[str, Any] = {
        "timeline": {
            "background": "#111815",
            "tracks": [captions_track, overlay_track, voiceover_track, visual_track],
        },
        "output": {
            "format": "mp4",
            "fps": 30,
            "size": {"width": 1080, "height": 1920},
        },
    }
    if callback_url:
        payload["callback"] = callback_url
    return payload


def submit_shotstack_render(edit_payload: dict[str, Any]) -> dict[str, Any]:
    """Queue a 9:16 MP4 render on Shotstack Edit API (10 free watermark-free credits, then ~$0.20/min PAYG)."""
    api_key = os.environ.get("SHOTSTACK_API_KEY", "").strip()
    if not api_key:
        return {"ok": False, "status": "needs_credentials", "error": "SHOTSTACK_API_KEY environment variable is not set."}

    env = os.environ.get("SHOTSTACK_ENV", "v1").strip() or "v1"
    url = f"https://api.shotstack.io/edit/{env}/render"
    resp = _http_json(
        url,
        method="POST",
        headers={"x-api-key": api_key},
        payload=edit_payload,
        timeout=25,
    )
    render_id = (resp.get("response") or {}).get("id")
    if resp.get("_error") or not render_id:
        return {
            "ok": False,
            "status": "failed",
            "error": resp.get("_error") or resp.get("message") or "Shotstack render submission failed",
            "details": resp,
        }
    return {
        "ok": True,
        "provider": "shotstack",
        "render_id": str(render_id),
        "env": env,
    }


def poll_shotstack_render(render_id: str) -> dict[str, Any]:
    """Poll Shotstack render status and return hosted MP4 URL once status == done."""
    api_key = os.environ.get("SHOTSTACK_API_KEY", "").strip()
    if not api_key or not render_id:
        return {"state": "unknown", "video_url": ""}

    env = os.environ.get("SHOTSTACK_ENV", "v1").strip() or "v1"
    url = f"https://api.shotstack.io/edit/{env}/render/{urllib.parse.quote(render_id)}"
    resp = _http_json(url, method="GET", headers={"x-api-key": api_key}, timeout=15)
    body = resp.get("response") or {}
    state = str(body.get("status") or "").lower()
    if state == "done":
        return {"state": "done", "video_url": str(body.get("url") or ""), "credits": body.get("credits"), "raw": body}
    if state == "failed" or resp.get("_error"):
        return {"state": "failed", "video_url": "", "error": body.get("error") or resp.get("_error") or "failed"}
    return {"state": "rendering", "shotstack_status": state, "video_url": ""}
