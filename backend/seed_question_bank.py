from __future__ import annotations

import asyncio
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db import AsyncSessionLocal
from backend.app.models.question_bank import QuestionBank

SEED_FILE = Path(__file__).parent / "data" / "seed" / "question_bank.json"


def load_question_bank_rows() -> list[dict]:
    with open(SEED_FILE, encoding="utf-8") as f:
        return json.load(f)


async def seed_question_bank(session: AsyncSession) -> int:
    """Idempotently seed static questions into `question_bank` without duplicating existing rows."""
    rows = load_question_bank_rows()
    existing_result = await session.execute(
        select(QuestionBank.category, QuestionBank.skill_name, QuestionBank.question_text)
    )
    existing_keys = {(cat, skill, text) for cat, skill, text in existing_result.all()}

    added = 0
    for item in rows:
        category = str(item.get("category") or "").strip()
        skill_name = item.get("skill_name")
        skill_name = str(skill_name).strip() if skill_name else None
        difficulty = str(item.get("difficulty") or "intermediate").strip().lower()
        question_text = str(item.get("question_text") or "").strip()
        options = item.get("options")
        correct_index = item.get("correct_index")

        if (
            not category
            or not question_text
            or not isinstance(options, list)
            or len(options) != 4
            or not isinstance(correct_index, int)
            or not (0 <= correct_index <= 3)
        ):
            continue

        key = (category, skill_name, question_text)
        if key in existing_keys:
            continue

        session.add(
            QuestionBank(
                category=category,
                skill_name=skill_name,
                difficulty=difficulty,
                question_text=question_text,
                options=[str(o).strip() for o in options],
                correct_index=correct_index,
                is_active=True,
            )
        )
        existing_keys.add(key)
        added += 1

    await session.flush()
    return added


async def _run() -> None:
    async with AsyncSessionLocal() as session:
        added = await seed_question_bank(session)
        await session.commit()
        print(f"Seeded {added} static question(s) into question_bank.")


if __name__ == "__main__":
    asyncio.run(_run())
