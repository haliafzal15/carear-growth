from datetime import datetime
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from .student import ORMModel
from .university import ProgramOut, ScholarshipOut, UniversityOut


# --- Checklist items ---

class ApplicationChecklistItemOut(ORMModel):
    id: UUID
    label: str
    is_completed: bool


class ChecklistItemCreate(BaseModel):
    label: str = Field(min_length=1, max_length=200)


class ChecklistItemUpdate(BaseModel):
    label: Optional[str] = Field(default=None, min_length=1, max_length=200)
    is_completed: Optional[bool] = None


# --- Applications ---

class ApplicationCreate(BaseModel):
    university_id: UUID
    program_id: Optional[UUID] = None
    scholarship_id: Optional[UUID] = None


class ApplicationUpdate(BaseModel):
    status: Optional[Literal["in_progress", "submitted"]] = None


class ApplicationOut(BaseModel):
    id: UUID
    status: Literal["in_progress", "submitted"]
    university: UniversityOut
    program: Optional[ProgramOut] = None
    scholarship: Optional[ScholarshipOut] = None
    checklist_items: List[ApplicationChecklistItemOut] = []
    completed_count: int
    total_count: int
    created_at: datetime
    timeframe: Optional[str] = None
