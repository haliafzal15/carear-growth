import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Integer, JSON, String, UniqueConstraint, UUID

from ..db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class QuestionBank(Base):
    """Static reusable multiple-choice question bank for skill verification tests."""

    __tablename__ = "question_bank"
    __table_args__ = (
        UniqueConstraint("category", "skill_name", "question_text", name="uq_question_bank_entry"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    category = Column(String(64), nullable=False, index=True)
    skill_name = Column(String(80), nullable=True, index=True)
    difficulty = Column(String(24), nullable=False, default="intermediate")
    question_text = Column(String(500), nullable=False)
    options = Column(JSON, nullable=False)
    correct_index = Column(Integer, nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)
