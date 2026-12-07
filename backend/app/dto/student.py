import re
from datetime import datetime
from decimal import Decimal
from typing import Annotated, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..models.student import ProficiencyLevel, JobType

ALPHABETS_ONLY_PATTERN = re.compile(r"^[A-Za-z]+([ '-][A-Za-z]+)*$")
MEANINGFUL_TEXT_PATTERN = re.compile(r"^(?=.*[A-Za-z])[A-Za-z0-9][A-Za-z0-9 .,'&()/+#-]*$")
SEMESTER_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 .-]{0,29}$")


def _validate_meaningful_text(v: str, field_label: str, max_len: int = 120) -> str:
    cleaned = " ".join(v.strip().split())
    if not cleaned:
        raise ValueError(f"{field_label} cannot be empty")
    if len(cleaned) > max_len or not MEANINGFUL_TEXT_PATTERN.match(cleaned):
        raise ValueError(f"{field_label} must contain valid text (not random numbers or symbols)")
    return cleaned


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Student profile ---

class StudentProfileBase(BaseModel):
    current_university: Optional[str] = None
    degree_program: Optional[str] = None
    semester: Optional[str] = None
    gpa: Optional[Decimal] = None
    gpa_scale: Optional[Decimal] = None
    country: Optional[str] = None
    nationality: Optional[str] = None
    graduation_year: Optional[int] = None
    preferred_degree_level: Optional[str] = None
    preferred_field: Optional[str] = None
    annual_budget_min: Optional[Decimal] = None
    annual_budget_max: Optional[Decimal] = None
    preferred_countries: Optional[List[str]] = None

    @field_validator("current_university", "degree_program", "preferred_field", "preferred_degree_level")
    @classmethod
    def validate_academic_text(cls, v: Optional[str], info) -> Optional[str]:
        if v is None:
            return v
        return _validate_meaningful_text(v, info.field_name)

    @field_validator("semester")
    @classmethod
    def validate_semester(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        cleaned = " ".join(v.strip().split())
        if not cleaned or not SEMESTER_PATTERN.match(cleaned):
            raise ValueError("semester must be a valid semester label (e.g. 6th or Fall 2026)")
        return cleaned

    @field_validator("country", "nationality")
    @classmethod
    def validate_alphabets_only(cls, v: Optional[str], info) -> Optional[str]:
        if v is not None and not ALPHABETS_ONLY_PATTERN.match(v.strip()):
            raise ValueError(f"{info.field_name} must contain alphabets only")
        return v

    @field_validator("gpa")
    @classmethod
    def validate_gpa(cls, v: Optional[Decimal]) -> Optional[Decimal]:
        if v is not None and v < Decimal("2.0"):
            raise ValueError("CGPA cannot be below 2.0 as universities do not award degrees below 2.0 CGPA.")
        return v

    @field_validator("gpa_scale")
    @classmethod
    def validate_gpa_scale(cls, v: Optional[Decimal]) -> Optional[Decimal]:
        if v is not None and (v < Decimal("2.0") or v > Decimal("100.0")):
            raise ValueError("gpa_scale must be between 2.0 and 100.0")
        return v

    @field_validator("annual_budget_min", "annual_budget_max")
    @classmethod
    def validate_budget_non_negative(cls, v: Optional[Decimal], info) -> Optional[Decimal]:
        if v is not None and v < Decimal("0"):
            raise ValueError(f"{info.field_name} cannot be negative")
        return v

    @model_validator(mode="after")
    def validate_gpa_and_budget_ranges(self):
        if self.gpa is not None and self.gpa_scale is not None and self.gpa > self.gpa_scale:
            raise ValueError("GPA cannot exceed GPA scale")
        if (
            self.annual_budget_min is not None
            and self.annual_budget_max is not None
            and self.annual_budget_min > self.annual_budget_max
        ):
            raise ValueError("annual_budget_min cannot exceed annual_budget_max")
        return self

    @field_validator("graduation_year")
    @classmethod
    def validate_graduation_year(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and not (1950 <= v <= 2100):
            raise ValueError("graduation_year must be between 1950 and 2100")
        return v


class StudentProfileCreate(StudentProfileBase):
    pass


class StudentProfileUpdate(StudentProfileBase):
    pass


class StudentProfileOut(ORMModel, StudentProfileBase):
    id: UUID
    user_id: UUID
    created_at: datetime
    updated_at: datetime


def _require_non_empty(v: str, field_label: str) -> str:
    return _validate_meaningful_text(v, field_label)


# --- Education history ---

class EducationHistoryBase(BaseModel):
    institution_name: str
    degree: str
    field_of_study: str
    start_date: datetime
    end_date: Optional[datetime] = None

    @field_validator("institution_name", "degree", "field_of_study")
    @classmethod
    def non_empty_text(cls, v: str, info) -> str:
        return _require_non_empty(v, info.field_name)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date cannot be before start_date")
        return self


class EducationHistoryCreate(EducationHistoryBase):
    pass


class EducationHistoryUpdate(BaseModel):
    institution_name: Optional[str] = None
    degree: Optional[str] = None
    field_of_study: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None


class EducationHistoryOut(ORMModel, EducationHistoryBase):
    id: UUID
    student_profile_id: UUID
    created_at: datetime
    updated_at: datetime


# --- Scholarship history ---

class ScholarshipHistoryBase(BaseModel):
    scholarship_name: str
    amount: Decimal = Field(ge=Decimal("0"))
    awarded_date: datetime

    @field_validator("scholarship_name")
    @classmethod
    def non_empty_name(cls, v: str) -> str:
        return _require_non_empty(v, "scholarship_name")


class ScholarshipHistoryCreate(ScholarshipHistoryBase):
    pass


class ScholarshipHistoryUpdate(BaseModel):
    scholarship_name: Optional[str] = None
    amount: Optional[Decimal] = None
    awarded_date: Optional[datetime] = None


class ScholarshipHistoryOut(ORMModel, ScholarshipHistoryBase):
    id: UUID
    student_profile_id: UUID
    created_at: datetime
    updated_at: datetime


# --- Certification ---

class CertificationBase(BaseModel):
    certification_name: str
    issuing_organization: str
    issue_date: datetime
    expiration_date: Optional[datetime] = None

    @field_validator("certification_name", "issuing_organization")
    @classmethod
    def non_empty_text(cls, v: str, info) -> str:
        return _require_non_empty(v, info.field_name)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.expiration_date is not None and self.expiration_date < self.issue_date:
            raise ValueError("expiration_date cannot be before issue_date")
        return self


class CertificationCreate(CertificationBase):
    pass


class CertificationUpdate(BaseModel):
    certification_name: Optional[str] = None
    issuing_organization: Optional[str] = None
    issue_date: Optional[datetime] = None
    expiration_date: Optional[datetime] = None


class CertificationOut(ORMModel, CertificationBase):
    id: UUID
    student_profile_id: UUID
    created_at: datetime
    updated_at: datetime


# --- Award ---

class AwardBase(BaseModel):
    award_name: str
    awarding_organization: str
    award_date: datetime

    @field_validator("award_name", "awarding_organization")
    @classmethod
    def non_empty_text(cls, v: str, info) -> str:
        return _require_non_empty(v, info.field_name)


class AwardCreate(AwardBase):
    pass


class AwardUpdate(BaseModel):
    award_name: Optional[str] = None
    awarding_organization: Optional[str] = None
    award_date: Optional[datetime] = None


class AwardOut(ORMModel, AwardBase):
    id: UUID
    student_profile_id: UUID
    created_at: datetime
    updated_at: datetime


# --- Skill ---

class StudentSkillBase(BaseModel):
    skill_name: str
    proficiency_level: ProficiencyLevel

    @field_validator("skill_name")
    @classmethod
    def non_empty_skill(cls, v: str) -> str:
        return _validate_meaningful_text(v, "skill_name", max_len=80)


class StudentSkillCreate(StudentSkillBase):
    pass


class StudentSkillUpdate(BaseModel):
    skill_name: Optional[str] = None
    proficiency_level: Optional[ProficiencyLevel] = None


class StudentSkillOut(ORMModel, StudentSkillBase):
    id: UUID
    student_profile_id: UUID
    created_at: datetime
    updated_at: datetime


# --- Work experience ---

class WorkExperienceBase(BaseModel):
    company_name: str
    position_title: str
    job_type: JobType
    start_date: datetime
    end_date: Optional[datetime] = None

    @field_validator("company_name", "position_title")
    @classmethod
    def non_empty_text(cls, v: str, info) -> str:
        return _require_non_empty(v, info.field_name)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date cannot be before start_date")
        return self


class WorkExperienceCreate(WorkExperienceBase):
    pass


class WorkExperienceUpdate(BaseModel):
    company_name: Optional[str] = None
    position_title: Optional[str] = None
    job_type: Optional[JobType] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None


class WorkExperienceOut(ORMModel, WorkExperienceBase):
    id: UUID
    student_profile_id: UUID
    created_at: datetime
    updated_at: datetime


# --- Skill test attempts ---

class SkillTestAttemptBase(BaseModel):
    correct_count: int = Field(ge=0)
    total_questions: int = Field(ge=1, le=30)
    percentage: Decimal = Field(ge=0, le=100)
    weak_areas: List[Annotated[str, Field(max_length=80)]] = Field(default_factory=list, max_length=11)

    @model_validator(mode="after")
    def correct_count_within_total(self):
        if self.correct_count > self.total_questions:
            raise ValueError("correct_count cannot exceed total_questions")
        return self


class SkillTestAttemptCreate(SkillTestAttemptBase):
    pass


class SkillTestAttemptUpdate(BaseModel):
    correct_count: Optional[int] = Field(default=None, ge=0)
    total_questions: Optional[int] = Field(default=None, ge=1, le=30)
    percentage: Optional[Decimal] = Field(default=None, ge=0, le=100)
    weak_areas: Optional[List[Annotated[str, Field(max_length=80)]]] = Field(default=None, max_length=11)


class SkillTestAttemptOut(ORMModel, SkillTestAttemptBase):
    id: UUID
    student_profile_id: UUID
    created_at: datetime
    updated_at: datetime
