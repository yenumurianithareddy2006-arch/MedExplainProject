from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Medicine, MedicineDoseLog, Report, User
from app.schemas import (
    AdherenceSummaryOut,
    DoseActionRequest,
    MedicineCreate,
    MedicineOut,
    MedicineUpdate,
    ScheduledDoseOut,
    TimeSlot,
    WeeklyAdherenceDay,
)

router = APIRouter(prefix="/api/medicines", tags=["My Medicine"])

DAY_MAP = {0: "mon", 1: "tue", 2: "wed", 3: "thu", 4: "fri", 5: "sat", 6: "sun"}


def _serialize_medicine(m: Medicine) -> MedicineOut:
    try:
        days = json.loads(m.days_of_week_json or "[]")
    except Exception:
        days = []
    try:
        slots = [TimeSlot(**s) for s in json.loads(m.time_slots_json or "[]")]
    except Exception:
        slots = []
    return MedicineOut(
        id=m.id,
        source_report_id=m.source_report_id,
        name=m.name,
        purpose_note=m.purpose_note,
        dosage_note=m.dosage_note,
        meal_timing=m.meal_timing,
        frequency_type=m.frequency_type,
        days_of_week=days,
        time_slots=slots,
        start_date=m.start_date,
        end_date=m.end_date,
        is_active=m.is_active,
        confirmed_by_user=m.confirmed_by_user,
        voice_reminder=m.voice_reminder,
        is_demo=m.is_demo,
        notes=m.notes,
        created_at=m.created_at,
    )


def _is_scheduled_on(med: Medicine, target: date) -> bool:
    if not med.is_active or not med.confirmed_by_user:
        return False
    try:
        start = date.fromisoformat(med.start_date)
    except Exception:
        return False
    if target < start:
        return False
    if med.end_date:
        try:
            end = date.fromisoformat(med.end_date)
            if target > end:
                return False
        except Exception:
            pass

    if med.frequency_type == "daily":
        return True

    try:
        days = [d.lower()[:3] for d in json.loads(med.days_of_week_json or "[]")]
    except Exception:
        days = []

    target_day = DAY_MAP[target.weekday()]
    if med.frequency_type == "weekly":
        if days:
            return target_day == days[0]
        return target.weekday() == start.weekday()

    if med.frequency_type == "custom_days":
        return target_day in days

    return False


def build_doses_for_date(db: Session, user_id: int, target_date_str: str) -> list[ScheduledDoseOut]:
    try:
        target = date.fromisoformat(target_date_str)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")

    meds = db.query(Medicine).filter(Medicine.user_id == user_id).all()
    logs = (
        db.query(MedicineDoseLog)
        .filter(
            MedicineDoseLog.user_id == user_id,
            MedicineDoseLog.scheduled_date == target_date_str,
        )
        .all()
    )
    log_map = {(l.medicine_id, l.slot_name): l for l in logs}

    now_local = datetime.now()
    now_utc = datetime.now(timezone.utc)
    is_today = target == date.today()
    doses: list[ScheduledDoseOut] = []

    for med in meds:
        if not _is_scheduled_on(med, target):
            continue
        try:
            slots = json.loads(med.time_slots_json or "[]")
        except Exception:
            slots = []
        for s in slots:
            slot_name = s.get("slot", "morning")
            sched_time = s.get("time", "08:00")
            log = log_map.get((med.id, slot_name))
            status_val = log.status if log else "pending"
            snooze_until = log.snooze_until if log else None
            acted_at = log.acted_at if log else None

            is_due = False
            if is_today and status_val in ("pending", "snoozed"):
                try:
                    hh, mm = map(int, sched_time.split(":"))
                    sched_dt = datetime.combine(target, datetime.min.time()).replace(hour=hh, minute=mm)
                    if status_val == "snoozed" and snooze_until is not None:
                        su = snooze_until
                        if su.tzinfo is None:
                            su = su.replace(tzinfo=timezone.utc)
                        is_due = now_utc >= su
                    else:
                        # Consider due if scheduled time has arrived (or within 2 min)
                        is_due = now_local >= (sched_dt - timedelta(minutes=1))
                except Exception:
                    is_due = False

            doses.append(
                ScheduledDoseOut(
                    medicine_id=med.id,
                    medicine_name=med.name,
                    purpose_note=med.purpose_note,
                    dosage_note=med.dosage_note,
                    meal_timing=med.meal_timing,
                    voice_reminder=med.voice_reminder,
                    scheduled_date=target_date_str,
                    slot_name=slot_name,
                    scheduled_time=sched_time,
                    status=status_val,
                    snooze_until=snooze_until,
                    acted_at=acted_at,
                    is_due_now=is_due,
                )
            )

    doses.sort(key=lambda d: (d.scheduled_time, d.medicine_name.lower()))
    return doses


@router.get("", response_model=list[MedicineOut])
def list_medicines(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meds = (
        db.query(Medicine)
        .filter(Medicine.user_id == current_user.id)
        .order_by(Medicine.is_active.desc(), Medicine.created_at.desc())
        .all()
    )
    return [_serialize_medicine(m) for m in meds]


@router.post("", response_model=MedicineOut, status_code=status.HTTP_201_CREATED)
def create_medicine(
    payload: MedicineCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.source_report_id is not None:
        rep = (
            db.query(Report)
            .filter(Report.id == payload.source_report_id, Report.user_id == current_user.id)
            .first()
        )
        if not rep:
            raise HTTPException(status_code=404, detail="Referenced source report not found.")

    med = Medicine(
        user_id=current_user.id,
        source_report_id=payload.source_report_id,
        name=payload.name.strip(),
        purpose_note=payload.purpose_note.strip(),
        dosage_note=payload.dosage_note.strip(),
        meal_timing=payload.meal_timing,
        frequency_type=payload.frequency_type,
        days_of_week_json=json.dumps([d.lower()[:3] for d in payload.days_of_week]),
        time_slots_json=json.dumps([s.model_dump() for s in payload.time_slots]),
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_active=True if payload.confirmed_by_user else False,
        confirmed_by_user=payload.confirmed_by_user,
        voice_reminder=payload.voice_reminder,
        notes=payload.notes.strip(),
    )
    db.add(med)
    db.commit()
    db.refresh(med)
    return _serialize_medicine(med)


@router.put("/{medicine_id}", response_model=MedicineOut)
def update_medicine(
    medicine_id: int,
    payload: MedicineUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    med = (
        db.query(Medicine)
        .filter(Medicine.id == medicine_id, Medicine.user_id == current_user.id)
        .first()
    )
    if not med:
        raise HTTPException(status_code=404, detail="Medicine schedule not found.")

    if payload.name is not None:
        med.name = payload.name.strip()
    if payload.purpose_note is not None:
        med.purpose_note = payload.purpose_note.strip()
    if payload.dosage_note is not None:
        med.dosage_note = payload.dosage_note.strip()
    if payload.meal_timing is not None:
        med.meal_timing = payload.meal_timing
    if payload.frequency_type is not None:
        med.frequency_type = payload.frequency_type
    if payload.days_of_week is not None:
        med.days_of_week_json = json.dumps([d.lower()[:3] for d in payload.days_of_week])
    if payload.time_slots is not None:
        med.time_slots_json = json.dumps([s.model_dump() for s in payload.time_slots])
    if payload.start_date is not None:
        med.start_date = payload.start_date
    if payload.end_date is not None:
        med.end_date = payload.end_date or None
    if payload.is_active is not None:
        med.is_active = payload.is_active
    if payload.confirmed_by_user is not None:
        med.confirmed_by_user = payload.confirmed_by_user
    if payload.voice_reminder is not None:
        med.voice_reminder = payload.voice_reminder
    if payload.notes is not None:
        med.notes = payload.notes.strip()

    db.commit()
    db.refresh(med)
    return _serialize_medicine(med)


@router.delete("/{medicine_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_medicine(
    medicine_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    med = (
        db.query(Medicine)
        .filter(Medicine.id == medicine_id, Medicine.user_id == current_user.id)
        .first()
    )
    if not med:
        raise HTTPException(status_code=404, detail="Medicine schedule not found.")
    db.delete(med)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/schedule/today", response_model=list[ScheduledDoseOut])
def get_schedule_for_date(
    target_date: str = Query("", description="YYYY-MM-DD, defaults to today"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    d_str = target_date.strip() or date.today().isoformat()
    return build_doses_for_date(db, current_user.id, d_str)


@router.post("/doses/log", response_model=ScheduledDoseOut)
def log_dose_action(
    payload: DoseActionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    med = (
        db.query(Medicine)
        .filter(Medicine.id == payload.medicine_id, Medicine.user_id == current_user.id)
        .first()
    )
    if not med:
        raise HTTPException(status_code=404, detail="Medicine not found.")

    log = (
        db.query(MedicineDoseLog)
        .filter(
            MedicineDoseLog.medicine_id == med.id,
            MedicineDoseLog.scheduled_date == payload.scheduled_date,
            MedicineDoseLog.slot_name == payload.slot_name,
        )
        .first()
    )

    now = datetime.now(timezone.utc)
    snooze_until = now + timedelta(minutes=payload.snooze_minutes) if payload.status == "snoozed" else None

    if not log:
        log = MedicineDoseLog(
            user_id=current_user.id,
            medicine_id=med.id,
            scheduled_date=payload.scheduled_date,
            slot_name=payload.slot_name,
            scheduled_time=payload.scheduled_time,
            status=payload.status,
            snooze_until=snooze_until,
            acted_at=now,
        )
        db.add(log)
    else:
        log.status = payload.status
        log.scheduled_time = payload.scheduled_time
        log.snooze_until = snooze_until
        log.acted_at = now

    db.commit()
    db.refresh(log)

    return ScheduledDoseOut(
        medicine_id=med.id,
        medicine_name=med.name,
        purpose_note=med.purpose_note,
        dosage_note=med.dosage_note,
        meal_timing=med.meal_timing,
        voice_reminder=med.voice_reminder,
        scheduled_date=log.scheduled_date,
        slot_name=log.slot_name,
        scheduled_time=log.scheduled_time,
        status=log.status,
        snooze_until=log.snooze_until,
        acted_at=log.acted_at,
        is_due_now=False,
    )


@router.get("/adherence/weekly", response_model=AdherenceSummaryOut)
def weekly_adherence(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    today = date.today()
    days_out: list[WeeklyAdherenceDay] = []
    tot_sched = 0
    tot_taken = 0
    tot_skipped = 0

    for offset in range(6, -1, -1):
        d = today - timedelta(days=offset)
        d_str = d.isoformat()
        doses = build_doses_for_date(db, current_user.id, d_str)
        sched = len(doses)
        taken = sum(1 for x in doses if x.status == "taken")
        skipped = sum(1 for x in doses if x.status == "skipped")
        pending = sched - taken - skipped
        pct = round((taken / sched) * 100.0, 1) if sched > 0 else 0.0

        tot_sched += sched
        tot_taken += taken
        tot_skipped += skipped
        days_out.append(
            WeeklyAdherenceDay(
                date=d_str,
                day_label=d.strftime("%a"),
                scheduled=sched,
                taken=taken,
                skipped=skipped,
                pending=pending,
                adherence_pct=pct,
            )
        )

    overall_pct = round((tot_taken / tot_sched) * 100.0, 1) if tot_sched > 0 else 0.0
    return AdherenceSummaryOut(
        days=days_out,
        total_scheduled=tot_sched,
        total_taken=tot_taken,
        total_skipped=tot_skipped,
        overall_pct=overall_pct,
    )
