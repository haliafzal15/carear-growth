import re
from datetime import datetime
from decimal import Decimal
from typing import Annotated, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..models.student import ProficiencyLevel, JobType

ALPHABETS_ONLY_PATTERN = re.compile(r"^[A-Za-z]+([ '-][A-Za-z]+)*$")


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


# --- Education history ---

class EducationHistoryBase(BaseModel):
    institution_name: str
    degree: str
    field_of_study: str
    start_date: datetime
    end_date: Optional[datetime] = None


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
    amount: Decimal
    awarded_date: datetime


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
