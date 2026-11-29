from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_db
from ..core.security import get_current_user
from ..models.user import User
from ..models.student import (
    StudentProfile,
    EducationHistory,
    StudentScholarshipHistory,
    Certification,
    Award,
    StudentSkill,
    WorkExperience,
    SkillTestAttempt,
)
from ..dto.student import (
    StudentProfileCreate,
    StudentProfileUpdate,
    StudentProfileOut,
    EducationHistoryCreate,
    EducationHistoryUpdate,
    EducationHistoryOut,
    ScholarshipHistoryCreate,
    ScholarshipHistoryUpdate,
    ScholarshipHistoryOut,
    CertificationCreate,
    CertificationUpdate,
    CertificationOut,
    AwardCreate,
    AwardUpdate,
    AwardOut,
    StudentSkillCreate,
    StudentSkillUpdate,
    StudentSkillOut,
    WorkExperienceCreate,
    WorkExperienceUpdate,
    WorkExperienceOut,
    SkillTestAttemptCreate,
    SkillTestAttemptUpdate,
    SkillTestAttemptOut,
)

router = APIRouter(prefix="/students", tags=["students"])


async def _get_own_profile(current_user: User, db: AsyncSession) -> StudentProfile:
    result = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found")
    return profile


@router.post("/profile", response_model=StudentProfileOut, status_code=status.HTTP_201_CREATED)
async def create_profile(
    payload: StudentProfileCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Student profile already exists")

    profile = StudentProfile(user_id=current_user.id, **payload.model_dump(exclude_unset=True))
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    return profile


@router.get("/profile", response_model=StudentProfileOut)
async def get_profile(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await _get_own_profile(current_user, db)


@router.patch("/profile", response_model=StudentProfileOut)
async def update_profile(
    payload: StudentProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile = await _get_own_profile(current_user, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    await db.commit()
    await db.refresh(profile)
    return profile


@router.delete("/profile", status_code=status.HTTP_204_NO_CONTENT)
async def delete_profile(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    profile = await _get_own_profile(current_user, db)
    await db.delete(profile)
    await db.commit()


def _register_child_crud(path: str, model, create_schema, update_schema, out_schema, allow_mutate: bool = True):
    """Wires up POST/GET/PATCH/DELETE for a student-profile child resource (e.g. education, skills)."""

    async def _get_item_or_404(item_id: UUID, current_user: User, db: AsyncSession):
        profile = await _get_own_profile(current_user, db)
        result = await db.execute(
            select(model).where(model.id == item_id, model.student_profile_id == profile.id)
        )
        item = result.scalar_one_or_none()
        if item is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
        return item

    @router.post(f"/profile/{path}", response_model=out_schema, status_code=status.HTTP_201_CREATED, name=f"create_{path}")
    async def create_item(
        payload: create_schema,
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ):
        profile = await _get_own_profile(current_user, db)
        item = model(student_profile_id=profile.id, **payload.model_dump())
        db.add(item)
        await db.commit()
        await db.refresh(item)
        return item

    @router.get(f"/profile/{path}", response_model=list[out_schema], name=f"list_{path}")
    async def list_items(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        profile = await _get_own_profile(current_user, db)
        result = await db.execute(select(model).where(model.student_profile_id == profile.id))
        return result.scalars().all()

    @router.get(f"/profile/{path}/{{item_id}}", response_model=out_schema, name=f"get_{path}")
    async def get_item(
        item_id: UUID,
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ):
        return await _get_item_or_404(item_id, current_user, db)

    if not allow_mutate:
        return

    @router.patch(f"/profile/{path}/{{item_id}}", response_model=out_schema, name=f"update_{path}")
    async def update_item(
        item_id: UUID,
        payload: update_schema,
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ):
        item = await _get_item_or_404(item_id, current_user, db)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(item, field, value)
        await db.commit()
        await db.refresh(item)
        return item

    @router.delete(f"/profile/{path}/{{item_id}}", status_code=status.HTTP_204_NO_CONTENT, name=f"delete_{path}")
    async def delete_item(
        item_id: UUID,
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ):
        item = await _get_item_or_404(item_id, current_user, db)
        await db.delete(item)
        await db.commit()


_register_child_crud("education", EducationHistory, EducationHistoryCreate, EducationHistoryUpdate, EducationHistoryOut)
_register_child_crud("scholarships", StudentScholarshipHistory, ScholarshipHistoryCreate, ScholarshipHistoryUpdate, ScholarshipHistoryOut)
_register_child_crud("certifications", Certification, CertificationCreate, CertificationUpdate, CertificationOut)
_register_child_crud("awards", Award, AwardCreate, AwardUpdate, AwardOut)
_register_child_crud("skills", StudentSkill, StudentSkillCreate, StudentSkillUpdate, StudentSkillOut)
_register_child_crud("work-experience", WorkExperience, WorkExperienceCreate, WorkExperienceUpdate, WorkExperienceOut)
_register_child_crud(
    "skill-test-attempts",
    SkillTestAttempt,
    SkillTestAttemptCreate,
    SkillTestAttemptUpdate,
    SkillTestAttemptOut,
    allow_mutate=False,
)
