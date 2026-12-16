"""True EU Landed Profit Math (VAT, €3 Parcel Duty, Fees, Returns), Hard Stops & Sourcing Simulator."""

from __future__ import annotations

from typing import Any

from config import (
    COUNTRY_TAX_PROFILES,
    DEFAULT_PAYMENT_FEE_FIXED,
    DEFAULT_PAYMENT_FEE_PCT,
    DEFAULT_RETURN_HANDLING_COST,
    DEFAULT_RETURN_RATE_PCT,
)
from services.compliance_engine import evaluate_eu_compliance

SOURCING_PLATFORM_RANKING = [
    {
        "tier": "Top Tier — Recommend",
        "platform": "Private Sourcing Agent (e.g., Supply Handlers) + EU 3PL",
        "stage": "private_agent_branded",
        "notes": "Direct China factory vetting, sample QC, custom packaging, and bulk EU warehouse import (eliminating €3/item D2C parcel duty & cutting transit to 2-4 days).",
    },
    {
        "tier": "Launch Only — Replace at Scale",
        "platform": "CJ Dropshipping / Zendrop",
        "stage": "test_cj_zendrop",
        "notes": "Usable for initial 4SB testing, but subject to €3/item EU D2C parcel charge on <=€150 orders and slower shipping. Graduate once validated.",
    },
    {
        "tier": "Average — Limited Control",
        "platform": "DSers",
        "stage": "research",
        "notes": "Simple ordering but zero supply chain, QC, or EU GPSR packaging compliance control.",
    },
    {
        "tier": "Skip — High Risk",
        "platform": "AliExpress / AutoDS",
        "stage": "avoid",
        "notes": "Use AliExpress for review/photo research only; both creators explicitly advise skipping AutoDS.",
    },
]


def evaluate_product_economics(
    cogs: float,
    shipping_buffer: float = 8.0,
    marketing_expense: float = 20.0,
    custom_selling_price: float | None = None,
    private_agent_cogs: float | None = None,
    supplier_orders: int = 200,
    supplier_rating: float = 4.7,
    verified_photos: bool = True,
    evergreen_problem: bool = True,
    target_geo: str = "DE",
    non_eu_origin: bool = True,
    return_rate_pct: float = DEFAULT_RETURN_RATE_PCT,
    return_handling_cost: float = DEFAULT_RETURN_HANDLING_COST,
    product_name: str = "",
    keyword: str = "",
    ad_claims: str = "",
    has_eu_responsible_person: bool = False,
    has_mdr_ce_docs: bool = False,
) -> dict[str, Any]:
    """Calculate true EU VAT-adjusted landed unit economics, €3 D2C parcel duty, returns reserve, and Hard Stops."""
    geo = target_geo.upper() if target_geo.upper() in COUNTRY_TAX_PROFILES else "DE"
    tax_profile = COUNTRY_TAX_PROFILES[geo]
    vat_rate = float(tax_profile["vat_rate"])
    symbol = str(tax_profile["symbol"])

    # Shavaan baseline formula (used when custom_selling_price is omitted):
    formula_price = round((cogs + shipping_buffer + marketing_expense) * 2.0, 2)
    selling_price = round(
        custom_selling_price if (custom_selling_price and custom_selling_price > 0) else formula_price,
        2,
    )

    # Item 5: Exact EU VAT-inclusive net revenue extraction
    # Example (DE 19% VAT): €100 gross -> €84.03 net ex-VAT, €15.97 VAT remitted
    net_revenue_ex_vat = round(selling_price / (1.0 + vat_rate), 2) if vat_rate > 0 else selling_price
    vat_amount = round(selling_price - net_revenue_ex_vat, 2)

    # Item 5: 2026 EU €3/item direct-to-consumer customs charge on parcels <= €150 from outside EU
    eu_parcel_duty = (
        float(tax_profile["eu_parcel_duty"])
        if (tax_profile["region"] == "EU" and non_eu_origin and net_revenue_ex_vat <= 150.0)
        else 0.0
    )

    # Payment processing fees (Shop Pay / Stripe ~2.9% + 0.30 on gross checkout price)
    payment_fee = round(selling_price * DEFAULT_PAYMENT_FEE_PCT + DEFAULT_PAYMENT_FEE_FIXED, 2)

    # Contribution left BEFORE ads and BEFORE returns (matches user's DE €100 -> ~€48 benchmark!)
    landed_cost_before_returns = round(cogs + shipping_buffer + eu_parcel_duty + payment_fee, 2)
    contribution_before_ads_and_returns = round(net_revenue_ex_vat - landed_cost_before_returns, 2)

    # Expected returns & refund reserve per shipped order
    ret_rate = max(0.0, min(50.0, float(return_rate_pct))) / 100.0
    expected_returns_reserve = round(ret_rate * (net_revenue_ex_vat + float(return_handling_cost)), 2)

    # True Contribution Margin BEFORE Ads (your real Max Break-Even CPA!)
    true_contribution_before_ads = round(contribution_before_ads_and_returns - expected_returns_reserve, 2)
    gross_margin_dollars = true_contribution_before_ads
    gross_margin_pct = round((true_contribution_before_ads / selling_price) * 100.0, 1) if selling_price > 0 else 0.0

    # Net profit after target CPA (marketing_expense)
    net_profit_at_target_cpa = round(true_contribution_before_ads - marketing_expense, 2)
    net_margin_pct = round((net_profit_at_target_cpa / selling_price) * 100.0, 1) if selling_price > 0 else 0.0

    # True Break-Even ROAS on Gross Checkout Revenue = Selling Price / True Contribution Before Ads
    breakeven_roas = round(selling_price / true_contribution_before_ads, 2) if true_contribution_before_ads > 0 else 99.0
    max_cpa = round(max(0.0, true_contribution_before_ads), 2)

    # Private Agent + EU 3PL scaling comparison (lower factory COGS, local EU shipping, zero €3 D2C parcel duty once bulk-imported!)
    agent_cogs = round(private_agent_cogs if (private_agent_cogs and private_agent_cogs > 0) else cogs * 0.65, 2)
    agent_shipping = round(max(4.5, shipping_buffer * 0.75), 2)
    agent_duty = 0.0  # Bulk commercial import to EU 3PL removes €3/parcel D2C charge
    agent_returns_reserve = round(max(0.03, ret_rate * 0.75) * (net_revenue_ex_vat + 4.5), 2)
    agent_contribution_before_ads = round(
        net_revenue_ex_vat - (agent_cogs + agent_shipping + agent_duty + payment_fee) - agent_returns_reserve,
        2,
    )
    agent_net_profit = round(agent_contribution_before_ads - marketing_expense, 2)
    agent_breakeven_roas = (
        round(selling_price / agent_contribution_before_ads, 2) if agent_contribution_before_ads > 0 else 99.0
    )
    monthly_uplift_at_30_orders_day = round((agent_net_profit - net_profit_at_target_cpa) * 30 * 30, 2)

    # Item 14: EU Compliance & Legal Gate
    compliance = evaluate_eu_compliance(
        product_name=product_name or keyword or "Physical Product",
        keyword=keyword,
        ad_claims=ad_claims,
        target_geo=geo,
        non_eu_seller=non_eu_origin,
        has_eu_responsible_person=has_eu_responsible_person,
        has_mdr_ce_docs=has_mdr_ce_docs,
    )

    # Item 7: Explicit HARD STOPS (poor margin or legal risk REJECTS a product instead of merely deducting points!)
    hard_stop_reasons: list[str] = list(compliance["hard_stop_reasons"])
    if true_contribution_before_ads < 25.0:
        hard_stop_reasons.append(
            f"MARGIN HARD STOP: Only {symbol}{true_contribution_before_ads:.2f} left before ads after {int(vat_rate * 100)}% VAT, "
            f"{symbol}{eu_parcel_duty:.0f} duty, fees & {return_rate_pct:.0f}% returns (minimum viable EU ad cushion is {symbol}25)."
        )
    if breakeven_roas > 3.2:
        hard_stop_reasons.append(
            f"ROAS HARD STOP: True break-even ROAS is {breakeven_roas:.2f}x (>3.2x ceiling) — unprofitable to scale on Meta cold traffic."
        )
    if selling_price < 45.0:
        hard_stop_reasons.append(
            f"PRICE-WAR HARD STOP: {symbol}{selling_price:.2f} retail cannot absorb EU VAT + €3 duty + Meta CPAs. Reposition into {symbol}80–{symbol}150 bundle."
        )

    hard_stop_rejected = len(hard_stop_reasons) > 0

    checks = [
        {
            "rule": f"True EU Margin Cushion ({symbol}35+ before ads after VAT, Duty & Returns)",
            "passed": true_contribution_before_ads >= 30.0,
            "ideal": true_contribution_before_ads >= 40.0,
            "detail": (
                f"{symbol}{contribution_before_ads_and_returns:.2f} before returns → {symbol}{true_contribution_before_ads:.2f} true max CPA "
                f"(Break-even ROAS {breakeven_roas:.2f}x)."
            ),
            "points": 30 if true_contribution_before_ads >= 40.0 else (20 if true_contribution_before_ads >= 30.0 else 4),
        },
        {
            "rule": f"Premium Retail Band ({symbol}50–{symbol}150; Sweet Spot {symbol}80–{symbol}150)",
            "passed": 50.0 <= selling_price <= 180.0,
            "ideal": 80.0 <= selling_price <= 150.0,
            "detail": (
                f"{symbol}{selling_price:.2f} gross ({symbol}{net_revenue_ex_vat:.2f} ex-{int(vat_rate * 100)}% VAT) supports paid social scaling."
                if 80.0 <= selling_price <= 150.0
                else f"{symbol}{selling_price:.2f} gross — check whether a bundle pushes AOV into {symbol}85–{symbol}135."
            ),
            "points": 20 if 80.0 <= selling_price <= 150.0 else (14 if 50.0 <= selling_price <= 180.0 else 2),
        },
        {
            "rule": "Proven Supplier Quality (>100 orders, >4.5★, Real Buyer Photos)",
            "passed": supplier_orders >= 100 and supplier_rating >= 4.5 and verified_photos,
            "ideal": supplier_orders >= 250 and supplier_rating >= 4.7 and verified_photos,
            "detail": f"{supplier_orders} orders · {supplier_rating:.1f}★ · Photos {'verified' if verified_photos else 'unverified'}.",
            "points": 20 if (supplier_orders >= 100 and supplier_rating >= 4.5 and verified_photos) else 6,
        },
        {
            "rule": "Evergreen Problem-Solving (Not a 72-Hour Viral Fad)",
            "passed": bool(evergreen_problem),
            "ideal": bool(evergreen_problem),
            "detail": "Evergreen problem-solver suitable for EU brand building & email LTV."
            if evergreen_problem
            else "Flagged as copycat trend — high 72-hour saturation risk.",
            "points": 15 if evergreen_problem else 3,
        },
        {
            "rule": "EU Regulatory & Compliance Gate (GPSR + MDR + CE)",
            "passed": not compliance["hard_stop_rejected"] and compliance["risk_level"] in ("low", "medium"),
            "ideal": compliance["risk_level"] == "low",
            "detail": compliance["gate_status"],
            "points": 15 if compliance["risk_level"] == "low" else (10 if compliance["risk_level"] == "medium" else 0),
        },
    ]

    qualification_score = min(100, sum(c["points"] for c in checks))
    if hard_stop_rejected:
        grade = "REJECTED — HARD STOP"
    elif compliance["risk_level"] == "high":
        grade = "HOLD — COMPLIANCE GATE"
    elif qualification_score >= 82:
        grade = "A — EU Launch Ready"
    elif qualification_score >= 68:
        grade = "B — Viable (Tighten Margin/Compliance)"
    else:
        grade = "C — Needs Re-Positioning"

    return {
        "target_geo": geo,
        "currency_symbol": symbol,
        "vat_rate_pct": round(vat_rate * 100.0, 1),
        "formula_price": formula_price,
        "selling_price": selling_price,
        "vat_amount": vat_amount,
        "net_revenue_ex_vat": net_revenue_ex_vat,
        "eu_parcel_duty": eu_parcel_duty,
        "payment_fee": payment_fee,
        "landed_cost": landed_cost_before_returns,
        "contribution_before_ads_and_returns": contribution_before_ads_and_returns,
        "return_rate_pct": return_rate_pct,
        "expected_returns_reserve": expected_returns_reserve,
        "true_contribution_before_ads": true_contribution_before_ads,
        "gross_margin_dollars": gross_margin_dollars,
        "gross_margin_pct": gross_margin_pct,
        "net_profit_at_target_cpa": net_profit_at_target_cpa,
        "net_margin_pct": net_margin_pct,
        "breakeven_roas": breakeven_roas,
        "max_cpa": max_cpa,
        "hard_stop_rejected": hard_stop_rejected,
        "hard_stop_reasons": hard_stop_reasons,
        "compliance": compliance,
        "qualification_score": qualification_score,
        "grade": grade,
        "checks": checks,
        "private_label_comparison": {
            "test_phase_cogs": cogs,
            "test_phase_shipping": shipping_buffer,
            "test_phase_duty": eu_parcel_duty,
            "test_phase_net_profit": net_profit_at_target_cpa,
            "agent_cogs": agent_cogs,
            "agent_shipping": agent_shipping,
            "agent_duty": agent_duty,
            "agent_gross_margin": agent_contribution_before_ads,
            "agent_net_profit": agent_net_profit,
            "agent_breakeven_roas": agent_breakeven_roas,
            "profit_uplift_per_order": round(agent_net_profit - net_profit_at_target_cpa, 2),
            "monthly_uplift_30_orders_day": monthly_uplift_at_30_orders_day,
        },
        "sourcing_ranking": SOURCING_PLATFORM_RANKING,
    }
