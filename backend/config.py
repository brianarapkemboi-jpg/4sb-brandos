"""Centralized configuration for 4SB BrandOS v2 (single source of truth)."""

from __future__ import annotations

import json
import os
from typing import Any

# Item 1: Single setting for Meta Graph API version (v21.0 removed Jan 21, 2027; v27.0 released Nov 2026)
DEFAULT_META_API_VERSION = os.environ.get("META_API_VERSION", "v27.0").strip() or "v27.0"

# Item 3: Fixed Trends reference anchor so scores across separate scans share one baseline
DEFAULT_REFERENCE_KEYWORD = os.environ.get("TRENDS_REFERENCE_KEYWORD", "water bottle").strip() or "water bottle"

# Item 5: 2026 EU standard VAT rates & direct-to-consumer non-EU parcel duty (€3/item up to €150)
COUNTRY_TAX_PROFILES: dict[str, dict[str, Any]] = {
    "DE": {"name": "Germany", "region": "EU", "currency": "EUR", "symbol": "€", "vat_rate": 0.19, "eu_parcel_duty": 3.0},
    "FR": {"name": "France", "region": "EU", "currency": "EUR", "symbol": "€", "vat_rate": 0.20, "eu_parcel_duty": 3.0},
    "NL": {"name": "Netherlands", "region": "EU", "currency": "EUR", "symbol": "€", "vat_rate": 0.21, "eu_parcel_duty": 3.0},
    "ES": {"name": "Spain", "region": "EU", "currency": "EUR", "symbol": "€", "vat_rate": 0.21, "eu_parcel_duty": 3.0},
    "IT": {"name": "Italy", "region": "EU", "currency": "EUR", "symbol": "€", "vat_rate": 0.22, "eu_parcel_duty": 3.0},
    "SE": {"name": "Sweden", "region": "EU", "currency": "EUR", "symbol": "€", "vat_rate": 0.25, "eu_parcel_duty": 3.0},
    "PL": {"name": "Poland", "region": "EU", "currency": "EUR", "symbol": "€", "vat_rate": 0.23, "eu_parcel_duty": 3.0},
    "GB": {"name": "United Kingdom", "region": "UK", "currency": "GBP", "symbol": "£", "vat_rate": 0.20, "eu_parcel_duty": 0.0},
    "US": {"name": "United States", "region": "NA", "currency": "USD", "symbol": "$", "vat_rate": 0.00, "eu_parcel_duty": 0.0},
}

DEFAULT_PAYMENT_FEE_PCT = 0.029
DEFAULT_PAYMENT_FEE_FIXED = 0.30
DEFAULT_RETURN_RATE_PCT = 8.0
DEFAULT_RETURN_HANDLING_COST = 6.0

# Item 16: Default scoring weights (recalibrated automatically by the Learning Loop once outcomes are logged)
DEFAULT_SCORING_WEIGHTS: dict[str, float] = {
    "meta_signal": 0.35,
    "evergreen_floor": 0.30,
    "momentum_90d": 0.15,
    "survivorship": 0.20,
}

GOOGLE_TRENDS_API_STATUS = {
    "status": "Limited Access / Approved Testers Only",
    "apply_url": "https://developers.google.com/search/apis/trends",
    "workaround": "Every scan is normalized against one fixed reference anchor keyword so scores remain comparable across separate runs.",
}


def get_meta_ads_archive_url(api_version: str | None = None) -> str:
    ver = (api_version or DEFAULT_META_API_VERSION).strip()
    if not ver.startswith("v"):
        ver = f"v{ver}"
    return f"https://graph.facebook.com/{ver}/ads_archive"


def load_runtime_settings(conn: Any) -> dict[str, Any]:
    """Load persistent runtime settings from SQLite system_settings with safe defaults."""
    settings: dict[str, Any] = {
        "meta_api_version": DEFAULT_META_API_VERSION,
        "reference_keyword": DEFAULT_REFERENCE_KEYWORD,
        "default_return_rate_pct": DEFAULT_RETURN_RATE_PCT,
        "eu_parcel_duty_eur": 3.0,
        "weights": dict(DEFAULT_SCORING_WEIGHTS),
        "weights_source": "initial_prior (uncalibrated — log real test outcomes in Learning Loop)",
    }
    try:
        rows = conn.execute("SELECT key, value FROM system_settings").fetchall()
        for r in rows:
            k = r["key"]
            v = r["value"]
            if k == "meta_api_version" and v:
                settings["meta_api_version"] = str(v)
            elif k == "reference_keyword" and v:
                settings["reference_keyword"] = str(v)
            elif k == "default_return_rate_pct":
                settings["default_return_rate_pct"] = float(v)
            elif k == "eu_parcel_duty_eur":
                settings["eu_parcel_duty_eur"] = float(v)
            elif k == "weights":
                parsed = json.loads(v)
                if isinstance(parsed, dict):
                    settings["weights"] = parsed
            elif k == "weights_source" and v:
                settings["weights_source"] = str(v)
    except Exception:
        pass
    return settings


def save_runtime_setting(conn: Any, key: str, value: Any, updated_at: str) -> None:
    serialized = json.dumps(value) if isinstance(value, (dict, list)) else str(value)
    conn.execute(
        """
        INSERT INTO system_settings (key, value, updated_at)
        VALUES (?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
        """,
        (key, serialized, updated_at),
    )
