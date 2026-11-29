import enum
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Enum, ForeignKey, Integer, Numeric, String, UUID
from sqlalchemy.dialects.postgresql import JSONB
from ..db import Base   

class ProficiencyLevel(enum.Enum):
    BEGINNER = "Beginner"
    INTERMEDIATE = "Intermediate"
    ADVANCED = "Advanced"
    EXPERT = "Expert"

class JobType(enum.Enum):
    FULL_TIME = "Full-time"
    PART_TIME = "Part-time"
    INTERNSHIP = "Internship"
    CONTRACT = "Contract"
    FREELANCE = "Freelance"

class StudentProfile(Base):
    __tablename__ = 'student_profiles'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey('users.id', ondelete='CASCADE'),
        unique=True,
        nullable=False,
    )
    current_university = Column(String, nullable=True)
    degree_program = Column(String, nullable=True)
    semester = Column(String, nullable=True)
    gpa = Column(Numeric(5, 2), nullable=True)
    gpa_scale = Column(Numeric(5, 2), nullable=True, default=4.0)
    country = Column(String, nullable=True)
    nationality = Column(String, nullable=True)
    graduation_year = Column(Integer, nullable=True)
    preferred_degree_level = Column(String, nullable=True)
    preferred_field = Column(String, nullable=True)
    annual_budget_min = Column(Numeric(14, 2), nullable=True)
    annual_budget_max = Column(Numeric(14, 2), nullable=True)
    preferred_countries = Column(JSONB, nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

class EducationHistory(Base):
    __tablename__ = 'education_histories'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey('student_profiles.id', ondelete='CASCADE'),
        nullable=False,
    )
    institution_name = Column(String, nullable=False)
    degree = Column(String, nullable=False)
    field_of_study = Column(String, nullable=False)
    start_date = Column(DateTime(timezone=True), nullable=False)
    end_date = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

class StudentScholarshipHistory(Base):
    __tablename__ = 'student_scholarship_histories'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey('student_profiles.id', ondelete='CASCADE'),
        nullable=False,
    )
    scholarship_name = Column(String, nullable=False)
    amount = Column(Numeric(10, 2), nullable=False)
    awarded_date = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

class Certification(Base):
    __tablename__ = 'certifications'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey('student_profiles.id', ondelete='CASCADE'),
        nullable=False,
    )
    certification_name = Column(String, nullable=False)
    issuing_organization = Column(String, nullable=False)
    issue_date = Column(DateTime(timezone=True), nullable=False)
    expiration_date = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

class Award(Base):
    __tablename__ = 'awards'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey('student_profiles.id', ondelete='CASCADE'),
        nullable=False,
    )
    award_name = Column(String, nullable=False)
    awarding_organization = Column(String, nullable=False)
    award_date = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

class StudentSkill(Base):
    __tablename__ = 'student_skills'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey('student_profiles.id', ondelete='CASCADE'),
        nullable=False,
    )
    skill_name = Column(String, nullable=False)
    proficiency_level = Column(Enum(ProficiencyLevel), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

class WorkExperience(Base):
    __tablename__ = 'work_experiences'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey('student_profiles.id', ondelete='CASCADE'),
        nullable=False,
    )
    company_name = Column(String, nullable=False)
    position_title = Column(String, nullable=False)
    job_type = Column(Enum(JobType), nullable=False)
    start_date = Column(DateTime(timezone=True), nullable=False)
    end_date = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.now(timezone.utc), onupdate=datetime.now(timezone.utc), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)


class SkillTestAttempt(Base):
    __tablename__ = 'skill_test_attempts'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_profile_id = Column(
        UUID(as_uuid=True),
        ForeignKey('student_profiles.id', ondelete='CASCADE'),
        nullable=False,
    )
    correct_count = Column(Integer, nullable=False)
    total_questions = Column(Integer, nullable=False)
    percentage = Column(Numeric(5, 2), nullable=False)
    weak_areas = Column(JSONB, nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    deleted_at = Column(DateTime(timezone=True), nullable=True)
