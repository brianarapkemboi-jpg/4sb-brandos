"""Comprehensive unit & FastAPI integration tests for 4SB BrandOS v2 (all 18 upgrades)."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

_tmp_dir = tempfile.TemporaryDirectory()
os.environ["ECOM_4SB_DB_PATH"] = str(Path(_tmp_dir.name) / "test_4sb_v2.db")

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient

from config import DEFAULT_META_API_VERSION, get_meta_ads_archive_url
from database import init_db
from main import app
from services.compliance_engine import evaluate_eu_compliance
from services.intelligence_engine import (
    calibrate_scoring_weights,
    generate_kill_test_card,
    mine_competitor_complaints,
)
from services.meta_4sb_engine import analyze_meta_ads_csv, generate_4sb_blueprint, rewrite_copy_with_emojis
from services.pricing_engine import evaluate_product_economics
from services.radar_engine import compute_90d_momentum
from services.trends_engine import parse_google_trends_csv, score_five_year_series


def test_meta_api_version_centralized():
    assert DEFAULT_META_API_VERSION != "v21.0"
    assert DEFAULT_META_API_VERSION == "v27.0"
    assert get_meta_ads_archive_url("v27.0") == "https://graph.facebook.com/v27.0/ads_archive"


def test_eu_germany_profit_waterfall_exact():
    # Exact user benchmark: €100 DE sale (19% VAT -> €84.03 net) - €22 COGS - €8 ship - €3 EU duty - €3.20 fees = €47.83 before ads & returns
    res = evaluate_product_economics(
        cogs=22.0,
        shipping_buffer=8.0,
        marketing_expense=20.0,
        custom_selling_price=100.0,
        target_geo="DE",
        non_eu_origin=True,
        return_rate_pct=8.0,
        product_name="Organic Linen Acupressure Mat",
    )
    assert res["vat_rate_pct"] == 19.0
    assert res["net_revenue_ex_vat"] == 84.03
    assert res["eu_parcel_duty"] == 3.0
    assert 47.0 <= res["contribution_before_ads_and_returns"] <= 48.5
    assert res["true_contribution_before_ads"] < res["contribution_before_ads_and_returns"]
    assert res["hard_stop_rejected"] is False
    # Private Agent + EU 3PL removes €3 parcel duty and lowers COGS
    assert res["private_label_comparison"]["agent_duty"] == 0.0
    assert res["private_label_comparison"]["profit_uplift_per_order"] > 0


def test_hard_stops_margin_and_legal_compliance():
    # Poor margin -> MARGIN HARD STOP
    low_margin = evaluate_product_economics(
        cogs=14.0,
        shipping_buffer=8.0,
        custom_selling_price=35.0,
        target_geo="DE",
        non_eu_origin=True,
    )
    assert low_margin["hard_stop_rejected"] is True
    assert "REJECTED" in low_margin["grade"]

    # Red light therapy & knee brace -> MDR compliance gate; banned cure claim -> LEGAL HARD STOP
    mdr_check = evaluate_eu_compliance(product_name="Red Light Therapy Panel", target_geo="DE")
    assert mdr_check["risk_level"] == "high"
    assert mdr_check["eu_responsible_person_required"] is True

    banned = evaluate_eu_compliance(
        product_name="Knee Brace",
        ad_claims="Clinically cures arthritis overnight",
        target_geo="DE",
    )
    assert banned["hard_stop_rejected"] is True


def test_winter_seasonality_detection():
    # Synthetic winter-peaking series (Nov-Feb 95, Jun-Aug 40)
    series = []
    for yr in (2023, 2024, 2025):
        for m in range(1, 13):
            v = 95 if m in (11, 12, 1, 2) else (40 if m in (6, 7, 8) else 65)
            series.append({"date": f"{yr}-{m:02d}", "value": v})
    scored = score_five_year_series(series, geo="DE")
    assert scored["is_winter_peaking"] is True
    assert scored["winter_to_summer_ratio"] >= 2.0
    assert "Winter" in scored["peak_season"]


def test_4sb_blueprint_and_meta_csv():
    bp = generate_4sb_blueprint(product_name="OrthoCore Lumbar Kit", target_geo="GB", daily_budget=70.0)
    assert bp["cold_budget"] == 60.0
    assert bp["retargeting_budget"] == 10.0
    assert len(bp["cold_campaign"]["ad_sets"]) == 3

    sample_path = BACKEND_DIR.parent / "sample_data" / "sample_meta_ads_export.csv"
    result = analyze_meta_ads_csv(sample_path.read_text(encoding="utf-8"))
    assert result["summary"]["kill_count"] >= 3
    assert any(hw["ad_name"] == "CAR1_5Benefits_Carousel" for hw in result["summary"]["hidden_winners"])


def test_complaint_miner_kill_card_and_learning_loop():
    cm = mine_competitor_complaints(
        keyword="acupressure mat",
        pasted_reviews="Foam flattened in two weeks and plastic smelled terrible.\nShipping from China took 3 weeks.",
        include_live_search=False,
    )
    assert cm["pasted_reviews_count"] == 2
    assert len(cm["recommended_ad_hooks"]) == 3

    kc = generate_kill_test_card(keyword="acupressure mat", target_geo="DE", cogs=22.0, shipping_buffer=8.0, selling_price=100.0)
    assert kc["launch_blocked"] is False
    assert len(kc["three_hooks"]) == 3
    assert len(kc["stop_rules"]) == 4

    cal = calibrate_scoring_weights(
        [
            {"predicted_meta_signal": 88, "predicted_evergreen_floor": 82, "predicted_momentum_90d": 65, "predicted_survivorship": 85, "ad_spend": 300, "revenue": 900, "outcome": "winner"},
            {"predicted_meta_signal": 45, "predicted_evergreen_floor": 75, "predicted_momentum_90d": 70, "predicted_survivorship": 25, "ad_spend": 200, "revenue": 100, "outcome": "loser", "failure_reason": "High CPA"},
        ]
    )
    assert round(sum(cal["recommended_weights"].values()), 2) == 1.0
    assert cal["recommended_weights"]["survivorship"] > 0.20


def test_fastapi_v2_end_to_end():
    init_db(seed=True)
    client = TestClient(app)

    # 1. Centralized Settings (Meta API version & Reference Anchor)
    r_set = client.get("/api/settings")
    assert r_set.status_code == 200
    assert r_set.json()["meta_api_version"] == "v27.0"
    assert r_set.json()["reference_keyword"] == "water bottle"

    r_patch = client.patch("/api/settings", json={"meta_api_version": "v27.0", "reference_keyword": "water bottle"})
    assert r_patch.status_code == 200

    # 2. Sample EU Meta Ads Audit: 6m+ veterans, Ad Graveyard hard stop, Auto-Discovery & Country Gaps
    r_eu = client.post("/api/radar/analyze-sample-ads", json={"default_geo": "DE", "min_active_days": 30})
    assert r_eu.status_code == 200
    eu = r_eu.json()
    assert eu["summary"]["veteran_180d_ads"] >= 4
    assert eu["summary"]["graveyard_dead_ads"] >= 8
    assert eu["summary"]["auto_discovered_count"] >= 2  # magnetic nasal strips & ergonomic kneeling chair
    assert eu["summary"]["country_gaps_count"] >= 2
    assert eu["summary"]["hard_stop_rejected_count"] >= 1  # posture corrector graveyard collapse!
    posture = next(i for i in eu["items"] if i["keyword"] == "posture corrector")
    assert posture["hard_stop_rejected"] is True
    assert posture["graveyard"]["brands_quit"] >= 6

    # 3. Learning Loop logging + weight calibration apply
    r_log = client.post(
        "/api/learning/outcomes",
        json={
            "product_name": "SpinaWell Test",
            "keyword": "acupressure mat",
            "target_geo": "DE",
            "predicted_meta_signal": 85,
            "predicted_evergreen_floor": 80,
            "predicted_momentum_90d": 65,
            "predicted_survivorship": 82,
            "ad_spend": 250,
            "revenue": 750,
            "orders": 8,
            "outcome": "winner",
        },
    )
    assert r_log.status_code == 200
    assert r_log.json()["real_roas"] == 3.0

    r_apply = client.post("/api/learning/apply-weights")
    assert r_apply.status_code == 200
    assert r_apply.json()["applied"] is True

    # 4. Weekly Top 3 Digest
    r_dig = client.post("/api/digest/weekly", json={"target_geo": "DE", "include_time_machine": False})
    assert r_dig.status_code == 200
    dig = r_dig.json()
    assert len(dig["top_rising"]) >= 1
    assert len(dig["top_died_or_rejected"]) >= 1
    assert "Weekly Top 3 EU Evergreen Alert" in dig["markdown_text"]

    # 5. 6-Month Time Machine Backtest
    r_tm = client.post("/api/intelligence/time-machine", json={"geo": "DE", "months_back": 6})
    assert r_tm.status_code == 200
    tm = r_tm.json()
    assert tm["summary"]["total_evaluated"] >= 5
    assert 0.0 <= tm["summary"]["hit_rate_pct"] <= 100.0

    # 6. Storefront Publish -> Live /store & /store/p/{slug} SEO HTML + Shopify CSV Export
    r_pub = client.post(
        "/api/storefront/publish",
        json={
            "product_name": "ErgoKneel Birch Posture Chair",
            "keyword": "ergonomic kneeling chair",
            "sub_niche": "Home Office Professionals",
            "target_geo": "DE",
            "cogs": 28.0,
            "shipping_buffer": 12.0,
            "selling_price": 129.0,
        },
    )
    assert r_pub.status_code == 200
    listing = r_pub.json()
    slug = listing["slug"]
    assert listing["kit"]["seo"]["json_ld"]["@type"] == "Product"
    assert len(listing["kit"]["where_to_sell"]) >= 3
    assert len(listing["kit"]["sourcing"]["phase_2_scale_suppliers"]) >= 2

    r_store = client.get("/store")
    assert r_store.status_code == 200
    assert "ErgoKneel Birch Posture Chair" in r_store.text

    r_pdp = client.get(f"/store/p/{slug}")
    assert r_pdp.status_code == 200
    assert 'application/ld+json' in r_pdp.text
    assert "€129.00" in r_pdp.text

    r_csv = client.get("/api/storefront/export-shopify-csv")
    assert r_csv.status_code == 200
    assert "Handle,Title,Body (HTML)" in r_csv.text
    assert slug in r_csv.text


def test_postgres_adapter_and_vercel_entrypoint():
    from database import _PgConnWrapper, _scalar_count, adapt_sql_for_postgres

    # 1. SQL translation checks
    ddl = adapt_sql_for_postgres("CREATE TABLE t (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT)")
    assert "SERIAL PRIMARY KEY" in ddl
    assert "AUTOINCREMENT" not in ddl

    ins_ignore = adapt_sql_for_postgres("INSERT OR IGNORE INTO radar_watchlist (keyword) VALUES (?)")
    assert ins_ignore == "INSERT INTO radar_watchlist (keyword) VALUES (%s) ON CONFLICT DO NOTHING"

    upsert = adapt_sql_for_postgres(
        "INSERT INTO storefront_listings (slug, product_name) VALUES (?, ?) ON CONFLICT(slug) DO UPDATE SET product_name = excluded.product_name"
    )
    assert "%s, %s" in upsert and "ON CONFLICT(slug) DO UPDATE" in upsert

    # 2. Dict row vs tuple row scalar count
    assert _scalar_count({"count": 7}) == 7
    assert _scalar_count((12,)) == 12

    # 3. Mock _PgConnWrapper verifies RETURNING id behavior
    executed_queries = []

    class FakePgCursor:
        rowcount = 1

        def execute(self, sql, params=()):
            executed_queries.append((sql, params))

        def fetchone(self):
            return {"id": 42}

        def fetchall(self):
            return []

    class FakePgConn:
        def cursor(self):
            return FakePgCursor()

        def commit(self):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    wrapper = _PgConnWrapper(FakePgConn())
    c1 = wrapper.execute("INSERT INTO products (name) VALUES (?)", ("Demo",))
    assert c1.lastrowid == 42
    assert executed_queries[-1][0].endswith("RETURNING id")

    c2 = wrapper.execute("INSERT INTO system_settings (key, value, updated_at) VALUES (?, ?, ?)", ("k", "v", "now"))
    assert c2.lastrowid is None
    assert "RETURNING" not in executed_queries[-1][0]

    c3 = wrapper.execute("INSERT OR IGNORE INTO radar_watchlist (keyword) VALUES (?)", ("demo",))
    assert c3.lastrowid is None
    assert "ON CONFLICT DO NOTHING" in executed_queries[-1][0]

    # 4. Vercel ASGI entrypoint import & cold-start health check
    import importlib.util
    from fastapi.testclient import TestClient

    root_dir = Path(__file__).resolve().parent.parent.parent
    spec = importlib.util.spec_from_file_location("vercel_api_index", root_dir / "api" / "index.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    client = TestClient(mod.app)
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    h = r_health.json()
    assert h["status"] == "ok"
    assert h["database"] in ("sqlite", "supabase_postgres")
    assert h["products_count"] >= 1

    r_store = client.get("/store")
    assert r_store.status_code == 200
    assert "NordHaus" in r_store.text


if __name__ == "__main__":
    test_meta_api_version_centralized()
    test_eu_germany_profit_waterfall_exact()
    test_hard_stops_margin_and_legal_compliance()
    test_winter_seasonality_detection()
    test_4sb_blueprint_and_meta_csv()
    test_complaint_miner_kill_card_and_learning_loop()
    test_fastapi_v2_end_to_end()
    test_postgres_adapter_and_vercel_entrypoint()
    print("ALL 8 V2 ENGINE, POSTGRES ADAPTER & VERCEL ASGI TESTS PASSED!")

