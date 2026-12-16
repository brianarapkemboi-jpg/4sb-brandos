"""90-Day Trending Evergreen Radar v2: Ad Graveyard, Auto-Discovery, Country Gaps, Confidence & Hard Stops."""

from __future__ import annotations

import csv
import io
import json
import os
import re
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any

from config import (
    DEFAULT_META_API_VERSION,
    DEFAULT_REFERENCE_KEYWORD,
    DEFAULT_SCORING_WEIGHTS,
    get_meta_ads_archive_url,
)
from services.compliance_engine import evaluate_eu_compliance
from services.pricing_engine import evaluate_product_economics
from services.trends_engine import MARKET_PROFILES, validate_five_year_demand

CORE_EU_MARKETS = ["DE", "GB", "FR", "NL", "ES", "IT", "SE", "PL"]

_TREND_CACHE: dict[tuple[str, str, str], tuple[float, dict[str, Any]]] = {}
_CACHE_TTL_SECONDS = 900.0


def _get_cached_trend(
    keyword: str,
    geo: str,
    reference_keyword: str = DEFAULT_REFERENCE_KEYWORD,
) -> dict[str, Any]:
    key = (keyword.strip().lower(), geo.upper(), reference_keyword.strip().lower())
    now = time.time()
    cached = _TREND_CACHE.get(key)
    if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
        return cached[1]
    res = validate_five_year_demand(keyword, geo, reference_keyword=reference_keyword)
    _TREND_CACHE[key] = (now, res)
    return res


def compute_90d_momentum(series: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute last-90-day momentum vs prior 90 days AND strictly vs same 3 calendar months last year."""
    values = [float(p.get("value", 0)) for p in series if p.get("value") is not None]
    if len(values) < 6:
        return {
            "recent_3m_avg": round(statistics.mean(values), 1) if values else 0.0,
            "prior_3m_avg": 0.0,
            "momentum_90d_pct": 0.0,
            "yoy_90d_pct": 0.0,
            "sparkline_12m": values[-12:],
            "sparkline_labels": [str(p.get("date", "")) for p in series[-12:]],
        }

    recent_3 = values[-3:]
    prior_3 = values[-6:-3]
    recent_avg = statistics.mean(recent_3)
    prior_avg = statistics.mean(prior_3) or 1.0
    momentum_90d_pct = round(((recent_avg - prior_avg) / prior_avg) * 100.0, 1)

    if len(values) >= 15:
        same_3_last_year = values[-15:-12]
        ly_avg = statistics.mean(same_3_last_year) or 1.0
        yoy_90d_pct = round(((recent_avg - ly_avg) / ly_avg) * 100.0, 1)
    else:
        yoy_90d_pct = momentum_90d_pct

    return {
        "recent_3m_avg": round(recent_avg, 1),
        "prior_3m_avg": round(prior_avg, 1),
        "momentum_90d_pct": momentum_90d_pct,
        "yoy_90d_pct": yoy_90d_pct,
        "sparkline_12m": values[-12:],
        "sparkline_labels": [str(p.get("date", "")) for p in series[-12:]],
    }


def _score_momentum_0_100(yoy_90d_pct: float, momentum_90d_pct: float, is_winter_peaking: bool) -> float:
    """Item 8: Weight same-period-last-year heavily (especially on winter-peaking items) so Q4 surges aren't mistaken for evergreen growth."""
    if is_winter_peaking:
        # Ignore QoQ winter spike; judge strictly against exact same months last year
        effective = yoy_90d_pct
    else:
        effective = yoy_90d_pct * 0.70 + momentum_90d_pct * 0.30
    score = 56.0 + effective * 0.90
    return round(max(10.0, min(100.0, score)), 1)


def compute_confidence_grade(
    trend_months: int,
    ads_count: int = 0,
    countries_count: int = 1,
    has_graveyard_data: bool = False,
    anchor_comparable: bool = False,
    is_live_meta_api: bool = False,
) -> dict[str, Any]:
    """Item 6: Explicit Confidence Grade ('High', 'Medium', 'Low') so thin data never masquerades as certainty."""
    pts = 0
    reasons: list[str] = []

    if trend_months >= 48:
        pts += 30
    elif trend_months >= 24:
        pts += 18
        reasons.append(f"Only {trend_months}m of trend history")
    else:
        pts += 5
        reasons.append(f"Thin trend history ({trend_months}m)")

    if anchor_comparable:
        pts += 15
    else:
        reasons.append("Not anchored against fixed reference keyword")

    if ads_count >= 10:
        pts += 25
    elif ads_count >= 4:
        pts += 15
        reasons.append(f"Small ad sample ({ads_count} ads)")
    else:
        reasons.append("No or very thin Meta ad sample")

    if countries_count >= 2:
        pts += 15
    else:
        reasons.append("Single-country signal only")

    if has_graveyard_data:
        pts += 15
    else:
        reasons.append("No inactive/dead Ad Graveyard survivorship data")

    if not is_live_meta_api and ads_count > 0:
        reasons.append("Imported/sample ad data (verify against live EU Meta API)")

    if pts >= 78:
        level = "High Confidence"
    elif pts >= 48:
        level = "Medium Confidence"
    else:
        level = "Low Confidence"

    return {
        "level": level,
        "score": pts,
        "reasons": reasons[:4],
    }


def build_meta_ad_library_url(keyword: str, geo: str = "DE", include_graveyard: bool = True) -> str:
    """Item 4 & 10: Never drop 6+ month evergreen ads by filtering start_date[min]; include active+inactive for survivorship."""
    return "https://www.facebook.com/ads/library/?" + urllib.parse.urlencode(
        {
            "active_status": "all" if include_graveyard else "active",
            "ad_type": "all",
            "country": geo.upper(),
            "q": keyword.strip(),
        }
    )


def _evaluate_watchlist_candidate(
    item: dict[str, Any],
    geo: str,
    reference_keyword: str = DEFAULT_REFERENCE_KEYWORD,
) -> dict[str, Any]:
    kw = str(item["keyword"]).strip()
    est_cogs = float(item.get("est_cogs", 18.0))
    trend = _get_cached_trend(kw, geo, reference_keyword=reference_keyword)
    metrics = trend["metrics"]
    mom = compute_90d_momentum(trend.get("series", []))

    evergreen_floor = float(metrics.get("consistency_score", 0.0))
    seasonality = float(metrics.get("seasonality_index", 1.0))
    is_winter_peaking = bool(metrics.get("is_winter_peaking", False))
    peak_season = str(metrics.get("peak_season", "Unknown"))
    peak_to_trough = float(metrics.get("peak_to_trough_ratio", 1.0))
    eu_edge = float(metrics.get("eu_advantage_score", 50.0))
    mom_score = _score_momentum_0_100(mom["yoy_90d_pct"], mom["momentum_90d_pct"], is_winter_peaking)

    # Item 5, 7 & 14: Run true EU landed profit math + EU Compliance Gate right inside the Radar!
    shavaan_price = round((est_cogs + 8.0 + 20.0) * 2.0, 2)
    econ = evaluate_product_economics(
        cogs=est_cogs,
        shipping_buffer=8.0,
        marketing_expense=20.0,
        custom_selling_price=shavaan_price,
        target_geo=geo,
        non_eu_origin=True,
        product_name=kw,
        keyword=kw,
    )

    hard_stops: list[str] = list(econ["hard_stop_reasons"])
    if peak_to_trough >= 2.8:
        hard_stops.append(f"SEASONAL CLIFF HARD STOP: Peak demand is {peak_to_trough:.1f}x off-peak trough ({peak_season}).")

    hard_stop_rejected = len(hard_stops) > 0

    composite = round(evergreen_floor * 0.45 + mom_score * 0.35 + eu_edge * 0.20, 1)
    confidence = compute_confidence_grade(
        trend_months=len(trend.get("series", [])),
        ads_count=0,
        countries_count=1,
        has_graveyard_data=False,
        anchor_comparable=bool(trend.get("anchor_info", {}).get("anchor_comparable")),
        is_live_meta_api=False,
    )

    if hard_stop_rejected:
        classification = "REJECTED — HARD STOP"
    elif econ["compliance"]["risk_level"] == "high":
        classification = "HOLD — MDR / COMPLIANCE GATE"
    elif is_winter_peaking:
        classification = "Winter-Peaking Seasonal"
    elif evergreen_floor >= 72 and seasonality <= 0.25 and mom["yoy_90d_pct"] >= 6:
        classification = "Breakout Evergreen"
    elif evergreen_floor >= 70 and seasonality <= 0.25:
        classification = "Steady Evergreen Winner"
    elif seasonality > 0.36 or evergreen_floor < 52:
        classification = "Seasonal / Fad Risk"
    else:
        classification = "Rising Watchlist"

    gtrends_compare_q = f"{kw},{reference_keyword}"
    gtrends_90d = "https://trends.google.com/trends/explore?" + urllib.parse.urlencode(
        {"date": "today 3-m", "geo": geo.upper(), "q": gtrends_compare_q}
    )

    return {
        "keyword": kw,
        "category": item.get("category", "General"),
        "sub_niche": item.get("sub_niche")
        or (trend["sub_niche_angles"][0]["sub_niche"] if trend.get("sub_niche_angles") else kw.title()),
        "target_geo": geo.upper(),
        "est_cogs": est_cogs,
        "shavaan_formula_price": shavaan_price,
        "true_eu_max_cpa": econ["max_cpa"],
        "true_eu_breakeven_roas": econ["breakeven_roas"],
        "eu_vat_pct": econ["vat_rate_pct"],
        "eu_parcel_duty": econ["eu_parcel_duty"],
        "compliance_gate": econ["compliance"]["gate_status"],
        "compliance_risk": econ["compliance"]["risk_level"],
        "hard_stop_rejected": hard_stop_rejected,
        "hard_stop_reasons": hard_stops,
        "evergreen_floor_score": evergreen_floor,
        "seasonality_index": seasonality,
        "peak_season": peak_season,
        "peak_to_trough_ratio": peak_to_trough,
        "is_winter_peaking": is_winter_peaking,
        "seasonal_warning": metrics.get("seasonal_warning", ""),
        "anchor_relative_index": trend.get("anchor_info", {}).get("relative_demand_index"),
        "reference_keyword": reference_keyword,
        "momentum_90d_pct": mom["momentum_90d_pct"],
        "yoy_90d_pct": mom["yoy_90d_pct"],
        "momentum_score": mom_score,
        "eu_advantage_score": eu_edge,
        "trending_evergreen_score": composite,
        "confidence": confidence,
        "score_display": f"{composite} · {confidence['level']}",
        "classification": classification,
        "sparkline_12m": mom["sparkline_12m"],
        "sparkline_labels": mom["sparkline_labels"],
        "suggest_count": len(trend.get("google_suggest", [])),
        "top_suggests": trend.get("google_suggest", [])[:4],
        "data_source": trend.get("data_source", ""),
        "links": {
            "meta_ad_library_all": build_meta_ad_library_url(kw, geo, include_graveyard=True),
            "meta_ad_library_90d": build_meta_ad_library_url(kw, geo, include_graveyard=False),
            "google_trends_90d": gtrends_90d,
            "google_trends_5y": trend["links"]["google_trends_5y"],
        },
    }


def scan_90d_evergreen_radar(
    watchlist_items: list[dict[str, Any]],
    geo: str = "DE",
    category: str = "All",
    reference_keyword: str = DEFAULT_REFERENCE_KEYWORD,
) -> dict[str, Any]:
    """Run live zero-key 90D x 5Y anchored radar with EU profit math, seasonality alerts & compliance hard stops."""
    geo_code = geo.upper() if geo.upper() in MARKET_PROFILES else "DE"
    filtered = [
        it for it in watchlist_items if category == "All" or str(it.get("category", "")).lower() == category.lower()
    ]
    if not filtered:
        filtered = watchlist_items[:10]

    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(_evaluate_watchlist_candidate, item, geo_code, reference_keyword) for item in filtered[:12]]
        for fut in futures:
            try:
                results.append(fut.result())
            except Exception:
                continue

    # Rank non-rejected, non-seasonal winners above rejected/seasonal items
    results.sort(
        key=lambda r: (
            not r["hard_stop_rejected"],
            r["compliance_risk"] not in ("critical", "high"),
            not r["is_winter_peaking"],
            r["trending_evergreen_score"],
        ),
        reverse=True,
    )

    breakout_count = sum(1 for r in results if r["classification"] == "Breakout Evergreen")
    steady_count = sum(1 for r in results if r["classification"] == "Steady Evergreen Winner")
    seasonal_count = sum(1 for r in results if r["is_winter_peaking"] or "Seasonal" in r["classification"])
    rejected_count = sum(1 for r in results if r["hard_stop_rejected"] or r["compliance_risk"] == "high")

    return {
        "mode": "trends_90d",
        "target_geo": geo_code,
        "reference_keyword": reference_keyword,
        "market_profile": MARKET_PROFILES[geo_code],
        "category": category,
        "scanned_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": {
            "total_scanned": len(results),
            "breakout_count": breakout_count,
            "steady_count": steady_count,
            "seasonal_flagged_count": seasonal_count,
            "hard_stop_or_compliance_count": rejected_count,
            "top_pick": results[0]["keyword"] if results else "",
            "top_score": results[0]["trending_evergreen_score"] if results else 0.0,
            "top_confidence": results[0]["confidence"]["level"] if results else "Low Confidence",
        },
        "items": results,
    }


def _parse_date_utc(raw: str) -> datetime | None:
    if not raw:
        return None
    clean = str(raw).strip()[:10]
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(clean, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def _compute_ad_lifespan_days(
    start_str: str,
    stop_str: str,
    is_active: bool,
    explicit_days: Any = None,
) -> int:
    if explicit_days is not None and str(explicit_days).strip() != "":
        try:
            return max(1, int(float(str(explicit_days).strip())))
        except ValueError:
            pass
    start_dt = _parse_date_utc(start_str)
    if not start_dt:
        return 30
    end_dt = datetime.now(timezone.utc) if is_active else (_parse_date_utc(stop_str) or datetime.now(timezone.utc))
    return max(1, (end_dt - start_dt).days)


def _extract_product_from_url_or_copy(url: str, copy_text: str) -> str:
    """Item 11: Auto-discover product names from landing page slugs & ad copy without a watchlist."""
    if url:
        m = re.search(r"/(?:products|product|collections|p|shop)/([a-z0-9\-_]+)", url.lower())
        if m:
            slug = m.group(1)
            tokens = [
                t
                for t in re.split(r"[\-_]+", slug)
                if t and t not in ("pro", "kit", "set", "eu", "de", "uk", "fr", "nl", "organic", "birch", "bamboo", "best", "official")
            ]
            if len(tokens) >= 2:
                return " ".join(tokens[:3])
    # Fallback: extract recurring e-commerce noun phrases from ad copy
    clean_copy = re.sub(r"[^a-zA-Z0-9\s\-]", " ", copy_text.lower())
    known_patterns = [
        r"(magnetic nasal strips?)",
        r"(kneeling chair)",
        r"(red light (?:therapy|panel))",
        r"(acupressure mat)",
        r"(weighted blanket)",
        r"(knee brace)",
        r"(posture corrector)",
        r"(neck traction)",
        r"(compression socks)",
        r"(lumbar (?:pillow|support))",
        r"(cooling blanket)",
        r"(eyelash curler)",
        r"(ice bath)",
        r"(silk pillowcase)",
    ]
    for pat in known_patterns:
        hit = re.search(pat, clean_copy)
        if hit:
            return hit.group(1).strip()
    return ""


def _build_country_gap_matrix(opportunities: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Item 12: Spot products scaling heavily in DE/GB/NL with 0-1 advertisers in PL, IT, ES, SE, or FR."""
    gaps: list[dict[str, Any]] = []
    for opp in opportunities:
        if opp.get("hard_stop_rejected") or opp.get("proven_30d_ads", 0) == 0:
            continue
        by_country: dict[str, dict[str, Any]] = opp.get("country_breakdown", {})
        strong_markets = [
            (c, info)
            for c, info in by_country.items()
            if info["active_brands"] >= 1 and info["eu_reach"] >= 100000
        ]
        if not strong_markets:
            continue

        open_markets = [c for c in CORE_EU_MARKETS if by_country.get(c, {}).get("active_brands", 0) == 0]
        low_comp_markets = [c for c in CORE_EU_MARKETS if by_country.get(c, {}).get("active_brands", 0) == 1 and c not in [s[0] for s in strong_markets]]
        target_gaps = (open_markets + low_comp_markets)[:4]
        if not target_gaps:
            continue

        strong_markets.sort(key=lambda x: x[1]["eu_reach"], reverse=True)
        anchor_str = ", ".join(f"{c} ({info['active_brands']} brands, {round(info['eu_reach']/1000)}K reach)" for c, info in strong_markets[:3])
        gaps.append(
            {
                "keyword": opp["keyword"],
                "composite_score": opp["composite_score"],
                "confidence_level": opp["confidence"]["level"],
                "scaling_in": anchor_str,
                "open_countries": target_gaps,
                "open_links": [
                    {
                        "country": c,
                        "active_brands": by_country.get(c, {}).get("active_brands", 0),
                        "ad_library_url": build_meta_ad_library_url(opp["keyword"], c, include_graveyard=True),
                    }
                    for c in target_gaps
                ],
                "matrix": {
                    c: {
                        "active_brands": by_country.get(c, {}).get("active_brands", 0),
                        "dead_brands": by_country.get(c, {}).get("dead_brands", 0),
                        "eu_reach": by_country.get(c, {}).get("eu_reach", 0),
                    }
                    for c in CORE_EU_MARKETS
                },
            }
        )
    gaps.sort(key=lambda g: (len(g["open_countries"]), g["composite_score"]), reverse=True)
    return gaps


def _score_meta_clusters_with_trends(
    raw_ads: list[dict[str, Any]],
    default_geo: str = "DE",
    min_active_days: int = 30,
    source_label: str = "Meta EU Ad Library",
    reference_keyword: str = DEFAULT_REFERENCE_KEYWORD,
    weights: dict[str, float] | None = None,
    existing_watchlist_keywords: set[str] | None = None,
    is_live_meta_api: bool = False,
) -> dict[str, Any]:
    """Cluster ACTIVE + INACTIVE (Ad Graveyard) EU ads by product across countries, verify 4 profit signals,
    detect auto-discovered products & country gaps, and apply Confidence Grades + Hard Stops."""
    w = weights or DEFAULT_SCORING_WEIGHTS
    wl_set = {k.strip().lower() for k in (existing_watchlist_keywords or set())}

    if not raw_ads:
        return {
            "mode": "meta_cross_score",
            "source_label": source_label,
            "target_geo": default_geo.upper(),
            "reference_keyword": reference_keyword,
            "weights_used": w,
            "is_live_meta_api": is_live_meta_api,
            "scanned_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "summary": {
                "total_ads_analyzed": 0,
                "active_ads": 0,
                "graveyard_dead_ads": 0,
                "proven_30d_ads": 0,
                "veteran_180d_ads": 0,
                "scaling_brands": 0,
                "opportunities_found": 0,
                "auto_discovered_count": 0,
                "hard_stop_rejected_count": 0,
                "total_eu_reach": 0,
            },
            "country_gaps": [],
            "auto_discovered": [],
            "items": [],
        }

    # Group ads by product keyword across ALL EU countries (enabling multi-country proof #9 + Country Gaps #12!)
    groups: dict[str, list[dict[str, Any]]] = {}
    for ad in raw_ads:
        kw = str(ad.get("keyword") or "").strip().lower()
        if not kw or kw == "ecommerce product":
            kw = _extract_product_from_url_or_copy(
                str(ad.get("landing_page_url") or ""),
                str(ad.get("ad_creative_body") or ""),
            ) or "unclassified product"
        groups.setdefault(kw, []).append(ad)

    # Pick primary geo (highest active reach) per product and fetch anchored 5Y Trends concurrently
    primary_geo_map: dict[str, str] = {}
    for kw, ads in groups.items():
        reach_by_geo: dict[str, int] = {}
        for a in ads:
            g = str(a.get("country") or default_geo).upper()[:2]
            if g not in MARKET_PROFILES:
                g = default_geo.upper()
            reach_by_geo[g] = reach_by_geo.get(g, 0) + int(a.get("eu_total_reach") or 0) + (1000 if a.get("is_active", True) else 0)
        primary_geo_map[kw] = max(reach_by_geo, key=reach_by_geo.get) if reach_by_geo else default_geo.upper()

    trend_map: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = {
            kw: pool.submit(_get_cached_trend, kw, primary_geo_map[kw], reference_keyword)
            for kw in groups
        }
        for kw, fut in futs.items():
            try:
                trend_map[kw] = fut.result()
            except Exception:
                trend_map[kw] = {
                    "metrics": {
                        "consistency_score": 55.0,
                        "seasonality_index": 0.22,
                        "eu_advantage_score": 80.0,
                        "is_winter_peaking": False,
                        "peak_season": "Unknown",
                        "peak_to_trough_ratio": 1.2,
                    },
                    "series": [],
                    "anchor_info": {"anchor_comparable": False, "relative_demand_index": None},
                    "links": {"google_trends_5y": ""},
                }

    opportunities: list[dict[str, Any]] = []
    auto_discovered_list: list[dict[str, Any]] = []
    total_active_ads = 0
    total_dead_ads = 0
    total_proven_ads = 0
    total_veteran_180d = 0
    total_scaling_brands = 0
    total_eu_reach_all = 0
    total_hard_stops = 0

    for kw, ads in groups.items():
        geo = primary_geo_map[kw]
        trend = trend_map[kw]
        metrics = trend["metrics"]
        mom = compute_90d_momentum(trend.get("series", []))

        by_brand: dict[str, list[dict[str, Any]]] = {}
        country_breakdown: dict[str, dict[str, Any]] = {}

        for ad in ads:
            brand = str(ad.get("page_name") or "Unknown Advertiser").strip()
            by_brand.setdefault(brand, []).append(ad)
            c = str(ad.get("country") or geo).upper()[:2]
            cb = country_breakdown.setdefault(c, {"active_brands_set": set(), "dead_brands_set": set(), "eu_reach": 0})
            if ad.get("is_active", True):
                cb["active_brands_set"].add(brand)
                cb["eu_reach"] += int(ad.get("eu_total_reach") or 0)
            else:
                cb["dead_brands_set"].add(brand)

        # Normalize country breakdown sets -> counts
        clean_country_breakdown: dict[str, dict[str, Any]] = {}
        for c, cb in country_breakdown.items():
            dead_only = cb["dead_brands_set"] - cb["active_brands_set"]
            clean_country_breakdown[c] = {
                "active_brands": len(cb["active_brands_set"]),
                "dead_brands": len(dead_only),
                "eu_reach": cb["eu_reach"],
            }

        brand_cards: list[dict[str, Any]] = []
        kw_active_ads = 0
        kw_dead_ads = 0
        kw_proven_ads = 0
        kw_veteran_180d = 0
        kw_reach = 0
        kw_max_days = 0
        kw_scaling_brands = 0
        brands_alive = 0
        brands_quit = 0
        dead_lifespans: list[int] = []
        any_fresh_creative = False
        active_countries_set: set[str] = set()

        for brand, b_ads in by_brand.items():
            active_list = [a for a in b_ads if a.get("is_active", True)]
            dead_list = [a for a in b_ads if not a.get("is_active", True)]
            kw_active_ads += len(active_list)
            kw_dead_ads += len(dead_list)

            if active_list:
                brands_alive += 1
            else:
                brands_quit += 1
                dead_lifespans.extend([int(a["active_days"]) for a in dead_list])

            active_days_list = [int(a["active_days"]) for a in active_list]
            max_days = max(active_days_list) if active_days_list else max(int(a["active_days"]) for a in b_ads)
            proven_cnt = sum(1 for d in active_days_list if d >= min_active_days)
            vet_180_cnt = sum(1 for d in active_days_list if d >= 180)
            fresh_creatives_30d = sum(1 for d in active_days_list if d <= 30)
            brand_countries = sorted({str(a.get("country") or geo).upper()[:2] for a in active_list})
            for bc in brand_countries:
                active_countries_set.add(bc)

            reach = sum(int(a.get("eu_total_reach") or 0) for a in active_list)

            # Item 9: Longevity != Profit! Require longevity + (fresh creative launches OR multi-country OR strong reach)
            has_fresh = fresh_creatives_30d >= 1 and proven_cnt >= 1
            if has_fresh:
                any_fresh_creative = True
            has_multi_geo = len(brand_countries) >= 2
            has_reach = reach >= 100000
            profit_signals_met = sum([proven_cnt >= 1, has_fresh, has_reach, has_multi_geo])
            is_scaling = bool(active_list) and proven_cnt >= 1 and profit_signals_met >= 2
            is_stale_unproven = bool(active_list) and proven_cnt >= 1 and not has_fresh and not has_multi_geo and not has_reach

            if is_scaling:
                kw_scaling_brands += 1

            kw_proven_ads += proven_cnt
            kw_veteran_180d += vet_180_cnt
            kw_reach += reach
            if active_list:
                kw_max_days = max(kw_max_days, max_days)

            sample_ad = sorted(
                active_list or b_ads,
                key=lambda x: (int(x["active_days"]), int(x.get("eu_total_reach") or 0)),
                reverse=True,
            )[0]
            brand_cards.append(
                {
                    "page_name": brand,
                    "status": "ACTIVE" if active_list else "QUIT (GRAVEYARD)",
                    "active_ads": len(active_list),
                    "dead_ads": len(dead_list),
                    "proven_30d_ads": proven_cnt,
                    "veteran_180d_ads": vet_180_cnt,
                    "fresh_creatives_30d": fresh_creatives_30d,
                    "countries": brand_countries,
                    "longest_active_days": max_days,
                    "eu_total_reach": reach,
                    "profit_signals_met": profit_signals_met,
                    "is_scaling": is_scaling,
                    "is_stale_unproven": is_stale_unproven,
                    "landing_page_url": str(sample_ad.get("landing_page_url") or ""),
                    "sample_copy": str(sample_ad.get("ad_creative_body") or "")[:240],
                    "ad_snapshot_url": str(sample_ad.get("ad_snapshot_url") or build_meta_ad_library_url(kw, geo)),
                }
            )

        brand_cards.sort(key=lambda b: (b["status"] == "ACTIVE", b["is_scaling"], b["eu_total_reach"]), reverse=True)

        total_active_ads += kw_active_ads
        total_dead_ads += kw_dead_ads
        total_proven_ads += kw_proven_ads
        total_veteran_180d += kw_veteran_180d
        total_scaling_brands += kw_scaling_brands
        total_eu_reach_all += kw_reach

        # Item 10: Ad Graveyard Survivorship Metrics
        brands_tried = brands_alive + brands_quit
        survival_rate_pct = round((brands_alive / brands_tried) * 100.0, 1) if brands_tried > 0 else 0.0
        avg_dead_lifespan = round(statistics.mean(dead_lifespans), 1) if dead_lifespans else 0.0
        graveyard_warning = brands_tried >= 3 and survival_rate_pct < 40.0
        graveyard_summary = (
            f"{brands_tried} brands tried → {brands_quit} quit ({survival_rate_pct:.0f}% survival"
            + (f" · avg dead lifespan {avg_dead_lifespan:.0f}d)" if avg_dead_lifespan > 0 else ")")
        )

        # Item 9: 4-Signal Meta Profit Proof Score (0-100)
        longevity_pts = min(30.0, (kw_max_days / 180.0) * 30.0)  # Rewards 6+ month evergreen veterans!
        refresh_pts = 25.0 if any_fresh_creative else 5.0
        reach_pts = min(25.0, (kw_reach / 400000.0) * 25.0) if kw_reach > 0 else 4.0
        multi_country_pts = min(20.0, len(active_countries_set) * 7.0)
        meta_signal_score = round(longevity_pts + refresh_pts + reach_pts + multi_country_pts, 1)

        # Survivorship Score (0-100)
        if brands_quit > 0:
            survivorship_score = round(min(100.0, survival_rate_pct * 1.05), 1)
        else:
            survivorship_score = 72.0  # No dead ads observed yet -> neutral-positive (confidence notes missing graveyard)

        evergreen_floor = float(metrics.get("consistency_score", 55.0))
        seasonality = float(metrics.get("seasonality_index", 0.22))
        is_winter_peaking = bool(metrics.get("is_winter_peaking", False))
        peak_season = str(metrics.get("peak_season", "Unknown"))
        mom_score = _score_momentum_0_100(mom["yoy_90d_pct"], mom["momentum_90d_pct"], is_winter_peaking)

        # Weighted score using calibratable weights (Item 16!)
        w_meta = float(w.get("meta_signal", 0.35))
        w_ever = float(w.get("evergreen_floor", 0.30))
        w_mom = float(w.get("momentum_90d", 0.15))
        w_surv = float(w.get("survivorship", 0.20))
        w_sum = max(0.01, w_meta + w_ever + w_mom + w_surv)
        composite = round(
            (meta_signal_score * w_meta + evergreen_floor * w_ever + mom_score * w_mom + survivorship_score * w_surv)
            / w_sum,
            1,
        )

        # Item 5, 7 & 14: True EU Margin + EU Compliance Gate + Hard Stops
        est_cogs = 22.0 if "blanket" in kw or "light" in kw or "chair" in kw else 16.0
        est_retail = round((est_cogs + 8.0 + 20.0) * 2.0, 2)
        active_ads_for_claims = [a for a in ads if a.get("is_active", True)] or ads
        all_copy = " ".join(str(a.get("ad_creative_body") or "") for a in active_ads_for_claims[:5])
        econ = evaluate_product_economics(
            cogs=est_cogs,
            shipping_buffer=8.0,
            marketing_expense=20.0,
            custom_selling_price=est_retail,
            target_geo=geo,
            non_eu_origin=True,
            product_name=kw,
            keyword=kw,
            ad_claims=all_copy,
        )

        hard_stops: list[str] = list(econ["hard_stop_reasons"])
        if brands_tried >= 4 and survival_rate_pct < 30.0:
            hard_stops.append(
                f"GRAVEYARD HARD STOP: {brands_tried} brands tried '{kw}' and {brands_quit} quit ({survival_rate_pct:.0f}% survival). High advertiser mortality."
            )
        hard_stop_rejected = len(hard_stops) > 0
        if hard_stop_rejected:
            total_hard_stops += 1

        # Item 6: Confidence Grade
        confidence = compute_confidence_grade(
            trend_months=len(trend.get("series", [])),
            ads_count=len(ads),
            countries_count=len(active_countries_set) or 1,
            has_graveyard_data=(kw_dead_ads > 0 or is_live_meta_api),
            anchor_comparable=bool(trend.get("anchor_info", {}).get("anchor_comparable")),
            is_live_meta_api=is_live_meta_api,
        )

        # Saturation & Verdict
        if kw_proven_ads == 0:
            saturation_verdict = "Unproven (<30d Only)"
        elif 1 <= brands_alive <= 8:
            saturation_verdict = f"Sweet Spot ({brands_alive} Alive / {brands_quit} Quit)"
        else:
            saturation_verdict = f"High Competition ({brands_alive} Alive)"

        if hard_stop_rejected:
            verdict = "REJECTED — HARD STOP"
        elif econ["compliance"]["risk_level"] == "high":
            verdict = "HOLD — EU MDR COMPLIANCE GATE"
        elif kw_proven_ads == 0:
            verdict = "Unproven Test — Wait 30d"
        elif kw_scaling_brands == 0:
            verdict = "Stale Longevity — No Fresh Proof"
        elif is_winter_peaking:
            verdict = "Winter-Peaking Seasonal"
        elif composite >= 74 and evergreen_floor >= 65:
            verdict = "Prime Evergreen Winner"
        elif composite >= 60:
            verdict = "Validated Contender"
        else:
            verdict = "Watch / Verify Margins"

        is_new_discovery = bool(wl_set) and (kw not in wl_set)
        opp_obj = {
            "keyword": kw,
            "target_geo": geo,
            "is_new_discovery": is_new_discovery,
            "verdict": verdict,
            "hard_stop_rejected": hard_stop_rejected,
            "hard_stop_reasons": hard_stops,
            "compliance": econ["compliance"],
            "eu_economics": {
                "selling_price": econ["selling_price"],
                "vat_rate_pct": econ["vat_rate_pct"],
                "eu_parcel_duty": econ["eu_parcel_duty"],
                "contribution_before_ads_and_returns": econ["contribution_before_ads_and_returns"],
                "max_cpa": econ["max_cpa"],
                "breakeven_roas": econ["breakeven_roas"],
                "currency_symbol": econ["currency_symbol"],
            },
            "saturation_verdict": saturation_verdict,
            "composite_score": composite,
            "confidence": confidence,
            "score_display": f"{composite} · {confidence['level']}",
            "meta_signal_score": meta_signal_score,
            "evergreen_floor_score": evergreen_floor,
            "survivorship_score": survivorship_score,
            "seasonality_index": seasonality,
            "peak_season": peak_season,
            "is_winter_peaking": is_winter_peaking,
            "seasonal_warning": metrics.get("seasonal_warning", ""),
            "momentum_90d_pct": mom["momentum_90d_pct"],
            "yoy_90d_pct": mom["yoy_90d_pct"],
            "total_active_ads": kw_active_ads,
            "graveyard_dead_ads": kw_dead_ads,
            "proven_30d_ads": kw_proven_ads,
            "veteran_180d_ads": kw_veteran_180d,
            "longest_active_days": kw_max_days,
            "scaling_brands_count": kw_scaling_brands,
            "has_fresh_creatives": any_fresh_creative,
            "active_countries": sorted(active_countries_set),
            "country_breakdown": clean_country_breakdown,
            "graveyard": {
                "brands_tried": brands_tried,
                "brands_alive": brands_alive,
                "brands_quit": brands_quit,
                "survival_rate_pct": survival_rate_pct,
                "avg_dead_lifespan_days": avg_dead_lifespan,
                "warning": graveyard_warning,
                "summary": graveyard_summary,
            },
            "total_eu_reach": kw_reach,
            "sparkline_12m": mom["sparkline_12m"],
            "top_brand": brand_cards[0],
            "brands": brand_cards,
            "links": {
                "meta_ad_library_all": build_meta_ad_library_url(kw, geo, include_graveyard=True),
                "meta_ad_library_90d": build_meta_ad_library_url(kw, geo, include_graveyard=False),
                "google_trends_5y": trend["links"].get("google_trends_5y", ""),
            },
        }
        opportunities.append(opp_obj)
        if is_new_discovery and not hard_stop_rejected:
            auto_discovered_list.append(
                {
                    "keyword": kw,
                    "target_geo": geo,
                    "composite_score": composite,
                    "confidence_level": confidence["level"],
                    "verdict": verdict,
                    "scaling_brands_count": kw_scaling_brands,
                    "longest_active_days": kw_max_days,
                    "total_eu_reach": kw_reach,
                    "top_landing_page": brand_cards[0]["landing_page_url"],
                }
            )

    # Sort clean winners first, compliance holds/seasonal next, hard-stop rejections at the bottom
    opportunities.sort(
        key=lambda o: (
            not o["hard_stop_rejected"],
            o["compliance"]["risk_level"] not in ("critical", "high"),
            o["proven_30d_ads"] > 0,
            o["composite_score"],
        ),
        reverse=True,
    )

    country_gaps = _build_country_gap_matrix(opportunities)

    return {
        "mode": "meta_cross_score",
        "source_label": source_label,
        "target_geo": default_geo.upper(),
        "reference_keyword": reference_keyword,
        "weights_used": w,
        "is_live_meta_api": is_live_meta_api,
        "scanned_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": {
            "total_ads_analyzed": len(raw_ads),
            "active_ads": total_active_ads,
            "graveyard_dead_ads": total_dead_ads,
            "proven_30d_ads": total_proven_ads,
            "veteran_180d_ads": total_veteran_180d,
            "scaling_brands": total_scaling_brands,
            "opportunities_found": len(opportunities),
            "auto_discovered_count": len(auto_discovered_list),
            "hard_stop_rejected_count": total_hard_stops,
            "country_gaps_count": len(country_gaps),
            "total_eu_reach": total_eu_reach_all,
        },
        "country_gaps": country_gaps,
        "auto_discovered": auto_discovered_list,
        "items": opportunities,
    }


def scan_meta_eu_ad_library(
    keyword: str,
    geo: str = "DE",
    access_token: str = "",
    min_active_days: int = 30,
    limit: int = 60,
    api_version: str = DEFAULT_META_API_VERSION,
    include_graveyard: bool = True,
    reference_keyword: str = DEFAULT_REFERENCE_KEYWORD,
    weights: dict[str, float] | None = None,
    existing_watchlist_keywords: set[str] | None = None,
) -> dict[str, Any]:
    """Items 1, 2, 4, 10: Query official Meta Ad Library Graph API (configurable v27.0+) for ACTIVE + INACTIVE EU DSA ads."""
    token = (access_token or os.environ.get("META_AD_LIBRARY_TOKEN", "")).strip()
    geo_code = geo.upper() if geo.upper() in MARKET_PROFILES else "DE"

    if not token:
        raise ValueError(
            "No Meta Ad Library API token configured. Save META_AD_LIBRARY_TOKEN or paste a free Meta Developer token, "
            "or use the CSV/JSON Importer or Sample EU Ads Audit below."
        )

    endpoint = get_meta_ads_archive_url(api_version)
    params = urllib.parse.urlencode(
        {
            "access_token": token,
            "ad_type": "ALL",
            "ad_active_status": "ALL" if include_graveyard else "ACTIVE",
            "ad_reached_countries": json.dumps([geo_code]),
            "search_terms": keyword.strip(),
            "limit": max(10, min(100, limit)),
            "fields": "id,page_name,ad_delivery_start_time,ad_delivery_stop_time,ad_creative_bodies,ad_creative_link_captions,ad_snapshot_url,eu_total_reach,publisher_platforms",
        }
    )
    url = f"{endpoint}?{params}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Ecom4SBBrandOS/2.0"})
        with urllib.request.urlopen(req, timeout=14) as resp:
            payload = json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        try:
            err_msg = json.loads(body).get("error", {}).get("message", body[:220])
        except Exception:
            err_msg = body[:220]
        raise ValueError(f"Meta Graph API ({api_version}) rejected request (HTTP {exc.code}): {err_msg}") from exc
    except Exception as exc:
        raise ValueError(f"Could not connect to Meta Graph API ({api_version}): {exc}") from exc

    raw_ads: list[dict[str, Any]] = []
    for ad in payload.get("data", []):
        bodies = ad.get("ad_creative_bodies") or []
        body_text = str(bodies[0]) if isinstance(bodies, list) and bodies else ""
        captions = ad.get("ad_creative_link_captions") or []
        landing_hint = str(captions[0]) if isinstance(captions, list) and captions else ""
        start_time = str(ad.get("ad_delivery_start_time") or "")
        stop_time = str(ad.get("ad_delivery_stop_time") or "")
        is_active = not bool(stop_time.strip())
        discovered_kw = _extract_product_from_url_or_copy(landing_hint, body_text) if keyword.strip().lower() in ("free shipping", "60-day", "30-tage", "livraison") else keyword.strip()

        raw_ads.append(
            {
                "page_name": str(ad.get("page_name") or "Unknown Brand"),
                "keyword": discovered_kw or keyword.strip(),
                "country": geo_code,
                "ad_delivery_start_time": start_time,
                "ad_delivery_stop_time": stop_time,
                "is_active": is_active,
                "active_days": _compute_ad_lifespan_days(start_time, stop_time, is_active),
                "eu_total_reach": int(ad.get("eu_total_reach") or 0),
                "ad_creative_body": body_text,
                "landing_page_url": landing_hint,
                "ad_snapshot_url": str(ad.get("ad_snapshot_url") or build_meta_ad_library_url(keyword, geo_code)),
            }
        )

    return _score_meta_clusters_with_trends(
        raw_ads,
        default_geo=geo_code,
        min_active_days=min_active_days,
        source_label=f"LIVE Meta EU Ad Library API {api_version} ({geo_code} · '{keyword.strip()}')",
        reference_keyword=reference_keyword,
        weights=weights,
        existing_watchlist_keywords=existing_watchlist_keywords,
        is_live_meta_api=True,
    )


def analyze_ad_library_export(
    content_text: str,
    filename: str = "meta_ads_export.csv",
    default_geo: str = "DE",
    min_active_days: int = 30,
    reference_keyword: str = DEFAULT_REFERENCE_KEYWORD,
    weights: dict[str, float] | None = None,
    existing_watchlist_keywords: set[str] | None = None,
) -> dict[str, Any]:
    """Parse Meta Ad Library / Ad-Spy CSV or JSON (ACTIVE + INACTIVE Graveyard) and run full v2 cross-scoring."""
    cleaned = content_text.lstrip("\ufeff").strip()
    if not cleaned:
        raise ValueError("Uploaded ad export file is empty.")

    raw_ads: list[dict[str, Any]] = []

    if filename.lower().endswith(".json") or cleaned.startswith("{") or cleaned.startswith("["):
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON file: {exc}") from exc
        records = parsed.get("data", parsed.get("ads", [])) if isinstance(parsed, dict) else parsed
        if not isinstance(records, list):
            raise ValueError("JSON must contain an array of ad objects (or a 'data' array from Meta Graph API).")
        for rec in records:
            if not isinstance(rec, dict):
                continue
            bodies = rec.get("ad_creative_bodies") or rec.get("ad_creative_body") or rec.get("copy") or ""
            body_text = str(bodies[0]) if isinstance(bodies, list) and bodies else str(bodies)
            start_t = str(rec.get("ad_delivery_start_time") or rec.get("start_date") or "")
            stop_t = str(rec.get("ad_delivery_stop_time") or rec.get("stop_date") or "")
            status_raw = str(rec.get("ad_active_status") or rec.get("status") or "").upper()
            is_active = (status_raw != "INACTIVE") and (not bool(stop_t.strip()))
            landing = str(rec.get("landing_page_url") or rec.get("landing_url") or "")
            kw_raw = str(rec.get("keyword") or rec.get("product") or rec.get("niche") or "")
            raw_ads.append(
                {
                    "page_name": str(rec.get("page_name") or rec.get("brand") or rec.get("advertiser") or "Unknown Brand"),
                    "keyword": kw_raw,
                    "country": str(rec.get("country") or rec.get("geo") or default_geo).upper()[:2],
                    "ad_delivery_start_time": start_t,
                    "ad_delivery_stop_time": stop_t,
                    "is_active": is_active,
                    "active_days": _compute_ad_lifespan_days(start_t, stop_t, is_active, rec.get("active_days")),
                    "eu_total_reach": int(float(rec.get("eu_total_reach") or rec.get("reach") or 0)),
                    "ad_creative_body": body_text,
                    "landing_page_url": landing,
                    "ad_snapshot_url": str(rec.get("ad_snapshot_url") or rec.get("url") or ""),
                }
            )
    else:
        reader = csv.DictReader(io.StringIO(cleaned))
        if not reader.fieldnames:
            raise ValueError("CSV must contain headers (e.g., page_name, keyword, country, ad_delivery_start_time, eu_total_reach).")
        for row in reader:
            lm = {str(k).strip().lower(): str(v or "").strip() for k, v in row.items() if k is not None}
            page_name = lm.get("page_name") or lm.get("brand") or lm.get("advertiser") or lm.get("page") or ""
            keyword = lm.get("keyword") or lm.get("product") or lm.get("niche") or lm.get("search_term") or ""
            landing = lm.get("landing_page_url") or lm.get("landing_url") or lm.get("website") or ""
            if not page_name and not keyword and not landing:
                continue
            country = (lm.get("country") or lm.get("geo") or default_geo).upper()[:2]
            start_t = lm.get("ad_delivery_start_time") or lm.get("start_date") or lm.get("started") or ""
            stop_t = lm.get("ad_delivery_stop_time") or lm.get("stop_date") or lm.get("ended") or ""
            status_raw = (lm.get("ad_active_status") or lm.get("status") or "ACTIVE").upper()
            is_active = (status_raw != "INACTIVE") and (not bool(stop_t.strip()))
            reach_str = (lm.get("eu_total_reach") or lm.get("reach") or lm.get("impressions") or "0").replace(",", "")
            try:
                reach_val = int(float(reach_str))
            except ValueError:
                reach_val = 0
            raw_ads.append(
                {
                    "page_name": page_name or "Unknown Brand",
                    "keyword": keyword,
                    "country": country,
                    "ad_delivery_start_time": start_t,
                    "ad_delivery_stop_time": stop_t,
                    "is_active": is_active,
                    "active_days": _compute_ad_lifespan_days(start_t, stop_t, is_active, lm.get("active_days")),
                    "eu_total_reach": reach_val,
                    "ad_creative_body": lm.get("ad_creative_body") or lm.get("copy") or lm.get("ad_copy") or "",
                    "landing_page_url": landing,
                    "ad_snapshot_url": lm.get("ad_snapshot_url") or lm.get("ad_library_url") or lm.get("url") or "",
                }
            )

    if not raw_ads:
        raise ValueError("No valid ad rows found in the uploaded file.")

    return _score_meta_clusters_with_trends(
        raw_ads,
        default_geo=default_geo,
        min_active_days=min_active_days,
        source_label=f"Ad Library Export ({filename})",
        reference_keyword=reference_keyword,
        weights=weights,
        existing_watchlist_keywords=existing_watchlist_keywords,
        is_live_meta_api=False,
    )


def has_meta_token_configured() -> bool:
    return bool(os.environ.get("META_AD_LIBRARY_TOKEN", "").strip())
