from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Report, User
from app.routers.reports_router import serialize_report_list_item
from app.schemas import CompareRequest, CompareResponse, ComparisonPoint, ComparisonSeries
from app.services.gemini_service import gemini_service

router = APIRouter(prefix="/api/compare", tags=["Historical Comparison"])


@router.post("", response_model=CompareResponse)
def compare_reports(
    payload: CompareRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    unique_ids = list(dict.fromkeys(payload.report_ids))
    if len(unique_ids) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select at least 2 distinct reports to compare.",
        )

    reports = (
        db.query(Report)
        .filter(Report.user_id == current_user.id, Report.id.in_(unique_ids))
        .all()
    )
    if len(reports) < 2:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Could not find at least 2 matching reports for your account.",
        )

    # Sort chronologically (report_date if present, fallback to uploaded_at)
    reports.sort(key=lambda r: (r.report_date or r.uploaded_at.strftime("%Y-%m-%d"), r.id))

    grouped: dict[str, list[ComparisonPoint]] = defaultdict(list)
    display_names: dict[str, str] = {}

    for r in reports:
        r_date = r.report_date or r.uploaded_at.strftime("%Y-%m-%d")
        for p in r.parameters:
            key = p.canonical_name
            display_names.setdefault(key, p.test_name)
            grouped[key].append(
                ComparisonPoint(
                    report_id=r.id,
                    report_date=r_date,
                    report_title=r.title,
                    lab_name=r.lab_name,
                    result_text=p.result_text,
                    result_numeric=p.result_numeric,
                    unit=p.unit or "",
                    reference_range_text=p.reference_range_text or "",
                    ref_low=p.ref_low,
                    ref_high=p.ref_high,
                    status=p.status,
                )
            )

    series_list: list[ComparisonSeries] = []
    global_flags: list[str] = []

    distinct_labs = {r.lab_name.strip() for r in reports if r.lab_name and r.lab_name.strip()}
    if len(distinct_labs) > 1:
        global_flags.append(
            f"Different laboratories used across selected reports: {', '.join(sorted(distinct_labs))}."
        )

    for canonical, pts in grouped.items():
        if len(pts) < 2:
            continue
        pts.sort(key=lambda pt: (pt.report_date, pt.report_id))
        units = {pt.unit.strip().lower() for pt in pts if pt.unit.strip()}
        labs = {pt.lab_name.strip().lower() for pt in pts if pt.lab_name and pt.lab_name.strip()}
        ranges = {pt.reference_range_text.strip().lower() for pt in pts if pt.reference_range_text.strip()}

        unit_changed = len(units) > 1
        lab_changed = len(labs) > 1
        range_changed = len(ranges) > 1

        notes: list[str] = []
        if unit_changed:
            msg = f"{display_names[canonical]}: unit changed ({' vs '.join(sorted({pt.unit for pt in pts if pt.unit}))})."
            notes.append(msg)
            global_flags.append(msg)
        if range_changed:
            msg = f"{display_names[canonical]}: reference range changed ({' vs '.join(sorted({pt.reference_range_text for pt in pts if pt.reference_range_text}))})."
            notes.append(msg)
            global_flags.append(msg)
        if lab_changed:
            notes.append("Measured by different laboratories.")

        numeric_pts = [pt.result_numeric for pt in pts if pt.result_numeric is not None]
        direction = "unclear"
        if len(numeric_pts) >= 2 and not unit_changed:
            first, last = numeric_pts[0], numeric_pts[-1]
            diff = last - first
            pct = abs(diff) / max(abs(first), 1e-6)
            if pct < 0.03:
                direction = "stable"
            elif diff > 0:
                direction = "up"
            else:
                direction = "down"

        series_list.append(
            ComparisonSeries(
                canonical_name=canonical,
                display_name=display_names[canonical],
                points=pts,
                unit_changed=unit_changed,
                lab_changed=lab_changed,
                range_changed=range_changed,
                change_notes=notes,
                direction=direction,
            )
        )

    series_dicts = [s.model_dump() for s in series_list]
    summary, questions, engine = gemini_service.summarize_trends(
        series=series_dicts, flags=global_flags, language=payload.language
    )

    return CompareResponse(
        reports=[serialize_report_list_item(r) for r in reports],
        series=series_list,
        trend_summary=summary,
        doctor_questions=questions,
        flags=list(dict.fromkeys(global_flags)),
        engine=engine,
    )
