"""Live 5-Year Demand Validator with Fixed Reference Anchor, Same-Period Seasonality & 6-Month Time Machine."""

from __future__ import annotations

import calendar
import csv
import io
import json
import statistics
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any

from config import DEFAULT_REFERENCE_KEYWORD, GOOGLE_TRENDS_API_STATUS

USER_AGENT = "Ecom4SBBrandOS/2.0 (+https://localhost/ecom-4sb-system)"

MARKET_PROFILES: dict[str, dict[str, Any]] = {
    "GB": {
        "name": "United Kingdom",
        "region": "Europe",
        "wiki_lang": "en",
        "hl": "en",
        "cpm_advantage": 86,
        "competition_label": "Moderate (Strong English EU Test Market)",
        "currency": "GBP",
    },
    "DE": {
        "name": "Germany",
        "region": "Europe",
        "wiki_lang": "de",
        "hl": "de",
        "cpm_advantage": 91,
        "competition_label": "Lower Competition · High Purchasing Power",
        "currency": "EUR",
    },
    "FR": {
        "name": "France",
        "region": "Europe",
        "wiki_lang": "fr",
        "hl": "fr",
        "cpm_advantage": 89,
        "competition_label": "Lower Competition · Brand-Responsive",
        "currency": "EUR",
    },
    "NL": {
        "name": "Netherlands",
        "region": "Europe",
        "wiki_lang": "nl",
        "hl": "nl",
        "cpm_advantage": 90,
        "competition_label": "Lower Competition · High English Fluency",
        "currency": "EUR",
    },
    "ES": {
        "name": "Spain",
        "region": "Europe",
        "wiki_lang": "es",
        "hl": "es",
        "cpm_advantage": 92,
        "competition_label": "Low Meta CPM · Under-Targeted",
        "currency": "EUR",
    },
    "IT": {
        "name": "Italy",
        "region": "Europe",
        "wiki_lang": "it",
        "hl": "it",
        "cpm_advantage": 91,
        "competition_label": "Low Meta CPM · Strong Lifestyle Demand",
        "currency": "EUR",
    },
    "SE": {
        "name": "Sweden",
        "region": "Europe",
        "wiki_lang": "sv",
        "hl": "sv",
        "cpm_advantage": 88,
        "competition_label": "High AOV · Low Dropshipper Saturation",
        "currency": "SEK",
    },
    "PL": {
        "name": "Poland",
        "region": "Europe",
        "wiki_lang": "pl",
        "hl": "pl",
        "cpm_advantage": 93,
        "competition_label": "Very Low CPM · Fast-Growing Ecom",
        "currency": "PLN",
    },
    "US": {
        "name": "United States",
        "region": "North America",
        "wiki_lang": "en",
        "hl": "en",
        "cpm_advantage": 42,
        "competition_label": "Very High Competition (Supply Handlers recommends EU first)",
        "currency": "USD",
    },
}

_WIKI_SERIES_CACHE: dict[tuple[str, str], tuple[float, tuple[list[dict[str, Any]], str, str]]] = {}
_CACHE_TTL = 1800.0


def _http_get_bytes(url: str, timeout: int = 8) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, application/xml, text/xml, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch_google_suggest(keyword: str, geo: str = "GB") -> list[str]:
    """Fetch live Google Search autocomplete suggestions localized to target country."""
    profile = MARKET_PROFILES.get(geo.upper(), MARKET_PROFILES["GB"])
    params = urllib.parse.urlencode(
        {
            "client": "firefox",
            "gl": geo.lower(),
            "hl": profile["hl"],
            "q": keyword,
        }
    )
    url = f"https://suggestqueries.google.com/complete/search?{params}"
    try:
        raw = _http_get_bytes(url, timeout=6).decode("utf-8", "replace")
        parsed = json.loads(raw)
        if isinstance(parsed, list) and len(parsed) >= 2 and isinstance(parsed[1], list):
            return [str(item) for item in parsed[1][:12]]
    except Exception:
        return []
    return []


def _resolve_wikipedia_article(keyword: str, lang: str) -> str | None:
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "list": "search",
            "srsearch": keyword,
            "srlimit": 3,
            "format": "json",
        }
    )
    url = f"https://{lang}.wikipedia.org/w/api.php?{params}"
    try:
        data = json.loads(_http_get_bytes(url, timeout=7).decode("utf-8", "replace"))
        hits = data.get("query", {}).get("search", [])
        if hits:
            return str(hits[0]["title"])
    except Exception:
        return None
    return None


def _fetch_wikimedia_5y_series(keyword: str, geo: str) -> tuple[list[dict[str, Any]], str, str]:
    """Fetch 5-year monthly interest curve from Wikimedia Pageviews REST API (cached 30m)."""
    key = (keyword.strip().lower(), geo.upper())
    now_ts = time.time()
    cached = _WIKI_SERIES_CACHE.get(key)
    if cached and (now_ts - cached[0]) < _CACHE_TTL:
        return cached[1]

    profile = MARKET_PROFILES.get(geo.upper(), MARKET_PROFILES["GB"])
    lang = profile["wiki_lang"]

    title = _resolve_wikipedia_article(keyword, lang)
    used_lang = lang
    if not title and lang != "en":
        title = _resolve_wikipedia_article(keyword, "en")
        used_lang = "en"

    if not title:
        return [], "", ""

    now = datetime.now(timezone.utc)
    end_year = now.year if now.month > 1 else now.year - 1
    end_month = now.month - 1 if now.month > 1 else 12
    end_day = calendar.monthrange(end_year, end_month)[1]
    start_year = end_year - 5
    start_str = f"{start_year}{end_month:02d}0100"
    end_str = f"{end_year}{end_month:02d}{end_day:02d}00"

    encoded_title = urllib.parse.quote(title.replace(" ", "_"), safe="")
    url = (
        f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
        f"{used_lang}.wikipedia/all-access/user/{encoded_title}/monthly/{start_str}/{end_str}"
    )
    try:
        data = json.loads(_http_get_bytes(url, timeout=8).decode("utf-8", "replace"))
        items = data.get("items", [])
        if not items and used_lang != "en":
            en_title = _resolve_wikipedia_article(keyword, "en")
            if en_title:
                encoded_en = urllib.parse.quote(en_title.replace(" ", "_"), safe="")
                en_url = (
                    f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
                    f"en.wikipedia/all-access/user/{encoded_en}/monthly/{start_str}/{end_str}"
                )
                data = json.loads(_http_get_bytes(en_url, timeout=8).decode("utf-8", "replace"))
                items = data.get("items", [])
                title = en_title
                used_lang = "en"

        if not items:
            return [], title, used_lang

        max_views = max(int(it.get("views", 0)) for it in items) or 1
        series = []
        for it in items:
            ts = str(it.get("timestamp", ""))
            date_label = f"{ts[:4]}-{ts[4:6]}" if len(ts) >= 6 else ts
            raw_views = int(it.get("views", 0))
            normalized = round((raw_views / max_views) * 100, 1)
            series.append({"date": date_label, "value": normalized, "raw_views": raw_views})
        result = (series, title, used_lang)
        _WIKI_SERIES_CACHE[key] = (now_ts, result)
        return result
    except Exception:
        return [], title, used_lang


def compute_anchor_normalized_index(
    series: list[dict[str, Any]],
    geo: str,
    reference_keyword: str = DEFAULT_REFERENCE_KEYWORD,
) -> dict[str, Any]:
    """Item 3: Score every product against ONE fixed reference keyword so separate scans stay comparable."""
    ref_kw = (reference_keyword or DEFAULT_REFERENCE_KEYWORD).strip()
    ref_series, ref_title, _ = _fetch_wikimedia_5y_series(ref_kw, geo)
    if not series or not ref_series:
        return {
            "reference_keyword": ref_kw,
            "reference_article": ref_title,
            "relative_demand_index": None,
            "anchor_comparable": False,
        }

    ref_by_date = {str(p["date"]): float(p.get("raw_views") or p.get("value") or 0) for p in ref_series}
    ratios: list[float] = []
    for pt in series[-12:]:
        d = str(pt["date"])
        p_raw = float(pt.get("raw_views") or pt.get("value") or 0)
        r_raw = ref_by_date.get(d, 0.0)
        if r_raw > 0:
            ratios.append((p_raw / r_raw) * 100.0)

    if not ratios:
        return {
            "reference_keyword": ref_kw,
            "reference_article": ref_title,
            "relative_demand_index": None,
            "anchor_comparable": False,
        }

    return {
        "reference_keyword": ref_kw,
        "reference_article": ref_title,
        "relative_demand_index": round(statistics.mean(ratios), 1),
        "anchor_comparable": True,
    }


def _detect_season_profile(series: list[dict[str, Any]]) -> dict[str, Any]:
    """Item 8: Strict same-weeks/months-last-year check + winter/summer peak-to-trough detection."""
    by_month: dict[int, list[float]] = {}
    for pt in series:
        parts = str(pt.get("date", "")).split("-")
        if len(parts) >= 2 and parts[1].isdigit():
            m = int(parts[1])
            if 1 <= m <= 12:
                by_month.setdefault(m, []).append(float(pt["value"]))

    if len(by_month) < 6:
        return {
            "peak_to_trough_ratio": 1.0,
            "winter_to_summer_ratio": 1.0,
            "peak_season": "Insufficient History",
            "seasonal_warning": "",
            "is_winter_peaking": False,
            "same_period_last_year_pct": 0.0,
        }

    month_avgs = {m: statistics.mean(vals) for m, vals in by_month.items()}
    peak_m = max(month_avgs, key=month_avgs.get)
    trough_m = min(month_avgs, key=month_avgs.get)
    peak_val = month_avgs[peak_m]
    trough_val = max(1.0, month_avgs[trough_m])
    peak_to_trough = round(peak_val / trough_val, 2)

    winter_vals = [month_avgs[m] for m in (11, 12, 1, 2) if m in month_avgs]
    summer_vals = [month_avgs[m] for m in (6, 7, 8) if m in month_avgs]
    winter_avg = statistics.mean(winter_vals) if winter_vals else peak_val
    summer_avg = max(1.0, statistics.mean(summer_vals)) if summer_vals else trough_val
    winter_to_summer = round(winter_avg / summer_avg, 2)

    if peak_to_trough < 1.35:
        peak_season = "Year-Round Flat"
    elif peak_m in (11, 12, 1, 2):
        peak_season = "Winter Peak (Nov–Feb)"
    elif peak_m in (6, 7, 8):
        peak_season = "Summer Peak (Jun–Aug)"
    elif peak_m in (3, 4, 5):
        peak_season = "Spring Peak (Mar–May)"
    else:
        peak_season = "Autumn Peak (Sep–Oct)"

    is_winter_peaking = winter_to_summer >= 1.45 or (peak_m in (11, 12, 1) and peak_to_trough >= 1.6)
    seasonal_warning = ""
    if is_winter_peaking:
        seasonal_warning = (
            f"Winter Seasonality Alert: Nov–Feb averages {winter_to_summer:.2f}x summer demand "
            f"(peak/trough {peak_to_trough:.2f}x). Q4/winter lift may fade in spring — judge strictly against same months last year."
        )
    elif peak_to_trough >= 1.75:
        seasonal_warning = (
            f"Seasonal Swing Alert ({peak_season}): peak month is {peak_to_trough:.2f}x off-peak trough."
        )

    # Same-period-last-year YoY check (last 3 months vs exact same 3 calendar months 12 months earlier)
    values = [float(p["value"]) for p in series]
    if len(values) >= 15:
        recent_3 = statistics.mean(values[-3:])
        last_yr_3 = max(1.0, statistics.mean(values[-15:-12]))
        same_period_yoy = round(((recent_3 - last_yr_3) / last_yr_3) * 100.0, 1)
    else:
        same_period_yoy = 0.0

    return {
        "peak_to_trough_ratio": peak_to_trough,
        "winter_to_summer_ratio": winter_to_summer,
        "peak_season": peak_season,
        "seasonal_warning": seasonal_warning,
        "is_winter_peaking": is_winter_peaking,
        "same_period_last_year_pct": same_period_yoy,
    }


def score_five_year_series(
    series: list[dict[str, Any]],
    geo: str = "GB",
    suggest_count: int = 8,
) -> dict[str, Any]:
    """Compute 5-year evergreen consistency, strict same-period seasonality, YoY growth, and EU advantage."""
    profile = MARKET_PROFILES.get(geo.upper(), MARKET_PROFILES["GB"])
    values = [float(p["value"]) for p in series if p.get("value") is not None]

    if len(values) < 4:
        return {
            "consistency_score": 0.0,
            "seasonality_index": 1.0,
            "yoy_growth_pct": 0.0,
            "same_period_last_year_pct": 0.0,
            "peak_to_trough_ratio": 1.0,
            "winter_to_summer_ratio": 1.0,
            "peak_season": "Insufficient History",
            "is_winter_peaking": False,
            "seasonal_warning": "",
            "eu_advantage_score": round(profile["cpm_advantage"] * 0.6, 1),
            "min_floor": 0.0,
            "mean_interest": 0.0,
            "verdict": "Insufficient Data — Import Google Trends CSV",
            "guidance": [
                "Open the direct Google Trends 5-Year link (compared against fixed reference keyword) and export multiTimeline.csv.",
            ],
        }

    mean_val = statistics.mean(values)
    stdev_val = statistics.pstdev(values) if len(values) > 1 else 0.0
    cv = (stdev_val / mean_val) if mean_val > 0 else 1.0

    healthy_floor_ratio = sum(1 for v in values if v >= max(15.0, mean_val * 0.45)) / len(values)
    min_val = min(values)

    by_month: dict[str, list[float]] = {}
    for p in series:
        d = str(p.get("date", ""))
        parts = d.split("-")
        if len(parts) >= 2 and parts[1].isdigit():
            by_month.setdefault(parts[1], []).append(float(p["value"]))

    if len(by_month) >= 6:
        month_avgs = [statistics.mean(vs) for vs in by_month.values()]
        m_mean = statistics.mean(month_avgs) or 1.0
        seasonality_index = round(statistics.pstdev(month_avgs) / m_mean, 3)
    else:
        seasonality_index = round(min(1.0, cv), 3)

    season_profile = _detect_season_profile(series)

    window = min(12, max(2, len(values) // 3))
    early_avg = statistics.mean(values[:window]) or 1.0
    recent_avg = statistics.mean(values[-window:])
    yoy_growth_pct = round(((recent_avg - early_avg) / early_avg) * 100.0, 1)

    # Penalize winter-peaking / severe peak-to-trough swings so seasonal products cannot spoof evergreen scores
    seasonal_penalty = 0.0
    if season_profile["is_winter_peaking"]:
        seasonal_penalty += min(18.0, (season_profile["winter_to_summer_ratio"] - 1.3) * 18.0)
    elif season_profile["peak_to_trough_ratio"] >= 1.8:
        seasonal_penalty += min(15.0, (season_profile["peak_to_trough_ratio"] - 1.6) * 10.0)

    consistency_raw = (
        healthy_floor_ratio * 55.0
        + max(0.0, (1.0 - min(seasonality_index / 0.55, 1.0))) * 35.0
        + min(10.0, (mean_val / 100.0) * 12.0)
        - seasonal_penalty
    )
    consistency_score = round(max(0.0, min(100.0, consistency_raw)), 1)

    suggest_bonus = min(10.0, suggest_count * 1.0)
    eu_advantage_score = round(
        min(
            100.0,
            profile["cpm_advantage"] * 0.55 + consistency_score * 0.35 + suggest_bonus,
        ),
        1,
    )

    guidance: list[str] = []
    if consistency_score >= 75 and seasonality_index <= 0.22 and not season_profile["is_winter_peaking"]:
        verdict = "Strong Evergreen"
        guidance.append("Passes 5-year consistency test: steady year-round floor without severe seasonal troughs.")
    elif season_profile["is_winter_peaking"] and consistency_score >= 55:
        verdict = "Winter-Peaking Seasonal"
        guidance.append(season_profile["seasonal_warning"])
    elif consistency_score >= 58 and seasonality_index <= 0.34:
        verdict = "Promising — Moderate Seasonality"
        guidance.append("Viable candidate with moderate swings; confirm offer holds up off-peak.")
    else:
        verdict = "Seasonal / Fad Risk (Avoid)"
        guidance.append("High volatility or trough risk — avoid single-season spikes and copycat fads.")

    if geo.upper() == "US":
        guidance.append("Supply Handlers alert: US Meta CPMs are saturated. Re-check in DE, FR, NL, PL, or IT.")
    else:
        guidance.append(f"European market edge ({profile['name']}): {profile['competition_label']}.")

    if season_profile["same_period_last_year_pct"] >= 8:
        guidance.append(
            f"Same-period YoY growth is positive (+{season_profile['same_period_last_year_pct']}% vs exact same 3 months last year)."
        )
    elif season_profile["same_period_last_year_pct"] <= -10:
        guidance.append(
            f"Same-period YoY is declining ({season_profile['same_period_last_year_pct']}% vs exact same 3 months last year)."
        )

    return {
        "consistency_score": consistency_score,
        "seasonality_index": seasonality_index,
        "yoy_growth_pct": yoy_growth_pct,
        "same_period_last_year_pct": season_profile["same_period_last_year_pct"],
        "peak_to_trough_ratio": season_profile["peak_to_trough_ratio"],
        "winter_to_summer_ratio": season_profile["winter_to_summer_ratio"],
        "peak_season": season_profile["peak_season"],
        "is_winter_peaking": season_profile["is_winter_peaking"],
        "seasonal_warning": season_profile["seasonal_warning"],
        "eu_advantage_score": eu_advantage_score,
        "min_floor": round(min_val, 1),
        "mean_interest": round(mean_val, 1),
        "verdict": verdict,
        "guidance": guidance,
    }


def validate_five_year_demand(
    keyword: str,
    geo: str = "GB",
    reference_keyword: str = DEFAULT_REFERENCE_KEYWORD,
) -> dict[str, Any]:
    """Run live 5-year demand analysis normalized against one fixed reference keyword."""
    clean_kw = keyword.strip()
    geo_code = geo.upper() if geo.upper() in MARKET_PROFILES else "GB"
    profile = MARKET_PROFILES[geo_code]

    suggestions = fetch_google_suggest(clean_kw, geo_code)
    series, wiki_title, wiki_lang = _fetch_wikimedia_5y_series(clean_kw, geo_code)
    anchor_info = compute_anchor_normalized_index(series, geo_code, reference_keyword=reference_keyword)

    data_source = (
        f"Live Wikimedia 5Y ({wiki_lang}.wikipedia: {wiki_title}) · Anchored vs '{anchor_info['reference_keyword']}' + Google Suggest ({geo_code})"
        if series
        else f"Live Google Suggest ({geo_code}) — No direct 5Y wiki series"
    )
    source_note = (
        f"Scores are normalized against fixed reference keyword '{anchor_info['reference_keyword']}' so separate product scans remain comparable. "
        f"Official Google Trends API is currently {GOOGLE_TRENDS_API_STATUS['status']} — open the pre-paired Google Trends comparison link or upload its multiTimeline.csv."
    )

    metrics = score_five_year_series(series, geo=geo_code, suggest_count=len(suggestions))
    metrics["anchor_relative_index"] = anchor_info["relative_demand_index"]
    metrics["reference_keyword"] = anchor_info["reference_keyword"]

    # Direct Google Trends URL comparing target keyword against the fixed reference keyword!
    gtrends_compare_q = f"{clean_kw},{anchor_info['reference_keyword']}"
    gtrends_url = "https://trends.google.com/trends/explore?" + urllib.parse.urlencode(
        {"date": "today 5-y", "geo": geo_code, "q": gtrends_compare_q}
    )
    ad_library_url = "https://www.facebook.com/ads/library/?" + urllib.parse.urlencode(
        {
            "active_status": "all",
            "ad_type": "all",
            "country": geo_code,
            "q": clean_kw,
        }
    )

    sub_niches = build_sub_niche_suggestions(clean_kw, suggestions, geo_code)

    return {
        "keyword": clean_kw,
        "target_geo": geo_code,
        "market_profile": profile,
        "data_source": data_source,
        "source_note": source_note,
        "google_trends_api": GOOGLE_TRENDS_API_STATUS,
        "anchor_info": anchor_info,
        "wiki_article": wiki_title,
        "google_suggest": suggestions,
        "sub_niche_angles": sub_niches,
        "series": series,
        "metrics": metrics,
        "links": {
            "google_trends_5y": gtrends_url,
            "meta_ad_library": ad_library_url,
        },
    }


def run_time_machine_backtest(
    watchlist_items: list[dict[str, Any]],
    geo: str = "DE",
    reference_keyword: str = DEFAULT_REFERENCE_KEYWORD,
    months_back: int = 6,
) -> dict[str, Any]:
    """Item 17: Score products using ONLY data available 6 months ago, then verify whether the picks held up."""
    geo_code = geo.upper() if geo.upper() in MARKET_PROFILES else "DE"

    def _backtest_one(item: dict[str, Any]) -> dict[str, Any] | None:
        kw = str(item["keyword"]).strip()
        series, wiki_title, _ = _fetch_wikimedia_5y_series(kw, geo_code)
        if len(series) < months_back + 15:
            return None

        past_series = series[:-months_back]
        future_series = series[-months_back:]

        past_metrics = score_five_year_series(past_series, geo=geo_code, suggest_count=6)
        past_values = [float(p["value"]) for p in past_series]
        future_values = [float(p["value"]) for p in future_series]

        # Same-period YoY as of 6 months ago
        p_recent3 = statistics.mean(past_values[-3:])
        p_ly3 = max(1.0, statistics.mean(past_values[-15:-12]))
        past_yoy_90d = round(((p_recent3 - p_ly3) / p_ly3) * 100.0, 1)

        # Historical composite score blind to the last 6 months
        mom_pts = max(10.0, min(100.0, 58.0 + past_yoy_90d * 0.9))
        historical_score = round(
            past_metrics["consistency_score"] * 0.55 + mom_pts * 0.25 + past_metrics["eu_advantage_score"] * 0.20,
            1,
        )
        would_have_picked = historical_score >= 68.0 and not past_metrics["is_winter_peaking"]

        # Actual outcome over the following 6 months (comparing against same 6 months the prior year!)
        future_avg = statistics.mean(future_values)
        all_values = [float(p["value"]) for p in series]
        prior_yr_same_6 = (
            statistics.mean(all_values[-(months_back + 12) : -12])
            if len(all_values) >= months_back + 12
            else statistics.mean(past_values[-6:])
        )
        actual_6m_vs_prior_yr_pct = round(((future_avg - max(1.0, prior_yr_same_6)) / max(1.0, prior_yr_same_6)) * 100.0, 1)
        actual_floor_held = min(future_values) >= max(12.0, statistics.mean(past_values[-12:]) * 0.45)

        held_up = actual_6m_vs_prior_yr_pct >= -10.0 and actual_floor_held

        return {
            "keyword": kw,
            "wiki_article": wiki_title,
            "as_of_date": past_series[-1]["date"],
            "verified_through": future_series[-1]["date"],
            "historical_score": historical_score,
            "historical_consistency": past_metrics["consistency_score"],
            "historical_yoy_90d_pct": past_yoy_90d,
            "historical_season_flag": past_metrics["peak_season"],
            "would_have_picked": would_have_picked,
            "actual_6m_vs_prior_yr_pct": actual_6m_vs_prior_yr_pct,
            "actual_floor_held": actual_floor_held,
            "held_up": held_up,
            "outcome_label": (
                "True Positive — Pick Held Up"
                if (would_have_picked and held_up)
                else (
                    "False Positive — Pick Faded"
                    if (would_have_picked and not held_up)
                    else (
                        "Missed Winner (Filtered Out)"
                        if (not would_have_picked and held_up and actual_6m_vs_prior_yr_pct >= 10)
                        else "Correctly Skipped"
                    )
                )
            ),
        }

    rows: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(_backtest_one, item) for item in watchlist_items[:12]]
        for f in futs:
            res = f.result()
            if res:
                rows.append(res)

    rows.sort(key=lambda r: r["historical_score"], reverse=True)
    picks = [r for r in rows if r["would_have_picked"]]
    hits = [r for r in picks if r["held_up"]]
    hit_rate = round((len(hits) / len(picks)) * 100.0, 1) if picks else 0.0

    return {
        "target_geo": geo_code,
        "months_back": months_back,
        "as_of_date": rows[0]["as_of_date"] if rows else "",
        "verified_through": rows[0]["verified_through"] if rows else "",
        "reference_keyword": reference_keyword,
        "summary": {
            "total_evaluated": len(rows),
            "historical_picks": len(picks),
            "picks_held_up": len(hits),
            "hit_rate_pct": hit_rate,
            "false_positives": len(picks) - len(hits),
        },
        "items": rows,
    }


def build_sub_niche_suggestions(
    keyword: str,
    suggestions: list[str],
    geo: str = "GB",
) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    seen: set[str] = set()

    for s in suggestions[:6]:
        if s.lower() != keyword.lower() and s.lower() not in seen:
            seen.add(s.lower())
            results.append(
                {
                    "sub_niche": s.title(),
                    "angle": f"Live {geo} buyer-intent query from Google Suggest",
                    "positioning": "Specialist single-problem brand store (€85–€140 AOV bundle)",
                }
            )

    demographic_templates = [
        (
            f"{keyword.title()} for Women 35-65",
            "High-spending demographic (Supply Handlers framework)",
            "Relatable 35-65 UGC creators + EU GPSR-compliant packaging",
        ),
        (
            f"Ergonomic / Travel {keyword.title()} for Desk Professionals",
            "Daily recurring pain-point buyer (Shavaan evergreen model)",
            "Dual-pack bundle to absorb EU VAT + €3 duty cleanly",
        ),
        (
            f"Recovery {keyword.title()} for Active 40+ / Hyrox",
            "Performance & recovery positioning (non-medical wellness claims)",
            "Custom-branded packaging via Private Agent + EU 3PL once validated",
        ),
    ]
    for title, angle, pos in demographic_templates:
        if len(results) >= 6:
            break
        results.append({"sub_niche": title, "angle": angle, "positioning": pos})

    return results


def parse_google_trends_csv(csv_text: str, geo: str = "GB") -> dict[str, Any]:
    """Parse raw Google Trends multiTimeline.csv export (supports 2-column anchored comparison CSV too)."""
    lines = [line for line in csv_text.splitlines() if line.strip()]
    header_idx = -1
    for i, line in enumerate(lines):
        low = line.lower()
        if low.startswith("week,") or low.startswith("month,") or low.startswith("day,"):
            header_idx = i
            break

    if header_idx == -1:
        raise ValueError("Could not locate Google Trends data header (expected 'Week,...' or 'Month,...').")

    reader = csv.reader(io.StringIO("\n".join(lines[header_idx:])))
    headers = next(reader, [])
    if len(headers) < 2:
        raise ValueError("CSV must contain at least Date and Interest columns.")

    raw_keyword = headers[1].split(":")[0].strip()
    ref_keyword = headers[2].split(":")[0].strip() if len(headers) >= 3 else ""

    series: list[dict[str, Any]] = []
    ratios: list[float] = []
    for row in reader:
        if len(row) < 2:
            continue
        date_str = row[0].strip()
        val_str = row[1].strip().replace("<", "").replace("%", "")
        try:
            val = float(val_str)
        except ValueError:
            continue
        pt: dict[str, Any] = {"date": date_str, "value": val}
        if len(row) >= 3:
            try:
                ref_val = float(row[2].strip().replace("<", "").replace("%", ""))
                if ref_val > 0:
                    ratios.append((val / ref_val) * 100.0)
                    pt["reference_value"] = ref_val
            except ValueError:
                pass
        series.append(pt)

    if not series:
        raise ValueError("No numeric trend rows were found in the uploaded CSV.")

    chart_series = series
    if len(series) > 90:
        monthly: dict[str, list[float]] = {}
        for pt in series:
            ym = pt["date"][:7]
            monthly.setdefault(ym, []).append(pt["value"])
        chart_series = [
            {"date": ym, "value": round(statistics.mean(vals), 1)}
            for ym, vals in sorted(monthly.items())
        ]

    metrics = score_five_year_series(chart_series, geo=geo, suggest_count=10)
    if ratios:
        metrics["anchor_relative_index"] = round(statistics.mean(ratios[-12:]), 1)
        metrics["reference_keyword"] = ref_keyword

    return {
        "keyword": raw_keyword,
        "target_geo": geo.upper(),
        "data_source": (
            f"Uploaded Google Trends CSV ({len(series)} points · Anchored vs '{ref_keyword}')"
            if ref_keyword
            else f"Uploaded Google Trends CSV ({len(series)} raw data points)"
        ),
        "series": chart_series,
        "metrics": metrics,
        "links": {
            "google_trends_5y": "https://trends.google.com/trends/explore?"
            + urllib.parse.urlencode({"date": "today 5-y", "geo": geo.upper(), "q": raw_keyword}),
            "meta_ad_library": "https://www.facebook.com/ads/library/?"
            + urllib.parse.urlencode(
                {
                    "active_status": "all",
                    "ad_type": "all",
                    "country": geo.upper(),
                    "q": raw_keyword,
                }
            ),
        },
    }


def fetch_live_trending_rss(geo: str = "GB") -> dict[str, Any]:
    geo_code = geo.upper() if geo.upper() in MARKET_PROFILES else "GB"
    url = f"https://trends.google.com/trending/rss?geo={geo_code}"
    ns = {"ht": "https://trends.google.com/trending/rss"}

    items_out: list[dict[str, Any]] = []
    error_msg = ""
    try:
        xml_bytes = _http_get_bytes(url, timeout=8)
        root = ET.fromstring(xml_bytes)
        channel = root.find("channel")
        if channel is not None:
            for item in channel.findall("item")[:15]:
                title = (item.findtext("title") or "").strip()
                traffic = (item.findtext("ht:approx_traffic", default="", namespaces=ns) or "").strip()
                pub_date = (item.findtext("pubDate") or "").strip()
                news_title = ""
                news_el = item.find("ht:news_item", ns)
                if news_el is not None:
                    news_title = (news_el.findtext("ht:news_item_title", default="", namespaces=ns) or "").strip()

                if title:
                    items_out.append(
                        {
                            "title": title,
                            "approx_traffic": traffic or "Rising",
                            "pub_date": pub_date,
                            "context": news_title,
                            "google_trends_url": "https://trends.google.com/trends/explore?"
                            + urllib.parse.urlencode({"date": "today 5-y", "geo": geo_code, "q": title}),
                        }
                    )
    except Exception as exc:
        error_msg = f"Could not reach live Google Trends RSS ({exc})."

    return {
        "geo": geo_code,
        "market_profile": MARKET_PROFILES[geo_code],
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "items": items_out,
        "error": error_msg,
    }


def list_market_profiles() -> list[dict[str, Any]]:
    return [{"code": code, **info} for code, info in MARKET_PROFILES.items()]
