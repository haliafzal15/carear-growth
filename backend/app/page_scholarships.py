from __future__ import annotations

from collections import defaultdict
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .db import get_db
from .models.university import Program, Scholarship, University, scholarship_open
from .models.user import User
from .pages import render, require_page_user, router

MAX_IDS = 50


def _parse_ids(raw: str) -> list[UUID]:
    ids: list[UUID] = []
    for part in raw.split(","):
        try:
            uid = UUID(part.strip())
        except ValueError:
            continue
        if uid not in ids:
            ids.append(uid)
    return ids[:MAX_IDS]


@router.get("/scholarships")
async def scholarships_page(
    request: Request,
    ids: str = "",
    user: User = Depends(require_page_user),
    db: AsyncSession = Depends(get_db),
):
    """Scholarships of the universities the student saved. The saved ids live in the browser,
    so the page JS sends them once as ?ids=... and everything else is rendered here."""
    uni_ids = _parse_ids(ids)
    sections: list[dict] = []
    if uni_ids:
        unis = {u.id: u for u in (await db.execute(select(University).where(University.id.in_(uni_ids)))).scalars()}
        schs = (
            await db.execute(
                select(Scholarship)
                .where(Scholarship.university_id.in_(uni_ids), scholarship_open())
                .order_by(Scholarship.deadline.asc().nulls_last(), Scholarship.title)
            )
        ).scalars().all()
        programs = (await db.execute(select(Program.id, Program.title).where(Program.university_id.in_(uni_ids)))).all()
        program_titles = {pid: title for pid, title in programs}
        by_uni = defaultdict(list)
        for s in schs:
            by_uni[s.university_id].append(s)
        for uid in uni_ids:
            uni = unis.get(uid)
            if uni is None:
                continue  # removed since it was saved
            sections.append({
                "university": uni,
                "scholarships": [
                    {"s": s, "program_title": program_titles.get(s.program_id) if s.program_id else None}
                    for s in by_uni.get(uid, [])
                ],
            })

    with_data = [sec for sec in sections if sec["scholarships"]]
    return render(
        request,
        "scholarships.html",
        user,
        "scholarships",
        has_ids=bool(uni_ids),
        university_count=len(sections),
        sections=with_data,
        total_scholarships=sum(len(sec["scholarships"]) for sec in with_data),
    )
