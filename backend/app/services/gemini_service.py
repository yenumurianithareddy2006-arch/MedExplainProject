from __future__ import annotations

import base64
import json
import logging
import re
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from app.config import settings
from app.services.analysis_service import (
    canonicalize_test_name,
    classify_parameter_status,
    parse_numeric_value,
    parse_reference_range,
)
from app.services.knowledge_base import get_knowledge_by_canonical
from app.services.ocr_service import (
    detect_report_type,
    extract_raw_text_from_file,
    heuristic_parse_medicines,
    heuristic_parse_parameters,
)
from app.services.safety import DISCLAIMER_EN, DISCLAIMER_TE

logger = logging.getLogger(__name__)


def _extract_json_block(raw: str) -> dict[str, Any]:
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except Exception:
        m = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                pass
    return {}


def is_prescription_explain_request(question: str) -> bool:
    q = (question or "").lower()
    patterns = [
        r"\bexplain\b.{0,30}\bprescription\b",
        r"\bdescribe\b.{0,30}\bprescription\b",
        r"\bwhat\b.{0,25}\bprescription\b.{0,25}\b(say|about|mean)\b",
        r"\bsimple\b.{0,20}\b(explanation|summary)\b",
        r"\bread\b.{0,20}\bprescription\b",
        r"ప్రిస్క్రిప్షన్.{0,20}(వివరించ|చెప్పు|అర్థం)",
        r"మందుల.{0,20}(వివరించ|చెప్పు|అర్థం)",
    ]
    return any(re.search(p, q, flags=re.IGNORECASE) for p in patterns)


def _file_to_image_data_urls(file_path: Path | None, mime_type: str, max_pages: int = 2) -> list[str]:
    """Convert JPG/PNG directly or render first pages of a PDF to PNG base64 data URLs for Groq Vision."""
    if not file_path or not file_path.exists():
        return []
    suffix = file_path.suffix.lower()
    mt = (mime_type or "").lower()

    if suffix in (".jpg", ".jpeg", ".png") or mt.startswith("image/"):
        img_mime = "image/png" if (suffix == ".png" or "png" in mt) else "image/jpeg"
        b64 = base64.b64encode(file_path.read_bytes()).decode("ascii")
        return [f"data:{img_mime};base64,{b64}"]

    if suffix == ".pdf" or "pdf" in mt:
        try:
            import pymupdf

            doc = pymupdf.open(str(file_path))
            urls: list[str] = []
            for page_idx in range(min(len(doc), max_pages)):
                pix = doc[page_idx].get_pixmap(dpi=150)
                b64 = base64.b64encode(pix.tobytes("png")).decode("ascii")
                urls.append(f"data:image/png;base64,{b64}")
            doc.close()
            return urls
        except Exception as exc:
            logger.warning("Could not render PDF pages for Groq vision OCR: %s", exc)
            return []

    return []


class GroqService:
    """Drop-in LLM service using Groq's OpenAI-compatible chat completions endpoint."""

    def _chat_completion(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        temperature: float = 0.2,
        json_mode: bool = False,
        timeout: float = 60.0,
    ) -> str:
        if not settings.groq_configured:
            raise RuntimeError("GROQ_API_KEY is not configured in backend/.env")

        target_model = model or settings.GROQ_TEXT_MODEL
        url = f"{settings.GROQ_BASE_URL}/chat/completions"
        headers = {
            "Authorization": f"Bearer {settings.GROQ_API_KEY}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "temperature": temperature,
        }
        if "gpt-oss" in target_model.lower():
            payload["reasoning_effort"] = "low"
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            if resp.status_code >= 400:
                detail = resp.text[:400]
                raise RuntimeError(f"Groq API HTTP {resp.status_code}: {detail}")
            data = resp.json()
            choices = data.get("choices") or []
            if not choices:
                raise RuntimeError("Groq API returned empty choices.")
            return str(choices[0].get("message", {}).get("content") or "").strip()

    def get_status(self) -> dict[str, Any]:
        return {
            "provider": "groq",
            "groq_configured": settings.groq_configured,
            "configured": settings.groq_configured,
            # Legacy compatibility field so existing clients don't break
            "gemini_configured": settings.groq_configured,
            "groq_key_masked": settings.groq_key_masked,
            "env_path": str(settings.ENV_PATH),
            "mode": "live" if settings.groq_configured else "mock_fallback",
            "model": settings.GROQ_TEXT_MODEL,
            "vision_model": settings.GROQ_VISION_MODEL,
            "base_url": settings.GROQ_BASE_URL,
            "setup_instructions": (
                None
                if settings.groq_configured
                else f"Set GROQ_API_KEY in {settings.ENV_PATH} and restart the backend to enable live Groq AI (openai/gpt-oss-120b)."
            ),
        }

    def extract_report(self, file_path: Path, mime_type: str, original_filename: str) -> dict[str, Any]:
        """Extract structured lab data or prescription drafts from PDF/JPG/PNG using Groq Vision or Text."""
        raw_text, local_engine = extract_raw_text_from_file(file_path, mime_type)

        if settings.groq_configured:
            prompt = """
You are a careful medical document transcription assistant.
Extract structured data from this uploaded medical lab report or prescription.
RULES:
1. Transcribe ONLY what appears in the document. Do NOT diagnose diseases, prescribe medicines, or invent values.
2. For each lab test, extract exact test_name, result_text, unit, reference_range_text, and confidence (0.0 to 1.0).
3. If this is a prescription (or lists prescribed medicines), populate suggested_medicines as DRAFT items for user review. If handwriting is unclear, mark "(unclear - verify)" in the name or dosage_note.
4. Detect report_type from: Complete Blood Count (CBC), Lipid Profile, Thyroid Panel, Blood Glucose / HbA1c, Liver Function Test (LFT), Kidney Function Test (KFT), Prescription, General Lab Report.
5. Return STRICT JSON ONLY matching this schema:
{
  "report_type": "string",
  "lab_name": "string or null",
  "report_date": "YYYY-MM-DD or null",
  "patient_name": "string or null",
  "extracted_text": "plain transcription preserving doctor notes and unclear words marked [unclear]",
  "parameters": [
    {"test_name": "string", "result_text": "string", "unit": "string", "reference_range_text": "string", "confidence": 0.95}
  ],
  "suggested_medicines": [
    {"name": "string", "dosage_note": "string", "meal_timing": "before_food|after_food|with_food|any_time", "frequency_type": "daily|weekly|custom_days", "purpose_note": "string", "time_slots": [{"slot": "morning", "time": "08:00"}], "notes": "string"}
  ]
}
"""
            # Prefer Groq Vision (Llama 4 Scout) for images or scanned PDFs without embedded text
            is_image = file_path.suffix.lower() in (".jpg", ".jpeg", ".png") or "image/" in (mime_type or "").lower()
            use_vision = is_image or len(raw_text.strip()) < 30

            if use_vision:
                try:
                    data_urls = _file_to_image_data_urls(file_path, mime_type, max_pages=2)
                    if data_urls:
                        content_parts: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
                        for url in data_urls:
                            content_parts.append({"type": "image_url", "image_url": {"url": url}})
                        reply = self._chat_completion(
                            messages=[{"role": "user", "content": content_parts}],
                            model=settings.GROQ_VISION_MODEL,
                            temperature=0.1,
                            json_mode=True,
                        )
                        parsed = _extract_json_block(reply)
                        if parsed:
                            return self._normalize_extracted_payload(
                                parsed,
                                fallback_text=raw_text,
                                engine=f"groq:{settings.GROQ_VISION_MODEL}",
                            )
                except Exception as exc:
                    logger.warning("Groq Vision OCR failed, trying text/fallback: %s", exc)

            # For digital PDFs with embedded text, structure using Llama 3.3 70B
            if raw_text.strip():
                try:
                    reply = self._chat_completion(
                        messages=[
                            {
                                "role": "user",
                                "content": f"{prompt}\n\nDOCUMENT TEXT:\n{raw_text[:12000]}",
                            }
                        ],
                        model=settings.GROQ_TEXT_MODEL,
                        temperature=0.1,
                        json_mode=True,
                    )
                    parsed = _extract_json_block(reply)
                    if parsed:
                        return self._normalize_extracted_payload(
                            parsed,
                            fallback_text=raw_text,
                            engine=f"groq:{settings.GROQ_TEXT_MODEL}",
                        )
                except Exception as exc:
                    logger.warning("Groq text extraction failed, using local fallback: %s", exc)

        # Clean fallback extraction using PyMuPDF/pdfplumber/Tesseract + heuristics
        detected_type = detect_report_type(raw_text, original_filename)
        params = heuristic_parse_parameters(raw_text)
        meds = heuristic_parse_medicines(raw_text)

        date_match = re.search(r"(\d{4}-\d{2}-\d{2})", raw_text)
        report_date = date_match.group(1) if date_match else date.today().isoformat()

        if not params and not meds:
            engine_name = f"fallback_mock ({local_engine})"
            if not raw_text:
                raw_text = (
                    f"[Uploaded file: {original_filename}]\n"
                    "No embedded text layer was found and live OCR did not return text. "
                    "Verify your GROQ_API_KEY in backend/.env or manually add/verify details."
                )
            if detected_type == "Prescription":
                meds = [
                    {
                        "name": "Sample Prescribed Tablet (Verify Name)",
                        "dosage_note": "Please enter exact dosage from your prescription",
                        "meal_timing": "after_food",
                        "frequency_type": "daily",
                        "purpose_note": "Enter purpose if desired",
                        "time_slots": [{"slot": "morning", "time": "08:00"}],
                        "notes": "Draft created in fallback OCR mode — please verify against your prescription.",
                    }
                ]
            else:
                params = [
                    {
                        "test_name": "Hemoglobin",
                        "canonical_name": "hemoglobin",
                        "result_text": "13.5",
                        "result_numeric": 13.5,
                        "unit": "g/dL",
                        "reference_range_text": "12.0 - 16.0",
                        "ref_low": 12.0,
                        "ref_high": 16.0,
                        "status": "normal",
                        "confidence": 0.45,
                        "needs_review": True,
                    },
                ]
        else:
            engine_name = f"local_heuristic ({local_engine})"

        return {
            "report_type": detected_type,
            "lab_name": None,
            "report_date": report_date,
            "patient_name": None,
            "extracted_text": raw_text,
            "ocr_engine": engine_name,
            "ocr_confidence": 0.85 if params else 0.45,
            "parameters": params,
            "suggested_medicines": meds,
        }

    def _normalize_extracted_payload(
        self, parsed: dict[str, Any], fallback_text: str, engine: str
    ) -> dict[str, Any]:
        params = []
        for raw_p in parsed.get("parameters") or []:
            test_name = str(raw_p.get("test_name") or "").strip()
            if not test_name:
                continue
            result_text = str(raw_p.get("result_text") or "").strip()
            unit = str(raw_p.get("unit") or "").strip()
            ref_text = str(raw_p.get("reference_range_text") or "").strip()
            conf = max(0.0, min(1.0, float(raw_p.get("confidence", 0.9))))
            num = parse_numeric_value(result_text)
            low, high = parse_reference_range(ref_text)
            status, needs_review = classify_parameter_status(num, low, high, conf)
            params.append(
                {
                    "test_name": test_name,
                    "canonical_name": canonicalize_test_name(test_name),
                    "result_text": result_text,
                    "result_numeric": num,
                    "unit": unit,
                    "reference_range_text": ref_text,
                    "ref_low": low,
                    "ref_high": high,
                    "status": status,
                    "confidence": conf,
                    "needs_review": needs_review,
                }
            )

        meds = []
        for raw_m in parsed.get("suggested_medicines") or []:
            name = str(raw_m.get("name") or "").strip()
            if not name:
                continue
            slots = raw_m.get("time_slots") or [{"slot": "morning", "time": "08:00"}]
            meds.append(
                {
                    "name": name,
                    "dosage_note": str(raw_m.get("dosage_note") or ""),
                    "meal_timing": raw_m.get("meal_timing")
                    if raw_m.get("meal_timing") in ("before_food", "after_food", "with_food", "any_time")
                    else "after_food",
                    "frequency_type": raw_m.get("frequency_type")
                    if raw_m.get("frequency_type") in ("daily", "weekly", "custom_days")
                    else "daily",
                    "purpose_note": str(raw_m.get("purpose_note") or ""),
                    "time_slots": slots,
                    "notes": str(raw_m.get("notes") or "Extracted draft — please verify with your prescription."),
                }
            )

        avg_conf = sum(p["confidence"] for p in params) / len(params) if params else 0.85
        return {
            "report_type": str(parsed.get("report_type") or "General Lab Report"),
            "lab_name": parsed.get("lab_name"),
            "report_date": parsed.get("report_date") or date.today().isoformat(),
            "patient_name": parsed.get("patient_name"),
            "extracted_text": str(parsed.get("extracted_text") or fallback_text or ""),
            "ocr_engine": engine,
            "ocr_confidence": round(avg_conf, 2),
            "parameters": params,
            "suggested_medicines": meds,
        }

    def explain_prescription_simple(
        self,
        report_title: str,
        extracted_text: str,
        suggested_medicines: list[dict[str, Any]],
        language: str = "en",
        file_path: Path | None = None,
        mime_type: str = "",
    ) -> dict[str, Any]:
        """Generate a very simple, jargon-free structured Prescription Explanation in English or Telugu."""
        med_lines = "\n".join(
            f"- {m.get('name', 'Unknown')}: dosage_note={m.get('dosage_note', '')}, "
            f"timing={m.get('meal_timing', '')}, freq={m.get('frequency_type', '')}, "
            f"notes={m.get('notes', '')}"
            for m in (suggested_medicines or [])
        ) or "No pre-parsed medicine list available."

        if settings.groq_configured:
            try:
                lang_instr = (
                    "Write the ENTIRE explanation in natural, friendly, simple Telugu (తెలుగు). "
                    "Keep medicine brand names as written on the slip in English letters."
                    if language == "te"
                    else "Write in natural, friendly, everyday English. Avoid medical jargon and long paragraphs."
                )

                if language == "te":
                    format_template = """
• **ఒక్క లైన్ సారాంశం:** (What the prescription appears to be about in simple words)
• **సూచించిన మందులు:**
  - **<Medicine name as written>** — <timing/frequency written> — <simple 1-line general use>
• **అస్పష్టమైన చేతిరాత గమనిక:** (List any unclear word/dosage and write "మీ డాక్టర్/ఫార్మసిస్ట్‌తో ధృవీకరించాలి", or say none spotted and still advise pharmacist check)
• **మీ డాక్టర్/ఫార్మసిస్ట్‌ను అడగవలసిన ప్రశ్నలు:**
  - <question 1>
  - <question 2>
  - <question 3>
"""
                else:
                    format_template = """
• **One-Line Overview:** <what the visit/prescription appears to be about in everyday words>
• **Medicines Listed:**
  - **<Medicine name as written>** — <how it is noted to be taken: timing/frequency> — <simple 1-line description of what it is generally used for>
• **Unclear Handwriting Flag:** <explicitly mark any hard-to-read word or dosage as "Needs verification with your doctor/pharmacist" instead of guessing>
• **Questions for Your Doctor/Pharmacist:**
  - <short practical question 1>
  - <short practical question 2>
  - <short practical question 3>
"""

                prompt = f"""
You are MedExplain, helping a patient with no medical background understand their doctor's prescription simply.
{lang_instr}

STRICT SAFETY RULES:
- Do NOT diagnose diseases with certainty, do NOT prescribe new medicines, and do NOT tell the patient to change or stop any dose.
- NEVER guess unclear handwriting or blurry dosages — ALWAYS flag them explicitly as "Needs verification with your doctor/pharmacist" (Telugu: "మీ డాక్టర్/ఫార్మసిస్ట్‌తో ధృవీకరించాలి").
- Keep sentences short, warm, clear, and jargon-free.

Prescription Title: {report_title}
Extracted OCR Text:
{extracted_text or 'No OCR text available.'}

Parsed Medicine Drafts:
{med_lines}

Return STRICT JSON ONLY:
{{
  "formatted_summary": "The full friendly explanation following the exact bulleted structure below",
  "doctor_questions": ["question 1", "question 2", "question 3"]
}}

Structure to use inside formatted_summary:
{format_template}
"""
                reply = self._chat_completion(
                    messages=[{"role": "user", "content": prompt}],
                    model=settings.GROQ_TEXT_MODEL,
                    temperature=0.2,
                    json_mode=True,
                )
                parsed = _extract_json_block(reply)
                summary_text = (parsed.get("formatted_summary") or "").strip()
                if summary_text:
                    return {
                        "summary": summary_text,
                        "doctor_questions": parsed.get("doctor_questions") or [],
                        "engine": f"groq:{settings.GROQ_TEXT_MODEL}",
                    }
            except Exception as exc:
                logger.warning("Groq simple prescription explanation failed: %s", exc)

        # Fallback structured template (strictly non-guessing, never adds unrelated lab info)
        if language == "te":
            bullets = []
            for m in suggested_medicines or []:
                timing = (m.get("meal_timing") or "after_food").replace("_", " ")
                bullets.append(
                    f"  - **{m.get('name', 'పేరు స్పష్టంగా లేదు')}** — {m.get('dosage_note') or 'ప్రిస్క్రిప్షన్‌లోని మోతాదు'} ({timing}) — ఈ మందు యొక్క ఖచ్చితమైన ఉపయోగాన్ని మీ డాక్టర్/ఫార్మసిస్ట్‌తో ధృవీకరించాలి."
                )
            if not bullets:
                bullets.append(
                    "  - ఈ ప్రిస్క్రిప్షన్ నుండి మందుల పేర్లు స్పష్టంగా చదవబడలేదు — మీ డాక్టర్/ఫార్మసిస్ట్‌తో ధృవీకరించాలి."
                )
            summary = (
                f"• **ఒక్క లైన్ సారాంశం:** '{report_title}' అనేది డాక్టర్ ఇచ్చిన మందుల ప్రిస్క్రిప్షన్. "
                "మందుల పేర్లు మరియు వివరాల కోసం లైవ్ Groq AI కనెక్షన్ అందుబాటులో లేకపోతే అన్ని వివరాలను జాగ్రత్తగా తనిఖీ చేయాలి.\n"
                "• **సూచించిన మందులు:**\n"
                + "\n".join(bullets)
                + "\n• **అస్పష్టమైన చేతిరాత గమనిక:** చేతిరాత లేదా మోతాదు స్పష్టంగా లేని ప్రతి అంశాన్ని ఊహించకుండా **మీ డాక్టర్/ఫార్మసిస్ట్‌తో ధృవీకరించాలి**.\n"
                "• **మీ డాక్టర్/ఫార్మసిస్ట్‌ను అడగవలసిన ప్రశ్నలు:**\n"
                "  - ప్రతి మందును భోజనానికి ముందు తీసుకోవాలా లేక తర్వాత తీసుకోవాలా?\n"
                "  - ఈ మందులను ఎన్ని రోజుల పాటు కొనసాగించాలి?\n"
                "  - ఒకవేళ డోస్ మర్చిపోతే ఏమి చేయాలి?"
            )
            questions = [
                "ప్రతి మందును భోజనానికి ముందు తీసుకోవాలా లేక తర్వాత తీసుకోవాలా?",
                "ఈ మందులను ఎన్ని రోజుల పాటు కొనసాగించాలి?",
                "ఒకవేళ డోస్ మర్చిపోతే ఏమి చేయాలి?",
            ]
            return {"summary": summary, "doctor_questions": questions, "engine": "fallback_prescription"}

        bullets = []
        for m in suggested_medicines or []:
            timing = (m.get("meal_timing") or "after_food").replace("_", " ")
            dosage = m.get("dosage_note") or "as written on slip"
            purpose = m.get("purpose_note") or "confirm general use with your pharmacist"
            bullets.append(
                f"  - **{m.get('name', 'Unreadable medicine name')}** — {dosage} ({timing}) — {purpose}."
            )
        if not bullets:
            bullets.append(
                "  - No medicine lines were automatically parsed from this image — Needs verification with your doctor/pharmacist."
            )
        summary = (
            f"• **One-Line Overview:** '{report_title}' appears to be a doctor's prescription slip. "
            "Configure a working `GROQ_API_KEY` in `backend/.env` to read handwritten slips directly in simple language.\n"
            "• **Medicines Listed:**\n"
            + "\n".join(bullets)
            + "\n• **Unclear Handwriting Flag:** Any hard-to-read name, strength, or timing **Needs verification with your doctor/pharmacist** — do not guess.\n"
            "• **Questions for Your Doctor/Pharmacist:**\n"
            "  - Should each medicine be taken before or after food?\n"
            "  - How many days should I take these medicines?\n"
            "  - What should I do if I accidentally miss a dose?"
        )
        questions = [
            "Should each medicine be taken before or after food?",
            "How many days should I take these medicines?",
            "What should I do if I accidentally miss a dose?",
        ]
        return {"summary": summary, "doctor_questions": questions, "engine": "fallback_prescription"}

    def explain_report(
        self,
        report_title: str,
        report_type: str,
        parameters: list[dict[str, Any]],
        language: str = "en",
        mode: str = "simple",
        extracted_text: str = "",
        suggested_medicines: list[dict[str, Any]] | None = None,
        file_path: Path | None = None,
        mime_type: str = "",
    ) -> dict[str, Any]:
        """Generate plain-language educational explanations (supports Prescription Simple Mode + Lab reports)."""
        is_prescription = "prescription" in (report_type or "").lower()
        if is_prescription:
            res = self.explain_prescription_simple(
                report_title=report_title,
                extracted_text=extracted_text,
                suggested_medicines=suggested_medicines or [],
                language=language,
                file_path=file_path,
                mime_type=mime_type,
            )
            return {
                "summary": res["summary"],
                "parameter_explanations": {},
                "doctor_questions": res.get("doctor_questions") or [],
                "engine": res.get("engine", "prescription_mode"),
            }

        if settings.groq_configured and parameters:
            try:
                lang_label = "Telugu (తెలుగు, natural everyday language)" if language == "te" else "simple English"
                style_desc = (
                    "everyday analogies and easy patient-friendly wording"
                    if mode == "simple"
                    else "clear educational detail covering test purpose, general meaning of high/low/normal values, and non-diagnostic context"
                )
                param_lines = "\n".join(
                    f"- {p['test_name']}: {p['result_text']} {p['unit']} (Ref: {p['reference_range_text'] or 'N/A'}, Flag: {p['status']})"
                    for p in parameters
                )
                prompt = f"""
You are MedExplain, an educational health-literacy assistant.
Language: {lang_label}
Style: {style_desc}
STRICT SAFETY RULE: NEVER diagnose any disease, NEVER prescribe medicines, and NEVER suggest changing or stopping treatments. Only explain what each test measures generally and what values outside the printed reference range mean in general terms.

Report: {report_title} ({report_type})
Parameters:
{param_lines}

Return STRICT JSON ONLY:
{{
  "summary": "overall friendly educational summary paragraph",
  "parameter_explanations": {{
    "EXACT_TEST_NAME": "explanation text"
  }},
  "doctor_questions": ["question 1", "question 2", "question 3"]
}}
"""
                reply = self._chat_completion(
                    messages=[{"role": "user", "content": prompt}],
                    model=settings.GROQ_TEXT_MODEL,
                    temperature=0.2,
                    json_mode=True,
                )
                parsed = _extract_json_block(reply)
                if parsed.get("summary"):
                    return {
                        "summary": parsed["summary"],
                        "parameter_explanations": parsed.get("parameter_explanations") or {},
                        "doctor_questions": parsed.get("doctor_questions") or [],
                        "engine": f"groq:{settings.GROQ_TEXT_MODEL}",
                    }
            except Exception as exc:
                logger.warning("Groq explanation failed, using educational KB fallback: %s", exc)

        # Deterministic curated KB fallback for lab reports
        param_explanations: dict[str, str] = {}
        high_names: list[str] = []
        low_names: list[str] = []
        unclear_names: list[str] = []

        for p in parameters:
            kb = get_knowledge_by_canonical(p["canonical_name"])
            status = p["status"]
            if status == "high":
                high_names.append(p["test_name"])
            elif status == "low":
                low_names.append(p["test_name"])
            elif status == "unclear":
                unclear_names.append(p["test_name"])

            if kb:
                if language == "te":
                    base = kb["simple_te"] if mode == "simple" else kb["detailed_te"]
                    if status == "low":
                        status_note = f" మీ విలువ ({p['result_text']} {p['unit']}) రిపోర్ట్ పరిధి ({p['reference_range_text']}) కంటే తక్కువగా గుర్తించబడింది."
                    elif status == "high":
                        status_note = f" మీ విలువ ({p['result_text']} {p['unit']}) రిపోర్ట్ పరిధి ({p['reference_range_text']}) కంటే ఎక్కువగా గుర్తించబడింది."
                    elif status == "normal":
                        status_note = f" మీ విలువ ({p['result_text']} {p['unit']}) రిపోర్ట్‌లో ఉన్న సాధారణ పరిధి ({p['reference_range_text']}) లోపల ఉంది."
                    else:
                        status_note = " రిఫరెన్స్ పరిధి స్పష్టంగా లేకపోవడంతో దయచేసి మీ డాక్టర్‌తో సమీక్షించండి."
                    param_explanations[p["test_name"]] = base + status_note
                else:
                    base = kb["simple_en"] if mode == "simple" else kb["detailed_en"]
                    if status == "low":
                        status_note = f" On this report, your reading ({p['result_text']} {p['unit']}) is flagged below the printed reference range ({p['reference_range_text']})."
                    elif status == "high":
                        status_note = f" On this report, your reading ({p['result_text']} {p['unit']}) is flagged above the printed reference range ({p['reference_range_text']})."
                    elif status == "normal":
                        status_note = f" On this report, your reading ({p['result_text']} {p['unit']}) falls within the printed reference range ({p['reference_range_text']})."
                    else:
                        status_note = " The reference range could not be matched automatically, so please review this line manually."
                    param_explanations[p["test_name"]] = base + status_note
            else:
                if language == "te":
                    param_explanations[p["test_name"]] = (
                        f"{p['test_name']} విలువ {p['result_text']} {p['unit']} (పరిధి: {p['reference_range_text'] or 'లభ్యం కాలేదు'}). "
                        "ఈ పరీక్ష యొక్క వ్యక్తిగత అర్థం కోసం మీ డాక్టర్‌ను అడగండి."
                    )
                else:
                    param_explanations[p["test_name"]] = (
                        f"{p['test_name']} recorded {p['result_text']} {p['unit']} "
                        f"(printed range: {p['reference_range_text'] or 'not available'}). "
                        "Ask your doctor how this specific marker fits into your overall health picture."
                    )

        total = len(parameters)
        normal_count = total - len(high_names) - len(low_names) - len(unclear_names)

        if language == "te":
            if mode == "simple":
                summary = (
                    f"ఈ '{report_title}' ({report_type}) రిపోర్ట్‌లో మొత్తం {total} పరీక్షా విలువలు నమోదయ్యాయి. "
                    f"వీటిలో {normal_count} విలువలు రిపోర్ట్ పరిధిలో సాధారణంగా ఉన్నాయి, "
                    f"{len(high_names)} ఎక్కువగా, {len(low_names)} తక్కువగా గుర్తించబడ్డాయి."
                )
            else:
                summary = (
                    f"విద్యాపరమైన వివరణ: '{report_title}' ({report_type}) లోని {total} పరీక్షలలో "
                    f"{normal_count} విలువలు ముద్రించిన రిఫరెన్స్ పరిధిలో ఉన్నాయి. "
                    f"పరిధి కంటే భిన్నంగా ఉన్నవి — ఎక్కువ: {', '.join(high_names) if high_names else 'లేవు'}; "
                    f"తక్కువ: {', '.join(low_names) if low_names else 'లేవు'}. "
                    "ల్యాబ్ విలువలు ఎప్పుడూ ఒకే సంఖ్యతో వ్యాధిని నిర్ధారించవు; మీ పూర్తి ఆరోగ్య చరిత్రతో కలిపి డాక్టర్ సమీక్షిస్తారు."
                )
            doctor_questions = [
                "సాధారణ పరిధి కంటే భిన్నంగా ఉన్న విలువలు నా విషయంలో ఏమైనా ప్రాధాన్యత కలిగి ఉన్నాయా?",
                "ఈ పరీక్షలను మళ్ళీ ఎప్పుడు చేయించుకోవడం మంచిది?",
                "ఈ రిపోర్ట్ ప్రకారం ఆహారం లేదా జీవనశైలిలో ఏవైనా సాధారణ జాగ్రత్తలు తీసుకోవాలా?",
            ]
        else:
            if mode == "simple":
                summary = (
                    f"This {report_type} report ('{report_title}') includes {total} test measurements. "
                    f"{normal_count} fall within the lab's printed reference range, "
                    f"{len(high_names)} are flagged high, and {len(low_names)} are flagged low."
                    + (f" ({len(unclear_names)} line(s) need manual review.)" if unclear_names else "")
                    + " Remember, out-of-range flags are discussion points for your doctor—not a diagnosis."
                )
            else:
                summary = (
                    f"Educational overview of '{report_title}' ({report_type}): out of {total} extracted parameters, "
                    f"{normal_count} are within the printed laboratory reference range. "
                    f"Above-range flags: {', '.join(high_names) if high_names else 'None'}. "
                    f"Below-range flags: {', '.join(low_names) if low_names else 'None'}. "
                    f"Needs manual verification: {', '.join(unclear_names) if unclear_names else 'None'}. "
                    "Reference ranges represent general population benchmarks for that specific lab's equipment. "
                    "Individual interpretation always requires a physician considering your symptoms, history, and medications."
                )
            doctor_questions = [
                f"What do the flagged values ({', '.join((high_names + low_names)[:3]) or 'in this report'}) mean in the context of my overall health?",
                "Should any of these tests be repeated after a certain period or with fasting preparation?",
                "Are there lifestyle, hydration, or nutrition factors worth discussing based on these numbers?",
            ]

        return {
            "summary": summary,
            "parameter_explanations": param_explanations,
            "doctor_questions": doctor_questions,
            "engine": "kb_educational_fallback",
        }

    def rag_chat_reply(
        self,
        question: str,
        report_title: str,
        report_type: str,
        extracted_text: str,
        parameters: list[dict[str, Any]],
        suggested_medicines: list[dict[str, Any]],
        kb_docs: list[dict[str, Any]],
        history: list[dict[str, str]],
        language: str = "en",
        file_path: Path | None = None,
        mime_type: str = "",
    ) -> dict[str, Any]:
        is_prescription = "prescription" in (report_type or "").lower()
        wants_simple_rx = is_prescription and is_prescription_explain_request(question)

        # If the user asks to explain/describe a prescription simply, use the structured mode
        if wants_simple_rx:
            rx = self.explain_prescription_simple(
                report_title=report_title,
                extracted_text=extracted_text,
                suggested_medicines=suggested_medicines,
                language=language,
                file_path=file_path,
                mime_type=mime_type,
            )
            disclaimer = DISCLAIMER_TE if language == "te" else DISCLAIMER_EN
            return {"answer": f"{rx['summary']}\n\n{disclaimer}", "engine": rx["engine"]}

        report_context = "\n".join(
            f"- {p['test_name']}: {p['result_text']} {p['unit']} (Ref: {p['reference_range_text'] or 'N/A'}, Status: {p['status']})"
            for p in parameters
        ) or "None (no numeric lab parameters extracted)."

        meds_context = "\n".join(
            f"- {m.get('name', '')}: dosage={m.get('dosage_note', '')}, timing={m.get('meal_timing', '')}, frequency={m.get('frequency_type', '')}, notes={m.get('notes', '')}"
            for m in (suggested_medicines or [])
        ) or "None."

        kb_context = (
            "\n\n".join(f"[{d['source']}] {d['title']}: {d['content']}" for d in kb_docs)
            if kb_docs
            else "No separate knowledge-base lab articles matched this specific question."
        )

        llm_error_msg: str | None = None
        if settings.groq_configured:
            try:
                lang_instr = (
                    "Answer warmly and directly in simple Telugu (తెలుగు). Keep medicine/test names in English brackets when helpful."
                    if language == "te"
                    else "Answer warmly and directly in plain, easy-to-understand English."
                )
                rx_hint = (
                    "This document is a PRESCRIPTION. Focus directly on the prescription text, doctor notes, and medicines listed — "
                    "do NOT bring up unrelated blood/lab tests like cholesterol or creatinine unless the user asked about them. "
                    "If handwriting or dosage looks unclear, clearly mark it as 'Needs verification with your doctor/pharmacist'."
                    if is_prescription
                    else "Answer the user's EXACT question using the uploaded report values/OCR text and only relevant reference information."
                )

                system_prompt = f"""
You are MedExplain AI, a safe educational medical report assistant.
{lang_instr}
{rx_hint}

STRICT SAFETY RULES:
- Directly answer the user's actual question first.
- NEVER diagnose any disease or condition.
- NEVER prescribe medicines, change dosages, or suggest stopping treatment.
- Ground your answer ONLY in the uploaded document text, extracted items, and relevant reference chunks below.
- Do NOT invent details that aren't in the document.
- End with a short reminder to confirm personal medical decisions with a doctor or pharmacist.

Uploaded Document: {report_title} (Type: {report_type})

Extracted OCR Text from Document:
{extracted_text or 'No OCR text available.'}

Extracted Prescription Medicine Drafts:
{meds_context}

Extracted Lab Parameters:
{report_context}

Relevant Trusted Medical Reference Chunks (if any):
{kb_context}
"""
                messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
                for m in history[-6:]:
                    role = "assistant" if m.get("role") == "assistant" else "user"
                    content = (m.get("content") or "").strip()
                    if content:
                        messages.append({"role": role, "content": content})
                # Ensure the user's exact question is always the final turn
                if not messages or messages[-1].get("role") != "user" or messages[-1].get("content") != question:
                    messages.append({"role": "user", "content": question})

                reply = self._chat_completion(
                    messages=messages,
                    model=settings.GROQ_TEXT_MODEL,
                    temperature=0.25,
                )
                if reply:
                    return {
                        "answer": reply,
                        "engine": f"groq:{settings.GROQ_TEXT_MODEL}",
                    }
            except Exception as exc:
                llm_error_msg = str(exc)
                logger.warning("Groq RAG chat failed: %s", exc)

        # Clean fallback mode: NEVER return unrelated lab snippets!
        if llm_error_msg:
            if language == "te":
                return {
                    "answer": (
                        f"మీ నిర్దిష్ట ప్రశ్నకు సమాధానం ఇవ్వడానికి Groq AI ({settings.GROQ_TEXT_MODEL}) తో కనెక్ట్ కాలేదు. "
                        f"దయచేసి `backend/.env` లోని మీ `GROQ_API_KEY` చెల్లుబాటు అయ్యేదో లేదో తనిఖీ చేయండి.\n\n"
                        f"{DISCLAIMER_TE}"
                    ),
                    "engine": "groq_error_fallback",
                }
            return {
                "answer": (
                    f"I could not reach Groq AI ({settings.GROQ_TEXT_MODEL}) to answer your specific question right now. "
                    f"Please verify that the `GROQ_API_KEY` in `backend/.env` is valid and active (error: {llm_error_msg[:180]}).\n\n"
                    f"{DISCLAIMER_EN}"
                ),
                "engine": "groq_error_fallback",
            }

        if not settings.groq_configured:
            if kb_docs and not is_prescription:
                top_kb = kb_docs[0]
                if language == "te":
                    return {
                        "answer": (
                            f"మీ ప్రశ్నకు సంబంధించిన సాధారణ సమాచారం ({top_kb['source']} — {top_kb['title']}):\n"
                            f"{top_kb.get('simple_te') or top_kb['content']}\n\n"
                            "గమనిక: మీ నిర్దిష్ట ప్రశ్నకు వ్యక్తిగతంగా సమాధానం పొందడానికి `backend/.env` లో `GROQ_API_KEY` ని జోడించి బ్యాకెండ్‌ను రీస్టార్ట్ చేయండి.\n\n"
                            f"{DISCLAIMER_TE}"
                        ),
                        "engine": "chromadb_kb_fallback",
                    }
                return {
                    "answer": (
                        f"General educational info matching your question ({top_kb['source']} — {top_kb['title']}):\n"
                        f"{top_kb['content']}\n\n"
                        "Note: To get a direct, conversational answer to this specific question about your uploaded document, "
                        "please configure a working `GROQ_API_KEY` in `backend/.env` and restart the backend.\n\n"
                        f"{DISCLAIMER_EN}"
                    ),
                    "engine": "chromadb_kb_fallback",
                }

            if language == "te":
                return {
                    "answer": (
                        f"ఈ నిర్దిష్ట ప్రశ్నకు ('{question}') సమాధానం ఇవ్వడానికి `backend/.env` లో చెల్లుబాటు అయ్యే `GROQ_API_KEY` అవసరం. "
                        "కీ కాన్ఫిగర్ చేయనందున సంబంధితం లేని ల్యాబ్ సమాచారాన్ని చూపించడం లేదు. "
                        "దయచేసి API కీ జోడించి బ్యాకెండ్‌ను రీస్టార్ట్ చేయండి.\n\n"
                        f"{DISCLAIMER_TE}"
                    ),
                    "engine": "fallback_needs_key",
                }
            return {
                "answer": (
                    f"Answering your specific question (\"{question}\") about \"{report_title}\" requires a working "
                    "`GROQ_API_KEY` configured in `backend/.env`. No unrelated lab definitions are shown here. "
                    "Please add your Groq API key and restart the backend.\n\n"
                    f"{DISCLAIMER_EN}"
                ),
                "engine": "fallback_needs_key",
            }

        return {
            "answer": (
                f"I could not generate an answer for that question right now. Please try again.\n\n"
                f"{DISCLAIMER_TE if language == 'te' else DISCLAIMER_EN}"
            ),
            "engine": "fallback_empty",
        }

    def summarize_trends(
        self,
        series: list[dict[str, Any]],
        flags: list[str],
        language: str = "en",
    ) -> tuple[str, list[str], str]:
        if settings.groq_configured and series:
            try:
                lang_label = "Telugu (తెలుగు)" if language == "te" else "simple English"
                summary_lines = []
                for s in series:
                    pts = " -> ".join(
                        f"{p['report_date']}: {p['result_text']} {p['unit']} ({p['status']})"
                        for p in s["points"]
                    )
                    summary_lines.append(f"- {s['display_name']}: {pts}")
                prompt = f"""
You are MedExplain, an educational health-trend assistant.
Language: {lang_label}
STRICT SAFETY: Do NOT diagnose diseases, prescribe, or suggest altering medications.
Summarize the numerical trends neutrally across dates and flag any unit/lab/reference-range changes.

Trends:
{chr(10).join(summary_lines)}

Data Comparison Warnings:
{chr(10).join(flags) if flags else 'None'}

Return STRICT JSON ONLY:
{{
  "trend_summary": "concise educational paragraph",
  "doctor_questions": ["q1", "q2", "q3"]
}}
"""
                reply = self._chat_completion(
                    messages=[{"role": "user", "content": prompt}],
                    model=settings.GROQ_TEXT_MODEL,
                    temperature=0.2,
                    json_mode=True,
                )
                parsed = _extract_json_block(reply)
                if parsed.get("trend_summary"):
                    return (
                        parsed["trend_summary"],
                        parsed.get("doctor_questions") or [],
                        f"groq:{settings.GROQ_TEXT_MODEL}",
                    )
            except Exception as exc:
                logger.warning("Groq trend summary failed: %s", exc)

        up_list = [s["display_name"] for s in series if s["direction"] == "up"]
        down_list = [s["display_name"] for s in series if s["direction"] == "down"]
        stable_list = [s["display_name"] for s in series if s["direction"] == "stable"]

        if language == "te":
            summary = (
                f"ఎంచుకున్న రిపోర్టులలో {len(series)} సమాన పరీక్షా విలువలను పోల్చాము. "
                f"పెరిగినవి: {', '.join(up_list) if up_list else 'లేవు'}; "
                f"తగ్గినవి: {', '.join(down_list) if down_list else 'లేవు'}; "
                f"స్థిరంగా ఉన్నవి: {', '.join(stable_list) if stable_list else 'లేవు'}. "
                + ("గమనిక: కొన్ని రిపోర్టుల మధ్య ల్యాబ్, యూనిట్లు లేదా రిఫరెన్స్ పరిధి మారింది." if flags else "")
            )
            questions = [
                "కాలక్రమేణా కనిపిస్తున్న ఈ మార్పులు సాధారణమైనవా లేదా గమనించాల్సినవా?",
                "వేర్వేరు ల్యాబ్‌లలో చేసిన పరీక్షలను ఒకే విధంగా పోల్చవచ్చా?",
                "తదుపరి ఫాలో-అప్ పరీక్ష ఎప్పుడు చేయించుకోవాలి?",
            ]
        else:
            summary = (
                f"Across the selected reports, {len(series)} matching parameter(s) were compared chronologically. "
                f"Values trending higher: {', '.join(up_list) if up_list else 'None'}. "
                f"Values trending lower: {', '.join(down_list) if down_list else 'None'}. "
                f"Relatively stable: {', '.join(stable_list) if stable_list else 'None'}. "
                + (
                    f"Important comparison alert: {len(flags)} difference(s) in units, labs, or reference ranges were detected—always verify equivalence before comparing directly."
                    if flags
                    else "Units and lab reference ranges matched across the compared parameters."
                )
            )
            questions = [
                "Are the upward or downward changes seen between these dates meaningful for my health?",
                "Could differences in lab equipment, fasting, or timing explain any variation?",
                "What target ranges should we monitor at my next routine checkup?",
            ]
        return summary, questions, "deterministic_fallback"


# Export singleton under both names so existing imports keep working seamlessly
groq_service = GroqService()
gemini_service = groq_service
