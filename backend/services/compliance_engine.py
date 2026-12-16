"""EU GPSR Responsible Person, EU MDR Medical-Device, CE/RoHS & Hard-Stop Compliance Gate."""

from __future__ import annotations

from typing import Any

from config import COUNTRY_TAX_PROFILES

# Medical-device & health-claim triggers under EU MDR (2017/745) & EU Health Claims Regulation
MDR_TRIGGERS = [
    ("red light therapy", "EU MDR Class IIa / Photobiomodulation risk: making pain, joint, or skin-treatment claims triggers Medical Device Regulation & CE/Notified Body requirements."),
    ("infrared", "EU MDR / Phototherapy risk: therapeutic or pain-relief claims require EU MDR conformity."),
    ("knee brace", "EU MDR Class I medical-device risk: orthopedic stabilization or injury-rehab claims trigger MDR registration, technical file, and EU Authorized Representative."),
    ("neck traction", "EU MDR Class I/IIa spinal-device risk: cervical decompression or herniated-disc claims require medical-device certification."),
    ("posture corrector", "EU MDR / health-claim boundary: claiming spine correction or medical back-pain cure triggers MDR; must market strictly as non-medical comfort/awareness gear."),
    ("tens unit", "EU MDR Class IIa active medical device — strictly regulated in EU/UK."),
    ("hearing", "EU MDR Class IIa medical device — hard regulatory barrier."),
    ("blood pressure", "EU MDR Class IIa diagnostic device — hard regulatory barrier."),
    ("tinnitus", "Medical treatment claim — prohibited without EU MDR clinical evidence."),
    ("cpap", "EU MDR Class IIa respiratory medical device — hard regulatory barrier."),
    ("acupressure", "Wellness boundary: safe as general relaxation/massage mat ONLY if you avoid medical cure claims (e.g., sciatica/arthritis)."),
    ("compression socks", "MDR boundary: >20 mmHg medical compression triggers Class I medical device rules; keep under sports/travel comfort positioning."),
]

ELECTRICAL_TRIGGERS = [
    "red light",
    "infrared",
    "led",
    "white noise",
    "heated",
    "massage gun",
    "usb",
    "electric",
    "bluetooth",
    "battery",
    "wireless",
    "charger",
    "curler",
]

HARD_BANNED_CLAIMS = [
    "cures ",
    "cure ",
    "heals arthritis",
    "treats sciatica",
    "clinically cures",
    "replaces surgery",
    "fda cured",
    "eliminates cancer",
    "prescription strength",
    "supplement",
    "gummies",
    "fat burner",
]


def evaluate_eu_compliance(
    product_name: str,
    keyword: str = "",
    ad_claims: str = "",
    target_geo: str = "DE",
    non_eu_seller: bool = True,
    has_eu_responsible_person: bool = False,
    has_mdr_ce_docs: bool = False,
) -> dict[str, Any]:
    """Audit product against EU GPSR, EU MDR medical-device rules, CE/RoHS electrical rules, and hard legal stops."""
    geo = target_geo.upper()
    tax_info = COUNTRY_TAX_PROFILES.get(geo, COUNTRY_TAX_PROFILES["DE"])
    is_eu = tax_info["region"] == "EU"
    is_uk = geo == "GB"

    haystack = f"{product_name} {keyword} {ad_claims}".lower()

    mdr_flags: list[dict[str, str]] = []
    for trigger, explanation in MDR_TRIGGERS:
        if trigger in haystack:
            mdr_flags.append({"trigger": trigger, "rule": explanation})

    electrical_flags = [kw for kw in ELECTRICAL_TRIGGERS if kw in haystack]
    banned_claim_hits = [phrase.strip() for phrase in HARD_BANNED_CLAIMS if phrase in haystack]

    required_docs: list[str] = []
    warnings: list[str] = []
    hard_stop_reasons: list[str] = []

    # 1. EU GPSR Responsible Person requirement (mandatory since Dec 2024 for all non-EU D2C goods into EU)
    if is_eu and non_eu_seller:
        required_docs.append("EU-based Responsible Person (GPSR Art. 16): name, postal address & email on packaging and product page.")
        required_docs.append("EU GPSR Risk Assessment & Technical File + Local-Language Safety Warnings.")
        if not has_eu_responsible_person:
            warnings.append(
                "EU GPSR Gate: Selling into the EU from outside the EU requires naming an EU-based Responsible Person for product safety (customs & marketplaces block non-compliant parcels)."
            )
    elif is_uk and non_eu_seller:
        required_docs.append("UK Product Safety Labeling & UKCA / CE documentation where applicable.")

    # 2. Hard banned disease/ingestible claims -> immediate HARD STOP
    if banned_claim_hits:
        hard_stop_reasons.append(
            f"LEGAL HARD STOP: Prohibited medical/ingestible claim detected ({', '.join(banned_claim_hits)}). Reject or rewrite completely."
        )

    # 3. High-risk active medical devices (Class IIa) without certification -> HARD STOP in EU/UK
    class_2a_hits = [m["trigger"] for m in mdr_flags if m["trigger"] in ("tens unit", "hearing", "blood pressure", "cpap", "tinnitus")]
    if (is_eu or is_uk) and class_2a_hits and not has_mdr_ce_docs:
        hard_stop_reasons.append(
            f"MEDICAL DEVICE HARD STOP: '{', '.join(class_2a_hits)}' is a regulated EU MDR Class IIa medical device. Cannot launch without CE Notified Body certification."
        )

    # 4. Red light therapy / knee brace / neck traction -> MDR Compliance Gate
    elevated_mdr = [m for m in mdr_flags if m["trigger"] not in class_2a_hits]
    if (is_eu or is_uk) and elevated_mdr:
        required_docs.append("EU MDR / Health-Claim Legal Review (strip all disease/medical cure language or obtain CE MDR Class I/IIa conformity).")
        if any(m["trigger"] in ("red light therapy", "knee brace", "neck traction") for m in elevated_mdr) and not has_mdr_ce_docs:
            warnings.append(
                "MDR Medical-Device Gate: Red light therapy, knee braces, and neck traction devices frequently trigger EU MDR & Meta health-claim rejections unless certified or strictly repositioned as non-medical wellness/sports accessories."
            )

    # 5. Electrical / Battery CE + RoHS + WEEE
    if (is_eu or is_uk) and electrical_flags:
        required_docs.append(f"CE + EMC + RoHS + WEEE Registration (electrical triggers: {', '.join(electrical_flags[:4])}).")

    # Determine overall compliance gate status
    if hard_stop_reasons:
        gate_status = "REJECTED — LEGAL HARD STOP"
        risk_level = "critical"
    elif (is_eu or is_uk) and any(m["trigger"] in ("red light therapy", "knee brace", "neck traction") for m in mdr_flags) and not has_mdr_ce_docs:
        gate_status = "HOLD — EU MDR / HEALTH-CLAIM GATE"
        risk_level = "high"
    elif is_eu and non_eu_seller and not has_eu_responsible_person:
        gate_status = "ACTION REQUIRED — EU GPSR RESPONSIBLE PERSON"
        risk_level = "medium"
    elif electrical_flags:
        gate_status = "VERIFY CE / ROHS / WEEE"
        risk_level = "medium"
    else:
        gate_status = "CLEAR (STANDARD EU GPSR)"
        risk_level = "low"

    return {
        "target_geo": geo,
        "is_eu_market": is_eu,
        "eu_responsible_person_required": bool(is_eu and non_eu_seller),
        "gate_status": gate_status,
        "risk_level": risk_level,
        "hard_stop_rejected": bool(hard_stop_reasons),
        "hard_stop_reasons": hard_stop_reasons,
        "mdr_flags": mdr_flags,
        "electrical_flags": electrical_flags,
        "required_docs": required_docs,
        "warnings": warnings,
    }
