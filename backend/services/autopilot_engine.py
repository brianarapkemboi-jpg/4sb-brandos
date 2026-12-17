"""Master Autonomous Orchestrator for 4SB BrandOS (Discovery -> Sourcing -> Store/LP -> Creatives -> Meta Ads -> Kill/Scale)."""

from __future__ import annotations

import json
import os
from typing import Any

from database import _scalar_count, get_conn, is_postgres, row_to_dict, utc_now
from services.checkout_engine import stripe_status
from services.cj_sourcing_engine import cj_is_configured, search_cj_products
from services.compliance_engine import evaluate_eu_compliance
from services.creative_factory import (
    build_4sb_creative_pack,
    creative_providers_status,
    sync_pending_video_renders,
    trigger_video_render_for_creative,
)
from services.meta_ads_api import (
    meta_marketing_status,
    pause_all_managed_campaigns,
    publish_4sb_campaign,
    sync_and_optimize_meta_ads,
)
from services.pricing_engine import evaluate_product_economics
from services.storefront_engine import build_storefront_launch_kit, slugify


DEFAULT_AUTOPILOT_CONFIG: dict[str, Any] = {
    "id": 1,
    "enabled": 1,
    "mode": "full_auto",
    "kill_switch": 0,
    "daily_spend_cap": 70.0,
    "monthly_spend_cap": 1500.0,
    "min_qualification_score": 80,
    "max_active_products": 3,
    "target_geos": ["DE", "GB", "NL"],
    "store_base_url": "https://4sb-brandos.vercel.app",
    "meta_ad_account_id": "",
    "meta_page_id": "",
    "meta_instagram_actor_id": "",
    "meta_pixel_id": "",
    "auto_source_cj": 1,
    "auto_publish_store": 1,
    "auto_generate_creatives": 1,
    "auto_launch_meta": 1,
    "auto_optimize_meta": 1,
    "auto_fulfill_cj": 1,
}


def get_or_init_autopilot_config(conn: Any) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM autopilot_config WHERE id = 1").fetchone()
    if not row:
        now = utc_now()
        conn.execute(
            """
            INSERT INTO autopilot_config (
                id, enabled, mode, kill_switch, daily_spend_cap, monthly_spend_cap,
                min_qualification_score, max_active_products, target_geos_json,
                store_base_url, meta_ad_account_id, meta_page_id, meta_instagram_actor_id,
                meta_pixel_id, auto_source_cj, auto_publish_store, auto_generate_creatives,
                auto_launch_meta, auto_optimize_meta, auto_fulfill_cj, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                1,
                1,
                "full_auto",
                0,
                70.0,
                1500.0,
                80,
                3,
                json.dumps(["DE", "GB", "NL"]),
                os.environ.get("PUBLIC_STORE_URL", "https://4sb-brandos.vercel.app").strip() or "https://4sb-brandos.vercel.app",
                os.environ.get("META_AD_ACCOUNT_ID", "").strip(),
                os.environ.get("META_PAGE_ID", "").strip(),
                os.environ.get("META_INSTAGRAM_ACTOR_ID", "").strip(),
                os.environ.get("META_PIXEL_ID", "").strip(),
                1,
                1,
                1,
                1,
                1,
                1,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM autopilot_config WHERE id = 1").fetchone()

    d = row_to_dict(row)
    try:
        d["target_geos"] = json.loads(d.pop("target_geos_json", '["DE","GB","NL"]'))
    except Exception:
        d["target_geos"] = ["DE", "GB", "NL"]

    # Fill from env if DB fields are blank
    for db_key, env_key in (
        ("meta_ad_account_id", "META_AD_ACCOUNT_ID"),
        ("meta_page_id", "META_PAGE_ID"),
        ("meta_instagram_actor_id", "META_INSTAGRAM_ACTOR_ID"),
        ("meta_pixel_id", "META_PIXEL_ID"),
    ):
        if not d.get(db_key) and os.environ.get(env_key, "").strip():
            d[db_key] = os.environ.get(env_key, "").strip()
    return d


def update_autopilot_config(conn: Any, patch: dict[str, Any]) -> dict[str, Any]:
    cur = get_or_init_autopilot_config(conn)
    for k, v in patch.items():
        if v is None:
            continue
        if k in cur:
            cur[k] = v

    geos = cur.get("target_geos") or ["DE", "GB", "NL"]
    if isinstance(geos, str):
        geos = [g.strip().upper() for g in geos.split(",") if g.strip()]
    now = utc_now()
    conn.execute(
        """
        UPDATE autopilot_config SET
            enabled = ?, mode = ?, kill_switch = ?, daily_spend_cap = ?, monthly_spend_cap = ?,
            min_qualification_score = ?, max_active_products = ?, target_geos_json = ?,
            store_base_url = ?, meta_ad_account_id = ?, meta_page_id = ?,
            meta_instagram_actor_id = ?, meta_pixel_id = ?,
            auto_source_cj = ?, auto_publish_store = ?, auto_generate_creatives = ?,
            auto_launch_meta = ?, auto_optimize_meta = ?, auto_fulfill_cj = ?, updated_at = ?
        WHERE id = 1
        """,
        (
            int(bool(cur["enabled"])),
            str(cur["mode"]),
            int(bool(cur["kill_switch"])),
            float(cur["daily_spend_cap"]),
            float(cur["monthly_spend_cap"]),
            int(cur["min_qualification_score"]),
            int(cur["max_active_products"]),
            json.dumps(geos),
            str(cur["store_base_url"]).strip() or "https://4sb-brandos.vercel.app",
            str(cur.get("meta_ad_account_id") or "").strip(),
            str(cur.get("meta_page_id") or "").strip(),
            str(cur.get("meta_instagram_actor_id") or "").strip(),
            str(cur.get("meta_pixel_id") or "").strip(),
            int(bool(cur["auto_source_cj"])),
            int(bool(cur["auto_publish_store"])),
            int(bool(cur["auto_generate_creatives"])),
            int(bool(cur["auto_launch_meta"])),
            int(bool(cur["auto_optimize_meta"])),
            int(bool(cur["auto_fulfill_cj"])),
            now,
        ),
    )
    return get_or_init_autopilot_config(conn)


def get_integration_readiness(cfg: dict[str, Any]) -> dict[str, Any]:
    meta = meta_marketing_status(cfg)
    stripe = stripe_status()
    creatives = creative_providers_status()
    return {
        "database": {"connected": True, "backend": "supabase_postgres" if is_postgres() else "sqlite"},
        "meta_marketing_api": meta,
        "stripe_checkout": stripe,
        "cj_dropshipping": {"connected": cj_is_configured(), "missing": [] if cj_is_configured() else ["CJ_API_KEY"]},
        "creative_factory": creatives,
        "vercel_schedules": {
            "cron_secret_set": bool(os.environ.get("CRON_SECRET", "").strip()),
            "jobs": [
                {"name": "autopilot-discovery", "schedule": "0 6 * * *", "purpose": "Daily product discovery, CJ sourcing & auto-publish to /store + /lp"},
                {"name": "autopilot-launch", "schedule": "0 8 * * *", "purpose": "Daily ad creative/video generation & Meta ABO campaign launch"},
                {"name": "autopilot-optimize", "schedule": "0 */4 * * *", "purpose": "Every 4h Meta Insights sync, 4SB Auto-Kill (>$50/0 sales) & +25% Scale"},
            ],
        },
    }


def _log_action(conn: Any, run_id: int, action_type: str, target_ref: str, status: str, details: dict[str, Any]) -> None:
    conn.execute(
        """
        INSERT INTO autopilot_actions (run_id, action_type, target_ref, status, details_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (run_id, action_type, target_ref, status, json.dumps(details), utc_now()),
    )


def _start_run(conn: Any, run_type: str, trigger_source: str) -> int:
    now = utc_now()
    cur = conn.execute(
        """
        INSERT INTO autopilot_runs (run_type, trigger_source, status, actions_count, summary_json, error_message, started_at, finished_at)
        VALUES (?, ?, 'running', 0, '{}', '', ?, ?)
        """,
        (run_type, trigger_source, now, now),
    )
    return int(cur.lastrowid or 0)


def _finish_run(conn: Any, run_id: int, status: str, actions_count: int, summary: dict[str, Any], error_message: str = "") -> None:
    conn.execute(
        """
        UPDATE autopilot_runs
        SET status = ?, actions_count = ?, summary_json = ?, error_message = ?, finished_at = ?
        WHERE id = ?
        """,
        (status, actions_count, json.dumps(summary), error_message, utc_now(), run_id),
    )


def run_discovery_and_sourcing_cycle(trigger_source: str = "manual") -> dict[str, Any]:
    """Step 1 Autonomous Loop: Qualify products -> CJ Dropshipping Sourcing -> Auto-publish passing products to /store & /lp."""
    with get_conn() as conn:
        cfg = get_or_init_autopilot_config(conn)
        run_id = _start_run(conn, "discovery", trigger_source)

        if int(cfg["kill_switch"]) == 1 or int(cfg["enabled"]) == 0:
            summary = {"skipped": True, "reason": "Autopilot is disabled or Kill Switch is active."}
            _finish_run(conn, run_id, "skipped", 0, summary)
            return {"run_id": run_id, "status": "skipped", "summary": summary}

        min_score = int(cfg["min_qualification_score"])
        max_active = int(cfg["max_active_products"])
        actions_taken = 0
        published_slugs: list[str] = []
        sourced_count = 0

        existing_listings = [
            row_to_dict(r) for r in conn.execute("SELECT slug, product_name, keyword FROM storefront_listings").fetchall()
        ]
        existing_slugs = {r["slug"] for r in existing_listings}
        existing_names = {r["product_name"].lower() for r in existing_listings}

        # 1. Inspect qualified products in DB
        products = [row_to_dict(r) for r in conn.execute("SELECT * FROM products ORDER BY qualification_score DESC, id DESC").fetchall()]

        for prod in products:
            name = prod["name"]
            geo = (prod.get("target_geo") or "DE").upper()
            keyword = prod.get("sub_niche") or name
            slug = slugify(f"{name}-{geo}")
            cogs = float(prod.get("cogs") or 18.0)
            shipping = float(prod.get("shipping_buffer") or 8.0)

            # Auto-source via CJ Dropshipping if enabled and no match saved yet
            cj_image = ""
            if int(cfg["auto_source_cj"]) == 1:
                existing_match = conn.execute(
                    "SELECT * FROM sourcing_matches WHERE product_name = ? ORDER BY selected DESC, id DESC LIMIT 1",
                    (name,),
                ).fetchone()
                if not existing_match:
                    cj_res = search_cj_products(name, target_geo=geo, limit=3, conn=conn)
                    if cj_res.get("connected") and cj_res.get("matches"):
                        best = cj_res["matches"][0]
                        cj_image = best.get("product_image_url") or ""
                        if best["cj_unit_price"] > 0:
                            cogs = best["cj_unit_price"]
                        if best["shipping_cost"] > 0:
                            shipping = best["shipping_cost"]
                        conn.execute(
                            """
                            INSERT INTO sourcing_matches (
                                keyword, product_name, listing_slug, supplier_source,
                                cj_pid, cj_vid, supplier_product_name, product_image_url,
                                cj_unit_price, shipping_cost, shipping_days, warehouse_country,
                                target_geo, selected, raw_json, created_at
                            ) VALUES (?, ?, ?, 'cj_dropshipping', ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                            """,
                            (
                                keyword,
                                name,
                                slug,
                                best["cj_pid"],
                                best["cj_vid"],
                                best["supplier_product_name"],
                                cj_image,
                                best["cj_unit_price"],
                                best["shipping_cost"],
                                best["shipping_days"],
                                best["warehouse_country"],
                                geo,
                                json.dumps(best.get("raw") or {}),
                                utc_now(),
                            ),
                        )
                        sourced_count += 1
                        actions_taken += 1
                        _log_action(
                            conn,
                            run_id,
                            "cj_source",
                            name,
                            "executed",
                            {
                                "cj_pid": best["cj_pid"],
                                "cj_vid": best["cj_vid"],
                                "cj_unit_price": best["cj_unit_price"],
                                "shipping_cost": best["shipping_cost"],
                                "shipping_days": best["shipping_days"],
                            },
                        )
                    else:
                        _log_action(
                            conn,
                            run_id,
                            "cj_source",
                            name,
                            "needs_credentials" if not cj_res.get("connected") else "skipped",
                            {"reason": cj_res.get("error") or "No CJ matches found"},
                        )
                else:
                    cj_image = row_to_dict(existing_match).get("product_image_url") or ""

            # Evaluate EU economics & compliance gate
            econ = evaluate_product_economics(
                cogs=cogs,
                shipping_buffer=shipping,
                marketing_expense=float(prod.get("marketing_expense") or 20.0),
                custom_selling_price=float(prod.get("selling_price") or 0) or None,
                private_agent_cogs=float(prod.get("private_agent_cogs") or round(cogs * 0.62, 2)),
                supplier_orders=int(prod.get("supplier_orders") or 250),
                supplier_rating=float(prod.get("supplier_rating") or 4.7),
                verified_photos=bool(prod.get("verified_photos", 1)),
                evergreen_problem=bool(prod.get("evergreen_problem", 1)),
                target_geo=geo,
                product_name=name,
                keyword=keyword,
            )
            comp = evaluate_eu_compliance(name, target_geo=geo)
            score = int(econ.get("qualification_score") or prod.get("qualification_score") or 0)

            # Auto-publish passing products to customer storefront (/store) and Ad Landing Page (/lp/{slug})
            if (
                int(cfg["auto_publish_store"]) == 1
                and score >= min_score
                and comp.get("risk_level") != "HIGH"
                and slug not in existing_slugs
                and name.lower() not in existing_names
                and len(existing_slugs) < max(max_active + 3, 6)
            ):
                kit = build_storefront_launch_kit(
                    product_name=name,
                    keyword=keyword,
                    sub_niche=prod.get("sub_niche") or "Evergreen Comfort & Wellness",
                    target_geo=geo,
                    cogs=cogs,
                    shipping_buffer=shipping,
                    selling_price=float(prod.get("selling_price") or econ["recommended_price"]),
                )
                if cj_image:
                    kit["product_image_url"] = cj_image
                conn.execute(
                    """
                    INSERT INTO storefront_listings (
                        slug, product_name, keyword, sub_niche, target_geo,
                        currency_symbol, selling_price, compare_at_price,
                        cogs, shipping_buffer, status, accent_color, kit_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'published', ?, ?, ?)
                    """,
                    (
                        slug,
                        name,
                        keyword,
                        prod.get("sub_niche") or "",
                        geo,
                        kit["currency_symbol"],
                        kit["selling_price"],
                        kit["compare_at_price"],
                        cogs,
                        shipping,
                        kit["accent_color"],
                        json.dumps(kit),
                        utc_now(),
                    ),
                )
                existing_slugs.add(slug)
                existing_names.add(name.lower())
                published_slugs.append(slug)
                actions_taken += 1
                _log_action(
                    conn,
                    run_id,
                    "publish_store",
                    slug,
                    "executed",
                    {
                        "product_name": name,
                        "score": score,
                        "store_url": f"{cfg['store_base_url'].rstrip('/')}/store/p/{slug}",
                        "landing_page_url": f"{cfg['store_base_url'].rstrip('/')}/lp/{slug}",
                    },
                )

        summary = {
            "checked_products": len(products),
            "cj_sourced": sourced_count,
            "auto_published_count": len(published_slugs),
            "published_slugs": published_slugs,
            "total_storefront_listings": len(existing_slugs),
        }
        _finish_run(conn, run_id, "completed", actions_taken, summary)
        return {"run_id": run_id, "status": "completed", "summary": summary}


def run_creative_and_launch_cycle(trigger_source: str = "manual") -> dict[str, Any]:
    """Step 2 Autonomous Loop: Generate 4SB static/carousel/video creatives & publish Meta ABO campaigns."""
    with get_conn() as conn:
        cfg = get_or_init_autopilot_config(conn)
        run_id = _start_run(conn, "meta_launch", trigger_source)

        if int(cfg["kill_switch"]) == 1 or int(cfg["enabled"]) == 0:
            summary = {"skipped": True, "reason": "Autopilot is disabled or Kill Switch is active."}
            _finish_run(conn, run_id, "skipped", 0, summary)
            return {"run_id": run_id, "status": "skipped", "summary": summary}

        max_active = int(cfg["max_active_products"])
        base_url = cfg["store_base_url"].rstrip("/")
        listings = [
            row_to_dict(r)
            for r in conn.execute("SELECT * FROM storefront_listings WHERE status = 'published' ORDER BY id DESC").fetchall()
        ]
        pain_rows = [row_to_dict(r) for r in conn.execute("SELECT pain_summary FROM pain_points ORDER BY id DESC LIMIT 6").fetchall()]
        pain_texts = [p["pain_summary"] for p in pain_rows if p.get("pain_summary")]

        actions_taken = 0
        creatives_created = 0
        videos_dispatched = 0
        campaigns_launched = 0
        campaigns_drafted = 0

        render_sync = sync_pending_video_renders(conn, base_url=base_url)

        active_meta_count = _scalar_count(
            conn.execute("SELECT COUNT(*) FROM meta_campaigns WHERE status IN ('ACTIVE', 'PAUSED')").fetchone()
        )

        option_a_enabled = bool(os.environ.get("FAL_KEY", "").strip() or os.environ.get("SHOTSTACK_API_KEY", "").strip())

        for row in listings[: max(max_active, 3)]:
            slug = row["slug"]
            row["kit"] = json.loads(row.get("kit_json") or "{}")
            supplier_img = row["kit"].get("product_image_url") or ""
            if not supplier_img:
                sm = conn.execute(
                    "SELECT product_image_url FROM sourcing_matches WHERE listing_slug = ? OR product_name = ? ORDER BY selected DESC, id DESC LIMIT 1",
                    (slug, row["product_name"]),
                ).fetchone()
                if sm:
                    supplier_img = row_to_dict(sm).get("product_image_url") or ""

            # 1. Generate creative pack if missing
            existing_creatives = [
                row_to_dict(c) for c in conn.execute("SELECT * FROM ad_creatives WHERE listing_slug = ? ORDER BY id ASC", (slug,)).fetchall()
            ]
            if not existing_creatives and int(cfg["auto_generate_creatives"]) == 1:
                pack = build_4sb_creative_pack(row, base_url=base_url, pain_points=pain_texts, supplier_image_url=supplier_img)
                now = utc_now()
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
                    item["id"] = int(cur.lastrowid or 0)
                    creatives_created += 1
                existing_creatives = [
                    row_to_dict(c) for c in conn.execute("SELECT * FROM ad_creatives WHERE listing_slug = ? ORDER BY id ASC", (slug,)).fetchall()
                ]
                actions_taken += 1
                _log_action(
                    conn,
                    run_id,
                    "generate_creative",
                    slug,
                    "executed",
                    {"product_name": row["product_name"], "creatives_count": len(existing_creatives)},
                )

            # 1b. Auto-dispatch Option A (fal.ai + Shotstack) 9:16 MP4 video render for primary motion video if not yet rendered
            if option_a_enabled and int(cfg["auto_generate_creatives"]) == 1 and existing_creatives:
                pending_video = next(
                    (
                        c
                        for c in existing_creatives
                        if c.get("creative_type") == "motion_video"
                        and c.get("status") == "ready"
                        and not str(c.get("media_url") or "").endswith(".mp4")
                        and c.get("render_provider") in ("script_ready", "", None)
                    ),
                    None,
                )
                if pending_video:
                    vr = trigger_video_render_for_creative(conn, int(pending_video["id"]), base_url=base_url)
                    if vr.get("ok"):
                        videos_dispatched += 1
                        actions_taken += 1
                        _log_action(
                            conn,
                            run_id,
                            "render_video_ad",
                            f"{slug}#{pending_video['id']}",
                            "executed",
                            vr,
                        )

            # 2. Launch Meta Ads campaign if none exists yet and within max_active_products
            existing_camp = conn.execute(
                "SELECT * FROM meta_campaigns WHERE listing_slug = ? ORDER BY id DESC LIMIT 1",
                (slug,),
            ).fetchone()
            lp_url = f"{base_url}/lp/{slug}"

            if int(cfg["auto_launch_meta"]) == 1 and existing_creatives:
                needs_launch = (not existing_camp) or (row_to_dict(existing_camp).get("status") == "draft")
                if needs_launch and active_meta_count < max_active:
                    res = publish_4sb_campaign(cfg, row, existing_creatives, lp_url)
                    if res.get("ok"):
                        if existing_camp:
                            conn.execute(
                                """
                                UPDATE meta_campaigns SET
                                    meta_campaign_id = ?, meta_adset_ids_json = ?, meta_ad_ids_json = ?,
                                    daily_budget = ?, status = ?, last_synced_at = ?, raw_json = ?
                                WHERE id = ?
                                """,
                                (
                                    res["meta_campaign_id"],
                                    json.dumps(res["meta_adset_ids"]),
                                    json.dumps(res["meta_ad_ids"]),
                                    res["daily_budget"],
                                    res["status"],
                                    utc_now(),
                                    json.dumps(res),
                                    row_to_dict(existing_camp)["id"],
                                ),
                            )
                        else:
                            conn.execute(
                                """
                                INSERT INTO meta_campaigns (
                                    listing_slug, product_name, target_geo, landing_page_url,
                                    meta_campaign_id, meta_adset_ids_json, meta_ad_ids_json,
                                    daily_budget, status, last_synced_at, raw_json, created_at
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    slug,
                                    row["product_name"],
                                    row["target_geo"],
                                    lp_url,
                                    res["meta_campaign_id"],
                                    json.dumps(res["meta_adset_ids"]),
                                    json.dumps(res["meta_ad_ids"]),
                                    res["daily_budget"],
                                    res["status"],
                                    utc_now(),
                                    json.dumps(res),
                                    utc_now(),
                                ),
                            )
                        for uc in res.get("uploaded_creatives") or []:
                            if uc.get("local_creative_id"):
                                conn.execute(
                                    """
                                    UPDATE ad_creatives
                                    SET meta_image_hash = ?, meta_video_id = ?, meta_creative_id = ?, status = 'published'
                                    WHERE id = ?
                                    """,
                                    (
                                        uc.get("meta_image_hash") or "",
                                        uc.get("meta_video_id") or "",
                                        uc.get("meta_creative_id") or "",
                                        int(uc["local_creative_id"]),
                                    ),
                                )
                        active_meta_count += 1
                        campaigns_launched += 1
                        actions_taken += 1
                        _log_action(
                            conn,
                            run_id,
                            "launch_meta_campaign",
                            slug,
                            "executed",
                            {
                                "meta_campaign_id": res["meta_campaign_id"],
                                "adsets": len(res["meta_adset_ids"]),
                                "ads": len(res["meta_ad_ids"]),
                                "daily_budget": res["daily_budget"],
                                "landing_page_url": lp_url,
                            },
                        )
                    else:
                        if not existing_camp:
                            conn.execute(
                                """
                                INSERT INTO meta_campaigns (
                                    listing_slug, product_name, target_geo, landing_page_url,
                                    daily_budget, status, raw_json, created_at
                                ) VALUES (?, ?, ?, ?, ?, 'draft', ?, ?)
                                """,
                                (
                                    slug,
                                    row["product_name"],
                                    row["target_geo"],
                                    lp_url,
                                    min(float(cfg["daily_spend_cap"]), 60.0),
                                    json.dumps({"pending_reason": res.get("error") or res.get("status")}),
                                    utc_now(),
                                ),
                            )
                            campaigns_drafted += 1
                        _log_action(
                            conn,
                            run_id,
                            "launch_meta_campaign",
                            slug,
                            res.get("status") or "skipped",
                            {"error": res.get("error"), "missing": res.get("missing") or [], "landing_page_url": lp_url},
                        )

        summary = {
            "creatives_created": creatives_created,
            "videos_dispatched": videos_dispatched,
            "video_renders_synced": render_sync,
            "campaigns_launched_live": campaigns_launched,
            "campaigns_queued_draft": campaigns_drafted,
        }
        _finish_run(conn, run_id, "completed", actions_taken, summary)
        return {"run_id": run_id, "status": "completed", "summary": summary}


def run_meta_optimizer_cycle(trigger_source: str = "manual") -> dict[str, Any]:
    """Step 3 Autonomous Loop: Pull live Meta Insights, pause $50+/0-sale losers, +25% scale ROAS winners."""
    with get_conn() as conn:
        cfg = get_or_init_autopilot_config(conn)
        run_id = _start_run(conn, "meta_optimizer", trigger_source)

        if int(cfg["kill_switch"]) == 1 or int(cfg["enabled"]) == 0:
            summary = {"skipped": True, "reason": "Autopilot is disabled or Kill Switch is active."}
            _finish_run(conn, run_id, "skipped", 0, summary)
            return {"run_id": run_id, "status": "skipped", "summary": summary}

        sync_pending_video_renders(conn, base_url=cfg["store_base_url"])
        res = sync_and_optimize_meta_ads(cfg)
        actions = res.get("actions") or []
        now = utc_now()

        for camp_id, totals in (res.get("campaign_totals") or {}).items():
            spend = round(float(totals.get("spend") or 0.0), 2)
            rev = round(float(totals.get("revenue") or 0.0), 2)
            purchases = int(totals.get("purchases") or 0)
            roas = round(rev / spend, 2) if spend > 0 else 0.0
            conn.execute(
                """
                UPDATE meta_campaigns
                SET spend_total = ?, revenue_total = ?, purchases_total = ?, roas = ?, last_synced_at = ?
                WHERE meta_campaign_id = ?
                """,
                (spend, rev, purchases, roas, now, camp_id),
            )

        for act in actions:
            _log_action(conn, run_id, act["action_type"], act["target_ref"], act["status"], act.get("details") or {})

        if not res.get("ok"):
            _log_action(
                conn,
                run_id,
                "meta_optimizer_sync",
                "meta_account",
                res.get("status") or "skipped",
                {"error": res.get("error"), "missing": res.get("missing") or []},
            )

        summary = {
            "meta_status": res.get("status"),
            "today_spend": res.get("today_spend", 0.0),
            "daily_cap": res.get("daily_cap", float(cfg["daily_spend_cap"])),
            "campaigns_synced": len(res.get("campaign_totals") or {}),
            "actions_executed": len(actions),
        }
        _finish_run(conn, run_id, "completed", len(actions), summary, error_message=str(res.get("error") or ""))
        return {"run_id": run_id, "status": "completed", "summary": summary, "actions": actions}


def run_full_autonomous_cycle(trigger_source: str = "manual") -> dict[str, Any]:
    """Run all 3 autonomous loops end-to-end: Discovery/Sourcing -> Creative/Meta Launch -> Meta Optimizer."""
    d = run_discovery_and_sourcing_cycle(trigger_source=trigger_source)
    l = run_creative_and_launch_cycle(trigger_source=trigger_source)
    o = run_meta_optimizer_cycle(trigger_source=trigger_source)
    return {
        "status": "completed",
        "trigger_source": trigger_source,
        "discovery": d,
        "creative_and_launch": l,
        "meta_optimizer": o,
    }


def trigger_emergency_kill_switch() -> dict[str, Any]:
    """Immediately disable autopilot and pause all live managed Meta campaigns."""
    with get_conn() as conn:
        cfg = get_or_init_autopilot_config(conn)
        run_id = _start_run(conn, "kill_switch", "manual")
        conn.execute("UPDATE autopilot_config SET kill_switch = 1, enabled = 0, updated_at = ? WHERE id = 1", (utc_now(),))
        camps = [
            row_to_dict(r)
            for r in conn.execute("SELECT id, meta_campaign_id FROM meta_campaigns WHERE status = 'ACTIVE'").fetchall()
        ]
        meta_ids = [c["meta_campaign_id"] for c in camps if c.get("meta_campaign_id")]
        pause_results = pause_all_managed_campaigns(cfg, meta_ids)
        conn.execute("UPDATE meta_campaigns SET status = 'PAUSED', last_synced_at = ? WHERE status = 'ACTIVE'", (utc_now(),))
        _log_action(
            conn,
            run_id,
            "kill_switch",
            "all_campaigns",
            "executed",
            {"paused_meta_campaigns": len(pause_results), "results": pause_results},
        )
        summary = {"kill_switch": True, "paused_campaigns": len(camps), "meta_api_paused": len(pause_results)}
        _finish_run(conn, run_id, "completed", len(camps) + 1, summary)
        return summary
