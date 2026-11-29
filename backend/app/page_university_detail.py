from __future__ import annotations

from uuid import UUID

from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from .db import get_db
from .models.user import User
from .pages import render, require_page_user, router
from .routers.university import get_university

REQUIREMENT_LABELS = [
    ("requires_academic_transcript", "Academic transcript"),
    ("requires_passport", "Passport"),
    ("requires_language_certificate", "Language certificate"),
    ("requires_statement_of_purpose", "Statement of purpose"),
    ("requires_recommendation_letter", "Recommendation letter"),
    ("requires_cv", "CV"),
]


@router.get("/universities/{university_id}")
async def university_detail_page(
    request: Request,
    university_id: str,
    user: User = Depends(require_page_user),
    db: AsyncSession = Depends(get_db),
):
    detail = None
    try:
        detail = await get_university(UUID(university_id), db)
    except (ValueError, HTTPException):
        detail = None

    if detail is None:
        response = render(request, "university_detail.html", user, "universities", university=None,
                          programs=[], scholarships=[], programs_by_id={}, requirement_labels=REQUIREMENT_LABELS)
        response.status_code = 404
        return response

    return render(
        request,
        "university_detail.html",
        user,
        "universities",
        university=detail,
        programs=detail.programs,
        scholarships=detail.scholarships,
        programs_by_id={p.id: p for p in detail.programs},
        requirement_labels=REQUIREMENT_LABELS,
    )
