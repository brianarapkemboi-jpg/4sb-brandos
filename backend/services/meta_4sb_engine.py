"""Shavaan Singh 4SB Meta Ads Campaign Architect, Emoji Copy Rewriter & Kill/Scale CSV Engine."""

from __future__ import annotations

import csv
import io
import re
from datetime import datetime
from typing import Any


def generate_4sb_blueprint(
    product_name: str,
    target_geo: str = "GB",
    daily_budget: float = 70.0,
    interests: list[str] | None = None,
    aov: float = 95.0,
) -> dict[str, Any]:
    """Generate Shavaan Singh's exact 4SB Meta Ads ABO campaign architecture."""
    clean_interests = [i.strip() for i in (interests or []) if i.strip()][:3]
    if len(clean_interests) < 3:
        defaults = ["Wellness & Ergonomics", "Online Shopping (Engaged Shoppers)", "Health & Recovery"]
        for d in defaults:
            if len(clean_interests) < 3 and d not in clean_interests:
                clean_interests.append(d)

    warnings: list[str] = []
    if daily_budget < 50.0:
        warnings.append(
            "Budget below $50/day minimum: Shavaan advises starting with organic social content until you can fund at least $50/day on Meta Ads."
        )

    # Shavaan's split ($70/day sweet spot -> exact $60 Cold [3 x $20] / $10 Retargeting)
    if daily_budget == 70.0:
        retargeting_budget = 10.0
        cold_budget = 60.0
    elif daily_budget > 70.0:
        retargeting_budget = round(max(10.0, daily_budget * 0.2), 2)
        cold_budget = round(daily_budget - retargeting_budget, 2)
    elif daily_budget >= 50.0:
        retargeting_budget = 10.0
        cold_budget = round(daily_budget - 10.0, 2)
    else:
        retargeting_budget = 0.0
        cold_budget = round(daily_budget, 2)

    # 3 Cold Ad Sets at $20-$35/day each (never <$20, never >$35 on new ad sets)
    num_cold_adsets = 3 if cold_budget >= 60.0 else (2 if cold_budget >= 40.0 else 1)
    per_adset = round(cold_budget / num_cold_adsets, 2)
    if per_adset > 35.0:
        warnings.append(
            f"Per-ad-set budget (${per_adset:.2f}/day) exceeds $35/day new-ad-set cap — Shavaan recommends adding another ABO ad set so Meta's algorithm doesn't become lazy."
        )
    elif per_adset < 20.0:
        warnings.append(
            f"Per-ad-set budget (${per_adset:.2f}/day) is under $20/day — at $20-$30 CPMs, you won't hit the 1,000-2,000 daily impressions needed for reliable testing data."
        )

    cold_ad_sets = [
        {
            "name": f"AS1_AdvPlus_PackA_{target_geo.upper()}",
            "optimization": "ABO (Ad Set Budget Optimization)",
            "daily_budget": per_adset,
            "targeting": f"Advantage+ Audience ({target_geo.upper()}, Broad AI Targeting — lowers CPM to ~$8-$13)",
            "creatives": [
                "Video 1 (Problem-Agitation Hook)",
                "Video 2 (Side-by-Side Comparison)",
                "Carousel 1 (5 Pain Points → 5 Benefits)",
                "Static 1 (Us-vs-Them / Lifestyle)",
            ],
            "max_creatives_rule": "4 / 4 max (prevents spend dilution)",
        },
        {
            "name": f"AS2_3Interests_PackA_{target_geo.upper()}",
            "optimization": "ABO (Ad Set Budget Optimization)",
            "daily_budget": per_adset,
            "targeting": f"3 Relevant Interests ({', '.join(clean_interests)}) in {target_geo.upper()}",
            "creatives": [
                "Video 1 (Problem-Agitation Hook)",
                "Video 2 (Side-by-Side Comparison)",
                "Carousel 1 (5 Pain Points → 5 Benefits)",
                "Static 1 (Us-vs-Them / Lifestyle)",
            ],
            "max_creatives_rule": "4 / 4 max (same creatives to benchmark Interest vs Advantage+)",
        },
        {
            "name": f"AS3_AdvPlus_PackB_{target_geo.upper()}",
            "optimization": "ABO (Ad Set Budget Optimization)",
            "daily_budget": per_adset,
            "targeting": f"Advantage+ Audience ({target_geo.upper()}, Broad AI Targeting)",
            "creatives": [
                "Video 3 (Relatable Customer Story 35-65)",
                "Video 4 (Founder / Unboxing Proof)",
                "Carousel 2 (Reviews & Guarantee)",
                "Static 2 (Unbranded Lifestyle Influencer Shot)",
            ],
            "max_creatives_rule": "4 / 4 max (tests second creative batch)",
        },
    ][:num_cold_adsets]

    retargeting_campaign = {
        "campaign_name": f"4SB_Master_Retargeting_{target_geo.upper()}_{product_name.replace(' ', '')[:16]}",
        "budget_mode": "ABO",
        "daily_budget": retargeting_budget,
        "ad_sets": [
            {
                "name": f"RT_Warm30D_All_{target_geo.upper()}",
                "daily_budget": retargeting_budget,
                "audiences": [
                    "25% Video Views (Last 30 Days)",
                    "Landing Page Views (Last 30 Days)",
                    "Instagram Profile Visits (Last 30 Days)",
                ],
                "creatives": [
                    "Carousel — Customer Reviews & Social Proof",
                    "Static — Objection Crusher + Risk-Free Guarantee",
                    "Video — Unboxing / Quality Close-Up",
                ],
            }
        ]
        if retargeting_budget > 0
        else [],
    }

    return {
        "product_name": product_name,
        "target_geo": target_geo.upper(),
        "daily_budget": daily_budget,
        "cold_budget": cold_budget,
        "retargeting_budget": retargeting_budget,
        "estimated_target_aov": aov,
        "warnings": warnings,
        "cold_campaign": {
            "campaign_name": f"4SB_Cold_ABO_{target_geo.upper()}_{product_name.replace(' ', '')[:18]}",
            "budget_mode": "ABO (Always ABO over CBO for launch control)",
            "objective": "Sales (Conversions — Purchase)",
            "daily_budget": cold_budget,
            "ad_sets": cold_ad_sets,
        },
        "retargeting_campaign": retargeting_campaign,
        "operating_rules": [
            "Wait 3-4 full days before making any kill or scale decisions.",
            "Always inspect individual creative performance inside weak ad sets (Carousels often carry ROAS).",
            "KILL Rule: Turn off any individual creative that spends > $50 with 0 sales.",
            "SCALE Rule: Increase winning ad sets by +20% to +30% every 2-3 days (never double overnight).",
            "Ad Copy Rule: Use scroll-stopping niche-relevant emojis and clean benefit bullets.",
        ],
    }


def rewrite_copy_with_emojis(
    original_copy: str,
    product_name: str,
    offer_hook: str = "",
    target_geo: str = "GB",
    niche_theme: str = "health",
) -> dict[str, Any]:
    """Rewrite competitor ad copy using Shavaan's emoji scroll-stopper structure."""
    theme_emojis = {
        "health": ("⚡", "✅", "🩺", "🌿"),
        "sleep": ("🌙", "❄️", "✨", "🛏️"),
        "fitness": ("💪", "🔥", "🏋️", "⏱️"),
        "beauty": ("✨", "💧", "🌸", "💫"),
        "pets": ("🐾", "💛", "🦴", "🏡"),
        "home": ("🏡", "✨", "🛠️", "📦"),
    }
    e1, e2, e3, e4 = theme_emojis.get(niche_theme.lower(), theme_emojis["health"])

    geo_flags = {
        "GB": "🇬🇧 Fast tracked UK shipping",
        "DE": "🇩🇪 Schneller Versand nach Deutschland",
        "FR": "🇫🇷 Livraison rapide suivie en France",
        "NL": "🇳🇱 Snelle verzending in Nederland",
        "ES": "🇪🇸 Envío rápido con seguimiento en España",
        "IT": "🇮🇹 Spedizione rapida tracciata in Italia",
        "SE": "🇸🇪 Snabb spårbar leverans i Sverige",
        "US": "🇺🇸 Tracked express dispatch",
    }
    shipping_line = geo_flags.get(target_geo.upper(), "🇪🇺 Fast tracked European delivery")

    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", original_copy.strip()) if s.strip()]
    hook_source = sentences[0] if sentences else f"Still struggling to find a reliable {product_name}?"
    benefit_source = sentences[1] if len(sentences) > 1 else f"Engineered for lasting daily comfort with {product_name}."

    offer_line = offer_hook.strip() or "25% Off Launch Bundle + 60-Day Money-Back Guarantee"

    primary_text = (
        f"{e1} {hook_source}\n\n"
        f"Meet {product_name} — built to outperform flimsy generic alternatives:\n"
        f"{e2} {benefit_source}\n"
        f"{e3} Designed for everyday reliability (no cheap 2-week wear-out)\n"
        f"{e4} {shipping_line}\n\n"
        f"🎁 Today's Offer: {offer_line}\n"
        f"👉 Tap 'Shop Now' before current batch stock runs out."
    )

    trimmed_offer = offer_line if len(offer_line) <= 48 else offer_line[:48].rsplit(" ", 1)[0]
    headline = f"{e1} {product_name} — {trimmed_offer}"
    description = f"⭐ 4.8/5 Verified Reviews · {shipping_line}"

    return {
        "primary_text": primary_text,
        "headline": headline,
        "description": description,
        "hook_variations": [
            f"{e1} Why thousands are ditching $25 generic fixes for {product_name}...",
            f"{e3} Honest 14-day test: Does {product_name} actually solve the problem?",
            f"{e2} Stop wasting money on cheap knockoffs — here's the difference.",
        ],
    }


def _clean_number(raw: Any) -> float:
    if raw is None:
        return 0.0
    text = str(raw).strip()
    if not text or text in ("-", "--", "N/A", "null"):
        return 0.0
    cleaned = re.sub(r"[^0-9.\-]", "", text)
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def _pick_col(row: dict[str, str], candidates: list[str]) -> str:
    lower_map = {k.strip().lower(): v for k, v in row.items() if k is not None}
    for cand in candidates:
        if cand in lower_map and str(lower_map[cand]).strip() != "":
            return str(lower_map[cand]).strip()
    for cand in candidates:
        for k, v in lower_map.items():
            if cand in k and str(v).strip() != "":
                return str(v).strip()
    return ""


def _parse_days_active(start_str: str, end_str: str) -> int:
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y"):
        try:
            d1 = datetime.strptime(start_str.strip(), fmt)
            d2 = datetime.strptime(end_str.strip(), fmt)
            return max(1, (d2 - d1).days + 1)
        except Exception:
            continue
    return 4


def analyze_meta_ads_csv(
    csv_text: str,
    breakeven_roas: float = 1.8,
    target_roas: float = 2.5,
    kill_spend_threshold: float = 50.0,
) -> dict[str, Any]:
    """Parse Meta Ads Manager CSV and apply Shavaan Singh's 4SB Kill / Hold / Scale rules."""
    cleaned_text = csv_text.lstrip("\ufeff").strip()
    if not cleaned_text:
        raise ValueError("Uploaded CSV is empty.")

    reader = csv.DictReader(io.StringIO(cleaned_text))
    if not reader.fieldnames:
        raise ValueError("CSV must include a header row exported from Meta Ads Manager.")

    parsed_rows: list[dict[str, Any]] = []
    for idx, raw in enumerate(reader):
        campaign = _pick_col(raw, ["campaign name", "campaign"]) or "Unnamed Campaign"
        ad_set = _pick_col(raw, ["ad set name", "ad set", "adset"]) or "Unnamed Ad Set"
        ad_name = _pick_col(raw, ["ad name", "ad", "creative"]) or f"Creative_{idx + 1}"

        spend = _clean_number(_pick_col(raw, ["amount spent", "spend", "cost"]))
        impressions = int(_clean_number(_pick_col(raw, ["impressions"])))
        clicks = int(_clean_number(_pick_col(raw, ["clicks (all)", "link clicks", "clicks"])))
        purchases = int(_clean_number(_pick_col(raw, ["purchases", "results", "conversions", "orders"])))
        revenue = _clean_number(
            _pick_col(
                raw,
                [
                    "purchases conversion value",
                    "purchase conversion value",
                    "conversion value",
                    "revenue",
                    "sales",
                ],
            )
        )
        adset_budget = _clean_number(_pick_col(raw, ["ad set budget", "daily budget", "budget"]))
        start_date = _pick_col(raw, ["reporting starts", "starts", "date start"])
        end_date = _pick_col(raw, ["reporting ends", "ends", "date end"])
        days_active = _parse_days_active(start_date, end_date) if (start_date and end_date) else 4

        # Skip summary/total rows at bottom of Meta exports
        if campaign.lower().startswith("total") or (spend == 0 and impressions == 0):
            continue

        is_retargeting = any(tag in f"{campaign} {ad_set}".lower() for tag in ("retarget", "rt_", "warm", "bof"))
        roas = round(revenue / spend, 2) if spend > 0 else 0.0
        cpa = round(spend / purchases, 2) if purchases > 0 else None
        cpm = round((spend / impressions) * 1000.0, 2) if impressions > 0 else 0.0
        ctr = round((clicks / impressions) * 100.0, 2) if impressions > 0 else 0.0

        parsed_rows.append(
            {
                "id": idx + 1,
                "campaign": campaign,
                "ad_set": ad_set,
                "ad_name": ad_name,
                "is_retargeting": is_retargeting,
                "adset_budget": adset_budget,
                "days_active": days_active,
                "spend": round(spend, 2),
                "impressions": impressions,
                "clicks": clicks,
                "purchases": purchases,
                "revenue": round(revenue, 2),
                "roas": roas,
                "cpa": cpa,
                "cpm": cpm,
                "ctr": ctr,
            }
        )

    if not parsed_rows:
        raise ValueError(
            "No valid ad rows found. Ensure your CSV has Amount spent, Ad set name, Ad name, Purchases, and Conversion value columns."
        )

    # Aggregate ad-set stats to detect hidden creative winners & structure guardrails
    adset_groups: dict[str, list[dict[str, Any]]] = {}
    for row in parsed_rows:
        key = f"{row['campaign']}||{row['ad_set']}"
        adset_groups.setdefault(key, []).append(row)

    adset_summary: list[dict[str, Any]] = []
    guardrail_warnings: list[dict[str, Any]] = []
    adset_roas_lookup: dict[str, float] = {}

    for key, items in adset_groups.items():
        camp, aset = key.split("||", 1)
        tot_spend = round(sum(i["spend"] for i in items), 2)
        tot_rev = round(sum(i["revenue"] for i in items), 2)
        tot_purch = sum(i["purchases"] for i in items)
        aset_roas = round(tot_rev / tot_spend, 2) if tot_spend > 0 else 0.0
        adset_roas_lookup[key] = aset_roas
        budget = items[0]["adset_budget"]
        is_rt = items[0]["is_retargeting"]
        creative_count = len(items)

        issues: list[str] = []
        if not is_rt and budget > 0:
            if budget < 20.0:
                msg = f"Cold ad set '{aset}' is at ${budget:.0f}/day (<$20/day minimum — insufficient reach for 1,000-2,000 daily impressions)."
                issues.append(msg)
                guardrail_warnings.append({"severity": "warning", "ad_set": aset, "rule": "Min $20/day Rule", "message": msg})
            elif budget > 35.0:
                msg = f"Cold ad set '{aset}' is at ${budget:.0f}/day (>$35/day new-ad-set cap — Meta algorithm gets lazy on unvalidated ad sets)."
                issues.append(msg)
                guardrail_warnings.append({"severity": "warning", "ad_set": aset, "rule": "Max $35/day Launch Cap", "message": msg})

        if creative_count > 4:
            msg = f"Ad set '{aset}' has {creative_count} creatives (4SB max is 4 per ad set to avoid spend dilution)."
            issues.append(msg)
            guardrail_warnings.append({"severity": "warning", "ad_set": aset, "rule": "Max 4 Creatives Rule", "message": msg})

        adset_summary.append(
            {
                "campaign": camp,
                "ad_set": aset,
                "is_retargeting": is_rt,
                "adset_budget": budget,
                "creative_count": creative_count,
                "spend": tot_spend,
                "revenue": tot_rev,
                "purchases": tot_purch,
                "roas": aset_roas,
                "issues": issues,
            }
        )

    # Evaluate every creative with 4SB rules
    kill_count = 0
    scale_count = 0
    hold_count = 0
    hidden_winners: list[dict[str, Any]] = []
    wasted_spend = 0.0

    for row in parsed_rows:
        key = f"{row['campaign']}||{row['ad_set']}"
        aset_roas = adset_roas_lookup[key]
        spend = row["spend"]
        purch = row["purchases"]
        roas = row["roas"]
        days = row["days_active"]
        budget = row["adset_budget"]

        action = "HOLD"
        badge = "hold"
        reason = ""
        recommended_budget = budget

        # Rule 1: Hard Kill >$50 spend with 0 sales
        if spend >= kill_spend_threshold and purch == 0:
            action = "KILL"
            badge = "kill"
            kill_count += 1
            wasted_spend += spend
            reason = f"Spent ${spend:.2f} with 0 purchases (exceeds 4SB ${kill_spend_threshold:.0f} kill threshold). Turn off immediately."

        # Rule 2: Underperforming after 3+ days with spend > $50 and ROAS below break-even
        elif days >= 3 and spend >= kill_spend_threshold and roas < breakeven_roas:
            action = "KILL"
            badge = "kill"
            kill_count += 1
            reason = f"ROAS {roas:.2f}x is below break-even ({breakeven_roas:.2f}x) after {days} days & ${spend:.2f} spent. Cut creative."

        # Rule 3: Scale Winner (+20-30% every 2-3 days)
        elif days >= 3 and purch >= 2 and roas >= target_roas:
            action = "SCALE +25%"
            badge = "scale"
            scale_count += 1
            recommended_budget = round(budget * 1.25, 2) if budget > 0 else 0.0
            reason = (
                f"Winner at {roas:.2f}x ROAS ({purch} sales over {days}d). "
                + (
                    f"Scale ad set +25% to ${recommended_budget:.2f}/day (never double overnight)."
                    if recommended_budget > 0
                    else "Scale budget +20-30% every 2-3 days."
                )
            )

        # Rule 4: Learning / Hold (<3 days or insufficient spend)
        elif days < 3 and spend < kill_spend_threshold:
            action = "WAIT (LEARNING)"
            badge = "hold"
            hold_count += 1
            reason = f"Only {days}d active (${spend:.2f} spent). Wait 3-4 full days before judging per 4SB rule."

        else:
            action = "HOLD / WATCH"
            badge = "hold"
            hold_count += 1
            if purch > 0 and roas >= breakeven_roas:
                reason = f"Profitable ({roas:.2f}x ROAS, {purch} sale{'s' if purch != 1 else ''}) — let collect 2+ sales before scaling +20-30%."
            else:
                reason = f"${spend:.2f} spent ({days}d). Monitor closely until ${kill_spend_threshold:.0f} spend or 3-4 days."

        # Hidden Winner Detection (Shavaan's key rule: inspect creatives inside weak ad sets!)
        is_hidden_winner = False
        if purch >= 2 and roas >= target_roas and aset_roas < target_roas:
            is_hidden_winner = True
            hidden_winners.append(
                {
                    "ad_name": row["ad_name"],
                    "ad_set": row["ad_set"],
                    "creative_roas": roas,
                    "adset_roas": aset_roas,
                    "purchases": purch,
                    "note": f"'{row['ad_name']}' is winning at {roas:.2f}x ROAS inside a weaker ad set ({aset_roas:.2f}x). Kill the losers in this ad set instead of shutting down the whole ad set!",
                }
            )

        row["action"] = action
        row["badge"] = badge
        row["reason"] = reason
        row["recommended_budget"] = recommended_budget
        row["is_hidden_winner"] = is_hidden_winner

    total_spend = round(sum(r["spend"] for r in parsed_rows), 2)
    total_revenue = round(sum(r["revenue"] for r in parsed_rows), 2)
    total_purchases = sum(r["purchases"] for r in parsed_rows)
    blended_roas = round(total_revenue / total_spend, 2) if total_spend > 0 else 0.0
    blended_cpa = round(total_spend / total_purchases, 2) if total_purchases > 0 else None

    return {
        "summary": {
            "total_creatives": len(parsed_rows),
            "total_adsets": len(adset_summary),
            "total_spend": total_spend,
            "total_revenue": total_revenue,
            "total_purchases": total_purchases,
            "blended_roas": blended_roas,
            "blended_cpa": blended_cpa,
            "kill_count": kill_count,
            "scale_count": scale_count,
            "hold_count": hold_count,
            "warning_count": len(guardrail_warnings),
            "wasted_zero_sale_spend": round(wasted_spend, 2),
            "breakeven_roas": breakeven_roas,
            "target_roas": target_roas,
            "kill_spend_threshold": kill_spend_threshold,
            "hidden_winners": hidden_winners,
            "guardrail_warnings": guardrail_warnings,
            "adset_summary": adset_summary,
        },
        "rows": parsed_rows,
    }
