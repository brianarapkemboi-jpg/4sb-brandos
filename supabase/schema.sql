-- 4SB BrandOS — Native Supabase PostgreSQL Schema
-- Note: The FastAPI backend auto-creates and seeds these tables on first request,
-- or you can paste and run this file directly in the Supabase SQL Editor.

CREATE TABLE IF NOT EXISTS niches (
    id SERIAL PRIMARY KEY,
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
    id SERIAL PRIMARY KEY,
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
    id SERIAL PRIMARY KEY,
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
    id SERIAL PRIMARY KEY,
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
    id SERIAL PRIMARY KEY,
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
    id SERIAL PRIMARY KEY,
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
    id SERIAL PRIMARY KEY,
    keyword TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL DEFAULT 'Health & Mobility',
    sub_niche TEXT NOT NULL DEFAULT '',
    est_cogs REAL NOT NULL DEFAULT 18.0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS radar_scans (
    id SERIAL PRIMARY KEY,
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
    id SERIAL PRIMARY KEY,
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
    id SERIAL PRIMARY KEY,
    generated_at TEXT NOT NULL,
    target_geo TEXT NOT NULL DEFAULT 'DE',
    digest_json TEXT NOT NULL DEFAULT '{}',
    markdown_text TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS storefront_listings (
    id SERIAL PRIMARY KEY,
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
    id SERIAL PRIMARY KEY,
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
    id SERIAL PRIMARY KEY,
    run_id INTEGER NOT NULL DEFAULT 0,
    action_type TEXT NOT NULL,
    target_ref TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'executed',
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sourcing_matches (
    id SERIAL PRIMARY KEY,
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
    id SERIAL PRIMARY KEY,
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
    id SERIAL PRIMARY KEY,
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
    id SERIAL PRIMARY KEY,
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

