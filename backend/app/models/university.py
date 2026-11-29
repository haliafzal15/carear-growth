import enum
import uuid
from datetime import date, datetime, timezone
from sqlalchemy import Boolean, Column, Date, DateTime, Enum, ForeignKey, Integer, Numeric, String, Text, UUID, and_, func, or_
from ..db import Base

class FeeFrequency(enum.Enum):
    MONTHLY = "monthly"
    YEARLY = "yearly"

class University(Base):
    __tablename__ = 'universities'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    logo_url = Column(String, nullable=True)
    website_url = Column(String, nullable=True)
    country = Column(String, nullable=False)
    state = Column(String, nullable=True)
    description = Column(Text, nullable=True)
    international_ranking = Column(Integer, nullable=True)
    scholarships_available = Column(Boolean, nullable=False, default=False)
    min_budget = Column(Numeric(14, 2), nullable=True)
    max_budget = Column(Numeric(14, 2), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

class Program(Base):
    __tablename__ = 'programs'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    university_id = Column(
        UUID(as_uuid=True),
        ForeignKey('universities.id', ondelete='CASCADE'),
        nullable=False,
    )
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    fee = Column(Numeric(14, 2), nullable=True)
    fee_frequency = Column(Enum(FeeFrequency), nullable=True)
    min_cgpa = Column(Numeric(5, 2), nullable=True)
    min_age = Column(Integer, nullable=True)
    requires_academic_transcript = Column(Boolean, nullable=False, default=False)
    requires_passport = Column(Boolean, nullable=False, default=False)
    requires_language_certificate = Column(Boolean, nullable=False, default=False)
    requires_statement_of_purpose = Column(Boolean, nullable=False, default=False)
    requires_recommendation_letter = Column(Boolean, nullable=False, default=False)
    requires_cv = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

class Scholarship(Base):
    __tablename__ = 'scholarships'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    university_id = Column(
        UUID(as_uuid=True),
        ForeignKey('universities.id', ondelete='CASCADE'),
        nullable=False,
    )
    program_id = Column(
        UUID(as_uuid=True),
        ForeignKey('programs.id', ondelete='SET NULL'),
        nullable=True,
    )
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    amount = Column(Numeric(14, 2), nullable=True)
    start_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)
    deadline = Column(Date, nullable=True)  # Kept in sync with end_date
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)


def scholarship_open():
    """WHERE clause for scholarships the portal may show: not deleted and not past end_date/deadline.

    A deadline of today is still open; only strictly-past deadlines are hidden.
    """
    effective_end = func.coalesce(Scholarship.end_date, Scholarship.deadline)
    return and_(
        Scholarship.deleted_at.is_(None),
        or_(effective_end.is_(None), effective_end >= date.today()),
    )
