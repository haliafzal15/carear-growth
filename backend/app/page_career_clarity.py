from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .db import get_db
from .models.student import StudentProfile
from .models.user import User
from .pages import render, require_page_user, router
from .routers.chat import chat_history_basis, get_conversation, list_conversations

BASE_URL = "/app/career-clarity"


def _when(moment: datetime) -> str:
    """Short label for the history list ('Today', 'Yesterday' or 'Sep 20')."""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    days = (datetime.now(timezone.utc).date() - moment.date()).days
    if days <= 0:
        return "Today"
    if days == 1:
        return "Yesterday"
    return f"{moment:%b} {moment.day}"


def _reply_text(content: str, table) -> str:
    # Assistant messages are stored as reply + flattened table text (for the model's history);
    # the table is rendered separately, so cut the flattened copy off.
    if table is None:
        return content
    return content.split("\n" + "\t".join(table.headers), 1)[0]


@router.get("/career-clarity")
async def career_clarity_page(
    request: Request,
    c: Optional[str] = None,
    user: User = Depends(require_page_user),
    db: AsyncSession = Depends(get_db),
):
    conversations = await list_conversations(current_user=user, db=db)

    current = None
    messages: list[dict] = []
    if c:
        try:
            current = await get_conversation(UUID(c), current_user=user, db=db)
        except (ValueError, HTTPException):
            return RedirectResponse(BASE_URL, status_code=303)
        messages = [
            {
                "from_user": m.role == "user",
                "text": m.content if m.role == "user" else _reply_text(m.content, m.table),
                "table": m.table,
            }
            for m in current.messages
        ]

    selected_path = (
        await db.execute(select(StudentProfile.preferred_field).where(StudentProfile.user_id == user.id))
    ).scalar_one_or_none() or ""

    return render(
        request,
        "career_clarity.html",
        user,
        "clarity",
        paths_basis=await chat_history_basis(user, db),
        selected_path=selected_path,
        conversations=[
            {"id": str(item.id), "title": item.title, "when": _when(item.updated_at)}
            for item in conversations
        ],
        current_id=str(current.id) if current else "",
        current_title=current.title if current else "AI Career Coach",
        messages=messages,
    )
