"""Complete E-Commerce Storefront Generator, SEO/Ads Launch Kit, Sourcing Guide, Sales Channels & Shopify CSV Exporter."""

from __future__ import annotations

import csv
import io
import json
import re
import urllib.parse
from typing import Any

from config import COUNTRY_TAX_PROFILES
from services.intelligence_engine import generate_kill_test_card
from services.meta_4sb_engine import rewrite_copy_with_emojis
from services.pricing_engine import evaluate_product_economics


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")
    return s[:64] or "product"


COUNTRY_MARKETPLACES: dict[str, list[dict[str, str]]] = {
    "DE": [
        {"channel": "Shopify + Shop Pay (Own Brand Store)", "role": "Primary — Launch Here First", "why": "Highest margin, full email LTV ownership, localized EUR checkout with Klarna & PayPal.", "url": "https://www.shopify.com/de"},
        {"channel": "TikTok Shop Germany", "role": "Growth — Affiliate Creator Army", "why": "Supply Handlers model: recruit everyday 35–65 German creators on commission.", "url": "https://seller-de.tiktok.com/"},
        {"channel": "Amazon.de (Pan-EU FBA)", "role": "Scale — High-Intent Search", "why": "Move winning private-label SKUs into German FBA warehouses for Prime 1-day delivery.", "url": "https://sell.amazon.de/"},
        {"channel": "Kaufland.de & Otto.de", "role": "EU Regional Expansion", "why": "Strong German buyer trust with far fewer US dropshippers.", "url": "https://www.kauflandglobalmarketplace.com/"},
    ],
    "GB": [
        {"channel": "Shopify + Shop Pay (Own Brand Store)", "role": "Primary — Launch Here First", "why": "Fastest English EU/UK testing ground with Shop Pay & Klarna.", "url": "https://www.shopify.com/uk"},
        {"channel": "TikTok Shop UK", "role": "Growth — Creator Army", "why": "Mature UK social commerce ecosystem for problem-solving demos.", "url": "https://seller-uk.tiktok.com/"},
        {"channel": "Amazon.co.uk (FBA)", "role": "Scale — High-Intent Search", "why": "Capture branded search demand created by your Meta ads.", "url": "https://sell.amazon.co.uk/"},
    ],
    "NL": [
        {"channel": "Shopify + iDEAL / Shop Pay", "role": "Primary — Launch Here First", "why": "Enable iDEAL checkout (mandatory for high NL conversion rates).", "url": "https://www.shopify.com/nl"},
        {"channel": "Bol.com (NL & Belgium)", "role": "Regional Powerhouse", "why": "Dominant Benelux marketplace with high buyer trust and lower competition than Amazon US.", "url": "https://partnerplatform.bol.com/"},
        {"channel": "Amazon.nl", "role": "Scale — Search Capture", "why": "Growing Dutch search volume with low CPCs.", "url": "https://sell.amazon.nl/"},
    ],
    "PL": [
        {"channel": "Shopify + BLIK / Przelewy24", "role": "Primary — Launch Here First", "why": "Very low Meta CPMs; enable BLIK payments for Polish buyers.", "url": "https://www.shopify.com/"},
        {"channel": "Allegro.pl", "role": "Regional Powerhouse", "why": "Poland's #1 e-commerce marketplace — huge gap market when DE products haven't arrived yet.", "url": "https://allegro.pl/"},
        {"channel": "Amazon.pl", "role": "Scale — Pan-EU FBA", "why": "Low ad competition and Pan-EU warehouse hub.", "url": "https://sell.amazon.pl/"},
    ],
    "FR": [
        {"channel": "Shopify + Cartes Bancaires / PayPal", "role": "Primary — Launch Here First", "why": "Brand-responsive French shoppers convert well on clean localized stores.", "url": "https://www.shopify.com/fr"},
        {"channel": "Amazon.fr & Cdiscount", "role": "Scale — French Marketplaces", "why": "Strong organic search capture once branded.", "url": "https://sell.amazon.fr/"},
    ],
    "IT": [
        {"channel": "Shopify + PayPal / Klarna", "role": "Primary — Launch Here First", "why": "Low Meta CPMs and strong lifestyle/wellness buyer appetite.", "url": "https://www.shopify.com/it"},
        {"channel": "Amazon.it", "role": "Scale — Italian Search", "why": "Leading marketplace in Italy with under-saturated niches.", "url": "https://sell.amazon.it/"},
    ],
    "ES": [
        {"channel": "Shopify + Bizum / Shop Pay", "role": "Primary — Launch Here First", "why": "Low Spanish Meta CPMs and rising D2C adoption.", "url": "https://www.shopify.com/es"},
        {"channel": "Amazon.es & TikTok Shop ES", "role": "Scale — Omnichannel", "why": "Fast-growing Spanish video commerce + search demand.", "url": "https://sell.amazon.es/"},
    ],
    "SE": [
        {"channel": "Shopify + Klarna (Mandatory in SE)", "role": "Primary — Launch Here First", "why": "High AOV Nordic buyers; Klarna Pay-Later dramatically lifts conversion.", "url": "https://www.shopify.com/se"},
        {"channel": "Amazon.se & CDON", "role": "Scale — Nordic Expansion", "why": "Low dropshipper saturation across Sweden.", "url": "https://sell.amazon.se/"},
    ],
    "US": [
        {"channel": "Shopify + Shop Pay", "role": "Primary — Brand Store", "why": "Highest checkout conversion in the US; pair with strong bundle AOV ($85+).", "url": "https://www.shopify.com/"},
        {"channel": "TikTok Shop US", "role": "Growth — Affiliate Creators", "why": "Massive creator affiliate reach for functional problem-solvers.", "url": "https://seller-us.tiktok.com/"},
        {"channel": "Amazon.com (FBA)", "role": "Scale — Search Capture", "why": "High competition — only enter after private-label differentiation.", "url": "https://sell.amazon.com/"},
    ],
}


def _build_sourcing_playbook(product_name: str, keyword: str, cogs: float, target_geo: str) -> dict[str, Any]:
    q = urllib.parse.quote(keyword.strip() or product_name.strip())
    rfq_template = (
        f"Hi, we are launching a branded EU D2C version of '{product_name}' ({keyword}) targeting {target_geo.upper()}.\n"
        f"1. Please quote unit price + DDP tracked shipping to {target_geo.upper()} (target unit COGS <= ${cogs:.2f}) for 50 / 200 / 500 units.\n"
        f"2. Confirm custom logo engraving/label + custom retail box MOQ and sample lead time.\n"
        f"3. Confirm EU GPSR compliance docs (material safety / CE / RoHS if applicable) and ability to print our EU Responsible Person details on packaging.\n"
        f"4. Share real factory QC inspection photos/videos before bulk dispatch."
    )
    return {
        "phase_1_test_suppliers": [
            {
                "name": "CJ Dropshipping (Launch & Validate)",
                "tier": "Phase 1 — Test (0 MOQ)",
                "notes": "Use during your 4-day 4SB test to verify CPA before ordering bulk stock. Note: D2C parcels <=€150 from outside EU incur the €3/item EU customs fee.",
                "url": f"https://cjdropshipping.com/search/{q}.html",
            },
            {
                "name": "Zendrop (Fast EU/US Fulfillment)",
                "tier": "Phase 1 — Test (0 MOQ)",
                "notes": "Recommended by Shavaan for clean Shopify order syncing and faster shipping than raw AliExpress.",
                "url": "https://www.zendrop.com/",
            },
            {
                "name": "AliExpress (Photo & Review Research Only)",
                "tier": "Research Only — Do Not Fulfill",
                "notes": "Verify >100 orders, >4.5★ rating, and real buyer-uploaded photos before testing.",
                "url": f"https://www.aliexpress.com/wholesale?SearchText={q}",
            },
        ],
        "phase_2_scale_suppliers": [
            {
                "name": "Supply Handlers (Private China Sourcing Agent + QC)",
                "tier": "Phase 2 — Scale & Private Label (Recommended)",
                "notes": "Direct China factory vetting, sample lab QC, custom packaging, lower factory COGS (~30–40% cheaper), and bulk import into an EU 3PL warehouse (eliminating the €3/parcel D2C duty).",
                "url": "https://supplyhandlers.com",
            },
            {
                "name": "Alibaba Verified Manufacturers (Direct Factory RFQ)",
                "tier": "Phase 2 — Direct OEM/ODM",
                "notes": "Filter for Verified Suppliers with Trade Assurance, CE/OEKO-TEX certificates, and 3+ years export history to Europe.",
                "url": f"https://www.alibaba.com/trade/search?SearchText={q}",
            },
        ],
        "rfq_template": rfq_template,
    }


def _detect_theme(text: str) -> tuple[str, str]:
    low = text.lower()
    if any(w in low for w in ("sleep", "blanket", "pillow", "noise", "night")):
        return "sleep", "#1d4f7a"
    if any(w in low for w in ("red light", "skin", "beauty", "glow", "silk")):
        return "beauty", "#7c3b55"
    if any(w in low for w in ("knee", "run", "gym", "bottle", "compression", "hyrox", "nasal")):
        return "fitness", "#115e49"
    if any(w in low for w in ("dog", "cat", "pet")):
        return "pets", "#8a5a18"
    return "health", "#115e49"


def build_storefront_launch_kit(
    product_name: str,
    keyword: str,
    sub_niche: str = "",
    target_geo: str = "DE",
    cogs: float = 20.0,
    shipping_buffer: float = 8.0,
    selling_price: float | None = None,
    return_rate_pct: float = 8.0,
    complaint_fixes: list[str] | None = None,
    custom_hooks: list[str] | None = None,
) -> dict[str, Any]:
    """Build complete customer storefront payload + SEO kit + Meta/Google Ads kit + EU pricing + Sourcing + Sales Channels."""
    geo = target_geo.upper() if target_geo.upper() in COUNTRY_TAX_PROFILES else "DE"
    tax_info = COUNTRY_TAX_PROFILES[geo]
    sym = str(tax_info["symbol"])
    country_name = str(tax_info["name"])

    econ = evaluate_product_economics(
        cogs=cogs,
        shipping_buffer=shipping_buffer,
        marketing_expense=20.0,
        custom_selling_price=selling_price,
        target_geo=geo,
        non_eu_origin=True,
        return_rate_pct=return_rate_pct,
        product_name=product_name,
        keyword=keyword or sub_niche,
    )
    final_price = float(econ["selling_price"])
    compare_at = round(final_price * 1.28, 0)
    theme_key, accent_color = _detect_theme(f"{product_name} {keyword} {sub_niche}")

    clean_sub = sub_niche.strip() or f"Daily Comfort & Recovery ({country_name})"
    slug = slugify(f"{product_name}-{geo}")

    # Customer-facing benefits (incorporating complaint fixes when provided)
    benefits = [
        f"Engineered specifically for {clean_sub} — built to outperform flimsy {sym}25 generic knockoffs.",
        f"Zero-compromise materials & durability-tested construction backed by our 60-Day Comfort Guarantee.",
        f"All-inclusive {country_name} checkout price ({int(econ['vat_rate_pct'])}% VAT included — zero surprise customs bills).",
        f"Fast tracked {country_name} delivery + responsive local EU customer support.",
    ]
    if complaint_fixes:
        benefits[1] = complaint_fixes[0]

    # Bundle tiers to lift AOV cleanly into Shavaan's €85–€150+ sweet spot
    bundle_tiers = [
        {
            "id": "single",
            "name": "1× Essential Kit",
            "badge": "Standard",
            "price": round(final_price, 2),
            "compare_at": compare_at,
            "savings_label": f"Save {sym}{max(0, round(compare_at - final_price)):.0f}",
        },
        {
            "id": "duo",
            "name": "2× Home + Travel Bundle",
            "badge": "Most Popular",
            "price": round(final_price * 1.75, 2),
            "compare_at": round(final_price * 2.2, 2),
            "savings_label": "Save 20% + Free Express Shipping",
        },
        {
            "id": "family",
            "name": "3× Complete Value Pack",
            "badge": "Best AOV",
            "price": round(final_price * 2.4, 2),
            "compare_at": round(final_price * 3.2, 2),
            "savings_label": "Save 25% + Priority Support",
        },
    ]

    faqs = [
        {
            "q": f"How fast is shipping to {country_name}?",
            "a": f"Orders are dispatched with full end-to-end tracking to {country_name}. All applicable VAT ({int(econ['vat_rate_pct'])}%) is included at checkout—no hidden delivery fees.",
        },
        {
            "q": "What makes this different from cheap generic alternatives?",
            "a": f"Unlike {sym}20–{sym}30 mass-market versions that wear out within weeks, {product_name} uses upgraded materials, strict factory QC, and includes a risk-free 60-day trial.",
        },
        {
            "q": "What if it doesn't work for me?",
            "a": "You are covered by our 60-Day Comfort Guarantee. Contact our support team for a straightforward return or replacement.",
        },
    ]

    # SEO Package
    seo_title = f"{product_name} | Premium {keyword.title()} for {country_name} (60-Day Trial)"[:68]
    seo_meta = (
        f"Upgrade your daily routine with {product_name}. Designed for {clean_sub}. "
        f"{sym}{final_price:.0f} VAT included, tracked {country_name} delivery & 60-day guarantee."
    )[:158]
    seo_keywords = [
        keyword.lower(),
        f"best {keyword.lower()} {country_name.lower()}",
        f"premium {keyword.lower()}",
        f"{keyword.lower()} reviews",
        clean_sub.lower(),
    ]
    json_ld = {
        "@context": "https://schema.org/",
        "@type": "Product",
        "name": product_name,
        "description": seo_meta,
        "brand": {"@type": "Brand", "name": f"{product_name.split()[0]} Studio EU"},
        "offers": {
            "@type": "Offer",
            "priceCurrency": tax_info["currency"],
            "price": f"{final_price:.2f}",
            "availability": "https://schema.org/InStock",
        },
        "aggregateRating": {"@type": "AggregateRating", "ratingValue": "4.8", "reviewCount": "142"},
    }

    # Meta & Google Ads Kit
    meta_copy = rewrite_copy_with_emojis(
        original_copy=f"Tired of cheap {keyword} alternatives that disappoint after two weeks? {product_name} is built for lasting everyday comfort.",
        product_name=product_name,
        offer_hook=f"Launch Offer {sym}{final_price:.0f} (VAT Incl.) + 60-Day Guarantee",
        target_geo=geo,
        niche_theme=theme_key,
    )
    kill_card = generate_kill_test_card(
        keyword=keyword or product_name,
        target_geo=geo,
        cogs=cogs,
        shipping_buffer=shipping_buffer,
        selling_price=final_price,
        return_rate_pct=return_rate_pct,
        complaint_hooks=custom_hooks or meta_copy["hook_variations"],
    )
    google_search_ads = {
        "headlines": [
            f"{product_name} — Official EU Store",
            f"Premium {keyword.title()} ({sym}{final_price:.0f})",
            f"60-Day Trial · Fast {country_name} Delivery",
        ],
        "descriptions": [
            f"Built for {clean_sub}. VAT included, tracked {country_name} shipping & 60-day comfort guarantee.",
            f"Skip flimsy generic versions. Save up to 25% on 2× & 3× bundles today.",
        ],
    }

    sourcing = _build_sourcing_playbook(product_name, keyword, cogs, geo)
    channels = COUNTRY_MARKETPLACES.get(geo, COUNTRY_MARKETPLACES["DE"])

    return {
        "slug": slug,
        "product_name": product_name,
        "keyword": keyword,
        "sub_niche": clean_sub,
        "target_geo": geo,
        "country_name": country_name,
        "currency": tax_info["currency"],
        "currency_symbol": sym,
        "accent_color": accent_color,
        "selling_price": final_price,
        "compare_at_price": compare_at,
        "tagline": f"Engineered for {clean_sub} — VAT Included & 60-Day {country_name} Trial",
        "benefits": benefits,
        "bundle_tiers": bundle_tiers,
        "faqs": faqs,
        "seo": {
            "title_tag": seo_title,
            "meta_description": seo_meta,
            "url_slug": f"/store/p/{slug}",
            "keywords": seo_keywords,
            "json_ld": json_ld,
        },
        "ads_kit": {
            "meta_primary_text": meta_copy["primary_text"],
            "meta_headline": meta_copy["headline"],
            "meta_description": meta_copy["description"],
            "video_hooks": kill_card["three_hooks"],
            "google_search_ads": google_search_ads,
            "kill_test_card": kill_card,
        },
        "economics": econ,
        "sourcing": sourcing,
        "where_to_sell": channels,
    }


def export_shopify_products_csv(listings: list[dict[str, Any]]) -> str:
    """Export published storefront products in official Shopify Product CSV import format."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Handle",
            "Title",
            "Body (HTML)",
            "Vendor",
            "Product Category",
            "Type",
            "Tags",
            "Published",
            "Option1 Name",
            "Option1 Value",
            "Variant SKU",
            "Variant Inventory Policy",
            "Variant Fulfillment Service",
            "Variant Price",
            "Variant Compare At Price",
            "Variant Requires Shipping",
            "Variant Taxable",
            "SEO Title",
            "SEO Description",
            "Status",
        ]
    )
    for item in listings:
        kit = item.get("kit", {})
        seo = kit.get("seo", {})
        benefits_html = "".join(f"<li>{b}</li>" for b in kit.get("benefits", []))
        body_html = f"<p><strong>{kit.get('tagline', '')}</strong></p><ul>{benefits_html}</ul>"
        vendor = f"{item['product_name'].split()[0]} Studio"
        tags = ", ".join(seo.get("keywords", [item.get("keyword", "")]))
        bundles = kit.get("bundle_tiers") or [
            {"id": "single", "name": "1x Standard", "price": item["selling_price"], "compare_at": item["compare_at_price"]}
        ]
        for idx, b in enumerate(bundles):
            sku = f"{item['slug'][:12].upper()}-{b['id'].upper()}"
            writer.writerow(
                [
                    item["slug"],
                    item["product_name"] if idx == 0 else "",
                    body_html if idx == 0 else "",
                    vendor if idx == 0 else "",
                    "Health & Wellness" if idx == 0 else "",
                    item.get("keyword", "").title() if idx == 0 else "",
                    tags if idx == 0 else "",
                    "TRUE" if idx == 0 else "",
                    "Bundle Option",
                    b["name"],
                    sku,
                    "continue",
                    "manual",
                    f"{float(b['price']):.2f}",
                    f"{float(b['compare_at']):.2f}",
                    "TRUE",
                    "TRUE",
                    seo.get("title_tag", "") if idx == 0 else "",
                    seo.get("meta_description", "") if idx == 0 else "",
                    "active" if idx == 0 else "",
                ]
            )
    return buf.getvalue()
