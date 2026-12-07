from __future__ import annotations

import argparse
import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
import asyncio

from backend.app.db import AsyncSessionLocal
from backend.app.models.university import FeeFrequency, Program, Scholarship, University
from backend.seed_question_bank import seed_question_bank

SEED_DIR = Path(__file__).parent / "data" / "seed"


def normalize_name(text: str) -> str:
    return " ".join((text or "").lower().split())


async def find_university(session: AsyncSession, name: str, country: str) -> University | None:
    result = await session.execute(
        select(University).where(
            func.lower(University.name) == name.lower(),
            func.lower(University.country) == country.lower(),
            University.deleted_at.is_(None),
        )
    )
    return result.scalar_one_or_none()


def _decimal(value: str | None) -> Decimal | None:
    if value is None or value.strip() == "":
        return None
    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def _date(value: str | None) -> date | None:
    if value is None or value.strip() == "":
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def _int(value: str | None) -> int | None:
    if value is None or value.strip() == "":
        return None
    return int(value)


def _bool(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes"}


def _logo_url(row: dict) -> str | None:
    """Prefer the CSV's logo_url; otherwise derive one from the university's domain."""
    explicit = (row.get("logo_url") or "").strip()
    if explicit:
        return explicit
    domain = (row.get("domain") or "").strip()
    return f"https://www.google.com/s2/favicons?domain={domain}&sz=128" if domain else None


def load_seed_rows() -> tuple[list[dict], list[dict], list[dict]]:
    def read_csv(name: str) -> list[dict]:
        with open(SEED_DIR / name, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    return read_csv("universities.csv"), read_csv("programs.csv"), read_csv("scholarships.csv")


async def seed(session: AsyncSession) -> tuple[int, int, int, int, int]:
    universities_csv, programs_csv, scholarships_csv = load_seed_rows()

    uni_added = 0
    uni_logo_backfilled = 0
    program_added = 0
    scholarship_added = 0
    scholarship_deadlines_backfilled = 0

    universities: dict[tuple[str, str], University] = {}
    for row in universities_csv:
        key = (normalize_name(row["name"]), normalize_name(row["country"]))
        logo_url = _logo_url(row)
        domain = (row.get("domain") or "").strip()
        website_url = f"https://{domain}" if domain else None
        
        existing = await find_university(session, row["name"], row["country"])
        if existing is None:
            university = University(
                name=row["name"],
                country=row["country"],
                state=row.get("state") or None,
                description=row.get("description") or None,
                international_ranking=_int(row.get("international_ranking")),
                scholarships_available=True,
                min_budget=_decimal(row.get("min_budget")),
                max_budget=_decimal(row.get("max_budget")),
                logo_url=logo_url,
                website_url=website_url,
            )
            session.add(university)
            await session.flush()
            uni_added += 1
        else:
            university = existing
            if logo_url and university.logo_url != logo_url:
                university.logo_url = logo_url
                uni_logo_backfilled += 1
            if website_url and getattr(university, "website_url", None) != website_url:
                university.website_url = website_url
                uni_logo_backfilled += 1
        universities[key] = university

    program_ids: dict[tuple[str, str, str], object] = {}
    existing_programs_by_uni: dict[str, set[str]] = {}
    for row in programs_csv:
        key = (normalize_name(row["university_name"]), normalize_name(row["country"]))
        university = universities.get(key)
        if university is None:
            continue

        if university.id not in existing_programs_by_uni:
            result = await session.execute(
                select(Program).where(
                    Program.university_id == university.id,
                    Program.deleted_at.is_(None),
                )
            )
            existing = {normalize_name(p.title): p.id for p in result.scalars().all()}
            existing_programs_by_uni[university.id] = existing
            for title_key, pid in existing.items():
                program_ids[(*key, title_key)] = pid

        title_key = normalize_name(row["title"])
        if title_key in existing_programs_by_uni[university.id]:
            continue

        program = Program(
            university_id=university.id,
            title=row["title"],
            description=row.get("description") or None,
            fee=_decimal(row.get("fee")),
            fee_frequency=FeeFrequency.YEARLY if row.get("fee_frequency") == "yearly" else FeeFrequency.MONTHLY if row.get("fee_frequency") == "monthly" else None,
            min_cgpa=_decimal(row.get("min_cgpa")),
            min_age=_int(row.get("min_age")),
            requires_academic_transcript=_bool(row.get("requires_academic_transcript")),
            requires_passport=_bool(row.get("requires_passport")),
            requires_language_certificate=_bool(row.get("requires_language_certificate")),
            requires_statement_of_purpose=_bool(row.get("requires_statement_of_purpose")),
            requires_recommendation_letter=_bool(row.get("requires_recommendation_letter")),
            requires_cv=_bool(row.get("requires_cv")),
        )
        session.add(program)
        await session.flush()
        existing_programs_by_uni[university.id][title_key] = program.id
        program_ids[(*key, title_key)] = program.id
        program_added += 1

    existing_scholarships_by_uni: dict[str, dict[str, Scholarship]] = {}
    for row in scholarships_csv:
        key = (normalize_name(row["university_name"]), normalize_name(row["country"]))
        university = universities.get(key)
        if university is None:
            continue

        if university.id not in existing_scholarships_by_uni:
            result = await session.execute(
                select(Scholarship).where(
                    Scholarship.university_id == university.id,
                    Scholarship.deleted_at.is_(None),
                )
            )
            existing_scholarships_by_uni[university.id] = {normalize_name(s.title): s for s in result.scalars().all()}

        deadline = _date(row.get("deadline"))
        start_date = _date(row.get("start_date")) or date(2026, 1, 1)
        end_date = _date(row.get("end_date")) or deadline or date(2027, 12, 31)
        existing = existing_scholarships_by_uni[university.id].get(normalize_name(row["title"]))
        if existing is not None:
            # Backfill only when NULL; never overwrite dates an admin may have edited.
            changed = False
            if deadline and existing.deadline is None:
                existing.deadline = deadline
                changed = True
            if existing.start_date is None:
                existing.start_date = start_date
                changed = True
            if existing.end_date is None:
                existing.end_date = end_date
                changed = True
            if changed:
                scholarship_deadlines_backfilled += 1
            continue

        program_id = None
        program_title = row.get("program_title") or ""
        if program_title:
            program_id = program_ids.get((*key, normalize_name(program_title)))

        scholarship = Scholarship(
            university_id=university.id,
            program_id=program_id,
            title=row["title"],
            description=row.get("description") or None,
            amount=_decimal(row.get("amount")),
            start_date=start_date,
            end_date=end_date,
            deadline=deadline or end_date,
        )
        session.add(scholarship)
        existing_scholarships_by_uni[university.id][normalize_name(row["title"])] = scholarship
        scholarship_added += 1

    await seed_question_bank(session)
    await session.commit()
    return uni_added, uni_logo_backfilled, program_added, scholarship_added, scholarship_deadlines_backfilled


async def run() -> tuple[int, int, int, int, int]:
    async with AsyncSessionLocal() as session:
        return await seed(session)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed universities, programs, and scholarships from backend/data/seed/*.csv.")
    parser.parse_args(argv)
    uni_added, uni_logo_backfilled, program_added, scholarship_added, deadlines_backfilled = asyncio.run(run())
    print(f"Seeded universities: {uni_added}")
    print(f"Backfilled logos: {uni_logo_backfilled}")
    print(f"Seeded programs: {program_added}")
    print(f"Seeded scholarships: {scholarship_added}")
    print(f"Backfilled scholarship deadlines: {deadlines_backfilled}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
