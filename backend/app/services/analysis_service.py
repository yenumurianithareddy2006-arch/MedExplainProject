from __future__ import annotations

import re
from typing import Optional

# Canonical name mapping so trends across labs/reports match smoothly
CANONICAL_ALIASES: dict[str, list[str]] = {
    "hemoglobin": ["hemoglobin", "haemoglobin", "hb", "hgb"],
    "wbc": ["wbc", "white blood cell", "total leucocyte count", "tlc", "leukocytes"],
    "rbc": ["rbc", "red blood cell", "erythrocyte"],
    "platelets": ["platelet", "platelets", "plt", "platelet count"],
    "hematocrit": ["hematocrit", "haematocrit", "hct", "pcv", "packed cell volume"],
    "mcv": ["mcv", "mean corpuscular volume"],
    "mch": ["mch", "mean corpuscular hemoglobin"],
    "mchc": ["mchc"],
    "total_cholesterol": ["total cholesterol", "cholesterol total", "cholesterol, total"],
    "ldl": ["ldl", "ldl cholesterol", "ldl-c", "low density lipoprotein"],
    "hdl": ["hdl", "hdl cholesterol", "hdl-c", "high density lipoprotein"],
    "triglycerides": ["triglycerides", "triglyceride", "tg", "trigs"],
    "vldl": ["vldl", "vldl cholesterol"],
    "tsh": ["tsh", "thyroid stimulating hormone"],
    "t3": ["t3", "total t3", "triiodothyronine", "free t3", "ft3"],
    "t4": ["t4", "total t4", "thyroxine", "free t4", "ft4"],
    "fasting_glucose": ["fasting blood glucose", "fasting glucose", "fbs", "fpg", "fasting blood sugar"],
    "postprandial_glucose": ["ppbs", "post prandial", "postprandial glucose"],
    "random_glucose": ["random blood sugar", "rbs", "random glucose", "blood glucose"],
    "hba1c": ["hba1c", "a1c", "glycated hemoglobin", "glycosylated hemoglobin"],
    "creatinine": ["creatinine", "serum creatinine"],
    "bun": ["bun", "blood urea nitrogen"],
    "urea": ["urea", "blood urea", "serum urea"],
    "egfr": ["egfr", "estimated gfr"],
    "uric_acid": ["uric acid"],
    "alt": ["alt", "sgpt", "alanine aminotransferase"],
    "ast": ["ast", "sgot", "aspartate aminotransferase"],
    "alp": ["alp", "alkaline phosphatase"],
    "bilirubin_total": ["total bilirubin", "bilirubin total", "bilirubin, total"],
    "albumin": ["albumin", "serum albumin"],
    "vitamin_d": ["vitamin d", "25-oh vitamin d", "vit d"],
    "vitamin_b12": ["vitamin b12", "vit b12", "cobalamin"],
    "sodium": ["sodium", "na+"],
    "potassium": ["potassium", "k+"],
}


def canonicalize_test_name(name: str) -> str:
    cleaned = re.sub(r"\([^)]*\)", "", name or "").strip().lower()
    cleaned = re.sub(r"[^a-z0-9\s\-+]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    for canonical, aliases in CANONICAL_ALIASES.items():
        for alias in aliases:
            if cleaned == alias or re.search(rf"\b{re.escape(alias)}\b", cleaned):
                return canonical

    slug = re.sub(r"[^a-z0-9]+", "_", cleaned).strip("_")
    return slug or "unknown_test"


def parse_numeric_value(raw: str | float | int | None) -> Optional[float]:
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    text = str(raw).strip().replace(",", "")
    m = re.search(r"[-+]?\d+(?:\.\d+)?", text)
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def parse_reference_range(range_text: str) -> tuple[Optional[float], Optional[float]]:
    if not range_text:
        return None, None
    cleaned = str(range_text).strip().replace(",", "").replace("–", "-").replace("—", "-")

    # Pattern: "12.0 - 16.0" or "12 to 16"
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:-|to)\s*(\d+(?:\.\d+)?)", cleaned, flags=re.IGNORECASE)
    if m:
        low, high = float(m.group(1)), float(m.group(2))
        if low <= high:
            return low, high
        return high, low

    # Pattern: "< 200" or "<= 100" or "up to 150"
    m = re.search(r"(?:<|<=|less than|up to|upto|below)\s*(\d+(?:\.\d+)?)", cleaned, flags=re.IGNORECASE)
    if m:
        return None, float(m.group(1))

    # Pattern: "> 40" or ">= 60" or "above 40"
    m = re.search(r"(?:>|>=|greater than|more than|above)\s*(\d+(?:\.\d+)?)", cleaned, flags=re.IGNORECASE)
    if m:
        return float(m.group(1)), None

    return None, None


def classify_parameter_status(
    result_numeric: Optional[float],
    ref_low: Optional[float],
    ref_high: Optional[float],
    confidence: float = 0.9,
) -> tuple[str, bool]:
    """Classify value purely against the printed reference range. Never diagnoses."""
    if result_numeric is None or (ref_low is None and ref_high is None):
        return "unclear", True

    status = "normal"
    if ref_low is not None and result_numeric < ref_low:
        status = "low"
    elif ref_high is not None and result_numeric > ref_high:
        status = "high"

    needs_review = confidence < 0.72
    return status, needs_review
