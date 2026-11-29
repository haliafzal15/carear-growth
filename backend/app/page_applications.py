from __future__ import annotations

from uuid import UUID

from fastapi import Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .db import get_db
from .models.application import Application
from .models.user import User
from .pages import render, require_page_user, router
from .routers.application import _get_own_application, _get_own_profile, _to_application_out_batch


def percent(completed: int, total: int) -> int:
    return round(completed / total * 100) if total > 0 else 0


@router.get("/applications")
async def applications_page(
    request: Request,
    user: User = Depends(require_page_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        profile = await _get_own_profile(user, db)
    except HTTPException:
        applications = []
    else:
        result = await db.execute(
            select(Application).where(Application.student_profile_id == profile.id).order_by(Application.created_at.desc())
        )
        applications = await _to_application_out_batch(list(result.scalars().all()), db)

    return render(request, "applications.html", user, "applications", applications=applications, percent=percent)


@router.get("/applications/{application_id}")
async def application_detail_page(
    request: Request,
    application_id: str,
    user: User = Depends(require_page_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        application = await _get_own_application(UUID(application_id), user, db)
    except (ValueError, HTTPException):
        return RedirectResponse("/app/applications", status_code=303)

    (out,) = await _to_application_out_batch([application], db)
    return render(
        request,
        "application_detail.html",
        user,
        "applications",
        app=out,
        progress_percent=percent(out.completed_count, out.total_count),
    )
