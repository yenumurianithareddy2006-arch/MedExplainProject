from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Medicine, Report, ReportParameter, User
from app.services.analysis_service import (
    canonicalize_test_name,
    classify_parameter_status,
    parse_numeric_value,
    parse_reference_range,
)
from app.services.gemini_service import gemini_service


def _write_demo_text_file(user_id: int, filename: str, content: str) -> Path:
    user_dir = settings.UPLOAD_DIR / str(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)
    path = user_dir / filename
    path.write_text(content, encoding="utf-8")
    return path


def seed_demo_data_for_user(db: Session, user: User) -> dict[str, int]:
    """Seed 2 sample lab reports (CBC + Lipid Profile across two dates) and 1 sample Diabetes medicine schedule."""
    existing_demo_reports = (
        db.query(Report).filter(Report.user_id == user.id, Report.is_demo.is_(True)).count()
    )
    existing_demo_meds = (
        db.query(Medicine).filter(Medicine.user_id == user.id, Medicine.is_demo.is_(True)).count()
    )
    if existing_demo_reports > 0 and existing_demo_meds > 0:
        return {"reports_created": 0, "medicines_created": 0, "already_seeded": 1}

    reports_created = 0
    today = date.today()
    date_old = (today - timedelta(days=90)).isoformat()
    date_recent = (today - timedelta(days=10)).isoformat()

    if existing_demo_reports == 0:
        # Report 1: Earlier CBC + Lipid Panel
        r1_text = (
            f"Demo Diagnostics Center\nReport Date: {date_old}\n"
            "Complete Blood Count (CBC) & Lipid Profile (Baseline)\n"
            "Hemoglobin: 11.6 g/dL (Ref: 12.0 - 16.0)\n"
            "WBC: 7200 /uL (Ref: 4000 - 11000)\n"
            "RBC: 4.3 million/uL (Ref: 4.2 - 5.4)\n"
            "Platelets: 245 K/uL (Ref: 150 - 450)\n"
            "MCV: 81.0 fL (Ref: 80.0 - 100.0)\n"
            "Total Cholesterol: 224 mg/dL (Ref: < 200)\n"
            "LDL Cholesterol: 148 mg/dL (Ref: < 100)\n"
            "HDL Cholesterol: 39 mg/dL (Ref: > 40)\n"
            "Triglycerides: 185 mg/dL (Ref: < 150)\n"
        )
        r1_path = _write_demo_text_file(user.id, "demo_cbc_lipid_baseline.txt", r1_text)
        r1_params_raw = [
            ("Hemoglobin", "11.6", "g/dL", "12.0 - 16.0"),
            ("WBC", "7200", "/uL", "4000 - 11000"),
            ("RBC", "4.3", "million/uL", "4.2 - 5.4"),
            ("Platelets", "245", "K/uL", "150 - 450"),
            ("MCV", "81.0", "fL", "80.0 - 100.0"),
            ("Total Cholesterol", "224", "mg/dL", "< 200"),
            ("LDL Cholesterol", "148", "mg/dL", "< 100"),
            ("HDL Cholesterol", "39", "mg/dL", "> 40"),
            ("Triglycerides", "185", "mg/dL", "< 150"),
        ]
        r1 = _create_demo_report(
            db=db,
            user=user,
            title="CBC & Lipid Profile (Baseline)",
            original_filename="demo_cbc_lipid_baseline.pdf",
            file_path=r1_path,
            report_type="Complete Blood Count (CBC)",
            lab_name="Sunrise Health Diagnostics",
            report_date=date_old,
            extracted_text=r1_text,
            raw_params=r1_params_raw,
        )
        reports_created += 1

        # Report 2: Follow-up Lipid Profile & CBC (different lab & slightly different range to showcase change alerts!)
        r2_text = (
            f"Apollo Wellness Lab\nReport Date: {date_recent}\n"
            "Lipid Profile & CBC (Follow-Up)\n"
            "Hemoglobin: 12.8 g/dL (Ref: 12.0 - 15.5)\n"
            "WBC: 6800 /uL (Ref: 4500 - 11000)\n"
            "RBC: 4.6 million/uL (Ref: 4.2 - 5.4)\n"
            "Platelets: 260 K/uL (Ref: 150 - 450)\n"
            "MCV: 85.0 fL (Ref: 80.0 - 100.0)\n"
            "Total Cholesterol: 196 mg/dL (Ref: < 200)\n"
            "LDL Cholesterol: 122 mg/dL (Ref: < 100)\n"
            "HDL Cholesterol: 46 mg/dL (Ref: > 40)\n"
            "Triglycerides: 142 mg/dL (Ref: < 150)\n"
        )
        r2_path = _write_demo_text_file(user.id, "demo_lipid_cbc_followup.txt", r2_text)
        r2_params_raw = [
            ("Hemoglobin", "12.8", "g/dL", "12.0 - 15.5"),
            ("WBC", "6800", "/uL", "4500 - 11000"),
            ("RBC", "4.6", "million/uL", "4.2 - 5.4"),
            ("Platelets", "260", "K/uL", "150 - 450"),
            ("MCV", "85.0", "fL", "80.0 - 100.0"),
            ("Total Cholesterol", "196", "mg/dL", "< 200"),
            ("LDL Cholesterol", "122", "mg/dL", "< 100"),
            ("HDL Cholesterol", "46", "mg/dL", "> 40"),
            ("Triglycerides", "142", "mg/dL", "< 150"),
        ]
        _create_demo_report(
            db=db,
            user=user,
            title="Lipid Profile & CBC (Follow-Up)",
            original_filename="demo_lipid_cbc_followup.pdf",
            file_path=r2_path,
            report_type="Lipid Profile",
            lab_name="Apollo Wellness Lab",
            report_date=date_recent,
            extracted_text=r2_text,
            raw_params=r2_params_raw,
        )
        reports_created += 1

    medicines_created = 0
    if existing_demo_meds == 0:
        sample_med = Medicine(
            user_id=user.id,
            name="Metformin 500mg (Sample)",
            purpose_note="Diabetes Management (Demo)",
            dosage_note="1 tablet as prescribed by doctor",
            meal_timing="after_food",
            frequency_type="daily",
            days_of_week_json="[]",
            time_slots_json=json.dumps(
                [
                    {"slot": "morning", "time": "08:30"},
                    {"slot": "night", "time": "20:30"},
                ]
            ),
            start_date=today.isoformat(),
            end_date=None,
            is_active=True,
            confirmed_by_user=True,
            voice_reminder=True,
            is_demo=True,
            notes="Sample schedule created via Load Demo Data. Edit or delete anytime.",
        )
        db.add(sample_med)
        medicines_created = 1

    db.commit()
    return {
        "reports_created": reports_created,
        "medicines_created": medicines_created,
        "already_seeded": 0,
    }


def _create_demo_report(
    db: Session,
    user: User,
    title: str,
    original_filename: str,
    file_path: Path,
    report_type: str,
    lab_name: str,
    report_date: str,
    extracted_text: str,
    raw_params: list[tuple[str, str, str, str]],
) -> Report:
    report = Report(
        user_id=user.id,
        title=title,
        original_filename=original_filename,
        stored_filename=file_path.name,
        file_path=str(file_path),
        mime_type="text/plain",
        file_size=len(extracted_text.encode("utf-8")),
        report_type=report_type,
        lab_name=lab_name,
        report_date=report_date,
        patient_name=user.full_name,
        extracted_text=extracted_text,
        ocr_engine="demo_seed",
        ocr_confidence=0.98,
        is_demo=True,
    )
    db.add(report)
    db.flush()

    param_dicts = []
    param_models = []
    for test_name, result_text, unit, ref_text in raw_params:
        canonical = canonicalize_test_name(test_name)
        num = parse_numeric_value(result_text)
        low, high = parse_reference_range(ref_text)
        status, needs_review = classify_parameter_status(num, low, high, 0.98)
        pm = ReportParameter(
            report_id=report.id,
            test_name=test_name,
            canonical_name=canonical,
            result_text=result_text,
            result_numeric=num,
            unit=unit,
            reference_range_text=ref_text,
            ref_low=low,
            ref_high=high,
            status=status,
            confidence=0.98,
            needs_review=needs_review,
            verified_by_user=True,
        )
        db.add(pm)
        param_models.append(pm)
        param_dicts.append(
            {
                "test_name": test_name,
                "canonical_name": canonical,
                "result_text": result_text,
                "unit": unit,
                "reference_range_text": ref_text,
                "status": status,
            }
        )

    # Pre-populate EN & TE simple and detailed explanations from curated KB/Gemini
    en_s = gemini_service.explain_report(title, report_type, param_dicts, language="en", mode="simple")
    en_d = gemini_service.explain_report(title, report_type, param_dicts, language="en", mode="detailed")
    te_s = gemini_service.explain_report(title, report_type, param_dicts, language="te", mode="simple")
    te_d = gemini_service.explain_report(title, report_type, param_dicts, language="te", mode="detailed")

    report.summary_simple_en = en_s["summary"]
    report.summary_detailed_en = en_d["summary"]
    report.summary_simple_te = te_s["summary"]
    report.summary_detailed_te = te_d["summary"]
    report.doctor_questions_json = json.dumps(en_s.get("doctor_questions") or [], ensure_ascii=False)

    for pm in param_models:
        pm.explanation_simple_en = en_s["parameter_explanations"].get(pm.test_name)
        pm.explanation_detailed_en = en_d["parameter_explanations"].get(pm.test_name)
        pm.explanation_simple_te = te_s["parameter_explanations"].get(pm.test_name)
        pm.explanation_detailed_te = te_d["parameter_explanations"].get(pm.test_name)

    return report
