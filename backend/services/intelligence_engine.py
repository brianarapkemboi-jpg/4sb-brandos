"""Complaint Miner, Kill Test Card Generator, Learning Loop Weight Calibrator & Weekly Top 3 Digest."""

from __future__ import annotations

import json
import re
import statistics
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

from config import DEFAULT_SCORING_WEIGHTS
from services.pricing_engine import evaluate_product_economics

USER_AGENT = "Ecom4SBBrandOS/2.0 (+https://localhost/ecom-4sb-system)"

COMPLAINT_CLUSTERS = [
    {
        "id": "durability",
        "label": "Flattens / Breaks / Cheap Build",
        "triggers": ["flat", "flatten", "broke", "broken", "cheap", "flimsy", "ripped", "fell apart", "stopped working", "junk", "plastic"],
        "factory_fix": "Upgrade core material density / reinforced stitching & require 10,000-cycle compression or drop-test QC from Supply Handlers.",
        "ad_angle": "Show a side-by-side squeeze/durability test: 'Why €25 generic versions flatten in 14 days — and how our reinforced build lasts years.'",
    },
    {
        "id": "heat_comfort",
        "label": "Overheating / Sweat / Skin Irritation",
        "triggers": ["hot", "sweat", "itch", "rash", "smell", "odor", "chemical", "uncomfortable", "sticky", "residue", "irritat"],
        "factory_fix": "Switch to breathable OEKO-TEX certified bamboo/linen cover, hypoallergenic medical-grade silicone, and zero-VOC odorless packaging.",
        "ad_angle": "Hook on comfort failure: 'Hated the sticky residue & chemical smell of cheap knockoffs? Here is the breathable natural alternative.'",
    },
    {
        "id": "fit_slip",
        "label": "Poor Fit / Slips / Wrong Sizing",
        "triggers": ["slip", "slides", "too small", "too tight", "size", "falls off", "doesn't stay", "awkward", "straps"],
        "factory_fix": "Add dual non-slip silicone grip strips, micro-adjustable straps, and localized EU sizing chart + fit guarantee insert.",
        "ad_angle": "Demonstrate movement/wear test: 'Won't roll, pinch, or slip down mid-day — engineered with dual anti-slip anchors.'",
    },
    {
        "id": "shipping_trust",
        "label": "Slow China Shipping / Impossible Returns",
        "triggers": ["shipping", "weeks", "return", "refund", "scam", "customer service", "customs", "duty", "china"],
        "factory_fix": "Use tracked EU DDP lines at launch, then move inventory to an EU 3PL warehouse (2-4 day delivery, zero €3 parcel friction, local EU return address).",
        "ad_angle": "Lead with local EU trust: 'Dispatched with full EU tracking + no-hassle 60-day comfort guarantee and local EU support.'",
    },
    {
        "id": "weak_results",
        "label": "Overpromised / Weak Real-World Results",
        "triggers": ["didn't work", "doesn't work", "waste of money", "useless", "disappointed", "gimmick", "weak", "power"],
        "factory_fix": "Publish honest specs (exact density, irradiance, weight, or dimensions) and include a 14-day guided usage card so buyers actually feel results.",
        "ad_angle": "Use realistic proof: 'No fake 24-hour miracle claims — here is our honest 14-day test log and why build specs actually matter.'",
    },
]


def _fetch_live_complaint_snippets(keyword: str, limit: int = 8) -> list[dict[str, Any]]:
    """Pull real buyer complaints from Arctic Shift Reddit (fast index) + HN Algolia fallback."""
    snippets: list[dict[str, Any]] = []
    subs = ["BuyItForLife", "backpain", "sleep", "running", "30PlusSkinCare"]
    for sub in subs:
        if len(snippets) >= limit:
            break
        params = urllib.parse.urlencode({"subreddit": sub, "title": keyword.strip(), "limit": 4})
        url = f"https://arctic-shift.photon-reddit.com/api/posts/search?{params}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=6) as resp:
                for p in json.loads(resp.read().decode("utf-8", "replace")).get("data", []):
                    title = str(p.get("title") or "").strip()
                    body = str(p.get("selftext") or "").strip()
                    if not title:
                        continue
                    text = f"{title}. {body[:280]}"
                    snippets.append(
                        {
                            "source": f"r/{p.get('subreddit', sub)}",
                            "text": text,
                            "url": f"https://www.reddit.com{p.get('permalink', '')}" if p.get("permalink") else "",
                        }
                    )
        except Exception:
            continue

    # Also query HN Algolia for buyer complaints/reviews
    if len(snippets) < 4:
        params = urllib.parse.urlencode({"query": f"{keyword.strip()} problem OR broke OR worth", "hitsPerPage": 6})
        url = f"https://hn.algolia.com/api/v1/search?{params}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=6) as resp:
                for h in json.loads(resp.read().decode("utf-8", "replace")).get("hits", []):
                    title = str(h.get("title") or h.get("story_title") or "").strip()
                    if title:
                        oid = str(h.get("objectID") or "")
                        snippets.append(
                            {
                                "source": "Forum·HN",
                                "text": title,
                                "url": f"https://news.ycombinator.com/item?id={oid}" if oid else "",
                            }
                        )
        except Exception:
            pass

    return snippets[:limit]


def mine_competitor_complaints(
    keyword: str,
    pasted_reviews: str = "",
    include_live_search: bool = True,
) -> dict[str, Any]:
    """Item 13: Turn competitors' bad reviews & buyer complaints into factory product improvements & ad angles."""
    corpus: list[dict[str, Any]] = []

    if pasted_reviews.strip():
        lines = [ln.strip() for ln in re.split(r"[\n\r]+", pasted_reviews.strip()) if len(ln.strip()) >= 8]
        for idx, ln in enumerate(lines[:40]):
            corpus.append({"source": f"Competitor Review #{idx + 1}", "text": ln, "url": ""})

    if include_live_search:
        corpus.extend(_fetch_live_complaint_snippets(keyword, limit=8))

    matched_clusters: list[dict[str, Any]] = []
    for cl in COMPLAINT_CLUSTERS:
        hits = []
        for entry in corpus:
            low = entry["text"].lower()
            matched_words = [t for t in cl["triggers"] if t in low]
            if matched_words:
                hits.append(
                    {
                        "source": entry["source"],
                        "excerpt": entry["text"][:220],
                        "signals": matched_words[:3],
                        "url": entry.get("url", ""),
                    }
                )
        if hits:
            matched_clusters.append(
                {
                    "id": cl["id"],
                    "theme": cl["label"],
                    "mentions": len(hits),
                    "factory_improvement": cl["factory_fix"],
                    "ad_angle": cl["ad_angle"],
                    "examples": hits[:3],
                }
            )

    matched_clusters.sort(key=lambda c: c["mentions"], reverse=True)

    # Always provide actionable top 3 product fixes even if pasted reviews were brief
    if not matched_clusters:
        for cl in COMPLAINT_CLUSTERS[:3]:
            matched_clusters.append(
                {
                    "id": cl["id"],
                    "theme": cl["label"],
                    "mentions": 0,
                    "factory_improvement": cl["factory_fix"],
                    "ad_angle": cl["ad_angle"],
                    "examples": [],
                }
            )

    ad_hooks = [
        f"Hook 1 (Attack #1 Flaw — {matched_clusters[0]['theme']}): {matched_clusters[0]['ad_angle']}",
        f"Hook 2 (Quality Upgrade — {matched_clusters[min(1, len(matched_clusters)-1)]['theme']}): {matched_clusters[min(1, len(matched_clusters)-1)]['ad_angle']}",
        f"Hook 3 (Trust & Guarantee): Why smart {keyword} buyers are skipping €25 dropship knockoffs for a 60-day EU-backed upgrade.",
    ]

    return {
        "keyword": keyword.strip(),
        "total_reviews_scanned": len(corpus),
        "pasted_reviews_count": sum(1 for c in corpus if c["source"].startswith("Competitor Review")),
        "live_threads_count": sum(1 for c in corpus if not c["source"].startswith("Competitor Review")),
        "clusters": matched_clusters,
        "recommended_ad_hooks": ad_hooks,
        "factory_brief_summary": [c["factory_improvement"] for c in matched_clusters[:3]],
    }


def generate_kill_test_card(
    keyword: str,
    target_geo: str = "DE",
    cogs: float = 18.0,
    shipping_buffer: float = 8.0,
    selling_price: float | None = None,
    return_rate_pct: float = 8.0,
    complaint_hooks: list[str] | None = None,
) -> dict[str, Any]:
    """Item 15: Structured Kill Test Card with test budget, true EU break-even CPA, 3 hooks, and hard stop rules."""
    econ = evaluate_product_economics(
        cogs=cogs,
        shipping_buffer=shipping_buffer,
        marketing_expense=20.0,
        custom_selling_price=selling_price,
        target_geo=target_geo,
        non_eu_origin=True,
        return_rate_pct=return_rate_pct,
        product_name=keyword,
        keyword=keyword,
    )
    sym = econ["currency_symbol"]
    max_cpa = econ["max_cpa"]
    be_roas = econ["breakeven_roas"]

    daily_budget = 70.0  # Shavaan 4SB sweet spot ($60 Cold [3x$20] + $10 Retargeting)
    test_days = 4
    total_test_budget = round(daily_budget * test_days, 2)
    creative_kill_spend = round(min(50.0, max(35.0, max_cpa * 1.15)), 2) if max_cpa > 0 else 50.0
    product_kill_spend = round(min(total_test_budget, max(160.0, max_cpa * 4.0)), 2) if max_cpa > 0 else 200.0

    hooks = complaint_hooks or [
        f"Video 1 (Problem Agitation): Tired of cheap {keyword} alternatives that fail after 2 weeks? Look at the difference side-by-side.",
        f"Video 2 (Relatable Customer 35-65): Honest 14-day test using {keyword} every evening — here is what actually changed.",
        f"Carousel 1 (5 Pain Points → 5 Fixes): Built for {target_geo.upper()} buyers — 60-day comfort trial & fast tracked delivery.",
    ]

    stop_rules = [
        f"Creative Hard Stop: Kill any individual ad at {sym}{creative_kill_spend:.0f} spend with 0 purchases (never let dead creatives bleed).",
        f"Learning Window: Wait 3–4 full days before judging any creative below {sym}{creative_kill_spend:.0f} spend.",
        f"Product Kill Rule: Kill entire product test if total spend hits {sym}{product_kill_spend:.0f} with blended CPA > {sym}{max_cpa:.2f} (or ROAS < {be_roas:.2f}x).",
        f"Scale Rule: Once a creative hits 2+ purchases at CPA <= {sym}{max(10.0, max_cpa * 0.72):.2f} (ROAS >= {round(be_roas * 1.35, 2):.2f}x), scale ABO ad set +20–30% every 2–3 days.",
    ]

    return {
        "keyword": keyword.strip(),
        "target_geo": econ["target_geo"],
        "currency_symbol": sym,
        "launch_blocked": econ["hard_stop_rejected"],
        "hard_stop_reasons": econ["hard_stop_reasons"],
        "compliance_gate": econ["compliance"]["gate_status"],
        "compliance_warnings": econ["compliance"]["warnings"],
        "budget_plan": {
            "daily_abo_budget": daily_budget,
            "cold_split": "3 ABO Ad Sets @ 20/day (2 Advantage+ + 1 Three-Interest, max 4 creatives each)",
            "retargeting_split": "1 Master Retargeting Ad Set @ 10/day (30d 25% VV + LPV + IG Visits)",
            "test_window_days": test_days,
            "total_test_cap": total_test_budget,
        },
        "unit_economics": {
            "gross_selling_price": econ["selling_price"],
            "vat_rate_pct": econ["vat_rate_pct"],
            "net_ex_vat": econ["net_revenue_ex_vat"],
            "eu_parcel_duty": econ["eu_parcel_duty"],
            "contribution_before_ads_and_returns": econ["contribution_before_ads_and_returns"],
            "expected_returns_reserve": econ["expected_returns_reserve"],
            "true_breakeven_cpa": max_cpa,
            "true_breakeven_roas": be_roas,
            "target_profitable_cpa": round(max(0.0, max_cpa * 0.72), 2),
        },
        "three_hooks": hooks[:3],
        "stop_rules": stop_rules,
    }


def calibrate_scoring_weights(outcomes: list[dict[str, Any]]) -> dict[str, Any]:
    """Item 16: Learning Loop — analyze logged real test outcomes and calibrate signal weights empirically."""
    total = len(outcomes)
    if total == 0:
        return {
            "total_tests": 0,
            "winners": 0,
            "breakeven": 0,
            "losers": 0,
            "win_rate_pct": 0.0,
            "total_spend": 0.0,
            "total_revenue": 0.0,
            "blended_roas": 0.0,
            "calibration_confidence": "No Data Yet (Using Initial Prior)",
            "recommended_weights": dict(DEFAULT_SCORING_WEIGHTS),
            "signal_attribution": [],
            "top_failure_reasons": [],
        }

    winners = [o for o in outcomes if o.get("outcome") == "winner"]
    breakevens = [o for o in outcomes if o.get("outcome") == "breakeven"]
    losers = [o for o in outcomes if o.get("outcome") == "loser"]

    tot_spend = round(sum(float(o.get("ad_spend") or 0) for o in outcomes), 2)
    tot_rev = round(sum(float(o.get("revenue") or 0) for o in outcomes), 2)
    blended_roas = round(tot_rev / tot_spend, 2) if tot_spend > 0 else 0.0
    win_rate = round((len(winners) / total) * 100.0, 1)

    signals = [
        ("meta_signal", "predicted_meta_signal", "Meta 4-Signal Proof"),
        ("evergreen_floor", "predicted_evergreen_floor", "5-Year Evergreen Floor"),
        ("momentum_90d", "predicted_momentum_90d", "90-Day Same-Period Momentum"),
        ("survivorship", "predicted_survivorship", "Ad Graveyard Survivorship"),
    ]

    attribution: list[dict[str, Any]] = []
    raw_lifts: dict[str, float] = {}

    for key, col, label in signals:
        w_vals = [float(o.get(col) or 50) for o in winners]
        l_vals = [float(o.get(col) or 50) for o in (losers + breakevens)]
        w_avg = round(statistics.mean(w_vals), 1) if w_vals else 0.0
        l_avg = round(statistics.mean(l_vals), 1) if l_vals else 0.0
        lift = round(w_avg - l_avg, 1) if (w_vals and l_vals) else 0.0
        raw_lifts[key] = max(2.0, 12.0 + lift)
        attribution.append(
            {
                "signal": key,
                "label": label,
                "winner_avg": w_avg,
                "non_winner_avg": l_avg,
                "separation": lift,
            }
        )

    # Empirical shrinkage toward prior weights when sample size < 15 to prevent noisy overfitting
    if winners and (losers or breakevens):
        lift_sum = sum(raw_lifts.values()) or 1.0
        empirical = {k: v / lift_sum for k, v in raw_lifts.items()}
        alpha = min(0.85, total / 15.0)
        blended = {
            k: round(DEFAULT_SCORING_WEIGHTS[k] * (1.0 - alpha) + empirical[k] * alpha, 3)
            for k in DEFAULT_SCORING_WEIGHTS
        }
        # Normalize to exact 1.00
        b_sum = sum(blended.values()) or 1.0
        recommended = {k: round(v / b_sum, 2) for k, v in blended.items()}
        # Fix rounding residual on largest key
        diff = round(1.0 - sum(recommended.values()), 2)
        if diff != 0:
            top_k = max(recommended, key=recommended.get)
            recommended[top_k] = round(recommended[top_k] + diff, 2)
        cal_conf = (
            "High Calibration Confidence (15+ Tests)"
            if total >= 15
            else f"Early Calibration ({total} tests — blended {int(alpha*100)}% empirical / {int((1-alpha)*100)}% prior)"
        )
    else:
        recommended = dict(DEFAULT_SCORING_WEIGHTS)
        cal_conf = f"Need both Winner and Loser tests to calibrate ({len(winners)}W / {len(losers)}L logged)"

    # Count failure reasons
    fail_counts: dict[str, int] = {}
    for o in losers:
        reason = str(o.get("failure_reason") or "Unspecified").strip()
        if reason:
            fail_counts[reason] = fail_counts.get(reason, 0) + 1
    top_failures = [
        {"reason": r, "count": c}
        for r, c in sorted(fail_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    ]

    return {
        "total_tests": total,
        "winners": len(winners),
        "breakeven": len(breakevens),
        "losers": len(losers),
        "win_rate_pct": win_rate,
        "total_spend": tot_spend,
        "total_revenue": tot_rev,
        "blended_roas": blended_roas,
        "calibration_confidence": cal_conf,
        "recommended_weights": recommended,
        "signal_attribution": attribution,
        "top_failure_reasons": top_failures,
    }


def generate_weekly_top3_digest(
    meta_scan: dict[str, Any] | None,
    trends_scan: dict[str, Any] | None,
    time_machine: dict[str, Any] | None = None,
    target_geo: str = "DE",
) -> dict[str, Any]:
    """Item 18: Weekly Top 3 Intelligence Alert — what rose, what died in the Graveyard, and why."""
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    week_label = datetime.now(timezone.utc).strftime("%Y-W%W")

    meta_items = (meta_scan or {}).get("items", [])
    trend_items = (trends_scan or {}).get("items", [])

    # Top 3 Rising Evergreen Winners (strictly exclude Hard Stop rejections!)
    clean_meta = [i for i in meta_items if not i.get("hard_stop_rejected") and i.get("proven_30d_ads", 0) > 0]
    rising: list[dict[str, Any]] = []
    for it in clean_meta[:3]:
        open_gaps = []
        for g in (meta_scan or {}).get("country_gaps", []):
            if g["keyword"] == it["keyword"]:
                open_gaps = g["open_countries"]
                break
        rising.append(
            {
                "keyword": it["keyword"],
                "target_geo": it["target_geo"],
                "score_display": it["score_display"],
                "verdict": it["verdict"],
                "why": (
                    f"{it['scaling_brands_count']} scaling brand(s) across {', '.join(it.get('active_countries') or [it['target_geo']])} · "
                    f"Longest active ad {it['longest_active_days']}d · {it['graveyard']['summary']} · "
                    f"True EU max CPA {it['eu_economics']['currency_symbol']}{it['eu_economics']['max_cpa']:.2f}."
                    + (f" Open EU gaps: {', '.join(open_gaps)}." if open_gaps else "")
                ),
                "compliance_gate": it["compliance"]["gate_status"],
            }
        )

    if len(rising) < 3:
        seen_kw = {r["keyword"] for r in rising}
        for t in trend_items:
            if len(rising) >= 3:
                break
            if t["keyword"] in seen_kw or t.get("hard_stop_rejected") or t.get("is_winter_peaking"):
                continue
            rising.append(
                {
                    "keyword": t["keyword"],
                    "target_geo": t["target_geo"],
                    "score_display": t["score_display"],
                    "verdict": t["classification"],
                    "why": (
                        f"5Y evergreen floor {t['evergreen_floor_score']}/100 · Same-period YoY "
                        f"{t['yoy_90d_pct']:+.1f}% · EU max CPA €{t['true_eu_max_cpa']:.2f}."
                    ),
                    "compliance_gate": t["compliance_gate"],
                }
            )

    # Top 3 Died / Rejected / Seasonal Trap Signals
    died: list[dict[str, Any]] = []
    for it in meta_items:
        if it.get("hard_stop_rejected") or it.get("graveyard", {}).get("warning") or it.get("is_winter_peaking") or it.get("compliance", {}).get("risk_level") == "high":
            reason_bits = []
            if it.get("hard_stop_reasons"):
                reason_bits.append(it["hard_stop_reasons"][0])
            elif it.get("graveyard", {}).get("warning"):
                reason_bits.append(f"Ad Graveyard: {it['graveyard']['summary']}")
            if it.get("is_winter_peaking"):
                reason_bits.append(f"Seasonal trap: {it.get('peak_season')}")
            if it.get("compliance", {}).get("risk_level") == "high":
                reason_bits.append(f"Compliance hold: {it['compliance']['gate_status']}")
            died.append(
                {
                    "keyword": it["keyword"],
                    "target_geo": it["target_geo"],
                    "status": it["verdict"],
                    "why": " · ".join(reason_bits),
                }
            )
    if len(died) < 3:
        seen_d = {d["keyword"] for d in died}
        for t in trend_items:
            if len(died) >= 3:
                break
            if t["keyword"] in seen_d:
                continue
            if t.get("hard_stop_rejected") or t.get("is_winter_peaking") or t.get("compliance_risk") == "high":
                died.append(
                    {
                        "keyword": t["keyword"],
                        "target_geo": t["target_geo"],
                        "status": t["classification"],
                        "why": (t.get("hard_stop_reasons") or [t.get("seasonal_warning") or t.get("compliance_gate")])[0],
                    }
                )

    top_gaps = (meta_scan or {}).get("country_gaps", [])[:3]
    next_actions = []
    if rising:
        next_actions.append(
            f"Generate a Kill Test Card for '{rising[0]['keyword']}' ({rising[0]['target_geo']}) and confirm EU GPSR Responsible Person before spending."
        )
    if top_gaps:
        next_actions.append(
            f"Exploit EU Country Gap: '{top_gaps[0]['keyword']}' is scaling in {top_gaps[0]['scaling_in']} with 0 active competitors in {', '.join(top_gaps[0]['open_countries'][:2])}."
        )
    if time_machine and time_machine.get("summary"):
        s = time_machine["summary"]
        next_actions.append(
            f"6-Month Time Machine hit rate: {s['hit_rate_pct']}% ({s['picks_held_up']}/{s['historical_picks']} picks held up) — log every live test in the Learning Loop to calibrate weights."
        )
    else:
        next_actions.append("Connect a live META_AD_LIBRARY_TOKEN (v27.0) to verify survivorship & reach on live EU DSA commercial ads before launching.")

    md_lines = [
        f"# Weekly Top 3 EU Evergreen Alert ({week_label} · {target_geo.upper()})",
        f"_Generated {now_iso}_",
        "",
        "## Top 3 Rising Evergreen Winners",
    ]
    for i, r in enumerate(rising[:3], 1):
        md_lines.append(f"{i}. **{r['keyword'].title()} ({r['target_geo']})** — `{r['score_display']}` ({r['verdict']})")
        md_lines.append(f"   - {r['why']}")
        md_lines.append(f"   - Compliance Gate: `{r['compliance_gate']}`")

    md_lines.append("")
    md_lines.append("## Top 3 Graveyard / Rejected / Seasonal Traps")
    for i, d in enumerate(died[:3], 1):
        md_lines.append(f"{i}. **{d['keyword'].title()} ({d['target_geo']})** — `{d['status']}`")
        md_lines.append(f"   - {d['why']}")

    md_lines.append("")
    md_lines.append("## Top 3 Actions This Week")
    for i, a in enumerate(next_actions[:3], 1):
        md_lines.append(f"{i}. {a}")

    return {
        "week_label": week_label,
        "generated_at": now_iso,
        "target_geo": target_geo.upper(),
        "top_rising": rising[:3],
        "top_died_or_rejected": died[:3],
        "country_gaps": top_gaps,
        "next_actions": next_actions[:3],
        "markdown_text": "\n".join(md_lines),
    }
