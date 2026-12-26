from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    preferred_language = Column(String(10), default="en", nullable=False)  # 'en' | 'te'
    voice_enabled = Column(Boolean, default=True, nullable=False)
    notifications_enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    reports = relationship("Report", back_populates="user", cascade="all, delete-orphan")
    medicines = relationship("Medicine", back_populates="user", cascade="all, delete-orphan")
    dose_logs = relationship("MedicineDoseLog", back_populates="user", cascade="all, delete-orphan")


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)
    mime_type = Column(String(100), nullable=False)
    file_size = Column(Integer, default=0, nullable=False)

    report_type = Column(String(100), default="General Lab Report", nullable=False)
    lab_name = Column(String(255), nullable=True)
    report_date = Column(String(32), nullable=True)  # ISO YYYY-MM-DD when available
    patient_name = Column(String(255), nullable=True)

    extracted_text = Column(Text, default="", nullable=False)
    ocr_engine = Column(String(64), default="mock", nullable=False)
    ocr_confidence = Column(Float, default=0.85, nullable=False)

    summary_simple_en = Column(Text, nullable=True)
    summary_detailed_en = Column(Text, nullable=True)
    summary_simple_te = Column(Text, nullable=True)
    summary_detailed_te = Column(Text, nullable=True)
    doctor_questions_json = Column(Text, default="[]", nullable=False)
    suggested_medicines_json = Column(Text, default="[]", nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)

    uploaded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="reports")
    parameters = relationship(
        "ReportParameter", back_populates="report", cascade="all, delete-orphan", order_by="ReportParameter.id"
    )
    chat_messages = relationship(
        "ChatMessage", back_populates="report", cascade="all, delete-orphan", order_by="ChatMessage.created_at"
    )


class ReportParameter(Base):
    __tablename__ = "report_parameters"

    id = Column(Integer, primary_key=True, index=True)
    report_id = Column(Integer, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True)
    test_name = Column(String(255), nullable=False)
    canonical_name = Column(String(255), nullable=False, index=True)
    result_text = Column(String(120), nullable=False)
    result_numeric = Column(Float, nullable=True)
    unit = Column(String(64), default="", nullable=False)
    reference_range_text = Column(String(120), default="", nullable=False)
    ref_low = Column(Float, nullable=True)
    ref_high = Column(Float, nullable=True)
    status = Column(String(32), default="unclear", nullable=False)  # low | normal | high | unclear
    confidence = Column(Float, default=0.9, nullable=False)
    needs_review = Column(Boolean, default=False, nullable=False)
    verified_by_user = Column(Boolean, default=False, nullable=False)
    explanation_simple_en = Column(Text, nullable=True)
    explanation_detailed_en = Column(Text, nullable=True)
    explanation_simple_te = Column(Text, nullable=True)
    explanation_detailed_te = Column(Text, nullable=True)

    report = relationship("Report", back_populates="parameters")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    report_id = Column(Integer, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(16), nullable=False)  # user | assistant
    content = Column(Text, nullable=False)
    language = Column(String(10), default="en", nullable=False)
    sources_json = Column(Text, default="[]", nullable=False)
    safety_refusal = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    report = relationship("Report", back_populates="chat_messages")


class Medicine(Base):
    __tablename__ = "medicines"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    source_report_id = Column(Integer, ForeignKey("reports.id", ondelete="SET NULL"), nullable=True)
    name = Column(String(255), nullable=False)
    purpose_note = Column(String(255), default="", nullable=False)
    dosage_note = Column(String(255), default="", nullable=False)
    meal_timing = Column(String(32), default="after_food", nullable=False)  # before_food|after_food|with_food|any_time
    frequency_type = Column(String(32), default="daily", nullable=False)  # daily|weekly|custom_days
    days_of_week_json = Column(Text, default="[]", nullable=False)  # ["mon","wed","fri"] or ["mon"] for weekly
    time_slots_json = Column(Text, default="[]", nullable=False)  # [{"slot":"morning","time":"08:00"}]
    start_date = Column(String(32), nullable=False)  # YYYY-MM-DD
    end_date = Column(String(32), nullable=True)  # YYYY-MM-DD optional
    is_active = Column(Boolean, default=True, nullable=False)
    confirmed_by_user = Column(Boolean, default=True, nullable=False)
    voice_reminder = Column(Boolean, default=True, nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    notes = Column(Text, default="", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="medicines")
    dose_logs = relationship(
        "MedicineDoseLog", back_populates="medicine", cascade="all, delete-orphan"
    )


class MedicineDoseLog(Base):
    __tablename__ = "medicine_dose_logs"
    __table_args__ = (
        UniqueConstraint("medicine_id", "scheduled_date", "slot_name", name="uq_med_date_slot"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True)
    scheduled_date = Column(String(32), nullable=False, index=True)  # YYYY-MM-DD
    slot_name = Column(String(32), nullable=False)  # morning|afternoon|evening|night
    scheduled_time = Column(String(10), nullable=False)  # HH:MM
    status = Column(String(24), default="pending", nullable=False)  # pending|taken|skipped|snoozed
    snooze_until = Column(DateTime(timezone=True), nullable=True)
    acted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="dose_logs")
    medicine = relationship("Medicine", back_populates="dose_logs")
