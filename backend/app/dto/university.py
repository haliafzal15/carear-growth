from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from .student import ORMModel
from ..models.university import FeeFrequency


# --- University ---

class UniversityBase(BaseModel):
    name: str
    logo_url: Optional[str] = None
    website_url: Optional[str] = None
    country: str
    state: Optional[str] = None
    description: Optional[str] = None
    international_ranking: Optional[int] = None
    scholarships_available: bool = False
    min_budget: Optional[Decimal] = None
    max_budget: Optional[Decimal] = None


class UniversityCreate(UniversityBase):
    pass


class UniversityUpdate(BaseModel):
    name: Optional[str] = None
    logo_url: Optional[str] = None
    website_url: Optional[str] = None
    country: Optional[str] = None
    state: Optional[str] = None
    description: Optional[str] = None
    international_ranking: Optional[int] = None
    scholarships_available: Optional[bool] = None
    min_budget: Optional[Decimal] = None
    max_budget: Optional[Decimal] = None


class UniversityOut(ORMModel, UniversityBase):
    id: UUID
    created_at: datetime
    updated_at: datetime
    average_fee: Optional[Decimal] = None
    scholarship_start_date: Optional[date] = None
    scholarship_end_date: Optional[date] = None
    scholarship_timeframe: Optional[str] = None
    scholarship_deadline_passed: bool = False


# --- Program ---

class ProgramBase(BaseModel):
    title: str
    description: Optional[str] = None
    fee: Optional[Decimal] = None
    fee_frequency: Optional[FeeFrequency] = None
    min_cgpa: Optional[Decimal] = Field(default=None, ge=Decimal("2.0"), description="Minimum CGPA required (must be >= 2.0)")
    min_age: Optional[int] = None
    requires_academic_transcript: bool = False
    requires_passport: bool = False
    requires_language_certificate: bool = False
    requires_statement_of_purpose: bool = False
    requires_recommendation_letter: bool = False
    requires_cv: bool = False


class ProgramCreate(ProgramBase):
    pass


class ProgramUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    fee: Optional[Decimal] = None
    fee_frequency: Optional[FeeFrequency] = None
    min_cgpa: Optional[Decimal] = Field(default=None, ge=Decimal("2.0"))
    min_age: Optional[int] = None
    requires_academic_transcript: Optional[bool] = None
    requires_passport: Optional[bool] = None
    requires_language_certificate: Optional[bool] = None
    requires_statement_of_purpose: Optional[bool] = None
    requires_recommendation_letter: Optional[bool] = None
    requires_cv: Optional[bool] = None


class ProgramOut(ORMModel, ProgramBase):
    id: UUID
    university_id: UUID
    created_at: datetime
    updated_at: datetime


# --- Scholarship ---

class ScholarshipBase(BaseModel):
    title: str
    description: Optional[str] = None
    program_id: Optional[UUID] = None
    amount: Optional[Decimal] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    deadline: Optional[date] = None


class ScholarshipCreate(ScholarshipBase):
    pass


class ScholarshipUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    program_id: Optional[UUID] = None
    amount: Optional[Decimal] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    deadline: Optional[date] = None


class ScholarshipOut(ORMModel, ScholarshipBase):
    id: UUID
    university_id: UUID
    created_at: datetime
    updated_at: datetime
    timeframe: Optional[str] = None
    deadline_passed: bool = False

    @model_validator(mode="after")
    def populate_timeframe_and_dates(self) -> "ScholarshipOut":
        eff_end = self.end_date or self.deadline
        if self.end_date is None and eff_end is not None:
            self.end_date = eff_end
        if self.deadline is None and eff_end is not None:
            self.deadline = eff_end
        self.deadline_passed = eff_end is not None and eff_end < date.today()
        if not self.timeframe:
            if self.deadline_passed and eff_end is not None:
                self.timeframe = f"Deadline over (ended {eff_end.strftime('%d %b %Y')})"
            elif self.start_date and eff_end:
                self.timeframe = f"Valid from {self.start_date.strftime('%b %Y')} until {eff_end.strftime('%b %Y')} (Valid until {eff_end.year})"
            elif eff_end:
                self.timeframe = f"Valid until {eff_end.year}"
            else:
                self.timeframe = "Open / Rolling"
        return self


# --- University detail (nested) ---

class UniversityDetailOut(UniversityOut):
    programs: List[ProgramOut] = []
    scholarships: List[ScholarshipOut] = []


# --- AI-recommended university (personalized ranking) ---

class RecommendedUniversityOut(UniversityOut):
    reason: str
    rank: int
