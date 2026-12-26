from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import settings
from app.database import get_db
from app.models import Report, ReportParameter, User
from app.schemas import (
    ExplainRequest,
    ReportDetailOut,
    ReportListItem,
    ReportParameterOut,
    ReportParameterUpdate,
    SuggestedMedicine,
)
from app.services.analysis_service import (
    canonicalize_test_name,
    classify_parameter_status,
    parse_numeric_value,
    parse_reference_range,
)
from app.services.gemini_service import gemini_service
from app.services.pdf_service import generate_report_pdf

router = APIRouter(prefix="/api/reports", tags=["Reports"])

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
ALLOWED_MIME_PREFIXES = ("application/pdf", "image/jpeg", "image/png", "image/jpg")


def serialize_report_list_item(r: Report) -> ReportListItem:
    params = r.parameters or []
    abnormal = sum(1 for p in params if p.status in ("low", "high"))
    review = sum(1 for p in params if p.needs_review and not p.verified_by_user)
    return ReportListItem(
        id=r.id,
        title=r.title,
        original_filename=r.original_filename,
        mime_type=r.mime_type,
        file_size=r.file_size,
        report_type=r.report_type,
        lab_name=r.lab_name,
        report_date=r.report_date,
        ocr_engine=r.ocr_engine,
        ocr_confidence=r.ocr_confidence,
        is_demo=r.is_demo,
        uploaded_at=r.uploaded_at,
        parameter_count=len(params),
        abnormal_count=abnormal,
        needs_review_count=review,
    )


def serialize_report_detail(r: Report) -> ReportDetailOut:
    try:
        doctor_questions = json.loads(r.doctor_questions_json or "[]")
    except Exception:
        doctor_questions = []
    try:
        raw_meds = json.loads(r.suggested_medicines_json or "[]")
        suggested_meds = [SuggestedMedicine(**m) for m in raw_meds]
    except Exception:
        suggested_meds = []

    return ReportDetailOut(
        id=r.id,
        title=r.title,
        original_filename=r.original_filename,
        mime_type=r.mime_type,
        file_size=r.file_size,
        report_type=r.report_type,
        lab_name=r.lab_name,
        report_date=r.report_date,
        patient_name=r.patient_name,
        extracted_text=r.extracted_text or "",
        ocr_engine=r.ocr_engine,
        ocr_confidence=r.ocr_confidence,
        summary_simple_en=r.summary_simple_en,
        summary_detailed_en=r.summary_detailed_en,
        summary_simple_te=r.summary_simple_te,
        summary_detailed_te=r.summary_detailed_te,
        doctor_questions=doctor_questions,
        suggested_medicines=suggested_meds,
        is_demo=r.is_demo,
        uploaded_at=r.uploaded_at,
        parameters=[ReportParameterOut.model_validate(p) for p in r.parameters],
    )


def _get_user_report(db: Session, user: User, report_id: int) -> Report:
    report = (
        db.query(Report).filter(Report.id == report_id, Report.user_id == user.id).first()
    )
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    return report


@router.post("/upload", response_model=ReportDetailOut, status_code=status.HTTP_201_CREATED)
async def upload_report(
    file: UploadFile = File(...),
    title: str = Form(""),
    report_type_override: str = Form(""),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    filename = file.filename or "medical_report"
    ext = Path(filename).suffix.lower()
    content_type = (file.content_type or "").lower()

    if ext not in ALLOWED_EXTENSIONS and not any(content_type.startswith(p) for p in ALLOWED_MIME_PREFIXES):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF, JPG, and PNG files are supported.",
        )

    data = await file.read()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File exceeds maximum size limit of {settings.MAX_UPLOAD_MB} MB.",
        )

    user_dir = settings.UPLOAD_DIR / str(current_user.id)
    user_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext or '.bin'}"
    dest = user_dir / stored_name
    dest.write_bytes(data)

    extracted = gemini_service.extract_report(
        file_path=dest,
        mime_type=content_type or ("application/pdf" if ext == ".pdf" else "image/jpeg"),
        original_filename=filename,
    )

    final_type = report_type_override.strip() or extracted["report_type"]
    final_title = title.strip() or Path(filename).stem.replace("_", " ").replace("-", " ").title()

    report = Report(
        user_id=current_user.id,
        title=final_title,
        original_filename=filename,
        stored_filename=stored_name,
        file_path=str(dest),
        mime_type=content_type or ("application/pdf" if ext == ".pdf" else "image/jpeg"),
        file_size=len(data),
        report_type=final_type,
        lab_name=extracted.get("lab_name"),
        report_date=extracted.get("report_date"),
        patient_name=extracted.get("patient_name") or current_user.full_name,
        extracted_text=extracted.get("extracted_text") or "",
        ocr_engine=extracted.get("ocr_engine") or "fallback",
        ocr_confidence=float(extracted.get("ocr_confidence") or 0.75),
        suggested_medicines_json=json.dumps(extracted.get("suggested_medicines") or [], ensure_ascii=False),
    )
    db.add(report)
    db.flush()

    param_models: list[ReportParameter] = []
    param_dicts: list[dict] = []
    for p in extracted.get("parameters") or []:
        pm = ReportParameter(
            report_id=report.id,
            test_name=p["test_name"],
            canonical_name=p["canonical_name"],
            result_text=p["result_text"],
            result_numeric=p["result_numeric"],
            unit=p["unit"],
            reference_range_text=p["reference_range_text"],
            ref_low=p["ref_low"],
            ref_high=p["ref_high"],
            status=p["status"],
            confidence=p["confidence"],
            needs_review=p["needs_review"],
            verified_by_user=False,
        )
        db.add(pm)
        param_models.append(pm)
        param_dicts.append(p)

    # Auto-generate initial simple English & Telugu summaries for smooth UX
    is_prescription = "prescription" in (final_type or "").lower()
    suggested_meds_list = extracted.get("suggested_medicines") or []
    if param_dicts or is_prescription:
        en_s = gemini_service.explain_report(
            final_title,
            final_type,
            param_dicts,
            "en",
            "simple",
            extracted_text=report.extracted_text or "",
            suggested_medicines=suggested_meds_list,
            file_path=dest,
            mime_type=report.mime_type or "",
        )
        te_s = gemini_service.explain_report(
            final_title,
            final_type,
            param_dicts,
            "te",
            "simple",
            extracted_text=report.extracted_text or "",
            suggested_medicines=suggested_meds_list,
            file_path=dest,
            mime_type=report.mime_type or "",
        )
        report.summary_simple_en = en_s["summary"]
        report.summary_simple_te = te_s["summary"]
        report.doctor_questions_json = json.dumps(en_s.get("doctor_questions") or [], ensure_ascii=False)
        for pm in param_models:
            pm.explanation_simple_en = en_s["parameter_explanations"].get(pm.test_name)
            pm.explanation_simple_te = te_s["parameter_explanations"].get(pm.test_name)

    db.commit()
    db.refresh(report)
    return serialize_report_detail(report)


@router.get("", response_model=list[ReportListItem])
def list_reports(
    search: str = Query("", max_length=120),
    report_type: str = Query("", max_length=120),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Report).filter(Report.user_id == current_user.id)
    if report_type and report_type.lower() != "all":
        q = q.filter(Report.report_type == report_type)
    reports = q.order_by(Report.uploaded_at.desc()).all()

    if search.strip():
        needle = search.strip().lower()
        filtered = []
        for r in reports:
            hay = f"{r.title} {r.report_type} {r.lab_name or ''} {r.original_filename} {r.report_date or ''}".lower()
            param_hit = any(needle in (p.test_name or "").lower() for p in (r.parameters or []))
            if needle in hay or param_hit:
                filtered.append(r)
        reports = filtered

    return [serialize_report_list_item(r) for r in reports]


@router.get("/{report_id}", response_model=ReportDetailOut)
def get_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = _get_user_report(db, current_user, report_id)
    return serialize_report_detail(report)


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = _get_user_report(db, current_user, report_id)
    file_path = Path(report.file_path) if report.file_path else None
    db.delete(report)
    db.commit()

    # Permanently remove stored file
    if file_path and file_path.exists():
        try:
            file_path.unlink()
        except Exception:
            pass
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/{report_id}/parameters/{param_id}", response_model=ReportParameterOut)
def update_parameter(
    report_id: int,
    param_id: int,
    payload: ReportParameterUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = _get_user_report(db, current_user, report_id)
    param = (
        db.query(ReportParameter)
        .filter(ReportParameter.id == param_id, ReportParameter.report_id == report.id)
        .first()
    )
    if not param:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parameter not found.")

    if payload.test_name is not None:
        param.test_name = payload.test_name.strip()
        param.canonical_name = canonicalize_test_name(param.test_name)
    if payload.result_text is not None:
        param.result_text = payload.result_text.strip()
        param.result_numeric = parse_numeric_value(param.result_text)
    if payload.unit is not None:
        param.unit = payload.unit.strip()
    if payload.reference_range_text is not None:
        param.reference_range_text = payload.reference_range_text.strip()
        low, high = parse_reference_range(param.reference_range_text)
        param.ref_low = low
        param.ref_high = high

    status_val, needs_review = classify_parameter_status(
        param.result_numeric, param.ref_low, param.ref_high, confidence=1.0
    )
    param.status = status_val
    param.verified_by_user = bool(payload.verified_by_user)
    param.needs_review = False if param.verified_by_user else needs_review
    param.confidence = 1.0 if param.verified_by_user else param.confidence

    db.commit()
    db.refresh(param)
    return ReportParameterOut.model_validate(param)


@router.post("/{report_id}/parameters", response_model=ReportParameterOut, status_code=status.HTTP_201_CREATED)
def add_parameter(
    report_id: int,
    payload: ReportParameterUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = _get_user_report(db, current_user, report_id)
    if not payload.test_name or not payload.result_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="test_name and result_text are required.",
        )
    canonical = canonicalize_test_name(payload.test_name)
    num = parse_numeric_value(payload.result_text)
    low, high = parse_reference_range(payload.reference_range_text or "")
    status_val, needs_review = classify_parameter_status(num, low, high, 1.0)
    pm = ReportParameter(
        report_id=report.id,
        test_name=payload.test_name.strip(),
        canonical_name=canonical,
        result_text=payload.result_text.strip(),
        result_numeric=num,
        unit=(payload.unit or "").strip(),
        reference_range_text=(payload.reference_range_text or "").strip(),
        ref_low=low,
        ref_high=high,
        status=status_val,
        confidence=1.0,
        needs_review=False if payload.verified_by_user else needs_review,
        verified_by_user=bool(payload.verified_by_user),
    )
    db.add(pm)
    db.commit()
    db.refresh(pm)
    return ReportParameterOut.model_validate(pm)


@router.post("/{report_id}/explain", response_model=ReportDetailOut)
def generate_explanation(
    report_id: int,
    payload: ExplainRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = _get_user_report(db, current_user, report_id)
    lang = payload.language
    mode = payload.mode

    summary_field = f"summary_{mode}_{lang}"
    if not payload.force_refresh and getattr(report, summary_field):
        return serialize_report_detail(report)

    param_dicts = [
        {
            "test_name": p.test_name,
            "canonical_name": p.canonical_name,
            "result_text": p.result_text,
            "unit": p.unit,
            "reference_range_text": p.reference_range_text,
            "status": p.status,
        }
        for p in report.parameters
    ]
    try:
        suggested_meds = json.loads(report.suggested_medicines_json or "[]")
    except Exception:
        suggested_meds = []
    file_path = Path(report.file_path) if report.file_path else None

    res = gemini_service.explain_report(
        report_title=report.title,
        report_type=report.report_type,
        parameters=param_dicts,
        language=lang,
        mode=mode,
        extracted_text=report.extracted_text or "",
        suggested_medicines=suggested_meds,
        file_path=file_path,
        mime_type=report.mime_type or "",
    )
    setattr(report, summary_field, res["summary"])
    if res.get("doctor_questions"):
        report.doctor_questions_json = json.dumps(res["doctor_questions"], ensure_ascii=False)

    exp_field = f"explanation_{mode}_{lang}"
    for p in report.parameters:
        exp_text = res["parameter_explanations"].get(p.test_name)
        if exp_text:
            setattr(p, exp_field, exp_text)

    db.commit()
    db.refresh(report)
    return serialize_report_detail(report)


@router.get("/{report_id}/pdf")
def download_pdf(
    report_id: int,
    lang: Literal["en", "te", "bilingual"] = Query("en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = _get_user_report(db, current_user, report_id)

    # Ensure explanations exist for requested language(s) before generating PDF
    needed_langs = ["en", "te"] if lang == "bilingual" else [lang]
    param_dicts = [
        {
            "test_name": p.test_name,
            "canonical_name": p.canonical_name,
            "result_text": p.result_text,
            "unit": p.unit,
            "reference_range_text": p.reference_range_text,
            "status": p.status,
        }
        for p in report.parameters
    ]
    is_prescription = "prescription" in (report.report_type or "").lower()
    try:
        suggested_meds = json.loads(report.suggested_medicines_json or "[]")
    except Exception:
        suggested_meds = []
    file_path = Path(report.file_path) if report.file_path else None

    changed = False
    for lg in needed_langs:
        if not getattr(report, f"summary_simple_{lg}") and (param_dicts or is_prescription):
            res = gemini_service.explain_report(
                report.title,
                report.report_type,
                param_dicts,
                lg,
                "simple",
                extracted_text=report.extracted_text or "",
                suggested_medicines=suggested_meds,
                file_path=file_path,
                mime_type=report.mime_type or "",
            )
            setattr(report, f"summary_simple_{lg}", res["summary"])
            for p in report.parameters:
                txt = res["parameter_explanations"].get(p.test_name)
                if txt:
                    setattr(p, f"explanation_simple_{lg}", txt)
            changed = True
    if changed:
        db.commit()
        db.refresh(report)

    pdf_bytes = generate_report_pdf(report, lang=lang)
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in report.title)[:40]
    filename = f"MedExplain_{safe_name}_{lang}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
