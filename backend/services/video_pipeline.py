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


DEFAULT_FAL_I2V_MODEL = "fal-ai/veo3.1/fast/image-to-video"
DEFAULT_FAL_T2V_MODEL = "fal-ai/veo3.1/fast"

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


DEFAULT_FAL_IMAGE_MODEL = "fal-ai/flux/dev"


def build_product_motion_prompt(product_name: str, keyword: str, hook: str, for_i2v: bool = False) -> str:
    if for_i2v:
        return (
            f"Ultra-clean locked-gimbal commercial push-in around {product_name}. "
            f"Preserve exact product shape and smooth matte surfaces with tack-sharp crystal-clear focus throughout. "
            f"Even diffused softbox studio daylight in a minimalist Scandinavian oak home office. "
            f"Audio: warm subtle ambient commercial background music and soft realistic studio foley, no narration, no voices. "
            f"Strictly zero shimmer, zero glittering, zero flicker, zero film grain, zero text, zero logos, zero watermarks."
        )
    return (
        f"Ultra-sharp vertical 9:16 4K commercial studio film for {product_name} ({keyword}). "
        f"A sleek charcoal-grey contoured ergonomic memory-foam lumbar support cushion with a smooth matte solid cover (no fine woven pattern), "
        f"strapped cleanly onto a modern minimalist matte-white and light-oak desk chair in a calm Scandinavian home office. "
        f"Very slow, rock-steady locked-gimbal dolly push-in. Even diffused natural daylight, clean crisp edges, high dynamic range, deep clean shadows, crystal-clear lens sharpness. "
        f"Audio: warm subtle ambient commercial background music and soft realistic studio foley, no narration, no voices. "
        f"Strictly zero shimmer, zero glittering, zero moire, zero flicker, zero film grain, zero floating dust or bokeh sparkles, zero on-screen text, zero brand logos, zero watermarks."
    )


def generate_fal_hero_image(product_name: str, keyword: str) -> dict[str, Any]:
    """Generate a clean, text-free 1080x1920 vertical 9:16 studio hero product photo on fal.ai."""
    fal_key = os.environ.get("FAL_KEY", "").strip()
    if not fal_key:
        return {"ok": False, "error": "FAL_KEY environment variable is not set."}

    image_model = os.environ.get("FAL_IMAGE_MODEL", DEFAULT_FAL_IMAGE_MODEL).strip() or DEFAULT_FAL_IMAGE_MODEL
    prompt = (
        f"Editorial commercial product photography, vertical 9:16 framing, of {product_name} ({keyword}). "
        f"Sleek matte charcoal-grey contoured ergonomic memory-foam lumbar support cushion mounted cleanly on a modern minimalist white-and-oak desk chair "
        f"in a sunlit Scandinavian home office. Crisp breathable woven fabric texture, clean stitched edges, soft natural morning window light, "
        f"warm cream walls, gentle plant bokeh in background, shot on 50mm lens, f/2.2, ultra-sharp tack-focus, magazine-quality D2C hero photo. "
        f"Strictly zero text, zero words, zero logos, zero watermarks, zero badges."
    )
    resp = _http_json(
        f"https://fal.run/{image_model.lstrip('/')}",
        method="POST",
        headers={"Authorization": f"Key {fal_key}"},
        payload={
            "prompt": prompt,
            "image_size": {"width": 1080, "height": 1920},
            "num_inference_steps": 28,
            "guidance_scale": 3.5,
            "num_images": 1,
            "enable_safety_checker": True,
            "output_format": "jpeg",
        },
        timeout=45,
    )
    images = resp.get("images") or []
    url = str((images[0] or {}).get("url") or "") if images and isinstance(images[0], dict) else ""
    if resp.get("_error") or not url:
        return {
            "ok": False,
            "error": resp.get("_error") or "fal.ai hero image generation failed",
            "details": resp,
        }
    return {"ok": True, "image_url": url, "model": image_model}


def submit_fal_video_job(
    product_name: str,
    keyword: str,
    hook: str,
    image_url: str = "",
    webhook_url: str = "",
    duration_seconds: int = 5,
    force_t2v: bool = False,
    use_standard: bool = False,
) -> dict[str, Any]:
    """Queue an async AI product B-roll video generation job on fal.ai (pay-per-second, no monthly fee)."""
    fal_key = os.environ.get("FAL_KEY", "").strip()
    if not fal_key:
        return {"ok": False, "status": "needs_credentials", "error": "FAL_KEY environment variable is not set."}

    custom_model = os.environ.get("FAL_VIDEO_MODEL", "").strip()
    has_image = (not force_t2v) and bool(image_url and image_url.startswith("https://"))
    if use_standard:
        model_id = "fal-ai/veo3.1/image-to-video" if has_image else "fal-ai/veo3.1"
    elif force_t2v:
        model_id = (custom_model.replace("/image-to-video", "") if custom_model else DEFAULT_FAL_T2V_MODEL) or DEFAULT_FAL_T2V_MODEL
    else:
        model_id = custom_model or (DEFAULT_FAL_I2V_MODEL if has_image else DEFAULT_FAL_T2V_MODEL)

    prompt = build_product_motion_prompt(product_name, keyword, hook, for_i2v=has_image)
    if "veo3" in model_id:
        # Veo 3.1 accepts discrete string durations: "4s", "6s", or "8s".
        if duration_seconds <= 4:
            veo_duration = "4s"
        elif duration_seconds <= 6:
            veo_duration = "6s"
        else:
            veo_duration = "8s"
        payload: dict[str, Any] = {
            "prompt": prompt,
            "aspect_ratio": "9:16",
            "duration": veo_duration,
            "resolution": os.environ.get("FAL_VIDEO_RESOLUTION", "1080p").strip() or "1080p",
            "generate_audio": os.environ.get("FAL_VEO_AUDIO", "true").strip().lower() in ("1", "true", "yes"),
        }
        if has_image and "image-to-video" in model_id:
            payload["image_url"] = image_url
    elif "minimax/h3-max" in model_id:
        payload = {
            "prompt": prompt,
            "duration": int(duration_seconds),
            "resolution": os.environ.get("FAL_VIDEO_RESOLUTION", "768P").strip() or "768P",
            "prompt_expansion_mode": "balanced",
        }
        if has_image:
            payload["image_url"] = image_url
        else:
            payload["aspect_ratio"] = "9:16"
    else:
        payload = {
            "prompt": prompt,
            "duration": int(duration_seconds),
            "aspect_ratio": "9:16",
        }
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
    product_images: list[str] | None = None,
    benefit_lines: list[str] | None = None,
    use_voiceover: bool = False,
    broll_duration_seconds: float | None = None,
) -> dict[str, Any]:
    """Build a crisp, full-bleed 1080x1920 9:16 Shotstack Edit v1 Reel.

    When `broll_video_url` is provided, matches the timeline length exactly to the video clip
    (`broll_duration_seconds`) so there are zero dead/blank frames after the footage ends.
    """
    import html as _html

    accent = accent_hex if accent_hex.startswith("#") and len(accent_hex) == 7 else "#115e49"
    images = [u.strip() for u in (product_images or []) if isinstance(u, str) and u.strip().startswith("https://")]
    if not images and fallback_image_url and fallback_image_url.startswith("https://"):
        images = [fallback_image_url]

    def _esc(val: str) -> str:
        return _html.escape(str(val or "").strip())

    def _clean_hook(val: str) -> str:
        s = str(val or product_name).replace("Desk Workers 35-55 ", "").strip()
        return _esc(s[:68])

    benefits = [b.strip() for b in (benefit_lines or []) if str(b).strip()]
    while len(benefits) < 2:
        defaults = [
            "Built for daily comfort — holds its shape",
            f"Tracked {target_geo.upper()} Delivery · VAT Included",
        ]
        benefits.append(defaults[len(benefits)])

    has_video = bool(broll_video_url and broll_video_url.startswith("https://"))
    if has_video and broll_duration_seconds and broll_duration_seconds > 0:
        total_len = float(broll_duration_seconds)
    elif has_video:
        total_len = 6.0
    else:
        total_len = 12.0
    scene_len = total_len / 4.0

    # Clean HTML overlay cards (top + bottom safe zones for Instagram/Meta Reels UI)
    def _top_pill(text: str, bg: str = "#115e49") -> dict[str, Any]:
        return {
            "type": "html",
            "html": (
                f"<div style='box-sizing:border-box;width:1000px;text-align:center;font-family:Montserrat,Arial,sans-serif;padding:8px;'>"
                f"<div style='display:inline-block;padding:16px 34px;background:{bg};color:#ffffff;"
                f"border:3px solid rgba(255,255,255,0.85);border-radius:999px;font-size:28px;font-weight:800;"
                f"letter-spacing:1.4px;text-shadow:0 2px 6px rgba(0,0,0,0.45);'>"
                f"{_esc(text)}</div></div>"
            ),
            "width": 1020,
            "height": 115,
        }

    def _caption_card(line: str, sub: str = "", bg: str = "rgba(12,16,14,0.96)", border: str = accent) -> dict[str, Any]:
        sub_html = (
            f"<div style='font-size:30px;font-weight:600;margin-top:14px;color:#f5f2eb;letter-spacing:0.2px;'>{_esc(sub)}</div>"
            if sub
            else ""
        )
        return {
            "type": "html",
            "html": (
                f"<div style='box-sizing:border-box;width:980px;margin:0 auto;padding:30px 36px;background:{bg};"
                f"border:4px solid {border};border-radius:28px;color:#ffffff;"
                f"font-family:Montserrat,Arial,sans-serif;text-align:center;line-height:1.18;'>"
                f"<div style='font-size:48px;font-weight:800;letter-spacing:-0.4px;text-shadow:0 2px 8px rgba(0,0,0,0.55);'>{line}</div>"
                f"{sub_html}</div>"
            ),
            "width": 1020,
            "height": 300,
        }

    if has_video and total_len <= 6.5:
        beat = round(total_len / 3.0, 2)
        caption_beats = [
            {
                "asset": _caption_card(_clean_hook(hook)),
                "start": 0,
                "length": beat,
                "position": "bottom",
                "offset": {"y": 0.13},
                "transition": {"in": "fade", "out": "fade"},
            },
            {
                "asset": _caption_card(_esc(benefits[0][:64]), sub="★ 4.8 Rated · Premium Ergonomic Support"),
                "start": beat,
                "length": beat,
                "position": "bottom",
                "offset": {"y": 0.13},
                "transition": {"in": "slideUp", "out": "fade"},
            },
            {
                "asset": _caption_card(
                    f"{_esc(price_label)}  ·  SHOP NOW →",
                    sub=f"{product_name[:38]}  ·  60-Day Home Trial",
                    bg=accent,
                    border="#f8f6f2",
                ),
                "start": round(beat * 2, 2),
                "length": round(total_len - beat * 2, 2),
                "position": "bottom",
                "offset": {"y": 0.13},
                "transition": {"in": "slideUp", "out": "fade"},
            },
        ]
    else:
        caption_beats = [
            {
                "asset": _caption_card(_clean_hook(hook)),
                "start": 0,
                "length": scene_len,
                "position": "bottom",
                "offset": {"y": 0.13},
                "transition": {"in": "fade", "out": "fade"},
            },
            {
                "asset": _caption_card(_esc(benefits[0][:64]), sub=product_name[:44]),
                "start": scene_len,
                "length": scene_len,
                "position": "bottom",
                "offset": {"y": 0.13},
                "transition": {"in": "slideUp", "out": "fade"},
            },
            {
                "asset": _caption_card(_esc(benefits[1][:64]), sub="★ 4.8 Rated · No Cheap Flat Foam"),
                "start": scene_len * 2,
                "length": scene_len,
                "position": "bottom",
                "offset": {"y": 0.13},
                "transition": {"in": "slideUp", "out": "fade"},
            },
            {
                "asset": _caption_card(
                    f"{_esc(price_label)}  ·  SHOP NOW →",
                    sub=f"{product_name[:38]}  ·  60-Day Home Trial",
                    bg=accent,
                    border="#f8f6f2",
                ),
                "start": scene_len * 3,
                "length": round(total_len - scene_len * 3, 2),
                "position": "bottom",
                "offset": {"y": 0.13},
                "transition": {"in": "slideUp", "out": "fade"},
            },
        ]

    overlay_clips: list[dict[str, Any]] = [
        # Brand eyebrow pill persistent across the top safe zone
        {
            "asset": _top_pill(f"NORDHAUS  ·  {target_geo.upper()} EDITION  ·  60-DAY TRIAL", bg=accent),
            "start": 0,
            "length": total_len,
            "position": "top",
            "offset": {"y": -0.09},
        },
        *caption_beats,
    ]

    # Visual Track: Real supplier/fal.ai MP4 footage OR 4 crisp multi-angle real product photo cuts
    visual_clips: list[dict[str, Any]] = []
    if broll_video_url and broll_video_url.startswith("https://"):
        visual_clips.append(
            {
                "asset": {
                    "type": "video",
                    "src": broll_video_url,
                    "volume": 0 if use_voiceover else 1,
                },
                "start": 0,
                "length": "alias://voiceover" if use_voiceover else total_len,
                "fit": "cover",
                "transition": {"in": "fade", "out": "fade"},
            }
        )
    elif images:
        effects = ["zoomIn", "zoomOut", "zoomIn", "zoomOut"]
        for i in range(4):
            img_src = images[i % len(images)]
            visual_clips.append(
                {
                    "asset": {
                        "type": "image",
                        "src": img_src,
                    },
                    "start": i * scene_len,
                    "length": scene_len,
                    "fit": "contain",
                    "scale": 0.88,
                    "position": "center",
                    "offset": {"y": 0.03},
                    "effect": effects[i],
                    "transition": {"in": "fade" if i == 0 else "carouselLeft", "out": "fade"},
                }
            )

    tracks: list[dict[str, Any]] = []

    if use_voiceover and script_text.strip():
        voice = os.environ.get("SHOTSTACK_VOICE", "").strip() or VOICE_BY_GEO.get(target_geo.upper(), "George")
        speech_model = os.environ.get("SHOTSTACK_TTS_MODEL", "elevenlabs-multilingual-v2").strip() or "elevenlabs-multilingual-v2"
        tracks.append(
            {
                "clips": [
                    {
                        "asset": {
                            "type": "rich-caption",
                            "src": "alias://voiceover",
                            "font": {"family": "Montserrat", "size": 44, "weight": 700, "color": "#ffffff"},
                            "stroke": {"width": 4, "color": "#000000"},
                            "active": {"font": {"color": "#fcba03"}},
                            "animation": {"style": "highlight"},
                        },
                        "start": 0,
                        "length": "end",
                        "width": 960,
                        "height": 220,
                        "position": "bottom",
                        "offset": {"y": 0.04},
                        "fit": "none",
                    }
                ]
            }
        )
        tracks.append({"clips": overlay_clips})
        tracks.append(
            {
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
        )
    else:
        tracks.append({"clips": overlay_clips})

    tracks.append({"clips": visual_clips})

    payload: dict[str, Any] = {
        "timeline": {
            "background": "#f8f6f2",
            "tracks": tracks,
        },
        "output": {
            "format": "mp4",
            "fps": 30,
            "quality": "high",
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
