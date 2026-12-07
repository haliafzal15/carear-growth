from __future__ import annotations

import json
from decimal import Decimal

from fastapi import Depends, Request
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from .db import get_db
from .dto.student import (
    AwardOut,
    CertificationOut,
    EducationHistoryOut,
    ScholarshipHistoryOut,
    SkillTestAttemptOut,
    WorkExperienceOut,
)
from .models.student import (
    Award,
    Certification,
    EducationHistory,
    JobType,
    SkillTestAttempt,
    StudentProfile,
    StudentScholarshipHistory,
    WorkExperience,
)
from .models.user import User
from .pages import render, require_page_user, router

# key matches the JSON API path (/students/profile/<key>) used by profile.js for add/edit/delete.
SECTIONS = [
    {"key": "education", "title": "Education history", "model": EducationHistory, "out": EducationHistoryOut,
     "summary": lambda i: f"{i['degree']} in {i['field_of_study']} — {i['institution_name']}"},
    {"key": "scholarships", "title": "Scholarships won", "model": StudentScholarshipHistory, "out": ScholarshipHistoryOut,
     "summary": lambda i: f"{i['scholarship_name']} — {i['amount']}"},
    {"key": "certifications", "title": "Certifications", "model": Certification, "out": CertificationOut,
     "summary": lambda i: f"{i['certification_name']} — {i['issuing_organization']}"},
    {"key": "awards", "title": "Awards", "model": Award, "out": AwardOut,
     "summary": lambda i: f"{i['award_name']} — {i['awarding_organization']}"},
    {"key": "work-experience", "title": "Work experience", "model": WorkExperience, "out": WorkExperienceOut,
     "summary": lambda i: f"{i['position_title']} at {i['company_name']}"},
]

# One statement = one database round trip (the remote DB costs a full round trip per statement):
# the profile row, every child list and the latest skill attempt come back as JSON rows.
_PROFILES = StudentProfile.__tablename__
_OWN_PROFILE = f"(SELECT id FROM {_PROFILES} WHERE user_id = :uid)"
_PAGE_SQL = text(
    f"SELECT 'profile' AS kind, to_jsonb(p)::text AS data FROM {_PROFILES} p WHERE p.user_id = :uid\n"
    + "".join(
        f"UNION ALL SELECT '{s['key']}', to_jsonb(t)::text FROM {s['model'].__tablename__} t "
        f"WHERE t.student_profile_id = {_OWN_PROFILE}\n"
        for s in SECTIONS
    )
    + f"UNION ALL SELECT 'latest', to_jsonb(t)::text FROM (SELECT * FROM {SkillTestAttempt.__tablename__} "
    f"WHERE student_profile_id = {_OWN_PROFILE} ORDER BY created_at DESC LIMIT 1) t"
)


def _row_data(raw: str) -> dict:
    data = json.loads(raw, parse_float=Decimal)  # keeps "3.40" as written instead of 3.4
    if "job_type" in data:  # the database stores the enum member name
        data["job_type"] = JobType[data["job_type"]]
    return data


@router.get("/profile")
async def profile_page(
    request: Request,
    user: User = Depends(require_page_user),
    db: AsyncSession = Depends(get_db),
):
    is_postgres = db.bind is not None and db.bind.dialect.name == "postgresql"
    by_kind: dict[str, list[dict]] = {}
    if is_postgres:
        for kind, raw in (await db.execute(_PAGE_SQL, {"uid": user.id})).all():
            by_kind.setdefault(kind, []).append(_row_data(raw))
        profile = by_kind.get("profile", [None])[0]
    else:
        profile_obj = (
            await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))
        ).scalar_one_or_none()
        profile = profile_obj
        if profile_obj is not None:
            for section in SECTIONS:
                rows = (
                    await db.execute(
                        select(section["model"]).where(section["model"].student_profile_id == profile_obj.id)
                    )
                ).scalars().all()
                by_kind[section["key"]] = list(rows)
            latest_obj = (
                await db.execute(
                    select(SkillTestAttempt)
                    .where(SkillTestAttempt.student_profile_id == profile_obj.id)
                    .order_by(SkillTestAttempt.created_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if latest_obj is not None:
                by_kind["latest"] = [latest_obj]

    sections = []
    for section in SECTIONS:
        items = []
        for row in by_kind.get(section["key"], []):
            data = section["out"].model_validate(row).model_dump(mode="json")
            items.append({"id": data["id"], "summary": section["summary"](data), "data": data})
        sections.append({"key": section["key"], "title": section["title"], "items": items})

    latest = None
    if by_kind.get("latest"):
        a = SkillTestAttemptOut.model_validate(by_kind["latest"][0])
        latest = {
            "percent": round(float(a.percentage)),
            "correct": a.correct_count,
            "total": a.total_questions,
            "date": f"{a.created_at:%b} {a.created_at.day}, {a.created_at.year}",
        }

    return render(
        request,
        "profile.html",
        user,
        "profile",
        profile=profile,
        has_profile=profile is not None,
        sections=sections,
        latest=latest,
    )
