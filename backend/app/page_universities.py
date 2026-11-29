from __future__ import annotations

import math
from typing import Optional
from urllib.parse import urlencode

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .db import get_db
from .models.university import Program, University
from .models.user import User
from .pages import render, require_page_user, router
from .routers.university import list_universities

PER_PAGE_CHOICES = [6, 12, 24, 48]


def _float_or_none(value: Optional[str]) -> Optional[float]:
    try:
        return float(value) if value not in (None, "") else None
    except ValueError:
        return None


@router.get("/universities")
async def universities_page(
    request: Request,
    country: str = "",
    scholarships: str = "",
    min_budget: str = "",
    max_budget: str = "",
    program: str = "",
    page: int = 1,
    per_page: int = 6,
    user: User = Depends(require_page_user),
    db: AsyncSession = Depends(get_db),
):
    per_page = per_page if per_page in PER_PAGE_CHOICES else 6
    universities = await list_universities(
        country=country or None,
        scholarships_available=True if scholarships else None,
        min_budget=_float_or_none(min_budget),
        max_budget=_float_or_none(max_budget),
        program=program or None,
        db=db,
    )
    universities.sort(key=lambda u: (u.international_ranking is None, u.international_ranking or 0))

    total = len(universities)
    total_pages = max(1, math.ceil(total / per_page))
    page = min(max(page, 1), total_pages)
    start = (page - 1) * per_page

    country_rows = await db.execute(
        select(University.country).where(University.deleted_at.is_(None)).distinct().order_by(University.country)
    )
    countries = [c for (c,) in country_rows.all()]

    program_rows = await db.execute(
        select(Program.title).where(Program.deleted_at.is_(None)).distinct().order_by(Program.title)
    )
    programs = [t for (t,) in program_rows.all()]

    window_start = max(1, page - 1)
    window_end = min(total_pages, window_start + 3)
    window_start = max(1, window_end - 3)

    def page_url(p: int) -> str:
        params = {k: v for k, v in request.query_params.items() if k != "page"}
        params["page"] = str(p)
        return "?" + urlencode(params)

    return render(
        request,
        "universities.html",
        user,
        "universities",
        universities=universities[start:start + per_page],
        total=total,
        countries=countries,
        programs=programs,
        filters={
            "country": country,
            "program": program,
            "scholarships": bool(scholarships),
            "min_budget": min_budget,
            "max_budget": max_budget,
        },
        page=page,
        total_pages=total_pages,
        per_page=per_page,
        per_page_choices=PER_PAGE_CHOICES,
        pages=list(range(window_start, window_end + 1)),
        page_url=page_url,
    )
