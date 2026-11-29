from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_db
from ..core.security import get_current_user
from ..models.application import Application, ApplicationChecklistItem, ApplicationStatus
from ..models.student import StudentProfile
from ..models.university import Program, Scholarship, University, scholarship_open
from ..models.user import User
from ..dto.application import (
    ApplicationCreate,
    ApplicationUpdate,
    ApplicationOut,
    ChecklistItemCreate,
    ChecklistItemUpdate,
    ApplicationChecklistItemOut,
)
from ..dto.university import ProgramOut, ScholarshipOut, UniversityOut
from .university import _to_university_out

router = APIRouter(prefix="/applications", tags=["applications"])

_CHECKLIST_LABELS = [
    ("requires_academic_transcript", "Academic transcript"),
    ("requires_passport", "Passport"),
    ("requires_language_certificate", "Language certificate"),
    ("requires_statement_of_purpose", "Statement of purpose"),
    ("requires_recommendation_letter", "Recommendation letter"),
    ("requires_cv", "CV"),
]

# Suggested items every application starts with, on top of what the program itself requires.
_GENERAL_CHECKLIST_LABELS = [
    "Complete the online application form",
    "Pay the application fee",
    "Proof of funds (bank statement)",
    "Passport-size photographs",
]
_SCHOLARSHIP_CHECKLIST_LABELS = [
    "Scholarship application form",
    "Scholarship motivation letter",
]


def _default_checklist_labels(program: Program | None, scholarship: Scholarship | None) -> list[str]:
    """Starter checklist for a new application. The student can remove any of these."""
    labels = [label for field, label in _CHECKLIST_LABELS if program is None or getattr(program, field)]
    labels += _GENERAL_CHECKLIST_LABELS
    if scholarship is not None:
        labels += _SCHOLARSHIP_CHECKLIST_LABELS
    return labels


async def _get_own_profile(current_user: User, db: AsyncSession) -> StudentProfile:
    result = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found")
    return profile


async def _get_own_application(application_id: UUID, current_user: User, db: AsyncSession) -> Application:
    profile = await _get_own_profile(current_user, db)
    result = await db.execute(
        select(Application).where(Application.id == application_id, Application.student_profile_id == profile.id)
    )
    application = result.scalar_one_or_none()
    if application is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found")
    return application


async def _to_application_out(application: Application, db: AsyncSession) -> ApplicationOut:
    out_list = await _to_application_out_batch([application], db)
    return out_list[0]


async def _to_application_out_batch(applications: list[Application], db: AsyncSession) -> list[ApplicationOut]:
    if not applications:
        return []

    university_ids = {a.university_id for a in applications}
    program_ids = {a.program_id for a in applications if a.program_id is not None}
    scholarship_ids = {a.scholarship_id for a in applications if a.scholarship_id is not None}
    application_ids = [a.id for a in applications]

    universities_by_id = {}
    if university_ids:
        result = await db.execute(select(University).where(University.id.in_(university_ids)))
        universities_by_id = {u.id: u for u in result.scalars().all()}

    schol_dates_result = await db.execute(
        select(
            Scholarship.university_id,
            func.min(Scholarship.start_date),
            func.max(func.coalesce(Scholarship.end_date, Scholarship.deadline)),
        )
        .where(Scholarship.university_id.in_(university_ids), scholarship_open())
        .group_by(Scholarship.university_id)
    )
    schol_dates_by_uni = {uid: (s_start, s_end) for uid, s_start, s_end in schol_dates_result.all()}

    programs_by_id = {}
    if program_ids:
        result = await db.execute(select(Program).where(Program.id.in_(program_ids)))
        programs_by_id = {p.id: p for p in result.scalars().all()}

    scholarships_by_id = {}
    if scholarship_ids:
        result = await db.execute(select(Scholarship).where(Scholarship.id.in_(scholarship_ids)))
        scholarships_by_id = {s.id: s for s in result.scalars().all()}

    items_result = await db.execute(
        select(ApplicationChecklistItem).where(ApplicationChecklistItem.application_id.in_(application_ids))
    )
    items_by_application: dict = {}
    for item in items_result.scalars().all():
        items_by_application.setdefault(item.application_id, []).append(item)

    out: list[ApplicationOut] = []
    for application in applications:
        items = items_by_application.get(application.id, [])
        uni_obj = universities_by_id[application.university_id]
        s_start, s_end = schol_dates_by_uni.get(uni_obj.id, (None, None))
        uni_out = _to_university_out(uni_obj, None, s_start, s_end)
        schol_out = (
            ScholarshipOut.model_validate(scholarships_by_id[application.scholarship_id])
            if application.scholarship_id in scholarships_by_id
            else None
        )
        timeframe = (
            schol_out.timeframe
            if schol_out and schol_out.timeframe
            else (uni_out.scholarship_timeframe or "Valid until 2027")
        )

        out.append(
            ApplicationOut(
                id=application.id,
                status=application.status.value,
                university=uni_out,
                program=ProgramOut.model_validate(programs_by_id[application.program_id]) if application.program_id in programs_by_id else None,
                scholarship=schol_out,
                checklist_items=[ApplicationChecklistItemOut.model_validate(i) for i in items],
                completed_count=sum(1 for i in items if i.is_completed),
                total_count=len(items),
                created_at=application.created_at,
                timeframe=timeframe,
            )
        )
    return out


@router.post("", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
async def create_application(
    payload: ApplicationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile = await _get_own_profile(current_user, db)

    uni_result = await db.execute(select(University).where(University.id == payload.university_id))
    university = uni_result.scalar_one_or_none()
    if university is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="University not found")

    # Check if this university has expired scholarships
    any_schol = await db.scalar(
        select(func.count(Scholarship.id)).where(Scholarship.university_id == university.id, Scholarship.deleted_at.is_(None))
    )
    active_schol = await db.scalar(
        select(func.count(Scholarship.id)).where(Scholarship.university_id == university.id, scholarship_open())
    )
    if (any_schol or 0) > 0 and (active_schol or 0) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot apply: this university's scholarship timeframe has expired.",
        )

    program: Program | None = None
    if payload.program_id is not None:
        prog_result = await db.execute(
            select(Program).where(Program.id == payload.program_id, Program.university_id == university.id)
        )
        program = prog_result.scalar_one_or_none()
        if program is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Program not found for this university")

    scholarship: Scholarship | None = None
    if payload.scholarship_id is not None:
        schol_result = await db.execute(
            select(Scholarship).where(
                Scholarship.id == payload.scholarship_id, Scholarship.university_id == university.id, scholarship_open()
            )
        )
        scholarship = schol_result.scalar_one_or_none()
        if scholarship is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Scholarship not found or no longer open for this university",
            )
        if program is None and scholarship.program_id is not None:
            prog_result = await db.execute(select(Program).where(Program.id == scholarship.program_id))
            program = prog_result.scalar_one_or_none()
    else:
        # Auto-link an active scholarship for the university / program if available
        schol_query = select(Scholarship).where(
            Scholarship.university_id == university.id,
            scholarship_open(),
        )
        if program is not None:
            prog_schol = await db.execute(schol_query.where(Scholarship.program_id == program.id).limit(1))
            scholarship = prog_schol.scalar_one_or_none()
        if scholarship is None:
            gen_schol = await db.execute(schol_query.limit(1))
            scholarship = gen_schol.scalar_one_or_none()

    resolved_program_id = program.id if program else None
    resolved_scholarship_id = scholarship.id if scholarship else None
    existing_result = await db.execute(
        select(Application).where(
            Application.student_profile_id == profile.id,
            Application.university_id == university.id,
            Application.scholarship_id == resolved_scholarship_id,
            Application.program_id == resolved_program_id,
        )
    )
    existing = existing_result.scalar_one_or_none()
    if existing is not None:
        return await _to_application_out(existing, db)

    application = Application(
        student_profile_id=profile.id,
        university_id=university.id,
        program_id=program.id if program else None,
        scholarship_id=scholarship.id if scholarship else None,
        status=ApplicationStatus.IN_PROGRESS,
    )
    db.add(application)
    await db.flush()

    for label in _default_checklist_labels(program, scholarship):
        db.add(ApplicationChecklistItem(application_id=application.id, label=label, is_completed=False))

    await db.commit()
    await db.refresh(application)
    return await _to_application_out(application, db)


@router.get("", response_model=list[ApplicationOut])
async def list_applications(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    profile = await _get_own_profile(current_user, db)
    result = await db.execute(
        select(Application).where(Application.student_profile_id == profile.id).order_by(Application.created_at.desc())
    )
    applications = list(result.scalars().all())
    return await _to_application_out_batch(applications, db)


@router.get("/{application_id}", response_model=ApplicationOut)
async def get_application(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    application = await _get_own_application(application_id, current_user, db)
    return await _to_application_out(application, db)


@router.patch("/{application_id}", response_model=ApplicationOut)
async def update_application(
    application_id: UUID,
    payload: ApplicationUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    application = await _get_own_application(application_id, current_user, db)
    if payload.status is not None:
        application.status = ApplicationStatus(payload.status)
    await db.commit()
    await db.refresh(application)
    return await _to_application_out(application, db)


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_application(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    application = await _get_own_application(application_id, current_user, db)
    await db.delete(application)
    await db.commit()


async def _get_own_checklist_item(
    application_id: UUID, item_id: UUID, current_user: User, db: AsyncSession
) -> ApplicationChecklistItem:
    await _get_own_application(application_id, current_user, db)
    result = await db.execute(
        select(ApplicationChecklistItem).where(
            ApplicationChecklistItem.id == item_id, ApplicationChecklistItem.application_id == application_id
        )
    )
    item = result.scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Checklist item not found")
    return item


@router.post("/{application_id}/checklist-items", response_model=ApplicationChecklistItemOut, status_code=status.HTTP_201_CREATED)
async def create_checklist_item(
    application_id: UUID,
    payload: ChecklistItemCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_own_application(application_id, current_user, db)
    item = ApplicationChecklistItem(application_id=application_id, label=payload.label, is_completed=False)
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return item


@router.patch("/{application_id}/checklist-items/{item_id}", response_model=ApplicationChecklistItemOut)
async def update_checklist_item(
    application_id: UUID,
    item_id: UUID,
    payload: ChecklistItemUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    item = await _get_own_checklist_item(application_id, item_id, current_user, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    await db.commit()
    await db.refresh(item)
    return item


@router.delete("/{application_id}/checklist-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_checklist_item(
    application_id: UUID,
    item_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    item = await _get_own_checklist_item(application_id, item_id, current_user, db)
    await db.delete(item)
    await db.commit()
