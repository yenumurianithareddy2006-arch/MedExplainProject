from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator


# ─── Auth ─────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    preferred_language: Literal["en", "te"] = "en"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=120)
    preferred_language: Optional[Literal["en", "te"]] = None
    voice_enabled: Optional[bool] = None
    notifications_enabled: Optional[bool] = None


class UserOut(BaseModel):
    id: int
    full_name: str
    email: str
    preferred_language: str
    voice_enabled: bool
    notifications_enabled: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ─── Reports & Parameters ─────────────────────────────────────────────

class ReportParameterOut(BaseModel):
    id: int
    report_id: int
    test_name: str
    canonical_name: str
    result_text: str
    result_numeric: Optional[float] = None
    unit: str
    reference_range_text: str
    ref_low: Optional[float] = None
    ref_high: Optional[float] = None
    status: str
    confidence: float
    needs_review: bool
    verified_by_user: bool
    explanation_simple_en: Optional[str] = None
    explanation_detailed_en: Optional[str] = None
    explanation_simple_te: Optional[str] = None
    explanation_detailed_te: Optional[str] = None

    model_config = {"from_attributes": True}


class ReportParameterUpdate(BaseModel):
    test_name: Optional[str] = None
    result_text: Optional[str] = None
    unit: Optional[str] = None
    reference_range_text: Optional[str] = None
    verified_by_user: Optional[bool] = True


class SuggestedMedicine(BaseModel):
    name: str
    dosage_note: str = ""
    meal_timing: str = "after_food"
    frequency_type: str = "daily"
    purpose_note: str = ""
    time_slots: list[dict[str, str]] = Field(default_factory=list)
    notes: str = ""


class ReportListItem(BaseModel):
    id: int
    title: str
    original_filename: str
    mime_type: str
    file_size: int
    report_type: str
    lab_name: Optional[str] = None
    report_date: Optional[str] = None
    ocr_engine: str
    ocr_confidence: float
    is_demo: bool
    uploaded_at: datetime
    parameter_count: int = 0
    abnormal_count: int = 0
    needs_review_count: int = 0


class ReportDetailOut(BaseModel):
    id: int
    title: str
    original_filename: str
    mime_type: str
    file_size: int
    report_type: str
    lab_name: Optional[str] = None
    report_date: Optional[str] = None
    patient_name: Optional[str] = None
    extracted_text: str
    ocr_engine: str
    ocr_confidence: float
    summary_simple_en: Optional[str] = None
    summary_detailed_en: Optional[str] = None
    summary_simple_te: Optional[str] = None
    summary_detailed_te: Optional[str] = None
    doctor_questions: list[str] = Field(default_factory=list)
    suggested_medicines: list[SuggestedMedicine] = Field(default_factory=list)
    is_demo: bool
    uploaded_at: datetime
    parameters: list[ReportParameterOut] = Field(default_factory=list)


class ExplainRequest(BaseModel):
    language: Literal["en", "te"] = "en"
    mode: Literal["simple", "detailed"] = "simple"
    force_refresh: bool = False


# ─── Chat / RAG ───────────────────────────────────────────────────────

class ChatSendRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    language: Literal["en", "te"] = "en"


class ChatSource(BaseModel):
    type: str  # report | knowledge_base | safety
    title: str
    source_name: str
    snippet: str = ""


class ChatMessageOut(BaseModel):
    id: int
    report_id: int
    role: str
    content: str
    language: str
    sources: list[ChatSource] = Field(default_factory=list)
    safety_refusal: bool
    created_at: datetime


# ─── Comparison ───────────────────────────────────────────────────────

class CompareRequest(BaseModel):
    report_ids: list[int] = Field(..., min_length=2)
    language: Literal["en", "te"] = "en"


class ComparisonPoint(BaseModel):
    report_id: int
    report_date: str
    report_title: str
    lab_name: Optional[str] = None
    result_text: str
    result_numeric: Optional[float] = None
    unit: str
    reference_range_text: str
    ref_low: Optional[float] = None
    ref_high: Optional[float] = None
    status: str


class ComparisonSeries(BaseModel):
    canonical_name: str
    display_name: str
    points: list[ComparisonPoint]
    unit_changed: bool = False
    lab_changed: bool = False
    range_changed: bool = False
    change_notes: list[str] = Field(default_factory=list)
    direction: str = "stable"  # up | down | stable | unclear


class CompareResponse(BaseModel):
    reports: list[ReportListItem]
    series: list[ComparisonSeries]
    trend_summary: str
    doctor_questions: list[str]
    flags: list[str]
    engine: str


# ─── Medicines & Reminders ────────────────────────────────────────────

class TimeSlot(BaseModel):
    slot: Literal["morning", "afternoon", "evening", "night"]
    time: str = Field(..., pattern=r"^\d{2}:\d{2}$")


class MedicineCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    purpose_note: str = Field("", max_length=255)
    dosage_note: str = Field("", max_length=255)
    meal_timing: Literal["before_food", "after_food", "with_food", "any_time"] = "after_food"
    frequency_type: Literal["daily", "weekly", "custom_days"] = "daily"
    days_of_week: list[str] = Field(default_factory=list)
    time_slots: list[TimeSlot] = Field(..., min_length=1)
    start_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    end_date: Optional[str] = None
    voice_reminder: bool = True
    confirmed_by_user: bool = True
    source_report_id: Optional[int] = None
    notes: str = Field("", max_length=1000)

    @field_validator("end_date")
    @classmethod
    def validate_end_date(cls, v: Optional[str]) -> Optional[str]:
        if v == "":
            return None
        return v


class MedicineUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    purpose_note: Optional[str] = Field(None, max_length=255)
    dosage_note: Optional[str] = Field(None, max_length=255)
    meal_timing: Optional[Literal["before_food", "after_food", "with_food", "any_time"]] = None
    frequency_type: Optional[Literal["daily", "weekly", "custom_days"]] = None
    days_of_week: Optional[list[str]] = None
    time_slots: Optional[list[TimeSlot]] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_active: Optional[bool] = None
    confirmed_by_user: Optional[bool] = None
    voice_reminder: Optional[bool] = None
    notes: Optional[str] = None


class MedicineOut(BaseModel):
    id: int
    source_report_id: Optional[int] = None
    name: str
    purpose_note: str
    dosage_note: str
    meal_timing: str
    frequency_type: str
    days_of_week: list[str]
    time_slots: list[TimeSlot]
    start_date: str
    end_date: Optional[str] = None
    is_active: bool
    confirmed_by_user: bool
    voice_reminder: bool
    is_demo: bool
    notes: str
    created_at: datetime


class DoseActionRequest(BaseModel):
    medicine_id: int
    scheduled_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    slot_name: Literal["morning", "afternoon", "evening", "night"]
    scheduled_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    status: Literal["taken", "skipped", "snoozed"]
    snooze_minutes: int = 15


class ScheduledDoseOut(BaseModel):
    medicine_id: int
    medicine_name: str
    purpose_note: str
    dosage_note: str
    meal_timing: str
    voice_reminder: bool
    scheduled_date: str
    slot_name: str
    scheduled_time: str
    status: str  # pending | taken | skipped | snoozed
    snooze_until: Optional[datetime] = None
    acted_at: Optional[datetime] = None
    is_due_now: bool = False


class WeeklyAdherenceDay(BaseModel):
    date: str
    day_label: str
    scheduled: int
    taken: int
    skipped: int
    pending: int
    adherence_pct: float


class AdherenceSummaryOut(BaseModel):
    days: list[WeeklyAdherenceDay]
    total_scheduled: int
    total_taken: int
    total_skipped: int
    overall_pct: float


class DashboardOut(BaseModel):
    total_reports: int
    total_medicines: int
    active_medicines: int
    taken_today: int
    pending_today: int
    abnormal_parameters_total: int
    needs_review_total: int
    recent_reports: list[ReportListItem]
    upcoming_doses: list[ScheduledDoseOut]
    ai_status: dict[str, Any]
    has_demo_data: bool
