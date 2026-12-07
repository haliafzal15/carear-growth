import logging
from datetime import date
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_db
from ..core.security import get_current_user, require_admin
from ..models.student import StudentProfile, StudentSkill
from ..models.user import User
from ..models.university import University, Program, Scholarship, scholarship_open
from ..dto.university import (
    UniversityCreate,
    UniversityUpdate,
    UniversityOut,
    UniversityDetailOut,
    RecommendedUniversityOut,
    ProgramCreate,
    ProgramUpdate,
    ProgramOut,
    ScholarshipCreate,
    ScholarshipUpdate,
    ScholarshipOut,
)
from ...shared.ai_handler import GeminiError, GeminiHandler

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/universities", tags=["universities"])
scholarships_router = APIRouter(prefix="/scholarships", tags=["scholarships"])

_RECOMMEND_SYSTEM = """You are CareerCoach's university recommendation engine.

You are given a STUDENT profile summary and a CATALOG of real universities, programs, and scholarships (each university line starts with its id).

Select and rank the universities from CATALOG that best fit this student, considering:
- Budget fit (student's annual budget vs each university's budget range)
- Country fit (student's preferred countries, if any)
- Academic fit (student's GPA vs each program's min_cgpa, where available)
- Field fit (student's preferred field of study vs each university's program titles)

Rules:
- Only recommend universities that appear in CATALOG. Use their exact id from CATALOG.
- Do not invent facts, fees, or scholarships not present in CATALOG.
- If the student profile has little or no information to match on, fall back to well-ranked, broadly strong universities from CATALOG.
- Return at most 6 recommendations, best fit first.
- Keep each reason to at most 8 words. Be terse — you have a small output budget.

Reply with JSON only, no other text:
{"recommendations": [{"university_id": "<id from CATALOG>", "reason": "short reason, max 8 words"}]}
"""


def _profile_summary_text(profile: StudentProfile, skills: List[StudentSkill]) -> str:
    lines = []
    if profile.preferred_field:
        lines.append(f"Preferred field of study: {profile.preferred_field}")
    if profile.preferred_degree_level:
        lines.append(f"Preferred degree level: {profile.preferred_degree_level}")
    if profile.gpa is not None:
        scale = profile.gpa_scale if profile.gpa_scale is not None else 4.0
        lines.append(f"GPA: {profile.gpa} / {scale}")
    if profile.annual_budget_min is not None or profile.annual_budget_max is not None:
        min_b = profile.annual_budget_min if profile.annual_budget_min is not None else 0
        max_b = profile.annual_budget_max if profile.annual_budget_max is not None else "no max"
        lines.append(f"Annual budget: {min_b}-{max_b} USD")
    if profile.preferred_countries:
        lines.append("Preferred countries: " + ", ".join(profile.preferred_countries))
    if profile.nationality:
        lines.append(f"Nationality: {profile.nationality}")
    if skills:
        skill_names = ", ".join(s.skill_name for s in skills[:10])
        lines.append(f"Skills: {skill_names}")
    return "\n".join(lines) if lines else "(no profile details provided yet — recommend broadly strong universities)"


_RECOMMEND_CANDIDATE_LIMIT = 12


def _prefilter_universities(universities: list[University], profile: StudentProfile) -> list[University]:
    """Narrow the full catalog down to a bounded candidate set before it goes into the
    LLM prompt. With 100+ seeded universities, sending every one of them (plus their
    programs/scholarships) blew the prompt up to ~20k tokens, which made the LLM
    call unreliable/slow. This is a cheap pre-rank (not the final recommendation logic,
    the model still does that) so the prompt stays a manageable size."""
    preferred_countries = {c.strip().lower() for c in (profile.preferred_countries or []) if c}
    budget_min = profile.annual_budget_min
    budget_max = profile.annual_budget_max

    def score(uni: University):
        points = 0
        if preferred_countries and (uni.country or "").strip().lower() in preferred_countries:
            points += 2
        if budget_min is not None or budget_max is not None:
            uni_min = uni.min_budget if uni.min_budget is not None else 0
            uni_max = uni.max_budget if uni.max_budget is not None else float("inf")
            want_min = budget_min if budget_min is not None else 0
            want_max = budget_max if budget_max is not None else float("inf")
            if uni_min <= want_max and uni_max >= want_min:
                points += 2
        rank = uni.international_ranking if uni.international_ranking is not None else 10_000
        return (-points, rank)

    ranked = sorted(universities, key=score)
    return ranked[:_RECOMMEND_CANDIDATE_LIMIT]


def _recommend_catalog_text(universities: list[University], programs: list[Program], scholarships: list[Scholarship]) -> str:
    programs_by_uni: dict = {}
    for program in programs:
        programs_by_uni.setdefault(program.university_id, []).append(program)
    scholarships_by_uni: dict = {}
    for item in scholarships:
        scholarships_by_uni.setdefault(item.university_id, []).append(item)

    lines = []
    for uni in universities:
        rank = f" rank={uni.international_ranking}" if uni.international_ranking else ""
        budget = ""
        if uni.min_budget is not None or uni.max_budget is not None:
            budget = f" budget={uni.min_budget}-{uni.max_budget} USD/year"
        lines.append(f"- id={uni.id} {uni.name} ({uni.country}{', ' + uni.state if uni.state else ''}){rank}{budget}")
        for program in programs_by_uni.get(uni.id, [])[:3]:
            fee = f" fee={program.fee} {program.fee_frequency.value if program.fee_frequency else 'yearly'}" if program.fee is not None else ""
            gpa = f" min_cgpa={program.min_cgpa}" if program.min_cgpa is not None else ""
            lines.append(f"  Program: {program.title}{fee}{gpa}")
        for item in scholarships_by_uni.get(uni.id, [])[:2]:
            amount = f" amount={item.amount} USD" if item.amount is not None else ""
            lines.append(f"  Scholarship: {item.title}{amount}")
    return "\n".join(lines) if lines else "(catalog is empty)"


async def _get_university_or_404(university_id: UUID, db: AsyncSession) -> University:
    result = await db.execute(select(University).where(University.id == university_id))
    university = result.scalar_one_or_none()
    if university is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="University not found")
    return university


async def _average_fee(university_id: UUID, db: AsyncSession) -> Optional[float]:
    result = await db.execute(select(func.avg(Program.fee)).where(Program.university_id == university_id))
    return result.scalar_one_or_none()


def _to_university_out(
    university: University,
    average_fee: Optional[float] = None,
    schol_start: Optional[date] = None,
    schol_end: Optional[date] = None,
    deadline_passed: bool = False,
) -> UniversityOut:
    data = UniversityOut.model_validate(university).model_dump()
    data["average_fee"] = average_fee
    data["scholarship_start_date"] = schol_start
    data["scholarship_end_date"] = schol_end
    data["scholarship_deadline_passed"] = deadline_passed
    if deadline_passed:
        data["scholarships_available"] = False
        data["scholarship_timeframe"] = (
            f"Deadline over (ended {schol_end.strftime('%d %b %Y')})" if schol_end else "Deadline over"
        )
    elif schol_end and schol_start:
        data["scholarship_timeframe"] = f"Valid from {schol_start.strftime('%b %Y')} until {schol_end.strftime('%b %Y')} (Valid until {schol_end.year})"
    elif schol_end:
        data["scholarship_timeframe"] = f"Valid until {schol_end.year}"
    elif university.scholarships_available:
        data["scholarship_timeframe"] = "Open / Rolling"
    return UniversityOut(**data)


@router.get("", response_model=List[UniversityOut])
async def list_universities(
    country: Optional[str] = None,
    scholarships_available: Optional[bool] = None,
    min_budget: Optional[float] = None,
    max_budget: Optional[float] = None,
    program: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    avg_fee_col = (
        select(func.avg(Program.fee))
        .where(Program.university_id == University.id)
        .correlate(University)
        .scalar_subquery()
    )
    schol_start_col = (
        select(func.min(Scholarship.start_date))
        .where(Scholarship.university_id == University.id, scholarship_open())
        .correlate(University)
        .scalar_subquery()
    )
    schol_end_col = (
        select(func.max(func.coalesce(Scholarship.end_date, Scholarship.deadline)))
        .where(Scholarship.university_id == University.id, scholarship_open())
        .correlate(University)
        .scalar_subquery()
    )
    any_schol_end_col = (
        select(func.max(func.coalesce(Scholarship.end_date, Scholarship.deadline)))
        .where(Scholarship.university_id == University.id, Scholarship.deleted_at.is_(None))
        .correlate(University)
        .scalar_subquery()
    )
    any_schol_subquery = select(Scholarship.id).where(
        Scholarship.university_id == University.id,
        Scholarship.deleted_at.is_(None),
    )
    active_schol_subquery = select(Scholarship.id).where(
        Scholarship.university_id == University.id,
        scholarship_open(),
    )
    query = select(
        University,
        avg_fee_col,
        schol_start_col,
        schol_end_col,
        any_schol_end_col,
        any_schol_subquery.exists(),
        active_schol_subquery.exists(),
    ).where(University.deleted_at.is_(None))

    if country:
        query = query.where(University.country == country)
    if scholarships_available is not None:
        query = query.where(University.scholarships_available == scholarships_available)
        if scholarships_available:
            query = query.where(active_schol_subquery.exists())
    if min_budget is not None:
        query = query.where((University.min_budget.is_(None)) | (University.min_budget >= min_budget))
    if max_budget is not None:
        query = query.where((University.min_budget.is_(None)) | (University.min_budget <= max_budget))
    if program:
        query = query.where(
            University.id.in_(
                select(Program.university_id).where(
                    Program.title.icontains(program.strip(), autoescape=True), Program.deleted_at.is_(None)
                )
            )
        )

    result = await db.execute(query)
    items: List[UniversityOut] = []
    for uni, avg_fee, s_start, s_end, any_end, has_any, has_open in result.all():
        expired = bool(has_any and not has_open)
        items.append(
            _to_university_out(
                uni,
                avg_fee,
                s_start,
                any_end if expired else s_end,
                deadline_passed=expired,
            )
        )
    return items


@router.post("", response_model=UniversityOut, status_code=status.HTTP_201_CREATED)
async def create_university(
    payload: UniversityCreate,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    university = University(**payload.model_dump())
    db.add(university)
    await db.commit()
    await db.refresh(university)
    return _to_university_out(university, None)


@router.get("/recommended", response_model=List[RecommendedUniversityOut])
async def recommended_universities(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile_result = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    profile = profile_result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Complete your student profile first to get AI recommendations.",
        )

    skills_result = await db.execute(select(StudentSkill).where(StudentSkill.student_profile_id == profile.id))
    skills = list(skills_result.scalars().all())

    # Only consider active, unexpired universities
    any_schol_sub = select(Scholarship.id).where(
        Scholarship.university_id == University.id,
        Scholarship.deleted_at.is_(None),
    )
    active_schol_sub = select(Scholarship.id).where(
        Scholarship.university_id == University.id,
        scholarship_open(),
    )
    uni_result = await db.execute(
        select(University).where(
            University.deleted_at.is_(None),
            ~any_schol_sub.exists() | active_schol_sub.exists(),
        )
    )
    all_universities = list(uni_result.scalars().all())
    if not all_universities:
        return []

    candidates = _prefilter_universities(all_universities, profile)
    universities_by_id = {str(u.id): u for u in candidates}
    ids = [u.id for u in candidates]

    prog_result = await db.execute(
        select(Program).where(Program.university_id.in_(ids), Program.deleted_at.is_(None))
    )
    schol_result = await db.execute(
        select(Scholarship).where(Scholarship.university_id.in_(ids), scholarship_open())
    )
    catalog = _recommend_catalog_text(candidates, list(prog_result.scalars().all()), list(schol_result.scalars().all()))
    user_prompt = "STUDENT:\n" + _profile_summary_text(profile, skills) + "\n\nCATALOG:\n" + catalog

    try:
        data = await GeminiHandler().generate_json(_RECOMMEND_SYSTEM, user_prompt, max_tokens=1600)
    except GeminiError as exc:
        logger.exception("University recommendation Gemini failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI recommendations are unavailable right now. Try again later.",
        ) from exc

    raw_recs = data.get("recommendations") if isinstance(data, dict) else None
    if not isinstance(raw_recs, list):
        raw_recs = []

    avg_fee_result = await db.execute(
        select(Program.university_id, func.avg(Program.fee))
        .where(Program.university_id.in_(ids))
        .group_by(Program.university_id)
    )
    avg_fees_by_uni = dict(avg_fee_result.all())

    schol_dates_result = await db.execute(
        select(
            Scholarship.university_id,
            func.min(Scholarship.start_date),
            func.max(func.coalesce(Scholarship.end_date, Scholarship.deadline)),
        )
        .where(Scholarship.university_id.in_(ids), scholarship_open())
        .group_by(Scholarship.university_id)
    )
    schol_dates_by_uni = {uid: (s_start, s_end) for uid, s_start, s_end in schol_dates_result.all()}

    results: List[RecommendedUniversityOut] = []
    seen: set = set()
    for item in raw_recs:
        if not isinstance(item, dict):
            continue
        uni_id = str(item.get("university_id") or "").strip()
        if uni_id not in universities_by_id or uni_id in seen:
            continue
        seen.add(uni_id)
        reason = str(item.get("reason") or "").strip()[:200] or "Matches your profile."
        uni = universities_by_id[uni_id]
        avg_fee = avg_fees_by_uni.get(uni.id)
        s_start, s_end = schol_dates_by_uni.get(uni.id, (None, None))
        base = _to_university_out(uni, avg_fee, s_start, s_end).model_dump()
        results.append(RecommendedUniversityOut(**base, reason=reason, rank=len(results) + 1))
        if len(results) >= 6:
            break

    return results


@router.get("/{university_id}", response_model=UniversityDetailOut)
async def get_university(university_id: UUID, db: AsyncSession = Depends(get_db)):
    university = await _get_university_or_404(university_id, db)

    average_fee = await _average_fee(university_id, db)
    programs_result = await db.execute(
        select(Program).where(Program.university_id == university_id, Program.deleted_at.is_(None))
    )
    scholarships_result = await db.execute(
        select(Scholarship).where(Scholarship.university_id == university_id, Scholarship.deleted_at.is_(None))
    )
    scholarships = list(scholarships_result.scalars().all())
    today = date.today()
    open_scholarships = [
        s for s in scholarships if (s.end_date or s.deadline) is None or (s.end_date or s.deadline) >= today
    ]
    deadline_passed = bool(scholarships) and not open_scholarships

    if deadline_passed:
        s_start = None
        expired_ends = [s.end_date or s.deadline for s in scholarships if (s.end_date or s.deadline) is not None]
        s_end = max(expired_ends) if expired_ends else None
    else:
        open_starts = [s.start_date for s in open_scholarships if s.start_date is not None]
        open_ends = [s.end_date or s.deadline for s in open_scholarships if (s.end_date or s.deadline) is not None]
        s_start = min(open_starts) if open_starts else None
        s_end = max(open_ends) if open_ends else None

    base_data = _to_university_out(
        university,
        average_fee,
        s_start,
        s_end,
        deadline_passed=deadline_passed,
    ).model_dump()
    return UniversityDetailOut(
        **base_data,
        programs=programs_result.scalars().all(),
        scholarships=scholarships,
    )


@router.patch("/{university_id}", response_model=UniversityOut)
async def update_university(
    university_id: UUID,
    payload: UniversityUpdate,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    university = await _get_university_or_404(university_id, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(university, field, value)
    await db.commit()
    await db.refresh(university)
    return _to_university_out(university, await _average_fee(university_id, db))


@router.delete("/{university_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_university(
    university_id: UUID,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    university = await _get_university_or_404(university_id, db)
    await db.delete(university)
    await db.commit()


def _register_university_child_crud(path: str, model, create_schema, update_schema, out_schema, list_filter=None):
    """Wires up POST/GET/PATCH/DELETE for a university-scoped resource (programs, scholarships).
    `list_filter` is an optional callable returning an extra WHERE clause for the list endpoint only
    (a callable, not a clause, so date-dependent filters are evaluated per request, not at import)."""

    async def _get_item_or_404(university_id: UUID, item_id: UUID, db: AsyncSession):
        result = await db.execute(
            select(model).where(model.id == item_id, model.university_id == university_id)
        )
        item = result.scalar_one_or_none()
        if item is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
        return item

    @router.post(f"/{{university_id}}/{path}", response_model=out_schema, status_code=status.HTTP_201_CREATED, name=f"create_{path}")
    async def create_item(
        university_id: UUID,
        payload: create_schema,
        admin: User = Depends(require_admin),
        db: AsyncSession = Depends(get_db),
    ):
        await _get_university_or_404(university_id, db)
        item = model(university_id=university_id, **payload.model_dump())
        db.add(item)
        await db.commit()
        await db.refresh(item)
        return item

    @router.get(f"/{{university_id}}/{path}", response_model=list[out_schema], name=f"list_{path}")
    async def list_items(university_id: UUID, db: AsyncSession = Depends(get_db)):
        await _get_university_or_404(university_id, db)
        query = select(model).where(model.university_id == university_id)
        if list_filter is not None:
            query = query.where(list_filter())
        result = await db.execute(query)
        return result.scalars().all()

    @router.get(f"/{{university_id}}/{path}/{{item_id}}", response_model=out_schema, name=f"get_{path}")
    async def get_item(university_id: UUID, item_id: UUID, db: AsyncSession = Depends(get_db)):
        return await _get_item_or_404(university_id, item_id, db)

    @router.patch(f"/{{university_id}}/{path}/{{item_id}}", response_model=out_schema, name=f"update_{path}")
    async def update_item(
        university_id: UUID,
        item_id: UUID,
        payload: update_schema,
        admin: User = Depends(require_admin),
        db: AsyncSession = Depends(get_db),
    ):
        item = await _get_item_or_404(university_id, item_id, db)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(item, field, value)
        await db.commit()
        await db.refresh(item)
        return item

    @router.delete(f"/{{university_id}}/{path}/{{item_id}}", status_code=status.HTTP_204_NO_CONTENT, name=f"delete_{path}")
    async def delete_item(
        university_id: UUID,
        item_id: UUID,
        admin: User = Depends(require_admin),
        db: AsyncSession = Depends(get_db),
    ):
        item = await _get_item_or_404(university_id, item_id, db)
        await db.delete(item)
        await db.commit()


_register_university_child_crud("programs", Program, ProgramCreate, ProgramUpdate, ProgramOut)
_register_university_child_crud(
    "scholarships", Scholarship, ScholarshipCreate, ScholarshipUpdate, ScholarshipOut, list_filter=scholarship_open
)


@scholarships_router.get("", response_model=List[ScholarshipOut])
async def list_scholarships(
    university_id: Optional[UUID] = None,
    program_id: Optional[UUID] = None,
    db: AsyncSession = Depends(get_db),
):
    query = select(Scholarship).where(scholarship_open())
    if university_id:
        query = query.where(Scholarship.university_id == university_id)
    if program_id:
        query = query.where(Scholarship.program_id == program_id)
    result = await db.execute(query)
    return result.scalars().all()
