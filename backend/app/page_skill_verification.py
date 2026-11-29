from __future__ import annotations

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .db import get_db
from .models.student import SkillTestAttempt, StudentProfile, StudentSkill
from .models.user import User
from .pages import render, require_page_user, router

PROFICIENCY_LEVELS = ["Beginner", "Intermediate", "Advanced", "Expert"]
HISTORY_LIMIT = 10


@router.get("/skill-verification")
async def skill_verification_page(
    request: Request,
    user: User = Depends(require_page_user),
    db: AsyncSession = Depends(get_db),
):
    skill_rows = await db.execute(
        select(StudentSkill)
        .join(StudentProfile, StudentProfile.id == StudentSkill.student_profile_id)
        .where(StudentProfile.user_id == user.id)
    )
    attempt_rows = await db.execute(
        select(SkillTestAttempt)
        .join(StudentProfile, StudentProfile.id == SkillTestAttempt.student_profile_id)
        .where(StudentProfile.user_id == user.id)
        .order_by(SkillTestAttempt.created_at.desc())
        .limit(HISTORY_LIMIT)
    )
    skills = [
        {"id": str(s.id), "name": s.skill_name, "level": s.proficiency_level.value}
        for s in skill_rows.scalars().all()
    ]
    attempts = [
        {
            "correct": a.correct_count,
            "total": a.total_questions,
            "percentage": round(float(a.percentage)),
            "weak_areas": ", ".join(a.weak_areas or []) or "None",
            "created_at": a.created_at,
        }
        for a in attempt_rows.scalars().all()
    ]
    return render(
        request,
        "skill_verification.html",
        user,
        "skills",
        skills=skills,
        attempts=attempts,
        levels=PROFICIENCY_LEVELS,
    )
