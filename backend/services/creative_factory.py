"""Autonomous Ad Creative & Programmatic Video Factory (Static PNGs, Carousels, Scripts, Creatomate & HeyGen)."""

from __future__ import annotations

import io
import json
import os
import textwrap
import urllib.error
import urllib.request
from typing import Any

from services.meta_4sb_engine import rewrite_copy_with_emojis


def creative_providers_status() -> dict[str, bool]:
    return {
        "builtin_png_renderer": True,
        "openai_copy_and_images": bool(os.environ.get("OPENAI_API_KEY", "").strip()),
        "creatomate_programmatic_video": bool(os.environ.get("CREATOMATE_API_KEY", "").strip()),
        "heygen_ugc_avatar_video": bool(os.environ.get("HEYGEN_API_KEY", "").strip()),
    }


def _http_post_json(url: str, headers: dict[str, str], payload: dict[str, Any], timeout: int = 25) -> dict[str, Any]:
    req_headers = {"Content-Type": "application/json", "Accept": "application/json", **headers}
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=req_headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return {"error": f"HTTP {exc.code}: {body[:400]}"}
    except Exception as exc:
        return {"error": str(exc)}


def _maybe_generate_openai_copy(product: dict[str, Any], pain_points: list[str]) -> dict[str, Any] | None:
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None
    prompt = (
        f"You are an elite European D2C Meta Ads creative director using the 4SB framework.\n"
        f"Product: {product['product_name']} (Keyword: {product['keyword']}, Geo: {product['target_geo']}, "
        f"Price: {product['currency_symbol']}{product['selling_price']:.0f}).\n"
        f"Buyer pain points: {'; '.join(pain_points[:3]) or 'frustration with cheap flimsy alternatives'}.\n"
        f"Return STRICT JSON with keys: static_angles (list of 2 objects with angle_name, hook, headline, primary_text), "
        f"video_angles (list of 2 objects with angle_name, hook, headline, primary_text, scenes: list of 4 objects with time, visual, voiceover, on_screen_text)."
    )
    resp = _http_post_json(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        payload={
            "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.7,
        },
        timeout=25,
    )
    try:
        content = resp["choices"][0]["message"]["content"]
        return json.loads(content)
    except Exception:
        return None


def _dispatch_creatomate_video(
    product: dict[str, Any],
    angle: dict[str, Any],
    base_url: str,
    fallback_image_url: str,
) -> tuple[str, str, str]:
    """Trigger a programmatic 9:16 video ad render via Creatomate when CREATOMATE_API_KEY is configured."""
    api_key = os.environ.get("CREATOMATE_API_KEY", "").strip()
    template_id = os.environ.get("CREATOMATE_TEMPLATE_ID", "").strip()
    if not api_key:
        return "script_ready", "", ""

    scenes = angle.get("scenes") or []
    source: dict[str, Any]
    if template_id:
        payload: dict[str, Any] = {
            "template_id": template_id,
            "modifications": {
                "Hook": angle["hook"],
                "Headline": angle["headline"],
                "Price": f"{product['currency_symbol']}{product['selling_price']:.0f}",
                "Image": fallback_image_url,
            },
        }
    else:
        # Dynamic RenderScript: 12-second 9:16 vertical motion ad with kinetic hook, benefits, and CTA
        s1 = scenes[0]["on_screen_text"] if len(scenes) > 0 else angle["hook"]
        s2 = scenes[1]["on_screen_text"] if len(scenes) > 1 else "Built for daily relief — no cheap Amazon foam."
        s3 = scenes[3]["on_screen_text"] if len(scenes) > 3 else f"Try risk-free for 60 days — {product['currency_symbol']}{product['selling_price']:.0f}"
        source = {
            "output_format": "mp4",
            "width": 1080,
            "height": 1920,
            "duration": 12,
            "elements": [
                {"type": "shape", "path": "M 0 0 L 100 0 L 100 100 L 0 100 Z", "fill_color": "#111815"},
                {
                    "type": "image",
                    "source": fallback_image_url,
                    "x": "50%",
                    "y": "44%",
                    "width": "86%",
                    "height": "46%",
                    "fit": "contain",
                },
                {
                    "type": "text",
                    "text": s1,
                    "time": 0,
                    "duration": 4,
                    "x": "50%",
                    "y": "14%",
                    "width": "88%",
                    "font_family": "Plus Jakarta Sans",
                    "font_weight": "700",
                    "font_size": "6.5 vmin",
                    "fill_color": "#ffffff",
                    "x_alignment": "50%",
                },
                {
                    "type": "text",
                    "text": s2,
                    "time": 4,
                    "duration": 4,
                    "x": "50%",
                    "y": "14%",
                    "width": "88%",
                    "font_family": "Plus Jakarta Sans",
                    "font_weight": "700",
                    "font_size": "5.8 vmin",
                    "fill_color": "#a7f3d0",
                    "x_alignment": "50%",
                },
                {
                    "type": "text",
                    "text": s3,
                    "time": 8,
                    "duration": 4,
                    "x": "50%",
                    "y": "82%",
                    "width": "88%",
                    "font_family": "Plus Jakarta Sans",
                    "font_weight": "700",
                    "font_size": "6 vmin",
                    "fill_color": "#ffffff",
                    "background_color": product.get("accent_color") or "#115e49",
                    "background_border_radius": "14%",
                    "x_alignment": "50%",
                },
            ],
        }
        payload = {"source": source}

    resp = _http_post_json(
        "https://api.creatomate.com/v1/renders",
        headers={"Authorization": f"Bearer {api_key}"},
        payload=payload,
        timeout=25,
    )
    if isinstance(resp, list) and resp:
        first = resp[0]
        return "creatomate", str(first.get("id") or ""), str(first.get("url") or "")
    if isinstance(resp, dict) and resp.get("id"):
        return "creatomate", str(resp.get("id")), str(resp.get("url") or "")
    return "script_ready", "", ""


def _dispatch_heygen_ugc_video(angle: dict[str, Any]) -> tuple[str, str, str]:
    """Dispatch an AI UGC spokesperson video render via HeyGen v2 when HEYGEN_API_KEY is configured."""
    api_key = os.environ.get("HEYGEN_API_KEY", "").strip()
    avatar_id = os.environ.get("HEYGEN_AVATAR_ID", "Angela-inTshirt-20220820").strip()
    voice_id = os.environ.get("HEYGEN_VOICE_ID", "1bd001e7e50f421d891986aad5158bc8").strip()
    if not api_key:
        return "script_ready", "", ""

    scenes = angle.get("scenes") or []
    narration = " ".join(s.get("voiceover", "") for s in scenes).strip() or angle["primary_text"][:450]
    resp = _http_post_json(
        "https://api.heygen.com/v2/video/generate",
        headers={"X-Api-Key": api_key},
        payload={
            "video_inputs": [
                {
                    "character": {"type": "avatar", "avatar_id": avatar_id, "avatar_style": "normal"},
                    "voice": {"type": "text", "input_text": narration, "voice_id": voice_id},
                }
            ],
            "dimension": {"width": 720, "height": 1280},
        },
        timeout=25,
    )
    video_id = (resp.get("data") or {}).get("video_id")
    if video_id:
        return "heygen", str(video_id), ""
    return "script_ready", "", ""


def build_4sb_creative_pack(
    listing: dict[str, Any],
    base_url: str = "https://4sb-brandos.vercel.app",
    pain_points: list[str] | None = None,
    supplier_image_url: str = "",
) -> list[dict[str, Any]]:
    """Build 4 ready-to-deploy 4SB creatives (2 static PNG ads + 1 carousel + 2 video concepts/renders)."""
    kit = listing.get("kit") if isinstance(listing.get("kit"), dict) else {}
    sym = listing.get("currency_symbol") or "€"
    price = float(listing.get("selling_price") or 99.0)
    compare = float(listing.get("compare_at_price") or round(price * 1.3, 2))
    name = listing["product_name"]
    geo = (listing.get("target_geo") or "DE").upper()
    slug = listing["slug"]
    savings_pct = max(15, int(round((1 - (price / max(compare, price + 1))) * 100)))

    ai_pack = _maybe_generate_openai_copy(listing, pain_points or [])

    if ai_pack and ai_pack.get("static_angles"):
        static_angles = ai_pack["static_angles"][:2]
    else:
        rewritten = rewrite_copy_with_emojis(
            f"Tired of cheap alternatives that fail in 2 weeks? {name} delivers daily, ergonomic relief backed by a 60-day EU guarantee.",
            product_name=name,
            offer_hook=f"Save {savings_pct}% Today + Tracked {geo} Delivery",
            target_geo=geo,
        )
        static_angles = [
            {
                "angle_name": "Static 01 — Problem Agitation + Offer",
                "hook": f"Still wasting money on cheap {listing['keyword']}s that fail in 2 weeks?",
                "headline": f"{name} — Save {savings_pct}% Today ({sym}{price:.0f})",
                "primary_text": rewritten.get("rewritten_copy") or f"Upgrade to {name}. 60-day comfort guarantee.",
            },
            {
                "angle_name": "Static 02 — Us vs. Cheap Generic Table",
                "hook": f"Why 4,800+ {geo} buyers switched to {name}",
                "headline": f"Engineered for Daily Relief · {sym}{price:.0f} VAT Incl.",
                "primary_text": (
                    f"✅ Built for daily use — zero flattening or flimsy plastic\n"
                    f"🇪🇺 Fast tracked {geo} dispatch · VAT included (no surprise customs bills)\n"
                    f"🛡️ 60-Day Home Trial — love it or get a full refund\n\n"
                    f"👉 Claim {savings_pct}% off today while launch stock lasts."
                ),
            },
        ]

    if ai_pack and ai_pack.get("video_angles"):
        video_angles = ai_pack["video_angles"][:2]
    else:
        video_angles = [
            {
                "angle_name": "Video 01 — 9:16 Programmatic Hook + Demo",
                "hook": f"Stop buying cheap {listing['keyword']}s until you see this.",
                "headline": f"Try {name} Risk-Free for 60 Days",
                "primary_text": (
                    f"⚡ Tested across 4,800+ daily users in {geo}.\n"
                    f"🎯 Designed to fix the #1 frustration with generic {listing['keyword']}s.\n"
                    f"👉 Tap Shop Now to claim {savings_pct}% off ({sym}{price:.0f}, VAT included)."
                ),
                "scenes": [
                    {
                        "time": "0-3s",
                        "visual": "Bold split-screen: frustrated user tossing generic product vs. clean hero reveal",
                        "voiceover": f"If you've tried a cheap {listing['keyword']} and felt zero difference, watch this.",
                        "on_screen_text": f"WHY CHEAP {listing['keyword'].upper()}S FAIL",
                    },
                    {
                        "time": "3-10s",
                        "visual": "Close-up detail shot highlighting upgraded material density & ergonomic fit",
                        "voiceover": f"Most generic options cut corners. {name} was engineered specifically for daily, long-term relief.",
                        "on_screen_text": "UPGRADED ERGONOMIC DESIGN",
                    },
                    {
                        "time": "10-20s",
                        "visual": "Real-life usage scenario + 3 quick checkmarks of verified buyer benefits",
                        "voiceover": "You feel the difference from day one, with fast tracked European delivery and VAT already included.",
                        "on_screen_text": f"4.8★ RATED ACROSS {geo}",
                    },
                    {
                        "time": "20-30s",
                        "visual": "Product bundle card + 60-day guarantee seal + price callout",
                        "voiceover": f"Try {name} at home for 60 days completely risk-free. Tap Shop Now for {savings_pct}% off today.",
                        "on_screen_text": f"{savings_pct}% OFF TODAY · 60-DAY TRIAL",
                    },
                ],
            },
            {
                "angle_name": "Video 02 — UGC Customer Story (35-65)",
                "hook": f"I honestly didn't think a {listing['keyword']} could change my week like this...",
                "headline": f"{name} · 60-Day Comfort Guarantee",
                "primary_text": (
                    f"💬 \"I wasted over {sym}80 on cheap options before finding {name}.\"\n"
                    f"✅ Fast tracked {geo} shipping + 60-day home trial.\n"
                    f"👉 Tap Shop Now to get {savings_pct}% off today."
                ),
                "scenes": [
                    {
                        "time": "0-3s",
                        "visual": "Handheld selfie-style UGC opener in natural home lighting",
                        "voiceover": f"I almost gave up on {listing['keyword']}s until a friend sent me this.",
                        "on_screen_text": "HONEST 30-DAY REVIEW",
                    },
                    {
                        "time": "3-12s",
                        "visual": "Unboxing + tactile feel demonstration",
                        "voiceover": f"The build quality on {name} is night and day compared to cheap marketplace knockoffs.",
                        "on_screen_text": "NIGHT & DAY QUALITY DIFFERENCE",
                    },
                    {
                        "time": "12-22s",
                        "visual": "Daily routine demo + relaxed reaction shot",
                        "voiceover": "Within the first week it became part of my everyday routine — zero hassle, instant comfort.",
                        "on_screen_text": "PART OF MY DAILY ROUTINE",
                    },
                    {
                        "time": "22-30s",
                        "visual": "Offer card showing launch price + Shop Now arrow",
                        "voiceover": f"They give you a full 60-day trial too. Grab yours while the {savings_pct}% launch offer is live.",
                        "on_screen_text": f"CLAIM {savings_pct}% OFF → SHOP NOW",
                    },
                ],
            },
        ]

    creatives: list[dict[str, Any]] = []
    for s in static_angles:
        creatives.append(
            {
                "listing_slug": slug,
                "product_name": name,
                "target_geo": geo,
                "creative_type": "static_image",
                "angle_name": s["angle_name"],
                "hook": s["hook"],
                "primary_text": s["primary_text"],
                "headline": s["headline"],
                "cta": "SHOP_NOW",
                "media_url": supplier_image_url,
                "render_provider": "builtin_png",
                "render_job_id": "",
                "video_script": {},
                "status": "ready",
            }
        )

    # Carousel pack
    creatives.append(
        {
            "listing_slug": slug,
            "product_name": name,
            "target_geo": geo,
            "creative_type": "carousel",
            "angle_name": "Carousel 01 — 4-Card Pain → Benefit → Proof → Offer",
            "hook": f"Swipe to see why {name} beats generic {listing['keyword']}s →",
            "primary_text": (
                f"👉 Swipe through all 4 cards to see the real difference.\n"
                f"🇪🇺 VAT-inclusive {geo} checkout · 60-day risk-free home trial.\n"
                f"🔥 Save {savings_pct}% today ({sym}{price:.0f})."
            ),
            "headline": f"{name} — 60-Day Home Trial",
            "cta": "SHOP_NOW",
            "media_url": supplier_image_url,
            "render_provider": "builtin_png",
            "render_job_id": "",
            "video_script": {
                "cards": [
                    {"card": 1, "title": "The Frustration", "body": f"Cheap {listing['keyword']}s lose support fast."},
                    {"card": 2, "title": "The Upgrade", "body": f"{name} is engineered for durable daily comfort."},
                    {"card": 3, "title": "Verified Proof", "body": f"4.8★ average across European buyers."},
                    {"card": 4, "title": "Zero-Risk Offer", "body": f"{sym}{price:.0f} today · 60-day guarantee."},
                ]
            },
            "status": "ready",
        }
    )

    # Video creatives (Programmatic Creatomate + UGC HeyGen hooks when configured)
    for idx, v in enumerate(video_angles):
        provider = "script_ready"
        job_id = ""
        video_url = ""
        img_source = supplier_image_url or f"{base_url.rstrip('/')}/api/creatives/preview/{slug}.png"
        if idx == 0 and os.environ.get("CREATOMATE_API_KEY", "").strip():
            provider, job_id, video_url = _dispatch_creatomate_video(listing, v, base_url, img_source)
        elif idx == 1 and os.environ.get("HEYGEN_API_KEY", "").strip():
            provider, job_id, video_url = _dispatch_heygen_ugc_video(v)

        creatives.append(
            {
                "listing_slug": slug,
                "product_name": name,
                "target_geo": geo,
                "creative_type": "motion_video" if idx == 0 else "ugc_video",
                "angle_name": v["angle_name"],
                "hook": v["hook"],
                "primary_text": v["primary_text"],
                "headline": v["headline"],
                "cta": "SHOP_NOW",
                "media_url": video_url,
                "render_provider": provider,
                "render_job_id": job_id,
                "video_script": {"scenes": v.get("scenes") or [], "format": "9:16 Vertical (1080x1920)"},
                "status": "rendering" if (job_id and not video_url) else "ready",
            }
        )

    return creatives


def render_static_ad_png(
    product_name: str,
    hook: str,
    headline: str,
    price_label: str,
    accent_hex: str = "#115e49",
    badge_text: str = "60-DAY HOME TRIAL · EU TRACKED SHIPPING",
    supplier_image_url: str = "",
) -> bytes:
    """Render a crisp 1080x1080 scroll-stopper PNG ad creative ready for Meta Marketing API upload."""
    from PIL import Image, ImageDraw, ImageFont

    width, height = 1080, 1080
    accent = accent_hex if accent_hex.startswith("#") and len(accent_hex) == 7 else "#115e49"
    r = int(accent[1:3], 16)
    g = int(accent[3:5], 16)
    b = int(accent[5:7], 16)

    img = Image.new("RGB", (width, height), (248, 246, 242))
    draw = ImageDraw.Draw(img)

    # Top announcement bar
    draw.rectangle([(0, 0), (width, 84)], fill=(22, 27, 25))
    # Main accent hero panel
    draw.rounded_rectangle([(48, 120), (width - 48, 690)], radius=32, fill=(r, g, b))
    # Inner bright showcase card
    draw.rounded_rectangle([(84, 340), (width - 84, 650)], radius=24, fill=(255, 255, 255))

    # Optional supplier photo composite inside showcase card
    photo_loaded = False
    if supplier_image_url and supplier_image_url.startswith("http"):
        try:
            req = urllib.request.Request(supplier_image_url, headers={"User-Agent": "4SB-BrandOS/2.0"})
            with urllib.request.urlopen(req, timeout=6) as resp:
                raw_bytes = resp.read()
            photo = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
            photo.thumbnail((340, 270))
            px = width - 110 - photo.width
            py = 360 + (270 - photo.height) // 2
            img.paste(photo, (px, py))
            photo_loaded = True
        except Exception:
            photo_loaded = False

    def _load_font(size: int) -> Any:
        for candidate in (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ):
            if os.path.exists(candidate):
                return ImageFont.truetype(candidate, size=size)
        return ImageFont.load_default()

    def _load_reg(size: int) -> Any:
        for candidate in (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ):
            if os.path.exists(candidate):
                return ImageFont.truetype(candidate, size=size)
        return ImageFont.load_default()

    f_top = _load_font(22)
    f_hook = _load_font(44)
    f_title = _load_font(38)
    f_body = _load_reg(26)
    f_price = _load_font(48)
    f_cta = _load_font(30)

    draw.text((width // 2, 42), badge_text[:56], fill=(244, 242, 236), font=f_top, anchor="mm")

    # Scroll-stopper hook text inside colored header
    hook_lines = textwrap.wrap(hook, width=32)[:3]
    y = 156
    for line in hook_lines:
        draw.text((88, y), line, fill=(255, 255, 255), font=f_hook)
        y += 54

    # Product value props inside white card
    max_w = 24 if photo_loaded else 42
    title_lines = textwrap.wrap(product_name, width=max_w)[:2]
    ty = 376
    for line in title_lines:
        draw.text((118, ty), line, fill=(22, 26, 24), font=f_title)
        ty += 48

    bullets = [
        "✓ Engineered for daily, lasting relief",
        "✓ VAT-inclusive EU tracked shipping",
        "✓ 60-Day Risk-Free Comfort Trial",
    ]
    by = ty + 20
    for bullet in bullets:
        draw.text((118, by), bullet, fill=(56, 68, 62), font=f_body)
        by += 40

    # Bottom offer + CTA bar
    draw.rounded_rectangle([(48, 728), (width - 48, 1020)], radius=28, fill=(255, 255, 255), outline=(227, 222, 212), width=3)
    hl_lines = textwrap.wrap(headline, width=36)[:2]
    hy = 762
    for line in hl_lines:
        draw.text((88, hy), line, fill=(22, 26, 24), font=f_title)
        hy += 46

    draw.text((88, 912), price_label, fill=(r, g, b), font=f_price)
    draw.rounded_rectangle([(width - 410, 886), (width - 84, 982)], radius=18, fill=(r, g, b))
    draw.text((width - 247, 934), "SHOP NOW →", fill=(255, 255, 255), font=f_cta, anchor="mm")

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
