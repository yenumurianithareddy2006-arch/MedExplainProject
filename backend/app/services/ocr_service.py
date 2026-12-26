from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import Any

from app.services.analysis_service import (
    canonicalize_test_name,
    classify_parameter_status,
    parse_numeric_value,
    parse_reference_range,
)

logger = logging.getLogger(__name__)


def _local_ocr_disabled() -> bool:
    return os.getenv("DISABLE_LOCAL_OCR", "").lower() in ("1", "true", "yes")


def _run_rapidocr_on_path(image_path: str) -> str:
    """Run local RapidOCR on an image file path and return joined text."""
    if _local_ocr_disabled():
        logger.info("Local RapidOCR disabled via DISABLE_LOCAL_OCR")
        return ""
    try:
        from rapidocr_onnxruntime import RapidOCR

        engine = RapidOCR()
        result, _ = engine(image_path)
        if not result:
            return ""
        lines = [item[1] for item in result if len(item) > 1 and item[1]]
        return "\n".join(lines).strip()
    except Exception as exc:
        logger.info("RapidOCR extraction unavailable: %s", exc)
        return ""


def _run_rapidocr_on_bytes(image_bytes: bytes) -> str:
    """Run local RapidOCR on raw PNG/JPG bytes (used for scanned PDF pages)."""
    if _local_ocr_disabled():
        logger.info("Local RapidOCR disabled via DISABLE_LOCAL_OCR")
        return ""
    try:
        from rapidocr_onnxruntime import RapidOCR

        engine = RapidOCR()
        result, _ = engine(image_bytes)
        if not result:
            return ""
        lines = [item[1] for item in result if len(item) > 1 and item[1]]
        return "\n".join(lines).strip()
    except Exception as exc:
        logger.info("RapidOCR PDF page extraction unavailable: %s", exc)
        return ""


def extract_raw_text_from_file(file_path: Path, mime_type: str) -> tuple[str, str]:
    """Extract raw text using PyMuPDF -> pdfplumber -> RapidOCR -> Tesseract fallback."""
    suffix = file_path.suffix.lower()

    if suffix == ".pdf" or "pdf" in (mime_type or "").lower():
        # 1. Try PyMuPDF
        try:
            import fitz

            doc = fitz.open(str(file_path))
            chunks = [page.get_text("text") for page in doc]
            doc.close()
            text = "\n".join(chunks).strip()
            if len(text) >= 20:
                return text, "pymupdf"
        except Exception as exc:
            logger.warning("PyMuPDF extraction failed: %s", exc)

        # 2. Try pdfplumber
        try:
            import pdfplumber

            chunks = []
            with pdfplumber.open(str(file_path)) as pdf:
                for page in pdf.pages:
                    t = page.extract_text() or ""
                    if t.strip():
                        chunks.append(t)
            text = "\n".join(chunks).strip()
            if len(text) >= 20:
                return text, "pdfplumber"
        except Exception as exc:
            logger.warning("pdfplumber extraction failed: %s", exc)

        # 3. Try rendering PDF pages and running RapidOCR (no external installs needed)
        try:
            import fitz

            doc = fitz.open(str(file_path))
            chunks = []
            for page in doc:
                pix = page.get_pixmap(dpi=200)
                page_text = _run_rapidocr_on_bytes(pix.tobytes("png"))
                if page_text:
                    chunks.append(page_text)
            doc.close()
            text = "\n".join(chunks).strip()
            if text:
                return text, "rapidocr_pdf"
        except Exception as exc:
            logger.info("RapidOCR PDF OCR unavailable: %s", exc)

        # 4. Try rendering PDF pages and running Tesseract if available
        try:
            import fitz
            import pytesseract
            from PIL import Image
            import io

            doc = fitz.open(str(file_path))
            chunks = []
            for page in doc:
                pix = page.get_pixmap(dpi=200)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                chunks.append(pytesseract.image_to_string(img))
            doc.close()
            text = "\n".join(chunks).strip()
            if text:
                return text, "tesseract_pdf"
        except Exception as exc:
            logger.info("Tesseract PDF OCR unavailable: %s", exc)

        return "", "pdf_no_text"

    # Image file: 1. Try RapidOCR first (works offline on Windows with zero system setup)
    rapid_text = _run_rapidocr_on_path(str(file_path))
    if rapid_text:
        return rapid_text, "rapidocr_ocr"

    # Image file: 2. Fallback to Tesseract if installed
    try:
        import pytesseract
        from PIL import Image

        img = Image.open(str(file_path))
        text = pytesseract.image_to_string(img).strip()
        if text:
            return text, "tesseract_ocr"
    except Exception as exc:
        logger.info("Tesseract image OCR unavailable: %s", exc)

    return "", "image_no_local_ocr"


def detect_report_type(text: str, filename: str = "") -> str:
    hay = f"{filename} {text}".lower()
    if any(k in hay for k in ["rx", "prescription", "tab.", "tablet", "cap.", "capsule", "1-0-1", "1-1-1", "after food", "before food", "syrup"]):
        return "Prescription"
    if any(k in hay for k in ["lipid", "cholesterol", "ldl", "hdl", "triglyceride", "vldl"]):
        return "Lipid Profile"
    if any(k in hay for k in ["hemoglobin", "haemoglobin", "cbc", "complete blood count", "wbc", "platelet", "hematocrit", "mcv"]):
        return "Complete Blood Count (CBC)"
    if any(k in hay for k in ["thyroid", "tsh", "t3", "t4", "thyroxine"]):
        return "Thyroid Panel"
    if any(k in hay for k in ["hba1c", "fasting blood glucose", "fasting glucose", "blood sugar", "fbs", "ppbs"]):
        return "Blood Glucose / HbA1c"
    if any(k in hay for k in ["creatinine", "urea", "bun", "egfr", "kidney", "renal", "kft", "rft"]):
        return "Kidney Function Test (KFT)"
    if any(k in hay for k in ["sgpt", "sgot", "alt", "ast", "bilirubin", "liver", "lft", "alkaline phosphatase"]):
        return "Liver Function Test (LFT)"
    return "General Lab Report"


def heuristic_parse_parameters(text: str) -> list[dict[str, Any]]:
    """Best-effort regex parser for common tabular lab report lines when LLM API is unavailable."""
    params: list[dict[str, Any]] = []
    seen = set()
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]

    # Match lines like: "Hemoglobin   11.8   g/dL   12.0 - 16.0"
    line_re = re.compile(
        r"^([A-Za-z][A-Za-z0-9\s\(\)/,\-\+]{2,42}?)\s+[:\-]?\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*"
        r"(g/dL|mg/dL|mmol/L|%|uIU/mL|mIU/L|U/L|fL|pg|million/uL|cells/uL|/uL|K/uL|ng/dL|ng/mL|pg/mL|mcg/dL|g/L|10\^3/uL|10\^6/uL)?\s*"
        r"([<>]=?\s*\d+(?:\.\d+)?|\d+(?:\.\d+)?\s*(?:-|–|to)\s*\d+(?:\.\d+)?)?",
        re.IGNORECASE,
    )

    skip_words = {"page", "date", "age", "phone", "id", "reg", "bill", "invoice", "sample", "report", "lab", "tel"}
    for line in lines:
        m = line_re.match(line)
        if not m:
            continue
        name = m.group(1).strip(" :-")
        if name.lower().split()[0] in skip_words or len(name) < 2:
            continue
        val_str = m.group(2).strip()
        unit = (m.group(3) or "").strip()
        ref = (m.group(4) or "").strip()
        canonical = canonicalize_test_name(name)
        if canonical in seen:
            continue
        seen.add(canonical)
        num = parse_numeric_value(val_str)
        low, high = parse_reference_range(ref)
        conf = 0.85 if ref else 0.58
        status, needs_review = classify_parameter_status(num, low, high, conf)
        params.append(
            {
                "test_name": name,
                "canonical_name": canonical,
                "result_text": val_str,
                "result_numeric": num,
                "unit": unit,
                "reference_range_text": ref,
                "ref_low": low,
                "ref_high": high,
                "status": status,
                "confidence": conf,
                "needs_review": needs_review,
            }
        )
    return params


def heuristic_parse_medicines(text: str) -> list[dict[str, Any]]:
    """Detect simple prescription-like lines for draft suggestions (always require user confirmation)."""
    drafts: list[dict[str, Any]] = []
    med_re = re.compile(
        r"(?:tab\.?|tablet|cap\.?|capsule|syrup)\s+([A-Za-z][A-Za-z0-9\-\s]{2,35}?)(?:\s+(\d+\s*(?:mg|mcg|g|ml)))?(?:\s+(1-0-1|1-1-1|1-0-0|0-0-1|0-1-0|od|bd|tds|once daily|twice daily))?",
        re.IGNORECASE,
    )
    for m in med_re.finditer(text or ""):
        name = (m.group(1) or "").strip(" ,.-")
        strength = (m.group(2) or "").strip()
        freq = (m.group(3) or "").lower().strip()
        if not name:
            continue
        full_name = f"{name} {strength}".strip()
        slots = [{"slot": "morning", "time": "08:00"}]
        if freq in ("1-0-1", "bd", "twice daily"):
            slots = [{"slot": "morning", "time": "08:00"}, {"slot": "night", "time": "20:00"}]
        elif freq in ("1-1-1", "tds"):
            slots = [
                {"slot": "morning", "time": "08:00"},
                {"slot": "afternoon", "time": "14:00"},
                {"slot": "night", "time": "20:00"},
            ]
        elif freq in ("0-0-1",):
            slots = [{"slot": "night", "time": "20:00"}]
        elif freq in ("0-1-0",):
            slots = [{"slot": "afternoon", "time": "14:00"}]
        meal = "before_food" if "before food" in (text or "").lower() else "after_food"
        drafts.append(
            {
                "name": full_name,
                "dosage_note": "As printed on prescription (confirm with doctor)",
                "meal_timing": meal,
                "frequency_type": "daily",
                "purpose_note": "",
                "time_slots": slots,
                "notes": "Auto-detected draft — please verify against your doctor's prescription before saving.",
            }
        )
    return drafts[:10]