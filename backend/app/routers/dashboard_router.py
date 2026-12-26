from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Medicine, Report, User
from app.routers.medicines_router import build_doses_for_date
from app.routers.reports_router import serialize_report_list_item
from app.schemas import DashboardOut
from app.services.demo_service import seed_demo_data_for_user
from app.services.gemini_service import gemini_service
from app.services.rag_service import rag_service

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("", response_model=DashboardOut)
def get_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reports = (
        db.query(Report)
        .filter(Report.user_id == current_user.id)
        .order_by(Report.uploaded_at.desc())
        .all()
    )
    meds = db.query(Medicine).filter(Medicine.user_id == current_user.id).all()
    active_meds = sum(1 for m in meds if m.is_active and m.confirmed_by_user)

    today_doses = build_doses_for_date(db, current_user.id, date.today().isoformat())
    taken_today = sum(1 for d in today_doses if d.status == "taken")
    pending_today = sum(1 for d in today_doses if d.status in ("pending", "snoozed"))

    abnormal_total = 0
    review_total = 0
    for r in reports:
        for p in r.parameters:
            if p.status in ("high", "low"):
                abnormal_total += 1
            if p.needs_review and not p.verified_by_user:
                review_total += 1

    has_demo = any(r.is_demo for r in reports) or any(m.is_demo for m in meds)

    ai_info = gemini_service.get_status()
    ai_info["rag"] = rag_service.status()

    return DashboardOut(
        total_reports=len(reports),
        total_medicines=len(meds),
        active_medicines=active_meds,
        taken_today=taken_today,
        pending_today=pending_today,
        abnormal_parameters_total=abnormal_total,
        needs_review_total=review_total,
        recent_reports=[serialize_report_list_item(r) for r in reports[:5]],
        upcoming_doses=today_doses,
        ai_status=ai_info,
        has_demo_data=has_demo,
    )


@router.post("/demo")
def load_demo_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = seed_demo_data_for_user(db, current_user)
    return {
        "ok": True,
        "message": (
            "Demo data was already loaded for your account."
            if result.get("already_seeded")
            else f"Loaded {result['reports_created']} sample lab reports and {result['medicines_created']} sample medicine schedule."
        ),
        **result,
    }
