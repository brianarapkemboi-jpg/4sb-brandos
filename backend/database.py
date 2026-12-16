"""Dual-backend database layer: Supabase PostgreSQL (via DATABASE_URL) + local SQLite fallback."""

from __future__ import annotations

import json
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()

# On read-only serverless runtimes (e.g. Vercel without DATABASE_URL), store fallback SQLite in /tmp
_default_sqlite_path = (
    "/tmp/ecom_4sb.db"
    if os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
    else str(Path(__file__).resolve().parent / "ecom_4sb.db")
)

DB_PATH = Path(os.environ.get("ECOM_4SB_DB_PATH", _default_sqlite_path))


def is_postgres() -> bool:
    url = os.environ.get("DATABASE_URL", "").strip()
    return url.startswith("postgres://") or url.startswith("postgresql://")


def get_database_url() -> str:
    url = os.environ.get("DATABASE_URL", "").strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    return url


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def adapt_sql_for_postgres(sql: str) -> str:
    """Translate SQLite-flavored SQL statements to valid PostgreSQL syntax."""
    out = sql.strip()
    # Replace parameter placeholders ? -> %s
    out = out.replace("?", "%s")
    # AUTOINCREMENT -> SERIAL
    out = re.sub(r"INTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT", "SERIAL PRIMARY KEY", out, flags=re.IGNORECASE)
    # INSERT OR IGNORE INTO ... -> INSERT INTO ... ON CONFLICT DO NOTHING
    if re.match(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO\b", out, flags=re.IGNORECASE):
        out = re.sub(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO\b", "INSERT INTO", out, flags=re.IGNORECASE)
        if "ON CONFLICT" not in out.upper():
            out = out.rstrip(";") + " ON CONFLICT DO NOTHING"
    return out


class _PgCursorWrapper:
    """Thin cursor adapter matching sqlite3.Cursor (rowcount, lastrowid, fetchone, fetchall)."""

    def __init__(self, cur: Any, lastrowid: int | None = None):
        self._cur = cur
        self.lastrowid = lastrowid
        self.rowcount = cur.rowcount

    def fetchone(self) -> Any:
        return self._cur.fetchone()

    def fetchall(self) -> list[Any]:
        return self._cur.fetchall()


class _PgConnWrapper:
    """Thin connection adapter so existing sqlite3-style queries run seamlessly on Supabase Postgres."""

    def __init__(self, pg_conn: Any):
        self._conn = pg_conn

    def execute(self, sql: str, params: tuple[Any, ...] | list[Any] | None = None) -> _PgCursorWrapper:
        pg_sql = adapt_sql_for_postgres(sql)
        is_insert = bool(re.match(r"^\s*INSERT\s+INTO\b", pg_sql, flags=re.IGNORECASE))
        wants_id = (
            is_insert
            and "RETURNING" not in pg_sql.upper()
            and "system_settings" not in pg_sql.lower()
            and "ON CONFLICT DO NOTHING" not in pg_sql.upper()
        )
        cur = self._conn.cursor()
        if wants_id:
            pg_sql_ret = pg_sql.rstrip(";") + " RETURNING id"
            cur.execute(pg_sql_ret, params or ())
            row = cur.fetchone()
            last_id = None
            if row:
                last_id = row["id"] if isinstance(row, dict) else row[0]
            return _PgCursorWrapper(cur, lastrowid=last_id)
        cur.execute(pg_sql, params or ())
        return _PgCursorWrapper(cur, lastrowid=None)

    def executemany(self, sql: str, seq_of_params: list[tuple[Any, ...]]) -> None:
        pg_sql = adapt_sql_for_postgres(sql)
        cur = self._conn.cursor()
        cur.executemany(pg_sql, seq_of_params)

    def executescript(self, script_sql: str) -> None:
        pg_script = adapt_sql_for_postgres(script_sql)
        statements = [s.strip() for s in pg_script.split(";") if s.strip()]
        cur = self._conn.cursor()
        for stmt in statements:
            cur.execute(stmt)

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()


def _open_postgres_connection() -> _PgConnWrapper:
    url = get_database_url()
    # Support psycopg (v3) or psycopg2 transparently
    try:
        import psycopg
        from psycopg.rows import dict_row

        conn = psycopg.connect(url, row_factory=dict_row, prepare_threshold=None)
        return _PgConnWrapper(conn)
    except ImportError:
        import psycopg2
        import psycopg2.extras

        conn = psycopg2.connect(url, cursor_factory=psycopg2.extras.RealDictCursor)
        return _PgConnWrapper(conn)


@contextmanager
def get_conn(db_path: Path | None = None) -> Iterator[Any]:
    if is_postgres() and db_path is None:
        conn = _open_postgres_connection()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return

    path = db_path or Path(os.environ.get("ECOM_4SB_DB_PATH", str(DB_PATH)))
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS niches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    market TEXT NOT NULL,
    niche TEXT NOT NULL,
    sub_niche TEXT NOT NULL,
    keyword TEXT NOT NULL,
    target_geo TEXT NOT NULL DEFAULT 'GB',
    consistency_score REAL NOT NULL DEFAULT 0,
    seasonality_index REAL NOT NULL DEFAULT 0,
    yoy_growth_pct REAL NOT NULL DEFAULT 0,
    eu_advantage_score REAL NOT NULL DEFAULT 0,
    verdict TEXT NOT NULL DEFAULT 'Review',
    data_source TEXT NOT NULL DEFAULT 'live',
    trend_series_json TEXT NOT NULL DEFAULT '[]',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pain_points (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    demographic TEXT NOT NULL,
    subreddit TEXT NOT NULL,
    post_title TEXT NOT NULL,
    pain_summary TEXT NOT NULL,
    willingness_score INTEGER NOT NULL DEFAULT 70,
    product_angle TEXT NOT NULL DEFAULT '',
    source_url TEXT NOT NULL DEFAULT '',
    upvotes INTEGER NOT NULL DEFAULT 0,
    comments_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    sub_niche TEXT NOT NULL,
    target_geo TEXT NOT NULL DEFAULT 'GB',
    cogs REAL NOT NULL DEFAULT 15.0,
    shipping_buffer REAL NOT NULL DEFAULT 8.0,
    marketing_expense REAL NOT NULL DEFAULT 20.0,
    selling_price REAL NOT NULL DEFAULT 86.0,
    private_agent_cogs REAL NOT NULL DEFAULT 9.5,
    supplier_orders INTEGER NOT NULL DEFAULT 250,
    supplier_rating REAL NOT NULL DEFAULT 4.7,
    verified_photos INTEGER NOT NULL DEFAULT 1,
    evergreen_problem INTEGER NOT NULL DEFAULT 1,
    sourcing_stage TEXT NOT NULL DEFAULT 'test_cj_zendrop',
    shopify_ready INTEGER NOT NULL DEFAULT 0,
    email_ltv_ready INTEGER NOT NULL DEFAULT 0,
    qualification_score INTEGER NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS competitors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brand_name TEXT NOT NULL,
    sub_niche TEXT NOT NULL,
    target_geo TEXT NOT NULL DEFAULT 'GB',
    website_url TEXT NOT NULL DEFAULT '',
    ad_library_url TEXT NOT NULL DEFAULT '',
    active_days INTEGER NOT NULL DEFAULT 45,
    offer_hook TEXT NOT NULL DEFAULT '',
    market_standard_score INTEGER NOT NULL DEFAULT 55,
    original_copy TEXT NOT NULL DEFAULT '',
    rewritten_copy TEXT NOT NULL DEFAULT '',
    creatives_json TEXT NOT NULL DEFAULT '{}',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ad_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,
    uploaded_at TEXT NOT NULL,
    total_spend REAL NOT NULL DEFAULT 0,
    total_revenue REAL NOT NULL DEFAULT 0,
    blended_roas REAL NOT NULL DEFAULT 0,
    kill_count INTEGER NOT NULL DEFAULT 0,
    scale_count INTEGER NOT NULL DEFAULT 0,
    hold_count INTEGER NOT NULL DEFAULT 0,
    warning_count INTEGER NOT NULL DEFAULT 0,
    summary_json TEXT NOT NULL DEFAULT '{}',
    rows_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS campaign_blueprints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    product_name TEXT NOT NULL,
    target_geo TEXT NOT NULL DEFAULT 'GB',
    daily_budget REAL NOT NULL DEFAULT 70.0,
    cold_budget REAL NOT NULL DEFAULT 60.0,
    retargeting_budget REAL NOT NULL DEFAULT 10.0,
    blueprint_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS radar_watchlist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL DEFAULT 'Health & Mobility',
    sub_niche TEXT NOT NULL DEFAULT '',
    est_cogs REAL NOT NULL DEFAULT 18.0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS radar_scans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mode TEXT NOT NULL DEFAULT 'trends_90d',
    target_geo TEXT NOT NULL DEFAULT 'GB',
    category TEXT NOT NULL DEFAULT 'All',
    scanned_at TEXT NOT NULL,
    summary_json TEXT NOT NULL DEFAULT '{}',
    items_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS system_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS test_outcomes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_name TEXT NOT NULL,
    keyword TEXT NOT NULL,
    target_geo TEXT NOT NULL DEFAULT 'DE',
    predicted_meta_signal REAL NOT NULL DEFAULT 60,
    predicted_evergreen_floor REAL NOT NULL DEFAULT 60,
    predicted_momentum_90d REAL NOT NULL DEFAULT 50,
    predicted_survivorship REAL NOT NULL DEFAULT 60,
    ad_spend REAL NOT NULL DEFAULT 0,
    revenue REAL NOT NULL DEFAULT 0,
    orders INTEGER NOT NULL DEFAULT 0,
    real_cpa REAL NOT NULL DEFAULT 0,
    real_roas REAL NOT NULL DEFAULT 0,
    outcome TEXT NOT NULL DEFAULT 'loser',
    failure_reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS weekly_digests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    generated_at TEXT NOT NULL,
    target_geo TEXT NOT NULL DEFAULT 'DE',
    digest_json TEXT NOT NULL DEFAULT '{}',
    markdown_text TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS storefront_listings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    keyword TEXT NOT NULL,
    sub_niche TEXT NOT NULL DEFAULT '',
    target_geo TEXT NOT NULL DEFAULT 'DE',
    currency_symbol TEXT NOT NULL DEFAULT '€',
    selling_price REAL NOT NULL DEFAULT 99.0,
    compare_at_price REAL NOT NULL DEFAULT 129.0,
    cogs REAL NOT NULL DEFAULT 20.0,
    shipping_buffer REAL NOT NULL DEFAULT 8.0,
    status TEXT NOT NULL DEFAULT 'published',
    accent_color TEXT NOT NULL DEFAULT '#115e49',
    kit_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS autopilot_config (
    id INTEGER PRIMARY KEY,
    enabled INTEGER NOT NULL DEFAULT 1,
    mode TEXT NOT NULL DEFAULT 'full_auto',
    kill_switch INTEGER NOT NULL DEFAULT 0,
    daily_spend_cap REAL NOT NULL DEFAULT 70.0,
    monthly_spend_cap REAL NOT NULL DEFAULT 1500.0,
    min_qualification_score INTEGER NOT NULL DEFAULT 80,
    max_active_products INTEGER NOT NULL DEFAULT 3,
    target_geos_json TEXT NOT NULL DEFAULT '["DE","GB","NL"]',
    store_base_url TEXT NOT NULL DEFAULT 'https://4sb-brandos.vercel.app',
    meta_ad_account_id TEXT NOT NULL DEFAULT '',
    meta_page_id TEXT NOT NULL DEFAULT '',
    meta_instagram_actor_id TEXT NOT NULL DEFAULT '',
    meta_pixel_id TEXT NOT NULL DEFAULT '',
    auto_source_cj INTEGER NOT NULL DEFAULT 1,
    auto_publish_store INTEGER NOT NULL DEFAULT 1,
    auto_generate_creatives INTEGER NOT NULL DEFAULT 1,
    auto_launch_meta INTEGER NOT NULL DEFAULT 1,
    auto_optimize_meta INTEGER NOT NULL DEFAULT 1,
    auto_fulfill_cj INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS autopilot_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_type TEXT NOT NULL,
    trigger_source TEXT NOT NULL DEFAULT 'manual',
    status TEXT NOT NULL DEFAULT 'completed',
    actions_count INTEGER NOT NULL DEFAULT 0,
    summary_json TEXT NOT NULL DEFAULT '{}',
    error_message TEXT NOT NULL DEFAULT '',
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS autopilot_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL DEFAULT 0,
    action_type TEXT NOT NULL,
    target_ref TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'executed',
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sourcing_matches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword TEXT NOT NULL,
    product_name TEXT NOT NULL,
    listing_slug TEXT NOT NULL DEFAULT '',
    supplier_source TEXT NOT NULL DEFAULT 'cj_dropshipping',
    cj_pid TEXT NOT NULL DEFAULT '',
    cj_vid TEXT NOT NULL DEFAULT '',
    supplier_product_name TEXT NOT NULL DEFAULT '',
    product_image_url TEXT NOT NULL DEFAULT '',
    cj_unit_price REAL NOT NULL DEFAULT 0,
    shipping_cost REAL NOT NULL DEFAULT 0,
    shipping_days TEXT NOT NULL DEFAULT '7-12 days',
    warehouse_country TEXT NOT NULL DEFAULT 'CN',
    target_geo TEXT NOT NULL DEFAULT 'DE',
    selected INTEGER NOT NULL DEFAULT 0,
    raw_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ad_creatives (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    listing_slug TEXT NOT NULL,
    product_name TEXT NOT NULL,
    target_geo TEXT NOT NULL DEFAULT 'DE',
    creative_type TEXT NOT NULL DEFAULT 'static_image',
    angle_name TEXT NOT NULL DEFAULT '',
    hook TEXT NOT NULL DEFAULT '',
    primary_text TEXT NOT NULL DEFAULT '',
    headline TEXT NOT NULL DEFAULT '',
    cta TEXT NOT NULL DEFAULT 'SHOP_NOW',
    media_url TEXT NOT NULL DEFAULT '',
    render_provider TEXT NOT NULL DEFAULT 'builtin_svg',
    render_job_id TEXT NOT NULL DEFAULT '',
    video_script_json TEXT NOT NULL DEFAULT '{}',
    meta_image_hash TEXT NOT NULL DEFAULT '',
    meta_video_id TEXT NOT NULL DEFAULT '',
    meta_creative_id TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'ready',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meta_campaigns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    listing_slug TEXT NOT NULL,
    product_name TEXT NOT NULL,
    target_geo TEXT NOT NULL DEFAULT 'DE',
    landing_page_url TEXT NOT NULL DEFAULT '',
    meta_campaign_id TEXT NOT NULL DEFAULT '',
    meta_adset_ids_json TEXT NOT NULL DEFAULT '[]',
    meta_ad_ids_json TEXT NOT NULL DEFAULT '[]',
    daily_budget REAL NOT NULL DEFAULT 70.0,
    status TEXT NOT NULL DEFAULT 'draft',
    spend_total REAL NOT NULL DEFAULT 0,
    revenue_total REAL NOT NULL DEFAULT 0,
    purchases_total INTEGER NOT NULL DEFAULT 0,
    roas REAL NOT NULL DEFAULT 0,
    last_scaled_at TEXT NOT NULL DEFAULT '',
    last_synced_at TEXT NOT NULL DEFAULT '',
    raw_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS storefront_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_number TEXT NOT NULL UNIQUE,
    stripe_session_id TEXT NOT NULL DEFAULT '',
    stripe_payment_intent TEXT NOT NULL DEFAULT '',
    listing_slug TEXT NOT NULL,
    product_name TEXT NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 1,
    unit_price REAL NOT NULL DEFAULT 0,
    total_amount REAL NOT NULL DEFAULT 0,
    currency TEXT NOT NULL DEFAULT 'EUR',
    customer_email TEXT NOT NULL DEFAULT '',
    customer_name TEXT NOT NULL DEFAULT '',
    shipping_address_json TEXT NOT NULL DEFAULT '{}',
    payment_status TEXT NOT NULL DEFAULT 'pending',
    fulfillment_status TEXT NOT NULL DEFAULT 'unfulfilled',
    cj_order_id TEXT NOT NULL DEFAULT '',
    tracking_number TEXT NOT NULL DEFAULT '',
    utm_source TEXT NOT NULL DEFAULT '',
    utm_campaign TEXT NOT NULL DEFAULT '',
    utm_content TEXT NOT NULL DEFAULT '',
    fbclid TEXT NOT NULL DEFAULT '',
    capi_sent INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
"""


DEFAULT_RADAR_WATCHLIST = [
    ("posture corrector", "Health & Mobility", "Desk Workers 35-55 Ergonomic Support", 15.0),
    ("weighted blanket", "Sleep & Recovery", "Anxiety & Deep Sleep Recovery", 22.0),
    ("acupressure mat", "Health & Mobility", "Home Back & Tension Relief", 16.0),
    ("red light therapy", "Women 35-65 Wellness", "At-Home Skin & Joint Phototherapy", 24.0),
    ("knee brace", "Active 35+ & Hyrox", "Runners & Knee Joint Stability", 14.0),
    ("compression socks", "Active 35+ & Hyrox", "Travel & Standing Shift Circulation", 11.0),
    ("blue light glasses", "Desk & Focus", "Remote Workers Eye Strain & Sleep", 12.0),
    ("neck traction", "Health & Mobility", "Cervical Spine & Tech-Neck Relief", 18.0),
    ("ergonomic mouse", "Desk & Focus", "Wrist & Carpal Tunnel Relief", 17.0),
    ("white noise machine", "Sleep & Recovery", "Light Sleepers & New Parents", 16.0),
]


def _scalar_count(row: Any) -> int:
    if isinstance(row, dict):
        return int(next(iter(row.values())))
    return int(row[0])


def init_db(db_path: Path | None = None, seed: bool = True) -> None:
    with get_conn(db_path) as conn:
        if is_postgres() and db_path is None:
            conn.execute("SELECT pg_advisory_xact_lock(485001)")
        conn.executescript(SCHEMA_SQL)
        if seed:
            count = _scalar_count(conn.execute("SELECT COUNT(*) FROM products").fetchone())
            if count == 0:
                _seed_initial_data(conn)
            wl_count = _scalar_count(conn.execute("SELECT COUNT(*) FROM radar_watchlist").fetchone())
            if wl_count == 0:
                now = utc_now()
                conn.executemany(
                    """
                    INSERT OR IGNORE INTO radar_watchlist (keyword, category, sub_niche, est_cogs, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    [(kw, cat, sn, cogs, now) for kw, cat, sn, cogs in DEFAULT_RADAR_WATCHLIST],
                )


def _seed_initial_data(conn: Any) -> None:
    now = utc_now()

    sample_series_1 = [
        {"date": f"2022-{m:02d}", "value": v}
        for m, v in enumerate([68, 70, 72, 74, 71, 69, 73, 75, 77, 79, 82, 80], 1)
    ] + [
        {"date": f"2023-{m:02d}", "value": v}
        for m, v in enumerate([74, 76, 78, 80, 79, 77, 81, 83, 84, 86, 89, 87], 1)
    ] + [
        {"date": f"2024-{m:02d}", "value": v}
        for m, v in enumerate([80, 82, 84, 85, 83, 82, 86, 88, 90, 92, 95, 93], 1)
    ] + [
        {"date": f"2025-{m:02d}", "value": v}
        for m, v in enumerate([86, 88, 90, 91, 89, 88, 92, 94, 96, 97, 100, 98], 1)
    ]

    sample_series_2 = [
        {"date": f"2022-{m:02d}", "value": v}
        for m, v in enumerate([61, 63, 66, 65, 68, 70, 69, 72, 71, 74, 75, 73], 1)
    ] + [
        {"date": f"2023-{m:02d}", "value": v}
        for m, v in enumerate([67, 69, 71, 72, 74, 76, 75, 78, 79, 81, 83, 80], 1)
    ] + [
        {"date": f"2024-{m:02d}", "value": v}
        for m, v in enumerate([74, 75, 77, 79, 81, 83, 82, 85, 86, 88, 90, 89], 1)
    ] + [
        {"date": f"2025-{m:02d}", "value": v}
        for m, v in enumerate([82, 84, 86, 87, 89, 91, 90, 93, 95, 97, 99, 96], 1)
    ]

    conn.executemany(
        """
        INSERT INTO niches (
            market, niche, sub_niche, keyword, target_geo,
            consistency_score, seasonality_index, yoy_growth_pct,
            eu_advantage_score, verdict, data_source, trend_series_json, notes, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                "Health & Mobility",
                "Posture & Back Relief",
                "Desk Workers 35-55 Lumbar Support",
                "lumbar support pillow",
                "GB",
                91.4,
                0.09,
                14.8,
                84.0,
                "Strong Evergreen",
                "seed_benchmark",
                json.dumps(sample_series_1),
                "Consistent year-round UK/EU search floor without Q4-only cliffs; lower Meta CPM than US.",
                now,
            ),
            (
                "Women 35-65 Wellness",
                "Sleep & Recovery",
                "Perimenopause Cooling Sleep Gear",
                "cooling blanket",
                "DE",
                86.2,
                0.14,
                18.5,
                88.5,
                "Strong Evergreen",
                "seed_benchmark",
                json.dumps(sample_series_2),
                "High-spending demographic highlighted in Supply Handlers framework; steady multi-year climb across DACH.",
                now,
            ),
        ],
    )

    conn.executemany(
        """
        INSERT INTO pain_points (
            demographic, subreddit, post_title, pain_summary,
            willingness_score, product_angle, source_url, upvotes, comments_count, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                "Women 35-65 (Sleep & Recovery)",
                "Menopause",
                "Night sweats waking me up 3x a night — what actually worked?",
                "Buyers repeatedly reject cheap polyester pads and explicitly ask for breathable, washable temperature-regulating bedding under £120.",
                92,
                "Branded Bamboo Cooling Sleep System (£89-£119 bundle with spare pillowcase)",
                "https://www.reddit.com/r/Menopause/",
                184,
                96,
                now,
            ),
            (
                "Desk Professionals 30-55",
                "backpain",
                "Sitting 9 hours a day destroys my lower back by 3pm — chair cushions that don't flatten?",
                "Strong frustration with $25 Amazon foam pillows flattening after 2 weeks; clear demand for medical-grade dual-density ergonomic support.",
                88,
                "Orthopedic Dual-Density Lumbar & Seat Kit (£94 with posture guide PDF)",
                "https://www.reddit.com/r/backpain/",
                142,
                67,
                now,
            ),
        ],
    )

    conn.executemany(
        """
        INSERT INTO products (
            name, sub_niche, target_geo, cogs, shipping_buffer, marketing_expense,
            selling_price, private_agent_cogs, supplier_orders, supplier_rating,
            verified_photos, evergreen_problem, sourcing_stage, shopify_ready,
            email_ltv_ready, qualification_score, notes, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                "OrthoCore Dual-Density Lumbar Kit",
                "Desk Workers 35-55 Lumbar Support",
                "GB",
                18.0,
                8.0,
                20.0,
                92.0,
                11.5,
                640,
                4.8,
                1,
                1,
                "validated_winner",
                1,
                1,
                95,
                "Passed 3-4 day 4SB test at 3.2x ROAS in UK. Ready to move from CJ Dropshipping to Supply Handlers private-label mold & box.",
                now,
            ),
            (
                "ThermCalm Bamboo Cooling Sleep Throw",
                "Perimenopause Cooling Sleep Gear",
                "DE",
                22.0,
                10.0,
                20.0,
                104.0,
                14.0,
                320,
                4.7,
                1,
                1,
                "test_cj_zendrop",
                1,
                0,
                90,
                "Exact Shavaan pricing formula: (€22 + €10 + €20) x 2 = €104. Launching 4SB €70/day ABO test in DE/NL.",
                now,
            ),
            (
                "AeroGrip Magnetic Gym Bottle Pro",
                "Hyrox & Strength Athletes",
                "FR",
                14.0,
                7.0,
                20.0,
                82.0,
                8.2,
                1150,
                4.6,
                1,
                1,
                "private_agent_branded",
                1,
                1,
                92,
                "Inspired by Supply Handlers functional innovation model (water bottle + MagSafe phone mount); laser-etched logo + custom sleeve.",
                now,
            ),
        ],
    )

    default_creatives = {
        "videos": [
            {"label": "Video 1 — Problem Agitation Hook", "done": True},
            {"label": "Video 2 — Side-by-Side Comparison", "done": True},
            {"label": "Video 3 — Relatable Customer Story (35-55)", "done": True},
            {"label": "Video 4 — Founder / Unboxing Proof", "done": False},
        ],
        "carousels": [
            {"label": "Carousel 1 — 5 Pain Points → 5 Benefits", "done": True},
            {"label": "Carousel 2 — Reviews & 30-Day Guarantee", "done": False},
        ],
        "statics": [
            {"label": "Static 1 — Clean Us-vs-Them Table", "done": True},
            {"label": "Static 2 — Lifestyle Influencer Shot (Unbranded)", "done": True},
        ],
    }

    conn.executemany(
        """
        INSERT INTO competitors (
            brand_name, sub_niche, target_geo, website_url, ad_library_url,
            active_days, offer_hook, market_standard_score, original_copy,
            rewritten_copy, creatives_json, notes, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                "BackRelief Studio UK",
                "Desk Workers 35-55 Lumbar Support",
                "GB",
                "https://example-competitor-uk.com",
                "https://www.facebook.com/ads/library/?active_status=all&ad_type=all&country=GB&q=lumbar+support+pillow",
                74,
                "30% Off Spring Posture Bundle + Free 60-Day Trial",
                65,
                "Stop waking up with lower back stiffness after long office days. Our memory foam cushion supports your spine all day.",
                "🪑 Sitting 8+ hours wrecking your lower back by 3 PM?\n\n✅ Dual-density orthopedic foam that never flattens\n⚡ Relieves tailbone & lumbar pressure in 7 days\n🇬🇧 Fast tracked UK dispatch + 60-day comfort guarantee\n\n👉 Claim 25% off the Complete Desk Kit today.",
                json.dumps(default_creatives),
                "Running 14 active variations for 74 days (>2 months profitability signal). Their static carousel is their longest-running unit.",
                now,
            ),
        ],
    )


def row_to_dict(row: Any) -> dict[str, Any]:
    return dict(row)
