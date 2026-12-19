"""FastAPI application for 4SB BrandOS — Test-to-Brand E-Commerce System."""

from __future__ import annotations

import json
import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from config import (
    COUNTRY_TAX_PROFILES,
    GOOGLE_TRENDS_API_STATUS,
    get_meta_ads_archive_url,
    load_runtime_settings,
    save_runtime_setting,
)
from database import _scalar_count, get_conn, init_db, is_postgres, row_to_dict, utc_now
from services.autopilot_engine import (
    get_integration_readiness,
    get_or_init_autopilot_config,
    run_creative_and_launch_cycle,
    run_discovery_and_sourcing_cycle,
    run_full_autonomous_cycle,
    run_meta_optimizer_cycle,
    trigger_emergency_kill_switch,
    update_autopilot_config,
)
from services.checkout_engine import (
    create_stripe_checkout_session,
    verify_stripe_webhook_signature,
)
from services.cj_sourcing_engine import (
    create_cj_fulfillment_order,
    search_cj_products,
)
from services.compliance_engine import evaluate_eu_compliance
from services.creative_factory import (
    build_4sb_creative_pack,
    handle_fal_video_completed,
    render_static_ad_png,
    sync_pending_video_renders,
    trigger_video_render_for_creative,
)
from services.brand_assets import (
    build_cover_svg,
    build_logo_svg,
    render_cover_png,
    render_logo_png,
)
from services.video_pipeline import verify_webhook_token
from services.intelligence_engine import (
    calibrate_scoring_weights,
    generate_kill_test_card,
    generate_weekly_top3_digest,
    mine_competitor_complaints,
)
from services.meta_4sb_engine import (
    analyze_meta_ads_csv,
    generate_4sb_blueprint,
    rewrite_copy_with_emojis,
)
from services.meta_ads_api import resolve_meta_ids, send_meta_capi_purchase
from services.pricing_engine import evaluate_product_economics
from services.radar_engine import (
    analyze_ad_library_export,
    has_meta_token_configured,
    scan_90d_evergreen_radar,
    scan_meta_eu_ad_library,
)
from services.reddit_engine import list_demographic_presets, search_reddit_pain_points
from services.storefront_engine import build_storefront_launch_kit, export_shopify_products_csv
from services.storefront_renderer import (
    render_ad_landing_page,
    render_order_success_page,
    render_product_page,
    render_storefront_index,
)
from services.trends_engine import (
    fetch_live_trending_rss,
    list_market_profiles,
    parse_google_trends_csv,
    run_time_machine_backtest,
    validate_five_year_demand,
)

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
SAMPLE_CSV_PATH = BASE_DIR / "sample_data" / "sample_meta_ads_export.csv"
SAMPLE_EU_ADS_PATH = BASE_DIR / "sample_data" / "sample_meta_eu_ads.csv"

_DB_BOOTSTRAPPED = False


def _seed_storefront_if_empty() -> None:
    with get_conn() as conn:
        if is_postgres():
            conn.execute("SELECT pg_advisory_xact_lock(485002)")
        cnt = _scalar_count(conn.execute("SELECT COUNT(*) FROM storefront_listings").fetchone())
        if cnt > 0:
            return
        defaults = [
            {
                "product_name": "SpinaWell Organic Acupressure Mat Set",
                "keyword": "acupressure mat",
                "sub_niche": "Desk Workers 35-55 Back & Evening Relief",
                "target_geo": "DE",
                "cogs": 22.0,
                "shipping_buffer": 8.0,
                "selling_price": 100.0,
            },
            {
                "product_name": "AeroBreathe Magnetic Nasal Relief Kit",
                "keyword": "magnetic nasal strips",
                "sub_niche": "Runners & Better Nighttime Breathing",
                "target_geo": "DE",
                "cogs": 14.0,
                "shipping_buffer": 7.0,
                "selling_price": 84.0,
            },
        ]
        now = utc_now()
        for item in defaults:
            kit = build_storefront_launch_kit(**item)
            conn.execute(
                """
                INSERT OR IGNORE INTO storefront_listings (
                    slug, product_name, keyword, sub_niche, target_geo, currency_symbol,
                    selling_price, compare_at_price, cogs, shipping_buffer, status,
                    accent_color, kit_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'published', ?, ?, ?)
                """,
                (
                    kit["slug"],
                    kit["product_name"],
                    kit["keyword"],
                    kit["sub_niche"],
                    kit["target_geo"],
                    kit["currency_symbol"],
                    kit["selling_price"],
                    kit["compare_at_price"],
                    item["cogs"],
                    item["shipping_buffer"],
                    kit["accent_color"],
                    json.dumps(kit),
                    now,
                ),
            )


def _ensure_db_bootstrapped() -> None:
    global _DB_BOOTSTRAPPED
    if _DB_BOOTSTRAPPED:
        return
    init_db(seed=True)
    _seed_storefront_if_empty()
    _DB_BOOTSTRAPPED = True


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _ensure_db_bootstrapped()
    yield


app = FastAPI(
    title="4SB BrandOS — Test-to-Brand E-Commerce System",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def ensure_serverless_db_ready(request, call_next):
    _ensure_db_bootstrapped()
    return await call_next(request)


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------


class TrendValidateRequest(BaseModel):
    keyword: str = Field(..., min_length=2, max_length=120)
    geo: str = Field(default="GB", min_length=2, max_length=4)


class SaveNicheRequest(BaseModel):
    market: str
    niche: str
    sub_niche: str
    keyword: str
    target_geo: str = "GB"
    consistency_score: float = 0.0
    seasonality_index: float = 0.0
    yoy_growth_pct: float = 0.0
    eu_advantage_score: float = 0.0
    verdict: str = "Review"
    data_source: str = "live"
    trend_series: list[dict[str, Any]] = Field(default_factory=list)
    notes: str = ""


class RedditSearchRequest(BaseModel):
    query: str = ""
    subreddit: str = ""
    demographic_key: str = "women_35_65"
    limit: int = Field(default=12, ge=3, le=25)


class SavePainPointRequest(BaseModel):
    demographic: str
    subreddit: str
    post_title: str
    pain_summary: str
    willingness_score: int = 75
    product_angle: str = ""
    source_url: str = ""
    upvotes: int = 0
    comments_count: int = 0


class PricingEvalRequest(BaseModel):
    cogs: float = Field(..., gt=0)
    shipping_buffer: float = Field(default=8.0, ge=0)
    marketing_expense: float = Field(default=20.0, ge=0)
    custom_selling_price: float | None = None
    private_agent_cogs: float | None = None
    supplier_orders: int = Field(default=200, ge=0)
    supplier_rating: float = Field(default=4.7, ge=0, le=5)
    verified_photos: bool = True
    evergreen_problem: bool = True
    target_geo: str = "DE"
    non_eu_origin: bool = True
    return_rate_pct: float = Field(default=8.0, ge=0, le=50)
    return_handling_cost: float = Field(default=6.0, ge=0)
    product_name: str = ""
    keyword: str = ""
    ad_claims: str = ""
    has_eu_responsible_person: bool = False
    has_mdr_ce_docs: bool = False


class ProductCreateRequest(BaseModel):
    name: str = Field(..., min_length=2)
    sub_niche: str = Field(..., min_length=2)
    target_geo: str = "GB"
    cogs: float = Field(..., gt=0)
    shipping_buffer: float = 8.0
    marketing_expense: float = 20.0
    selling_price: float | None = None
    private_agent_cogs: float | None = None
    supplier_orders: int = 200
    supplier_rating: float = 4.7
    verified_photos: bool = True
    evergreen_problem: bool = True
    sourcing_stage: str = "test_cj_zendrop"
    shopify_ready: bool = False
    email_ltv_ready: bool = False
    notes: str = ""


class ProductPatchRequest(BaseModel):
    sourcing_stage: str | None = None
    shopify_ready: bool | None = None
    email_ltv_ready: bool | None = None
    selling_price: float | None = None
    private_agent_cogs: float | None = None
    notes: str | None = None


class CompetitorCreateRequest(BaseModel):
    brand_name: str = Field(..., min_length=2)
    sub_niche: str
    target_geo: str = "GB"
    website_url: str = ""
    ad_library_url: str = ""
    active_days: int = 45
    offer_hook: str = ""
    market_standard_score: int = 60
    original_copy: str = ""
    rewritten_copy: str = ""
    creatives: dict[str, Any] | None = None
    notes: str = ""


class CompetitorPatchRequest(BaseModel):
    active_days: int | None = None
    offer_hook: str | None = None
    rewritten_copy: str | None = None
    creatives: dict[str, Any] | None = None
    notes: str | None = None


class RewriteCopyRequest(BaseModel):
    original_copy: str = Field(..., min_length=5)
    product_name: str = Field(..., min_length=2)
    offer_hook: str = ""
    target_geo: str = "GB"
    niche_theme: str = "health"


class BlueprintRequest(BaseModel):
    name: str = ""
    product_name: str = Field(..., min_length=2)
    target_geo: str = "GB"
    daily_budget: float = Field(default=70.0, gt=0)
    interests: list[str] = Field(default_factory=list)
    aov: float = Field(default=95.0, gt=0)
    save: bool = True


class SampleAnalyzeRequest(BaseModel):
    breakeven_roas: float = 1.8
    target_roas: float = 2.5
    kill_spend_threshold: float = 50.0


# ---------------------------------------------------------------------------
# Health & Executive Overview
# ---------------------------------------------------------------------------


@app.get("/api/health")
def health_check() -> dict[str, Any]:
    with get_conn() as conn:
        products_count = _scalar_count(conn.execute("SELECT COUNT(*) FROM products").fetchone())
    return {
        "status": "ok",
        "system": "4SB BrandOS",
        "database": "supabase_postgres" if is_postgres() else "sqlite",
        "products_count": products_count,
    }


@app.get("/api/overview")
def get_overview() -> dict[str, Any]:
    with get_conn() as conn:
        niches = [row_to_dict(r) for r in conn.execute("SELECT * FROM niches ORDER BY id DESC").fetchall()]
        pains = [row_to_dict(r) for r in conn.execute("SELECT * FROM pain_points ORDER BY id DESC").fetchall()]
        products = [row_to_dict(r) for r in conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall()]
        competitors = [row_to_dict(r) for r in conn.execute("SELECT * FROM competitors ORDER BY id DESC").fetchall()]
        blueprints = [
            row_to_dict(r) for r in conn.execute("SELECT * FROM campaign_blueprints ORDER BY id DESC").fetchall()
        ]
        latest_snap_row = conn.execute("SELECT * FROM ad_snapshots ORDER BY id DESC LIMIT 1").fetchone()

    latest_snapshot = None
    if latest_snap_row:
        snap = row_to_dict(latest_snap_row)
        snap["summary"] = json.loads(snap.pop("summary_json", "{}"))
        snap.pop("rows_json", None)
        latest_snapshot = snap

    stage_counts = {
        "research": 0,
        "test_cj_zendrop": 0,
        "validated_winner": 0,
        "private_agent_branded": 0,
    }
    avg_price = 0.0
    for p in products:
        st = p.get("sourcing_stage", "research")
        if st in stage_counts:
            stage_counts[st] += 1
        avg_price += float(p.get("selling_price", 0))
    if products:
        avg_price = round(avg_price / len(products), 2)

    eu_niches = sum(1 for n in niches if n.get("target_geo", "GB") != "US")
    evergreen_niches = sum(1 for n in niches if "Strong" in str(n.get("verdict", "")))
    proven_competitors = sum(1 for c in competitors if int(c.get("active_days", 0)) >= 30)

    return {
        "counts": {
            "niches": len(niches),
            "evergreen_niches": evergreen_niches,
            "eu_niches": eu_niches,
            "pain_points": len(pains),
            "products": len(products),
            "competitors": len(competitors),
            "proven_competitors": proven_competitors,
            "blueprints": len(blueprints),
        },
        "avg_selling_price": avg_price,
        "stage_counts": stage_counts,
        "latest_snapshot": latest_snapshot,
        "recent_products": products[:4],
        "recent_niches": niches[:4],
    }


# ---------------------------------------------------------------------------
# Trends & EU Niches
# ---------------------------------------------------------------------------


@app.get("/api/markets")
def api_markets() -> list[dict[str, Any]]:
    return list_market_profiles()


@app.post("/api/trends/validate")
def api_validate_trend(req: TrendValidateRequest) -> dict[str, Any]:
    with get_conn() as conn:
        st = load_runtime_settings(conn)
    return validate_five_year_demand(req.keyword, req.geo, reference_keyword=st["reference_keyword"])


@app.post("/api/trends/upload-csv")
async def api_upload_trends_csv(
    file: UploadFile = File(...),
    geo: str = Form("GB"),
) -> dict[str, Any]:
    raw = await file.read()
    try:
        text = raw.decode("utf-8", errors="replace")
        return parse_google_trends_csv(text, geo=geo)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/trends/trending-rss")
def api_trending_rss(geo: str = "GB") -> dict[str, Any]:
    return fetch_live_trending_rss(geo)


@app.get("/api/niches")
def list_niches() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM niches ORDER BY id DESC").fetchall()
    out = []
    for r in rows:
        d = row_to_dict(r)
        d["trend_series"] = json.loads(d.pop("trend_series_json", "[]"))
        out.append(d)
    return out


@app.post("/api/niches")
def save_niche(req: SaveNicheRequest) -> dict[str, Any]:
    now = utc_now()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO niches (
                market, niche, sub_niche, keyword, target_geo,
                consistency_score, seasonality_index, yoy_growth_pct,
                eu_advantage_score, verdict, data_source, trend_series_json, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                req.market,
                req.niche,
                req.sub_niche,
                req.keyword,
                req.target_geo.upper(),
                req.consistency_score,
                req.seasonality_index,
                req.yoy_growth_pct,
                req.eu_advantage_score,
                req.verdict,
                req.data_source,
                json.dumps(req.trend_series),
                req.notes,
                now,
            ),
        )
        new_id = cur.lastrowid
        row = conn.execute("SELECT * FROM niches WHERE id = ?", (new_id,)).fetchone()
    d = row_to_dict(row)
    d["trend_series"] = json.loads(d.pop("trend_series_json", "[]"))
    return d


@app.delete("/api/niches/{niche_id}")
def delete_niche(niche_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM niches WHERE id = ?", (niche_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Niche not found")
    return {"deleted": True, "id": niche_id}


# ---------------------------------------------------------------------------
# Reddit Pain-Point Miner
# ---------------------------------------------------------------------------


@app.get("/api/reddit/presets")
def api_reddit_presets() -> list[dict[str, Any]]:
    return list_demographic_presets()


@app.post("/api/reddit/search")
def api_reddit_search(req: RedditSearchRequest) -> dict[str, Any]:
    return search_reddit_pain_points(
        query=req.query,
        subreddit=req.subreddit,
        demographic_key=req.demographic_key,
        limit=req.limit,
    )


@app.get("/api/pain-points")
def list_pain_points() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM pain_points ORDER BY id DESC").fetchall()
    return [row_to_dict(r) for r in rows]


@app.post("/api/pain-points")
def save_pain_point(req: SavePainPointRequest) -> dict[str, Any]:
    now = utc_now()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO pain_points (
                demographic, subreddit, post_title, pain_summary,
                willingness_score, product_angle, source_url, upvotes, comments_count, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                req.demographic,
                req.subreddit,
                req.post_title,
                req.pain_summary,
                req.willingness_score,
                req.product_angle,
                req.source_url,
                req.upvotes,
                req.comments_count,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM pain_points WHERE id = ?", (cur.lastrowid,)).fetchone()
    return row_to_dict(row)


@app.delete("/api/pain-points/{pain_id}")
def delete_pain_point(pain_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM pain_points WHERE id = ?", (pain_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Pain point not found")
    return {"deleted": True, "id": pain_id}


# ---------------------------------------------------------------------------
# Product Qualification, Shavaan Pricing Formula & Sourcing Pipeline
# ---------------------------------------------------------------------------


@app.post("/api/pricing/evaluate")
def api_evaluate_pricing(req: PricingEvalRequest) -> dict[str, Any]:
    return evaluate_product_economics(
        cogs=req.cogs,
        shipping_buffer=req.shipping_buffer,
        marketing_expense=req.marketing_expense,
        custom_selling_price=req.custom_selling_price,
        private_agent_cogs=req.private_agent_cogs,
        supplier_orders=req.supplier_orders,
        supplier_rating=req.supplier_rating,
        verified_photos=req.verified_photos,
        evergreen_problem=req.evergreen_problem,
        target_geo=req.target_geo,
        non_eu_origin=req.non_eu_origin,
        return_rate_pct=req.return_rate_pct,
        return_handling_cost=req.return_handling_cost,
        product_name=req.product_name,
        keyword=req.keyword,
        ad_claims=req.ad_claims,
        has_eu_responsible_person=req.has_eu_responsible_person,
        has_mdr_ce_docs=req.has_mdr_ce_docs,
    )


@app.get("/api/products")
def list_products() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
    result = []
    for r in rows:
        d = row_to_dict(r)
        d["economics"] = evaluate_product_economics(
            cogs=float(d["cogs"]),
            shipping_buffer=float(d["shipping_buffer"]),
            marketing_expense=float(d["marketing_expense"]),
            custom_selling_price=float(d["selling_price"]),
            private_agent_cogs=float(d["private_agent_cogs"]),
            supplier_orders=int(d["supplier_orders"]),
            supplier_rating=float(d["supplier_rating"]),
            verified_photos=bool(d["verified_photos"]),
            evergreen_problem=bool(d["evergreen_problem"]),
            target_geo=str(d.get("target_geo") or "DE"),
            product_name=str(d.get("name") or ""),
            keyword=str(d.get("sub_niche") or ""),
        )
        result.append(d)
    return result


@app.post("/api/products")
def create_product(req: ProductCreateRequest) -> dict[str, Any]:
    econ = evaluate_product_economics(
        cogs=req.cogs,
        shipping_buffer=req.shipping_buffer,
        marketing_expense=req.marketing_expense,
        custom_selling_price=req.selling_price,
        private_agent_cogs=req.private_agent_cogs,
        supplier_orders=req.supplier_orders,
        supplier_rating=req.supplier_rating,
        verified_photos=req.verified_photos,
        evergreen_problem=req.evergreen_problem,
        target_geo=req.target_geo,
        product_name=req.name,
        keyword=req.sub_niche,
    )
    now = utc_now()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO products (
                name, sub_niche, target_geo, cogs, shipping_buffer, marketing_expense,
                selling_price, private_agent_cogs, supplier_orders, supplier_rating,
                verified_photos, evergreen_problem, sourcing_stage, shopify_ready,
                email_ltv_ready, qualification_score, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                req.name,
                req.sub_niche,
                req.target_geo.upper(),
                req.cogs,
                req.shipping_buffer,
                req.marketing_expense,
                econ["selling_price"],
                econ["private_label_comparison"]["agent_cogs"],
                req.supplier_orders,
                req.supplier_rating,
                1 if req.verified_photos else 0,
                1 if req.evergreen_problem else 0,
                req.sourcing_stage,
                1 if req.shopify_ready else 0,
                1 if req.email_ltv_ready else 0,
                econ["qualification_score"],
                req.notes,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM products WHERE id = ?", (cur.lastrowid,)).fetchone()
    d = row_to_dict(row)
    d["economics"] = econ
    return d


@app.patch("/api/products/{product_id}")
def update_product(product_id: int, req: ProductPatchRequest) -> dict[str, Any]:
    with get_conn() as conn:
        existing = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Product not found")
        cur_data = row_to_dict(existing)

        sourcing_stage = req.sourcing_stage if req.sourcing_stage is not None else cur_data["sourcing_stage"]
        shopify_ready = (1 if req.shopify_ready else 0) if req.shopify_ready is not None else cur_data["shopify_ready"]
        email_ltv_ready = (1 if req.email_ltv_ready else 0) if req.email_ltv_ready is not None else cur_data["email_ltv_ready"]
        selling_price = req.selling_price if req.selling_price is not None else cur_data["selling_price"]
        private_agent_cogs = req.private_agent_cogs if req.private_agent_cogs is not None else cur_data["private_agent_cogs"]
        notes = req.notes if req.notes is not None else cur_data["notes"]

        econ = evaluate_product_economics(
            cogs=float(cur_data["cogs"]),
            shipping_buffer=float(cur_data["shipping_buffer"]),
            marketing_expense=float(cur_data["marketing_expense"]),
            custom_selling_price=float(selling_price),
            private_agent_cogs=float(private_agent_cogs),
            supplier_orders=int(cur_data["supplier_orders"]),
            supplier_rating=float(cur_data["supplier_rating"]),
            verified_photos=bool(cur_data["verified_photos"]),
            evergreen_problem=bool(cur_data["evergreen_problem"]),
        )

        conn.execute(
            """
            UPDATE products
            SET sourcing_stage = ?, shopify_ready = ?, email_ltv_ready = ?,
                selling_price = ?, private_agent_cogs = ?, qualification_score = ?, notes = ?
            WHERE id = ?
            """,
            (
                sourcing_stage,
                shopify_ready,
                email_ltv_ready,
                selling_price,
                private_agent_cogs,
                econ["qualification_score"],
                notes,
                product_id,
            ),
        )
        updated = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    d = row_to_dict(updated)
    d["economics"] = econ
    return d


@app.delete("/api/products/{product_id}")
def delete_product(product_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Product not found")
    return {"deleted": True, "id": product_id}


# ---------------------------------------------------------------------------
# Competitor "Market Standard" Vault & 4SB Copy Rewriter
# ---------------------------------------------------------------------------


DEFAULT_CREATIVE_MATRIX = {
    "videos": [
        {"label": "Video 1 — Problem Agitation Hook", "done": False},
        {"label": "Video 2 — Side-by-Side Comparison", "done": False},
        {"label": "Video 3 — Relatable Customer Story (35-65)", "done": False},
        {"label": "Video 4 — Founder / Unboxing Proof", "done": False},
    ],
    "carousels": [
        {"label": "Carousel 1 — 5 Pain Points → 5 Benefits", "done": False},
        {"label": "Carousel 2 — Reviews & Risk-Free Guarantee", "done": False},
    ],
    "statics": [
        {"label": "Static 1 — Clean Us-vs-Them Table", "done": False},
        {"label": "Static 2 — Unbranded Lifestyle Influencer Shot", "done": False},
    ],
}


@app.get("/api/competitors")
def list_competitors() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM competitors ORDER BY id DESC").fetchall()
    out = []
    for r in rows:
        d = row_to_dict(r)
        d["creatives"] = json.loads(d.pop("creatives_json", "{}")) or DEFAULT_CREATIVE_MATRIX
        out.append(d)
    return out


@app.post("/api/competitors")
def create_competitor(req: CompetitorCreateRequest) -> dict[str, Any]:
    now = utc_now()
    creatives = req.creatives or DEFAULT_CREATIVE_MATRIX
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO competitors (
                brand_name, sub_niche, target_geo, website_url, ad_library_url,
                active_days, offer_hook, market_standard_score, original_copy,
                rewritten_copy, creatives_json, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                req.brand_name,
                req.sub_niche,
                req.target_geo.upper(),
                req.website_url,
                req.ad_library_url,
                req.active_days,
                req.offer_hook,
                req.market_standard_score,
                req.original_copy,
                req.rewritten_copy,
                json.dumps(creatives),
                req.notes,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM competitors WHERE id = ?", (cur.lastrowid,)).fetchone()
    d = row_to_dict(row)
    d["creatives"] = json.loads(d.pop("creatives_json", "{}"))
    return d


@app.patch("/api/competitors/{comp_id}")
def update_competitor(comp_id: int, req: CompetitorPatchRequest) -> dict[str, Any]:
    with get_conn() as conn:
        existing = conn.execute("SELECT * FROM competitors WHERE id = ?", (comp_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Competitor not found")
        cur_data = row_to_dict(existing)

        active_days = req.active_days if req.active_days is not None else cur_data["active_days"]
        offer_hook = req.offer_hook if req.offer_hook is not None else cur_data["offer_hook"]
        rewritten_copy = req.rewritten_copy if req.rewritten_copy is not None else cur_data["rewritten_copy"]
        creatives_json = json.dumps(req.creatives) if req.creatives is not None else cur_data["creatives_json"]
        notes = req.notes if req.notes is not None else cur_data["notes"]

        conn.execute(
            """
            UPDATE competitors
            SET active_days = ?, offer_hook = ?, rewritten_copy = ?, creatives_json = ?, notes = ?
            WHERE id = ?
            """,
            (active_days, offer_hook, rewritten_copy, creatives_json, notes, comp_id),
        )
        row = conn.execute("SELECT * FROM competitors WHERE id = ?", (comp_id,)).fetchone()
    d = row_to_dict(row)
    d["creatives"] = json.loads(d.pop("creatives_json", "{}"))
    return d


@app.delete("/api/competitors/{comp_id}")
def delete_competitor(comp_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM competitors WHERE id = ?", (comp_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Competitor not found")
    return {"deleted": True, "id": comp_id}


@app.post("/api/competitors/rewrite-copy")
def api_rewrite_copy(req: RewriteCopyRequest) -> dict[str, Any]:
    return rewrite_copy_with_emojis(
        original_copy=req.original_copy,
        product_name=req.product_name,
        offer_hook=req.offer_hook,
        target_geo=req.target_geo,
        niche_theme=req.niche_theme,
    )


# ---------------------------------------------------------------------------
# Meta 4SB Campaign Architect & Kill/Scale CSV Engine
# ---------------------------------------------------------------------------


@app.post("/api/meta/blueprint")
def api_create_blueprint(req: BlueprintRequest) -> dict[str, Any]:
    bp = generate_4sb_blueprint(
        product_name=req.product_name,
        target_geo=req.target_geo,
        daily_budget=req.daily_budget,
        interests=req.interests,
        aov=req.aov,
    )
    saved_id = None
    if req.save:
        bp_name = req.name.strip() or f"4SB Launch · {req.product_name} ({req.target_geo.upper()})"
        with get_conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO campaign_blueprints (
                    name, product_name, target_geo, daily_budget, cold_budget,
                    retargeting_budget, blueprint_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    bp_name,
                    req.product_name,
                    req.target_geo.upper(),
                    bp["daily_budget"],
                    bp["cold_budget"],
                    bp["retargeting_budget"],
                    json.dumps(bp),
                    utc_now(),
                ),
            )
            saved_id = cur.lastrowid
    return {"id": saved_id, "blueprint": bp}


@app.get("/api/meta/blueprints")
def list_blueprints() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM campaign_blueprints ORDER BY id DESC").fetchall()
    out = []
    for r in rows:
        d = row_to_dict(r)
        d["blueprint"] = json.loads(d.pop("blueprint_json", "{}"))
        out.append(d)
    return out


@app.delete("/api/meta/blueprints/{bp_id}")
def delete_blueprint(bp_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM campaign_blueprints WHERE id = ?", (bp_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Blueprint not found")
    return {"deleted": True, "id": bp_id}


def _persist_ad_snapshot(filename: str, analysis: dict[str, Any]) -> dict[str, Any]:
    s = analysis["summary"]
    now = utc_now()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO ad_snapshots (
                filename, uploaded_at, total_spend, total_revenue, blended_roas,
                kill_count, scale_count, hold_count, warning_count, summary_json, rows_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                filename,
                now,
                s["total_spend"],
                s["total_revenue"],
                s["blended_roas"],
                s["kill_count"],
                s["scale_count"],
                s["hold_count"],
                s["warning_count"],
                json.dumps(s),
                json.dumps(analysis["rows"]),
            ),
        )
        snap_id = cur.lastrowid
    return {
        "id": snap_id,
        "filename": filename,
        "uploaded_at": now,
        "summary": s,
        "rows": analysis["rows"],
    }


@app.post("/api/meta/analyze-csv")
async def api_analyze_meta_csv(
    file: UploadFile = File(...),
    breakeven_roas: float = Form(1.8),
    target_roas: float = Form(2.5),
    kill_spend_threshold: float = Form(50.0),
) -> dict[str, Any]:
    raw = await file.read()
    try:
        text = raw.decode("utf-8", errors="replace")
        analysis = analyze_meta_ads_csv(
            text,
            breakeven_roas=breakeven_roas,
            target_roas=target_roas,
            kill_spend_threshold=kill_spend_threshold,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _persist_ad_snapshot(file.filename or "meta_ads_export.csv", analysis)


@app.post("/api/meta/analyze-sample")
def api_analyze_sample(req: SampleAnalyzeRequest) -> dict[str, Any]:
    if not SAMPLE_CSV_PATH.exists():
        raise HTTPException(status_code=404, detail="Sample Meta Ads CSV not found")
    text = SAMPLE_CSV_PATH.read_text(encoding="utf-8")
    analysis = analyze_meta_ads_csv(
        text,
        breakeven_roas=req.breakeven_roas,
        target_roas=req.target_roas,
        kill_spend_threshold=req.kill_spend_threshold,
    )
    return _persist_ad_snapshot("sample_meta_ads_export.csv", analysis)


@app.get("/api/meta/snapshots")
def list_snapshots() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, filename, uploaded_at, total_spend, total_revenue,
                   blended_roas, kill_count, scale_count, hold_count, warning_count
            FROM ad_snapshots ORDER BY id DESC LIMIT 20
            """
        ).fetchall()
    return [row_to_dict(r) for r in rows]


@app.get("/api/meta/snapshots/{snap_id}")
def get_snapshot(snap_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM ad_snapshots WHERE id = ?", (snap_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Snapshot not found")
    d = row_to_dict(row)
    d["summary"] = json.loads(d.pop("summary_json", "{}"))
    d["rows"] = json.loads(d.pop("rows_json", "[]"))
    return d


@app.delete("/api/meta/snapshots/{snap_id}")
def delete_snapshot(snap_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM ad_snapshots WHERE id = ?", (snap_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Snapshot not found")
    return {"deleted": True, "id": snap_id}


# ---------------------------------------------------------------------------
# Centralized System Settings (Meta API Version, Reference Anchor, Weights)
# ---------------------------------------------------------------------------


class SettingsPatchRequest(BaseModel):
    meta_api_version: str | None = None
    reference_keyword: str | None = None
    default_return_rate_pct: float | None = Field(default=None, ge=0, le=50)
    eu_parcel_duty_eur: float | None = Field(default=None, ge=0, le=50)
    weights: dict[str, float] | None = None


@app.get("/api/settings")
def api_get_settings() -> dict[str, Any]:
    with get_conn() as conn:
        st = load_runtime_settings(conn)
    return {
        **st,
        "meta_endpoint": get_meta_ads_archive_url(st["meta_api_version"]),
        "env_token_configured": has_meta_token_configured(),
        "google_trends_api": GOOGLE_TRENDS_API_STATUS,
        "country_tax_profiles": COUNTRY_TAX_PROFILES,
    }


@app.patch("/api/settings")
def api_patch_settings(req: SettingsPatchRequest) -> dict[str, Any]:
    now = utc_now()
    with get_conn() as conn:
        if req.meta_api_version is not None and req.meta_api_version.strip():
            ver = req.meta_api_version.strip()
            if not ver.startswith("v"):
                ver = f"v{ver}"
            save_runtime_setting(conn, "meta_api_version", ver, now)
        if req.reference_keyword is not None and req.reference_keyword.strip():
            save_runtime_setting(conn, "reference_keyword", req.reference_keyword.strip().lower(), now)
        if req.default_return_rate_pct is not None:
            save_runtime_setting(conn, "default_return_rate_pct", req.default_return_rate_pct, now)
        if req.eu_parcel_duty_eur is not None:
            save_runtime_setting(conn, "eu_parcel_duty_eur", req.eu_parcel_duty_eur, now)
        if req.weights is not None:
            save_runtime_setting(conn, "weights", req.weights, now)
            save_runtime_setting(conn, "weights_source", "manual_override", now)
        st = load_runtime_settings(conn)
    return {
        **st,
        "meta_endpoint": get_meta_ads_archive_url(st["meta_api_version"]),
        "env_token_configured": has_meta_token_configured(),
        "google_trends_api": GOOGLE_TRENDS_API_STATUS,
        "country_tax_profiles": COUNTRY_TAX_PROFILES,
    }


# ---------------------------------------------------------------------------
# EU Compliance Gate (GPSR Responsible Person + MDR Medical Devices + CE)
# ---------------------------------------------------------------------------


class ComplianceAuditRequest(BaseModel):
    product_name: str
    keyword: str = ""
    ad_claims: str = ""
    target_geo: str = "DE"
    non_eu_seller: bool = True
    has_eu_responsible_person: bool = False
    has_mdr_ce_docs: bool = False


@app.post("/api/compliance/audit")
def api_compliance_audit(req: ComplianceAuditRequest) -> dict[str, Any]:
    return evaluate_eu_compliance(
        product_name=req.product_name,
        keyword=req.keyword,
        ad_claims=req.ad_claims,
        target_geo=req.target_geo,
        non_eu_seller=req.non_eu_seller,
        has_eu_responsible_person=req.has_eu_responsible_person,
        has_mdr_ce_docs=req.has_mdr_ce_docs,
    )


# ---------------------------------------------------------------------------
# 90-Day Trending Evergreen Radar v2 & Meta EU Ad Library Cross-Scorer
# ---------------------------------------------------------------------------


class WatchlistCreateRequest(BaseModel):
    keyword: str = Field(..., min_length=2, max_length=120)
    category: str = "Health & Mobility"
    sub_niche: str = ""
    est_cogs: float = Field(default=18.0, gt=0)


class RadarScanRequest(BaseModel):
    geo: str = "DE"
    category: str = "All"
    custom_keywords: list[str] = Field(default_factory=list)


class MetaEuScanRequest(BaseModel):
    keyword: str = Field(..., min_length=2, max_length=120)
    geo: str = "DE"
    access_token: str = ""
    min_active_days: int = Field(default=30, ge=1, le=365)
    limit: int = Field(default=60, ge=10, le=100)
    include_graveyard: bool = True


class SampleEuAdsRequest(BaseModel):
    default_geo: str = "DE"
    min_active_days: int = Field(default=30, ge=1, le=365)


def _persist_radar_scan(scan: dict[str, Any], category: str = "All") -> dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO radar_scans (mode, target_geo, category, scanned_at, summary_json, items_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                scan.get("mode", "trends_90d"),
                scan.get("target_geo", "DE"),
                category,
                scan.get("scanned_at", utc_now()),
                json.dumps(scan.get("summary", {})),
                json.dumps(scan.get("items", [])),
            ),
        )
        scan_id = cur.lastrowid
    return {"id": scan_id, **scan}


def _get_watchlist_keywords(conn: Any) -> set[str]:
    rows = conn.execute("SELECT keyword FROM radar_watchlist").fetchall()
    return {str(r["keyword"]).strip().lower() for r in rows}


@app.get("/api/radar/meta-status")
def api_radar_meta_status() -> dict[str, Any]:
    with get_conn() as conn:
        st = load_runtime_settings(conn)
    return {
        "env_token_configured": has_meta_token_configured(),
        "meta_api_version": st["meta_api_version"],
        "endpoint": get_meta_ads_archive_url(st["meta_api_version"]),
        "reference_keyword": st["reference_keyword"],
        "weights": st["weights"],
        "weights_source": st["weights_source"],
        "eu_dsa_note": "EU DSA exposes BOTH active and inactive (1-year Ad Graveyard) commercial ads across EU countries via Meta Graph API.",
    }


@app.get("/api/radar/watchlist")
def list_radar_watchlist() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM radar_watchlist ORDER BY id DESC").fetchall()
    return [row_to_dict(r) for r in rows]


@app.post("/api/radar/watchlist")
def add_radar_watchlist(req: WatchlistCreateRequest) -> dict[str, Any]:
    kw = req.keyword.strip().lower()
    now = utc_now()
    with get_conn() as conn:
        existing = conn.execute("SELECT * FROM radar_watchlist WHERE lower(keyword) = ?", (kw,)).fetchone()
        if existing:
            raise HTTPException(status_code=400, detail=f"'{kw}' is already in your radar watchlist.")
        cur = conn.execute(
            """
            INSERT INTO radar_watchlist (keyword, category, sub_niche, est_cogs, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (kw, req.category.strip() or "Health & Mobility", req.sub_niche.strip(), req.est_cogs, now),
        )
        row = conn.execute("SELECT * FROM radar_watchlist WHERE id = ?", (cur.lastrowid,)).fetchone()
    return row_to_dict(row)


@app.delete("/api/radar/watchlist/{item_id}")
def delete_radar_watchlist(item_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM radar_watchlist WHERE id = ?", (item_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Watchlist item not found")
    return {"deleted": True, "id": item_id}


@app.post("/api/radar/scan")
def api_run_radar_scan(req: RadarScanRequest) -> dict[str, Any]:
    with get_conn() as conn:
        st = load_runtime_settings(conn)
        if req.custom_keywords:
            items = [
                {"keyword": kw.strip(), "category": "Custom Scan", "sub_niche": "", "est_cogs": 18.0}
                for kw in req.custom_keywords
                if kw.strip()
            ]
            cat = "Custom"
        else:
            rows = conn.execute("SELECT * FROM radar_watchlist ORDER BY id ASC").fetchall()
            items = [row_to_dict(r) for r in rows]
            cat = req.category

    scan = scan_90d_evergreen_radar(
        items,
        geo=req.geo,
        category=cat,
        reference_keyword=st["reference_keyword"],
    )
    return _persist_radar_scan(scan, category=cat)


@app.post("/api/radar/meta-eu-scan")
def api_run_meta_eu_scan(req: MetaEuScanRequest) -> dict[str, Any]:
    with get_conn() as conn:
        st = load_runtime_settings(conn)
        wl_kws = _get_watchlist_keywords(conn)
    try:
        scan = scan_meta_eu_ad_library(
            keyword=req.keyword,
            geo=req.geo,
            access_token=req.access_token,
            min_active_days=req.min_active_days,
            limit=req.limit,
            api_version=st["meta_api_version"],
            include_graveyard=req.include_graveyard,
            reference_keyword=st["reference_keyword"],
            weights=st["weights"],
            existing_watchlist_keywords=wl_kws,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _persist_radar_scan(scan, category=req.keyword.strip())


@app.post("/api/radar/import-ads")
async def api_import_ad_library(
    file: UploadFile = File(...),
    default_geo: str = Form("DE"),
    min_active_days: int = Form(30),
) -> dict[str, Any]:
    raw = await file.read()
    with get_conn() as conn:
        st = load_runtime_settings(conn)
        wl_kws = _get_watchlist_keywords(conn)
    try:
        text = raw.decode("utf-8", errors="replace")
        scan = analyze_ad_library_export(
            text,
            filename=file.filename or "meta_ads_export.csv",
            default_geo=default_geo,
            min_active_days=min_active_days,
            reference_keyword=st["reference_keyword"],
            weights=st["weights"],
            existing_watchlist_keywords=wl_kws,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _persist_radar_scan(scan, category=file.filename or "Import")


@app.post("/api/radar/analyze-sample-ads")
def api_analyze_sample_eu_ads(req: SampleEuAdsRequest) -> dict[str, Any]:
    if not SAMPLE_EU_ADS_PATH.exists():
        raise HTTPException(status_code=404, detail="Sample EU Meta Ads CSV not found")
    with get_conn() as conn:
        st = load_runtime_settings(conn)
        wl_kws = _get_watchlist_keywords(conn)
    text = SAMPLE_EU_ADS_PATH.read_text(encoding="utf-8")
    scan = analyze_ad_library_export(
        text,
        filename="sample_meta_eu_ads.csv",
        default_geo=req.default_geo,
        min_active_days=req.min_active_days,
        reference_keyword=st["reference_keyword"],
        weights=st["weights"],
        existing_watchlist_keywords=wl_kws,
    )
    return _persist_radar_scan(scan, category="Sample EU Ads")


@app.get("/api/radar/scans")
def list_radar_scans() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, mode, target_geo, category, scanned_at, summary_json FROM radar_scans ORDER BY id DESC LIMIT 12"
        ).fetchall()
    out = []
    for r in rows:
        d = row_to_dict(r)
        d["summary"] = json.loads(d.pop("summary_json", "{}"))
        out.append(d)
    return out


@app.get("/api/radar/scans/{scan_id}")
def get_radar_scan(scan_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM radar_scans WHERE id = ?", (scan_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Radar scan not found")
    d = row_to_dict(row)
    d["summary"] = json.loads(d.pop("summary_json", "{}"))
    d["items"] = json.loads(d.pop("items_json", "[]"))
    return d


# ---------------------------------------------------------------------------
# Intelligence Suite: Complaint Miner, Kill Test Cards, Time Machine, Learning Loop, Weekly Digest
# ---------------------------------------------------------------------------


class ComplaintMineRequest(BaseModel):
    keyword: str = Field(..., min_length=2)
    pasted_reviews: str = ""
    include_live_search: bool = True


class KillCardRequest(BaseModel):
    keyword: str = Field(..., min_length=2)
    target_geo: str = "DE"
    cogs: float = Field(default=18.0, gt=0)
    shipping_buffer: float = Field(default=8.0, ge=0)
    selling_price: float | None = None
    return_rate_pct: float = Field(default=8.0, ge=0, le=50)
    complaint_hooks: list[str] | None = None


class TimeMachineRequest(BaseModel):
    geo: str = "DE"
    months_back: int = Field(default=6, ge=3, le=18)


class LogTestOutcomeRequest(BaseModel):
    product_name: str = Field(..., min_length=2)
    keyword: str = Field(..., min_length=2)
    target_geo: str = "DE"
    predicted_meta_signal: float = Field(default=65.0, ge=0, le=100)
    predicted_evergreen_floor: float = Field(default=70.0, ge=0, le=100)
    predicted_momentum_90d: float = Field(default=60.0, ge=0, le=100)
    predicted_survivorship: float = Field(default=70.0, ge=0, le=100)
    ad_spend: float = Field(..., ge=0)
    revenue: float = Field(..., ge=0)
    orders: int = Field(default=0, ge=0)
    outcome: str = Field(default="loser")
    failure_reason: str = ""


class WeeklyDigestRequest(BaseModel):
    target_geo: str = "DE"
    include_time_machine: bool = False


@app.post("/api/intelligence/complaints")
def api_mine_complaints(req: ComplaintMineRequest) -> dict[str, Any]:
    return mine_competitor_complaints(
        keyword=req.keyword,
        pasted_reviews=req.pasted_reviews,
        include_live_search=req.include_live_search,
    )


@app.post("/api/intelligence/kill-card")
def api_generate_kill_card(req: KillCardRequest) -> dict[str, Any]:
    return generate_kill_test_card(
        keyword=req.keyword,
        target_geo=req.target_geo,
        cogs=req.cogs,
        shipping_buffer=req.shipping_buffer,
        selling_price=req.selling_price,
        return_rate_pct=req.return_rate_pct,
        complaint_hooks=req.complaint_hooks,
    )


@app.post("/api/intelligence/time-machine")
def api_time_machine(req: TimeMachineRequest) -> dict[str, Any]:
    with get_conn() as conn:
        st = load_runtime_settings(conn)
        rows = conn.execute("SELECT * FROM radar_watchlist ORDER BY id ASC").fetchall()
    items = [row_to_dict(r) for r in rows]
    return run_time_machine_backtest(
        watchlist_items=items,
        geo=req.geo,
        reference_keyword=st["reference_keyword"],
        months_back=req.months_back,
    )


@app.get("/api/learning/outcomes")
def api_list_learning_outcomes() -> dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM test_outcomes ORDER BY id DESC").fetchall()
        st = load_runtime_settings(conn)
    outcomes = [row_to_dict(r) for r in rows]
    calibration = calibrate_scoring_weights(outcomes)
    return {
        "current_weights": st["weights"],
        "weights_source": st["weights_source"],
        "calibration": calibration,
        "outcomes": outcomes,
    }


@app.post("/api/learning/outcomes")
def api_log_learning_outcome(req: LogTestOutcomeRequest) -> dict[str, Any]:
    real_roas = round(req.revenue / req.ad_spend, 2) if req.ad_spend > 0 else 0.0
    real_cpa = round(req.ad_spend / req.orders, 2) if req.orders > 0 else 0.0
    outcome_clean = req.outcome.strip().lower()
    if outcome_clean not in ("winner", "breakeven", "loser"):
        outcome_clean = "winner" if real_roas >= 2.2 else ("breakeven" if real_roas >= 1.5 else "loser")

    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO test_outcomes (
                product_name, keyword, target_geo,
                predicted_meta_signal, predicted_evergreen_floor, predicted_momentum_90d, predicted_survivorship,
                ad_spend, revenue, orders, real_cpa, real_roas, outcome, failure_reason, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                req.product_name.strip(),
                req.keyword.strip().lower(),
                req.target_geo.upper(),
                req.predicted_meta_signal,
                req.predicted_evergreen_floor,
                req.predicted_momentum_90d,
                req.predicted_survivorship,
                req.ad_spend,
                req.revenue,
                req.orders,
                real_cpa,
                real_roas,
                outcome_clean,
                req.failure_reason.strip(),
                utc_now(),
            ),
        )
        row = conn.execute("SELECT * FROM test_outcomes WHERE id = ?", (cur.lastrowid,)).fetchone()
    return row_to_dict(row)


@app.delete("/api/learning/outcomes/{outcome_id}")
def api_delete_learning_outcome(outcome_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM test_outcomes WHERE id = ?", (outcome_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Outcome not found")
    return {"deleted": True, "id": outcome_id}


@app.post("/api/learning/apply-weights")
def api_apply_calibrated_weights() -> dict[str, Any]:
    now = utc_now()
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM test_outcomes ORDER BY id DESC").fetchall()
        outcomes = [row_to_dict(r) for r in rows]
        cal = calibrate_scoring_weights(outcomes)
        save_runtime_setting(conn, "weights", cal["recommended_weights"], now)
        save_runtime_setting(conn, "weights_source", cal["calibration_confidence"], now)
        st = load_runtime_settings(conn)
    return {
        "applied": True,
        "weights": st["weights"],
        "weights_source": st["weights_source"],
        "calibration": cal,
    }


@app.post("/api/digest/weekly")
def api_generate_weekly_digest(req: WeeklyDigestRequest) -> dict[str, Any]:
    with get_conn() as conn:
        st = load_runtime_settings(conn)
        wl_rows = conn.execute("SELECT * FROM radar_watchlist ORDER BY id ASC").fetchall()
        wl_items = [row_to_dict(r) for r in wl_rows]
        wl_kws = {str(r["keyword"]).strip().lower() for r in wl_items}
        latest_meta_row = conn.execute(
            "SELECT * FROM radar_scans WHERE mode = 'meta_cross_score' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        latest_trends_row = conn.execute(
            "SELECT * FROM radar_scans WHERE mode = 'trends_90d' ORDER BY id DESC LIMIT 1"
        ).fetchone()

    meta_scan = None
    if latest_meta_row:
        md = row_to_dict(latest_meta_row)
        meta_scan = {
            "summary": json.loads(md["summary_json"]),
            "items": json.loads(md["items_json"]),
            "country_gaps": [],
        }
        # Re-hydrate country gaps if needed
        from services.radar_engine import _build_country_gap_matrix
        meta_scan["country_gaps"] = _build_country_gap_matrix(meta_scan["items"])
    elif SAMPLE_EU_ADS_PATH.exists():
        meta_scan = analyze_ad_library_export(
            SAMPLE_EU_ADS_PATH.read_text(encoding="utf-8"),
            filename="sample_meta_eu_ads.csv",
            default_geo=req.target_geo,
            reference_keyword=st["reference_keyword"],
            weights=st["weights"],
            existing_watchlist_keywords=wl_kws,
        )

    trends_scan = None
    if latest_trends_row:
        td = row_to_dict(latest_trends_row)
        trends_scan = {"summary": json.loads(td["summary_json"]), "items": json.loads(td["items_json"])}
    else:
        trends_scan = scan_90d_evergreen_radar(
            wl_items, geo=req.target_geo, reference_keyword=st["reference_keyword"]
        )

    tm = (
        run_time_machine_backtest(wl_items, geo=req.target_geo, reference_keyword=st["reference_keyword"])
        if req.include_time_machine
        else None
    )
    digest = generate_weekly_top3_digest(meta_scan, trends_scan, time_machine=tm, target_geo=req.target_geo)

    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO weekly_digests (generated_at, target_geo, digest_json, markdown_text) VALUES (?, ?, ?, ?)",
            (digest["generated_at"], digest["target_geo"], json.dumps(digest), digest["markdown_text"]),
        )
        digest_id = cur.lastrowid

    return {"id": digest_id, **digest}


@app.get("/api/digest/weekly")
def api_list_weekly_digests() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM weekly_digests ORDER BY id DESC LIMIT 10").fetchall()
    out = []
    for r in rows:
        d = row_to_dict(r)
        parsed = json.loads(d.pop("digest_json", "{}"))
        out.append({"id": d["id"], **parsed})
    return out


# ---------------------------------------------------------------------------
# E-Commerce Storefront Publisher, Launch Kits, Shopify CSV & Live /store Pages
# ---------------------------------------------------------------------------


class PublishStorefrontRequest(BaseModel):
    product_name: str = Field(..., min_length=2)
    keyword: str = Field(..., min_length=2)
    sub_niche: str = ""
    target_geo: str = "DE"
    cogs: float = Field(default=20.0, gt=0)
    shipping_buffer: float = Field(default=8.0, ge=0)
    selling_price: float | None = None
    return_rate_pct: float = Field(default=8.0, ge=0, le=50)
    complaint_fixes: list[str] | None = None
    custom_hooks: list[str] | None = None


def _load_storefront_listings() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM storefront_listings ORDER BY id DESC").fetchall()
    out = []
    for r in rows:
        d = row_to_dict(r)
        d["kit"] = json.loads(d.pop("kit_json", "{}"))
        out.append(d)
    return out


@app.get("/api/storefront/listings")
def api_list_storefront() -> list[dict[str, Any]]:
    return _load_storefront_listings()


@app.post("/api/storefront/publish")
def api_publish_storefront(req: PublishStorefrontRequest) -> dict[str, Any]:
    kit = build_storefront_launch_kit(
        product_name=req.product_name.strip(),
        keyword=req.keyword.strip(),
        sub_niche=req.sub_niche.strip(),
        target_geo=req.target_geo,
        cogs=req.cogs,
        shipping_buffer=req.shipping_buffer,
        selling_price=req.selling_price,
        return_rate_pct=req.return_rate_pct,
        complaint_fixes=req.complaint_fixes,
        custom_hooks=req.custom_hooks,
    )
    now = utc_now()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO storefront_listings (
                slug, product_name, keyword, sub_niche, target_geo, currency_symbol,
                selling_price, compare_at_price, cogs, shipping_buffer, status,
                accent_color, kit_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'published', ?, ?, ?)
            ON CONFLICT(slug) DO UPDATE SET
                product_name = excluded.product_name,
                keyword = excluded.keyword,
                sub_niche = excluded.sub_niche,
                target_geo = excluded.target_geo,
                currency_symbol = excluded.currency_symbol,
                selling_price = excluded.selling_price,
                compare_at_price = excluded.compare_at_price,
                cogs = excluded.cogs,
                shipping_buffer = excluded.shipping_buffer,
                accent_color = excluded.accent_color,
                kit_json = excluded.kit_json,
                created_at = excluded.created_at
            """,
            (
                kit["slug"],
                kit["product_name"],
                kit["keyword"],
                kit["sub_niche"],
                kit["target_geo"],
                kit["currency_symbol"],
                kit["selling_price"],
                kit["compare_at_price"],
                req.cogs,
                req.shipping_buffer,
                kit["accent_color"],
                json.dumps(kit),
                now,
            ),
        )
        row = conn.execute("SELECT * FROM storefront_listings WHERE slug = ?", (kit["slug"],)).fetchone()
    d = row_to_dict(row)
    d["kit"] = json.loads(d.pop("kit_json", "{}"))
    return d


@app.delete("/api/storefront/listings/{listing_id}")
def api_delete_storefront_listing(listing_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM storefront_listings WHERE id = ?", (listing_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Listing not found")
    return {"deleted": True, "id": listing_id}


@app.get("/api/storefront/export-shopify-csv")
def api_export_shopify_csv() -> Response:
    listings = _load_storefront_listings()
    csv_text = export_shopify_products_csv(listings)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="shopify_products_export.csv"'},
    )


def _get_active_pixel_id() -> str:
    try:
        with get_conn() as conn:
            cfg = get_or_init_autopilot_config(conn)
            return resolve_meta_ids(cfg).get("pixel_id") or ""
    except Exception:
        return os.environ.get("META_PIXEL_ID", "").strip()


@app.get("/store", response_class=HTMLResponse)
def customer_storefront_home() -> HTMLResponse:
    listings = _load_storefront_listings()
    return HTMLResponse(content=render_storefront_index(listings, pixel_id=_get_active_pixel_id()))


@app.get("/store/order-success", response_class=HTMLResponse)
def customer_order_success(order: str = "", session_id: str = "") -> HTMLResponse:
    row = None
    with get_conn() as conn:
        if order:
            row = conn.execute("SELECT * FROM storefront_orders WHERE order_number = ?", (order,)).fetchone()
        elif session_id:
            row = conn.execute("SELECT * FROM storefront_orders WHERE stripe_session_id = ?", (session_id,)).fetchone()
    order_dict = row_to_dict(row) if row else None
    return HTMLResponse(content=render_order_success_page(order_dict, order_number=order, pixel_id=_get_active_pixel_id()))


@app.get("/store/p/{slug}", response_class=HTMLResponse)
def customer_storefront_product(slug: str) -> HTMLResponse:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM storefront_listings WHERE slug = ?", (slug,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Product page not found")
    d = row_to_dict(row)
    d["kit"] = json.loads(d.pop("kit_json", "{}"))
    return HTMLResponse(content=render_product_page(d, pixel_id=_get_active_pixel_id()))


@app.get("/lp/{slug}", response_class=HTMLResponse)
def customer_ad_landing_page(slug: str) -> HTMLResponse:
    """Dedicated high-converting Homepage for Meta Ads traffic (/lp/{slug})."""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM storefront_listings WHERE slug = ?", (slug,)).fetchone()
        sm = None
        if row:
            sm = conn.execute(
                "SELECT product_image_url FROM sourcing_matches WHERE listing_slug = ? OR product_name = ? ORDER BY selected DESC, id DESC LIMIT 1",
                (slug, row_to_dict(row)["product_name"]),
            ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Ad landing page not found")
    d = row_to_dict(row)
    d["kit"] = json.loads(d.pop("kit_json", "{}"))
    supplier_img = row_to_dict(sm).get("product_image_url", "") if sm else ""
    return HTMLResponse(
        content=render_ad_landing_page(d, pixel_id=_get_active_pixel_id(), supplier_image_url=supplier_img)
    )


# ---------------------------------------------------------------------------
# Autonomous Autopilot, Sourcing, Ad Creative Factory, Meta Ads & Stripe Checkout
# ---------------------------------------------------------------------------


class AutopilotConfigPatch(BaseModel):
    enabled: bool | None = None
    mode: str | None = None
    kill_switch: bool | None = None
    daily_spend_cap: float | None = Field(default=None, ge=10.0, le=50000.0)
    monthly_spend_cap: float | None = Field(default=None, ge=50.0, le=500000.0)
    min_qualification_score: int | None = Field(default=None, ge=40, le=100)
    max_active_products: int | None = Field(default=None, ge=1, le=20)
    target_geos: list[str] | None = None
    store_base_url: str | None = None
    meta_ad_account_id: str | None = None
    meta_page_id: str | None = None
    meta_instagram_actor_id: str | None = None
    meta_pixel_id: str | None = None
    auto_source_cj: bool | None = None
    auto_publish_store: bool | None = None
    auto_generate_creatives: bool | None = None
    auto_launch_meta: bool | None = None
    auto_optimize_meta: bool | None = None
    auto_fulfill_cj: bool | None = None


class CJSearchRequest(BaseModel):
    keyword: str = Field(..., min_length=2, max_length=120)
    target_geo: str = "DE"
    product_name: str = ""
    listing_slug: str = ""


class CreateCheckoutRequest(BaseModel):
    listing_slug: str
    quantity: int = Field(default=1, ge=1, le=10)
    utm_source: str = ""
    utm_campaign: str = ""
    utm_content: str = ""
    fbclid: str = ""


def _verify_cron_auth(request: Request) -> None:
    expected = os.environ.get("CRON_SECRET", "").strip()
    if not expected:
        raise HTTPException(status_code=503, detail="CRON_SECRET not configured on server")
    auth = request.headers.get("authorization", "").strip()
    if auth != f"Bearer {expected}":
        raise HTTPException(status_code=401, detail="Unauthorized schedule invocation")


@app.get("/api/autopilot/status")
def api_autopilot_status() -> dict[str, Any]:
    with get_conn() as conn:
        cfg = get_or_init_autopilot_config(conn)
        readiness = get_integration_readiness(cfg)
        runs = []
        for r in conn.execute("SELECT * FROM autopilot_runs ORDER BY id DESC LIMIT 20").fetchall():
            d = row_to_dict(r)
            d["summary"] = json.loads(d.pop("summary_json", "{}"))
            runs.append(d)
        actions = []
        for r in conn.execute("SELECT * FROM autopilot_actions ORDER BY id DESC LIMIT 40").fetchall():
            d = row_to_dict(r)
            d["details"] = json.loads(d.pop("details_json", "{}"))
            actions.append(d)
        sourcing = [row_to_dict(r) for r in conn.execute("SELECT * FROM sourcing_matches ORDER BY id DESC LIMIT 25").fetchall()]
        creatives = []
        for r in conn.execute("SELECT * FROM ad_creatives ORDER BY id DESC LIMIT 40").fetchall():
            d = row_to_dict(r)
            d["video_script"] = json.loads(d.pop("video_script_json", "{}"))
            d["preview_png_url"] = f"/api/creatives/{d['id']}/image.png"
            creatives.append(d)
        campaigns = []
        for r in conn.execute("SELECT * FROM meta_campaigns ORDER BY id DESC LIMIT 25").fetchall():
            d = row_to_dict(r)
            d["meta_adset_ids"] = json.loads(d.pop("meta_adset_ids_json", "[]"))
            d["meta_ad_ids"] = json.loads(d.pop("meta_ad_ids_json", "[]"))
            d["raw"] = json.loads(d.pop("raw_json", "{}"))
            campaigns.append(d)
        orders = []
        for r in conn.execute("SELECT * FROM storefront_orders ORDER BY id DESC LIMIT 30").fetchall():
            d = row_to_dict(r)
            d["shipping_address"] = json.loads(d.pop("shipping_address_json", "{}"))
            orders.append(d)
        listings = [
            {
                "slug": row_to_dict(r)["slug"],
                "product_name": row_to_dict(r)["product_name"],
                "target_geo": row_to_dict(r)["target_geo"],
                "selling_price": row_to_dict(r)["selling_price"],
                "currency_symbol": row_to_dict(r)["currency_symbol"],
                "store_url": f"/store/p/{row_to_dict(r)['slug']}",
                "landing_page_url": f"/lp/{row_to_dict(r)['slug']}",
            }
            for r in conn.execute("SELECT slug, product_name, target_geo, selling_price, currency_symbol FROM storefront_listings ORDER BY id DESC").fetchall()
        ]
    return {
        "config": cfg,
        "readiness": readiness,
        "listings": listings,
        "runs": runs,
        "actions": actions,
        "sourcing_matches": sourcing,
        "creatives": creatives,
        "meta_campaigns": campaigns,
        "orders": orders,
    }


@app.patch("/api/autopilot/config")
def api_update_autopilot_config(req: AutopilotConfigPatch) -> dict[str, Any]:
    with get_conn() as conn:
        cfg = update_autopilot_config(conn, req.model_dump(exclude_none=True))
        readiness = get_integration_readiness(cfg)
    return {"config": cfg, "readiness": readiness}


@app.post("/api/autopilot/run/{cycle}")
def api_run_autopilot_cycle(cycle: str) -> dict[str, Any]:
    c = cycle.strip().lower()
    if c == "discovery":
        return run_discovery_and_sourcing_cycle(trigger_source="manual")
    if c == "launch":
        return run_creative_and_launch_cycle(trigger_source="manual")
    if c == "optimize":
        return run_meta_optimizer_cycle(trigger_source="manual")
    if c == "full":
        return run_full_autonomous_cycle(trigger_source="manual")
    raise HTTPException(status_code=400, detail="Cycle must be one of: discovery, launch, optimize, full")


@app.post("/api/autopilot/kill-switch")
def api_autopilot_kill_switch() -> dict[str, Any]:
    return trigger_emergency_kill_switch()


@app.post("/api/autopilot/cron/discovery")
def api_cron_discovery(request: Request) -> dict[str, Any]:
    _verify_cron_auth(request)
    return run_discovery_and_sourcing_cycle(trigger_source="schedule")


@app.post("/api/autopilot/cron/launch")
def api_cron_launch(request: Request) -> dict[str, Any]:
    _verify_cron_auth(request)
    return run_creative_and_launch_cycle(trigger_source="schedule")


@app.post("/api/autopilot/cron/optimize")
def api_cron_optimize(request: Request) -> dict[str, Any]:
    _verify_cron_auth(request)
    return run_meta_optimizer_cycle(trigger_source="schedule")


@app.post("/api/sourcing/cj/search")
def api_cj_search(req: CJSearchRequest) -> dict[str, Any]:
    with get_conn() as conn:
        res = search_cj_products(req.keyword, target_geo=req.target_geo, limit=5, conn=conn)
        saved = []
        if res.get("connected") and res.get("matches"):
            now = utc_now()
            for idx, m in enumerate(res["matches"]):
                cur = conn.execute(
                    """
                    INSERT INTO sourcing_matches (
                        keyword, product_name, listing_slug, supplier_source,
                        cj_pid, cj_vid, supplier_product_name, product_image_url,
                        cj_unit_price, shipping_cost, shipping_days, warehouse_country,
                        target_geo, selected, raw_json, created_at
                    ) VALUES (?, ?, ?, 'cj_dropshipping', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        req.keyword,
                        req.product_name or req.keyword,
                        req.listing_slug,
                        m["cj_pid"],
                        m["cj_vid"],
                        m["supplier_product_name"],
                        m["product_image_url"],
                        m["cj_unit_price"],
                        m["shipping_cost"],
                        m["shipping_days"],
                        m["warehouse_country"],
                        req.target_geo.upper(),
                        1 if idx == 0 else 0,
                        json.dumps(m.get("raw") or {}),
                        now,
                    ),
                )
                saved.append({"id": int(cur.lastrowid or 0), **m})
        return {**res, "saved_matches": saved}


@app.post("/api/creatives/generate/{slug}")
def api_generate_creatives_for_slug(slug: str) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM storefront_listings WHERE slug = ?", (slug,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Storefront listing not found")
        d = row_to_dict(row)
        d["kit"] = json.loads(d.pop("kit_json", "{}"))
        cfg = get_or_init_autopilot_config(conn)
        sm = conn.execute(
            "SELECT product_image_url FROM sourcing_matches WHERE listing_slug = ? OR product_name = ? ORDER BY selected DESC, id DESC LIMIT 1",
            (slug, d["product_name"]),
        ).fetchone()
        supplier_img = row_to_dict(sm).get("product_image_url", "") if sm else d["kit"].get("product_image_url", "")
        pain_rows = [row_to_dict(r)["pain_summary"] for r in conn.execute("SELECT pain_summary FROM pain_points ORDER BY id DESC LIMIT 5").fetchall()]
        pack = build_4sb_creative_pack(d, base_url=cfg["store_base_url"], pain_points=pain_rows, supplier_image_url=supplier_img)

        conn.execute("DELETE FROM ad_creatives WHERE listing_slug = ? AND status IN ('ready', 'rendering')", (slug,))
        now = utc_now()
        created = []
        for item in pack:
            cur = conn.execute(
                """
                INSERT INTO ad_creatives (
                    listing_slug, product_name, target_geo, creative_type, angle_name,
                    hook, primary_text, headline, cta, media_url, render_provider,
                    render_job_id, video_script_json, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["listing_slug"],
                    item["product_name"],
                    item["target_geo"],
                    item["creative_type"],
                    item["angle_name"],
                    item["hook"],
                    item["primary_text"],
                    item["headline"],
                    item["cta"],
                    item["media_url"],
                    item["render_provider"],
                    item["render_job_id"],
                    json.dumps(item.get("video_script") or {}),
                    item["status"],
                    now,
                ),
            )
            cid = int(cur.lastrowid or 0)
            created.append({"id": cid, "preview_png_url": f"/api/creatives/{cid}/image.png", **item})
    return {"slug": slug, "count": len(created), "creatives": created}


class RenderVideoRequest(BaseModel):
    prefer_mode: str = "auto"


@app.post("/api/creatives/{creative_id}/render-video")
def api_render_video_creative(creative_id: int, req: RenderVideoRequest | None = None) -> dict[str, Any]:
    """Trigger Option A pay-as-you-go 9:16 MP4 ad render via fal.ai + Shotstack."""
    mode = (req.prefer_mode if req else "auto") or "auto"
    with get_conn() as conn:
        cfg = get_or_init_autopilot_config(conn)
        return trigger_video_render_for_creative(conn, creative_id, base_url=cfg["store_base_url"], prefer_mode=mode)


@app.post("/api/creatives/sync-renders")
def api_sync_video_renders() -> dict[str, Any]:
    """Poll pending fal.ai and Shotstack renders and advance finished videos to ready."""
    with get_conn() as conn:
        cfg = get_or_init_autopilot_config(conn)
        return sync_pending_video_renders(conn, base_url=cfg["store_base_url"])


@app.post("/api/webhooks/fal")
async def api_fal_webhook(request: Request, creative_id: int = 0, token: str = "") -> dict[str, Any]:
    """Receive fal.ai completion webhook and automatically chain into Shotstack (voiceover + captions)."""
    if creative_id <= 0 or not verify_webhook_token(creative_id, token):
        raise HTTPException(status_code=401, detail="Invalid fal.ai webhook token")
    body = await request.json()
    payload = body.get("payload") if isinstance(body.get("payload"), dict) else body
    video_obj = (payload or {}).get("video") or ((payload or {}).get("data") or {}).get("video") or {}
    video_url = str(video_obj.get("url") or "")
    with get_conn() as conn:
        cfg = get_or_init_autopilot_config(conn)
        res = handle_fal_video_completed(conn, creative_id, video_url, base_url=cfg["store_base_url"])
    return {"received": True, "creative_id": creative_id, **res}


@app.post("/api/webhooks/shotstack")
async def api_shotstack_webhook(request: Request, creative_id: int = 0, token: str = "") -> dict[str, Any]:
    """Receive Shotstack completion webhook and mark the hosted 9:16 MP4 ad creative ready for Meta Ads."""
    if creative_id <= 0 or not verify_webhook_token(creative_id, token):
        raise HTTPException(status_code=401, detail="Invalid Shotstack webhook token")
    body = await request.json()
    status = str(body.get("status") or "").lower()
    video_url = str(body.get("url") or "")
    with get_conn() as conn:
        row = conn.execute("SELECT video_script_json FROM ad_creatives WHERE id = ?", (creative_id,)).fetchone()
        if not row:
            return {"received": True, "ignored": "creative_not_found"}
        script_obj = json.loads(row_to_dict(row).get("video_script_json") or "{}")
        meta = script_obj.get("render_meta") or {}
        if status == "done" and video_url:
            meta["stage"] = "completed"
            script_obj["render_meta"] = meta
            conn.execute(
                "UPDATE ad_creatives SET media_url = ?, video_script_json = ?, status = 'ready' WHERE id = ?",
                (video_url, json.dumps(script_obj), creative_id),
            )
            return {"received": True, "creative_id": creative_id, "status": "ready", "media_url": video_url}
        meta["stage"] = f"shotstack_{status or 'failed'}"
        meta["error"] = str(body.get("error") or "")
        script_obj["render_meta"] = meta
        conn.execute(
            "UPDATE ad_creatives SET video_script_json = ?, status = 'ready' WHERE id = ?",
            (json.dumps(script_obj), creative_id),
        )
    return {"received": True, "creative_id": creative_id, "status": status}


@app.get("/api/creatives/{creative_id}/image.png")
def api_creative_png(creative_id: int) -> Response:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM ad_creatives WHERE id = ?", (creative_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Creative not found")
        c = row_to_dict(row)
        listing = conn.execute("SELECT * FROM storefront_listings WHERE slug = ?", (c["listing_slug"],)).fetchone()
        ld = row_to_dict(listing) if listing else {}
    sym = ld.get("currency_symbol") or "€"
    price_val = float(ld.get("selling_price") or 99.0)
    png = render_static_ad_png(
        product_name=c["product_name"],
        hook=c.get("hook") or c["product_name"],
        headline=c.get("headline") or c["product_name"],
        price_label=f"{sym}{price_val:.0f} · VAT Included",
        accent_hex=ld.get("accent_color") or "#115e49",
        supplier_image_url=c.get("media_url") if str(c.get("media_url") or "").startswith("http") and not str(c.get("media_url") or "").endswith(".mp4") else "",
    )
    return Response(content=png, media_type="image/png", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/api/creatives/preview/{slug}.png")
def api_slug_preview_png(slug: str) -> Response:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM storefront_listings WHERE slug = ?", (slug,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Listing not found")
        ld = row_to_dict(row)
        kit = json.loads(ld.get("kit_json") or "{}")
    sym = ld.get("currency_symbol") or "€"
    png = render_static_ad_png(
        product_name=ld["product_name"],
        hook=kit.get("tagline") or f"Upgrade Your Daily {ld['keyword'].title()}",
        headline=f"{ld['product_name']} · 60-Day Home Trial",
        price_label=f"{sym}{float(ld['selling_price']):.0f} · VAT Included",
        accent_hex=ld.get("accent_color") or "#115e49",
        supplier_image_url=kit.get("product_image_url") or "",
    )
    return Response(content=png, media_type="image/png", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/api/brand/logo.png")
def api_brand_logo_png() -> Response:
    return Response(
        content=render_logo_png(1024),
        media_type="image/png",
        headers={
            "Cache-Control": "public, max-age=86400",
            "Content-Disposition": 'inline; filename="nordhaus-wellness-logo-1024.png"',
        },
    )


@app.get("/api/brand/logo.svg")
def api_brand_logo_svg() -> Response:
    return Response(
        content=build_logo_svg(),
        media_type="image/svg+xml",
        headers={
            "Cache-Control": "public, max-age=86400",
            "Content-Disposition": 'inline; filename="nordhaus-wellness-logo.svg"',
        },
    )


@app.get("/api/brand/cover.png")
def api_brand_cover_png() -> Response:
    return Response(
        content=render_cover_png(1640, 624),
        media_type="image/png",
        headers={
            "Cache-Control": "public, max-age=86400",
            "Content-Disposition": 'inline; filename="nordhaus-wellness-cover-1640x624.png"',
        },
    )


@app.get("/api/brand/cover.svg")
def api_brand_cover_svg() -> Response:
    return Response(
        content=build_cover_svg(),
        media_type="image/svg+xml",
        headers={
            "Cache-Control": "public, max-age=86400",
            "Content-Disposition": 'inline; filename="nordhaus-wellness-cover.svg"',
        },
    )


@app.post("/api/checkout/create-session")
def api_create_checkout_session(req: CreateCheckoutRequest, request: Request) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM storefront_listings WHERE slug = ?", (req.listing_slug,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Product not found")
        listing = row_to_dict(row)
        kit = json.loads(listing.get("kit_json") or "{}")
        cfg = get_or_init_autopilot_config(conn)
        sm = conn.execute(
            "SELECT product_image_url FROM sourcing_matches WHERE listing_slug = ? OR product_name = ? ORDER BY selected DESC, id DESC LIMIT 1",
            (req.listing_slug, listing["product_name"]),
        ).fetchone()
        img_url = row_to_dict(sm).get("product_image_url", "") if sm else kit.get("product_image_url", "")

        order_number = f"NH-{uuid.uuid4().hex[:8].upper()}"
        base_url = cfg.get("store_base_url") or str(request.base_url).rstrip("/")
        res = create_stripe_checkout_session(
            listing=listing,
            order_number=order_number,
            quantity=req.quantity,
            base_url=base_url,
            utm={
                "utm_source": req.utm_source,
                "utm_campaign": req.utm_campaign,
                "utm_content": req.utm_content,
                "fbclid": req.fbclid,
            },
            product_image_url=img_url,
        )
        if not res.get("ok"):
            return res

        unit_price = float(listing["selling_price"])
        conn.execute(
            """
            INSERT INTO storefront_orders (
                order_number, stripe_session_id, listing_slug, product_name,
                quantity, unit_price, total_amount, currency,
                payment_status, fulfillment_status, utm_source, utm_campaign,
                utm_content, fbclid, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', 'unfulfilled', ?, ?, ?, ?, ?)
            """,
            (
                order_number,
                res["session_id"],
                req.listing_slug,
                listing["product_name"],
                req.quantity,
                unit_price,
                round(unit_price * req.quantity, 2),
                res["currency"],
                req.utm_source,
                req.utm_campaign,
                req.utm_content,
                req.fbclid,
                utc_now(),
            ),
        )
    return {"ok": True, "order_number": order_number, "checkout_url": res["checkout_url"], "currency": res["currency"]}


@app.post("/api/webhooks/stripe")
async def api_stripe_webhook(request: Request) -> dict[str, Any]:
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")
    secret = os.environ.get("STRIPE_WEBHOOK_SECRET", "").strip()
    if secret and not verify_stripe_webhook_signature(payload, sig, secret):
        raise HTTPException(status_code=400, detail="Invalid Stripe webhook signature")

    event = json.loads(payload.decode("utf-8"))
    if event.get("type") != "checkout.session.completed":
        return {"received": True, "ignored": event.get("type")}

    session = (event.get("data") or {}).get("object") or {}
    meta = session.get("metadata") or {}
    order_number = meta.get("order_number") or session.get("client_reference_id") or ""
    if not order_number:
        return {"received": True, "ignored": "no_order_number"}

    cust = session.get("customer_details") or {}
    shipping = session.get("shipping_details") or {}
    addr = shipping.get("address") or cust.get("address") or {}
    addr_payload = {
        "line1": addr.get("line1", ""),
        "line2": addr.get("line2", ""),
        "city": addr.get("city", ""),
        "state": addr.get("state", ""),
        "postal_code": addr.get("postal_code", ""),
        "country": addr.get("country", "DE"),
        "phone": cust.get("phone", ""),
    }

    with get_conn() as conn:
        row = conn.execute("SELECT * FROM storefront_orders WHERE order_number = ?", (order_number,)).fetchone()
        if not row:
            return {"received": True, "ignored": "order_not_found"}
        order = row_to_dict(row)
        cfg = get_or_init_autopilot_config(conn)

        conn.execute(
            """
            UPDATE storefront_orders
            SET payment_status = 'paid',
                stripe_payment_intent = ?,
                customer_email = ?,
                customer_name = ?,
                shipping_address_json = ?
            WHERE order_number = ?
            """,
            (
                str(session.get("payment_intent") or ""),
                str(cust.get("email") or ""),
                str(shipping.get("name") or cust.get("name") or ""),
                json.dumps(addr_payload),
                order_number,
            ),
        )
        order["customer_email"] = str(cust.get("email") or "")
        order["customer_name"] = str(shipping.get("name") or cust.get("name") or "")
        order["shipping_address"] = addr_payload

        # 1. Fire Meta Conversions API (CAPI) Purchase event
        pixel_id = resolve_meta_ids(cfg).get("pixel_id") or ""
        capi_sent = 0
        if pixel_id:
            lp_url = f"{cfg['store_base_url'].rstrip('/')}/lp/{order['listing_slug']}"
            capi_res = send_meta_capi_purchase(pixel_id, order, lp_url)
            if capi_res.get("sent"):
                capi_sent = 1
                conn.execute("UPDATE storefront_orders SET capi_sent = 1 WHERE order_number = ?", (order_number,))

        # 2. Auto-fulfill via CJ Dropshipping API if enabled & mapped
        cj_status = "unfulfilled"
        cj_order_id = ""
        if int(cfg.get("auto_fulfill_cj") or 0) == 1:
            sm = conn.execute(
                "SELECT cj_vid FROM sourcing_matches WHERE (listing_slug = ? OR product_name = ?) AND cj_vid != '' ORDER BY selected DESC, id DESC LIMIT 1",
                (order["listing_slug"], order["product_name"]),
            ).fetchone()
            cj_vid = row_to_dict(sm).get("cj_vid", "") if sm else ""
            if cj_vid:
                cj_res = create_cj_fulfillment_order(order, cj_vid, conn=conn)
                if cj_res.get("ok"):
                    cj_status = "submitted_cj"
                    cj_order_id = cj_res.get("cj_order_id", "")
                    conn.execute(
                        "UPDATE storefront_orders SET fulfillment_status = ?, cj_order_id = ? WHERE order_number = ?",
                        (cj_status, cj_order_id, order_number),
                    )

    return {"received": True, "order_number": order_number, "capi_sent": bool(capi_sent), "cj_order_id": cj_order_id}


# ---------------------------------------------------------------------------
# Serve Compiled React SPA (when frontend/dist exists)
# ---------------------------------------------------------------------------

if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    import hashlib as _hashlib

    def _serve_spa_index() -> HTMLResponse:
        index_html = FRONTEND_DIST / "index.html"
        if not index_html.exists():
            raise HTTPException(status_code=404, detail="Frontend not built yet")
        content = index_html.read_text(encoding="utf-8")
        content_etag = f'"{_hashlib.sha256(content.encode("utf-8")).hexdigest()[:24]}"'
        return HTMLResponse(
            content=content,
            headers={
                "Cache-Control": "no-cache, no-store, must-revalidate",
                "Pragma": "no-cache",
                "Expires": "0",
                "ETag": content_etag,
            },
        )

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        if full_path and full_path != "index.html":
            target = FRONTEND_DIST / full_path
            if target.exists() and target.is_file():
                return FileResponse(str(target))
        return _serve_spa_index()


