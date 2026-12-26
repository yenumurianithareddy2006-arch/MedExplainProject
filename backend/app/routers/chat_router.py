from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import ChatMessage, Report, User
from app.schemas import ChatMessageOut, ChatSendRequest, ChatSource
from app.services.gemini_service import gemini_service
from app.services.rag_service import rag_service
from app.services.safety import check_safety_refusal

router = APIRouter(prefix="/api/chat", tags=["RAG Chatbot"])


def _get_user_report(db: Session, user: User, report_id: int) -> Report:
    report = (
        db.query(Report).filter(Report.id == report_id, Report.user_id == user.id).first()
    )
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    return report


def _serialize_msg(m: ChatMessage) -> ChatMessageOut:
    try:
        raw_sources = json.loads(m.sources_json or "[]")
        sources = [ChatSource(**s) for s in raw_sources]
    except Exception:
        sources = []
    return ChatMessageOut(
        id=m.id,
        report_id=m.report_id,
        role=m.role,
        content=m.content,
        language=m.language,
        sources=sources,
        safety_refusal=m.safety_refusal,
        created_at=m.created_at,
    )


@router.get("/{report_id}", response_model=list[ChatMessageOut])
def get_history(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = _get_user_report(db, current_user, report_id)
    msgs = (
        db.query(ChatMessage)
        .filter(ChatMessage.report_id == report.id, ChatMessage.user_id == current_user.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return [_serialize_msg(m) for m in msgs]


@router.post("/{report_id}", response_model=ChatMessageOut, status_code=status.HTTP_201_CREATED)
def send_message(
    report_id: int,
    payload: ChatSendRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = _get_user_report(db, current_user, report_id)
    question = payload.message.strip()
    lang = payload.language

    user_msg = ChatMessage(
        report_id=report.id,
        user_id=current_user.id,
        role="user",
        content=question,
        language=lang,
        sources_json="[]",
        safety_refusal=False,
    )
    db.add(user_msg)
    db.flush()

    # Safety Guardrail Check
    is_refusal, refusal_text = check_safety_refusal(question, language=lang)
    if is_refusal:
        safety_sources = [
            {
                "type": "safety",
                "title": "MedExplain Educational Safety Policy",
                "source_name": "Safety Guardrail",
                "snippet": "MedExplain does not diagnose diseases, prescribe medicines, or recommend changing/stopping treatments.",
            }
        ]
        bot_msg = ChatMessage(
            report_id=report.id,
            user_id=current_user.id,
            role="assistant",
            content=refusal_text,
            language=lang,
            sources_json=json.dumps(safety_sources, ensure_ascii=False),
            safety_refusal=True,
        )
        db.add(bot_msg)
        db.commit()
        db.refresh(bot_msg)
        return _serialize_msg(bot_msg)

    is_prescription = "prescription" in (report.report_type or "").lower()

    # Retrieve ONLY genuinely relevant ChromaDB chunks scoped to the USER'S exact question
    # For Prescriptions, use strict matching so unrelated cholesterol/kidney docs are never pulled.
    kb_docs = rag_service.retrieve(
        query=question,
        top_k=3,
        min_score=0.22 if is_prescription else 0.16,
        strict=is_prescription,
    )

    recent_history = (
        db.query(ChatMessage)
        .filter(ChatMessage.report_id == report.id, ChatMessage.user_id == current_user.id)
        .order_by(ChatMessage.created_at.desc())
        .limit(8)
        .all()
    )
    recent_history.reverse()
    hist_dicts = [{"role": m.role, "content": m.content} for m in recent_history]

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

    ai_res = gemini_service.rag_chat_reply(
        question=question,
        report_title=report.title,
        report_type=report.report_type,
        extracted_text=report.extracted_text or "",
        parameters=param_dicts,
        suggested_medicines=suggested_meds,
        kb_docs=kb_docs,
        history=hist_dicts,
        language=lang,
        file_path=file_path,
        mime_type=report.mime_type or "",
    )

    sources = [
        {
            "type": "report",
            "title": report.title,
            "source_name": f"Uploaded {report.report_type} ({report.report_date or 'No Date'})",
            "snippet": (
                f"{len(suggested_meds)} prescription draft(s) and OCR text referenced."
                if is_prescription
                else f"{len(param_dicts)} extracted lab parameters and OCR text referenced."
            ),
        }
    ]
    for doc in kb_docs:
        sources.append(
            {
                "type": "knowledge_base",
                "title": doc["title"],
                "source_name": doc["source"],
                "snippet": doc["content"][:180] + ("..." if len(doc["content"]) > 180 else ""),
            }
        )

    bot_msg = ChatMessage(
        report_id=report.id,
        user_id=current_user.id,
        role="assistant",
        content=ai_res["answer"],
        language=lang,
        sources_json=json.dumps(sources, ensure_ascii=False),
        safety_refusal=False,
    )
    db.add(bot_msg)
    db.commit()
    db.refresh(bot_msg)
    return _serialize_msg(bot_msg)


@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def clear_chat(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = _get_user_report(db, current_user, report_id)
    db.query(ChatMessage).filter(
        ChatMessage.report_id == report.id, ChatMessage.user_id == current_user.id
    ).delete()
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
