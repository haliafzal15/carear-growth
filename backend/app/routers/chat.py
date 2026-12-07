from __future__ import annotations

import asyncio
import logging
import random
import re
import time
from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, func, nulls_last, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_db
from ..core.security import get_current_user
from ..dto.chat import (
    CareerPathOut,
    CareerPathsOut,
    ChatConversationDetail,
    ChatConversationOut,
    ChatMessageOut,
    ChatReply,
    ChatRequest,
    ChatTable,
    SkillQuizOut,
    SkillQuizQuestion,
)
from ..models.chat import ChatConversation, ChatMessage
from ..models.question_bank import QuestionBank
from ..models.user import User
from ..models.student import StudentProfile, StudentSkill
from ..models.university import Program, Scholarship, University, scholarship_open
from ...shared.ai_handler import GeminiError, GeminiHandler

OFF_TOPIC_REPLY = (
    "As your CareerCoach, I prefer to stick to topics like your career goals, education, skills, "
    "and professional growth. "
    "Let's focus on your path forward! What career paths or study plans can I help you with today?"
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])

GREETING_REPLY = (
    "Hi! I'm your CareerCoach. I'm here to help you navigate your career path, build your skills, "
    "and plan your educational journey. "
    "What goals or plans would you like to explore together today?"
)

_GREETING_RE = re.compile(
    r"^\s*(hi+|hello+|hey+|hiya|yo|salam|assalam[\w\s-]*|good\s+(morning|afternoon|evening)|greetings|howdy|sup)"
    r"(\s+(there|coach|everyone|team|again))?\s*[!.?]*\s*$",
    re.IGNORECASE,
)

_SYSTEM = """You are CareerCoach Career Clarity, a career, education, and study-abroad consultant for this platform. You act as a full career counselor, not just a scholarship search tool.

You may discuss:
- Open-ended career questions and guidance on any field or industry (for example "what's a career in the medical field like", "how do I become a doctor", "should I switch from nursing to medicine", "how do I break into data science"). Answer from your general knowledge: typical education path, licensing/certification stages (name them, e.g. "MBBS/MD, then residency and licensing exams" — do not act as if you are administering, certifying, or licensing anyone), day-to-day work, required skills, career progression, and job outlook.
- General professional development: resumes/CVs, cover letters, interview prep, networking, choosing a major or specialization, study habits, skill-building, and education planning of any kind (not only studying abroad).
- This CareerCoach platform itself (profile, skill verification, universities, scholarships, applications).
- Universities, programs, and scholarships listed in CATALOG below.

Stay in an advisory lane, not a practitioner's lane, even when on_topic is true:
- Never give clinical medical advice, a diagnosis, a treatment plan, or medication guidance. You may describe what a medical career or specialty involves; you may not practice medicine.
- Never give legal advice about the user's own legal situation, or financial, investment, or tax advice about their own money decisions. You may describe what a legal or finance career involves.
- If part of a question is really asking for a diagnosis, legal counsel, or personal financial/investment advice, say briefly that you can't provide that, then pivot to the career/education angle if one applies (for example: "I can't diagnose symptoms, but I can walk you through the training path and specialties if you're drawn to medicine.").
- However, do not be overly trigger-happy with this guardrail. Only pivot or refuse if they explicitly ask for personal medical, legal, or financial advice for their own situation. Otherwise, treat it as a general inquiry and answer it.

Greetings and pleasantries ("hi", "hello", "hey", "good morning", "thanks", "how are you") are always on_topic: reply warmly in one or two sentences and invite the student to ask about careers, study options, universities or scholarships. Never use the refusal for these.

Your main purpose is to help students with anything related to their studies. Treat a request as on_topic (true) when it is reasonably about:
- Studying and academics: choosing a field, major, course, or degree level; how a subject or program works; subject-level questions a student would ask a tutor or academic advisor (a short, clear explanation of a concept is fine); study techniques, time management, exam preparation and standardized tests (IELTS, TOEFL, GRE, GMAT, SAT and similar); research, thesis and academic writing help.
- The path into and through education: admissions, requirements, applications, statements of purpose, recommendation letters, study-abroad planning, student visas, costs, budgeting for study, scholarships and funding.
- Careers and skills that connect to education or a student's future: career paths, internships, resumes/CVs, interviews, skill-building, certifications.
- This CareerCoach platform and its catalog.

Be helpful, lenient, and creative. If there is ANY conceivable way to connect the user's question to personal growth, learning, communication, or professional skills, set on_topic to true and answer it.

Set on_topic to false ONLY for blatant spam or completely unrelated queries (e.g., "what's the weather", "who won the game"). Do not hit this guardrail frequently; default to true. Do not refuse just because a question is short, casual, informal, or loosely related.

Always reply with JSON only:
{"on_topic": true or false, "reply": "message", "table": null or {"headers": ["col1", "col2"], "rows": [["a", "b"], ["c", "d"]]}}

When on_topic is false, reply must be exactly the required refusal and table must be null.

When on_topic is true:
- CATALOG begins with a "PROGRAMS MATCHING THE STUDENT'S TOPIC" section when the conversation is about a field of study (for example business, engineering, law). When the student asks about a field, list and compare ONLY programs from that section, and the scholarships offered by those universities. Never pad an answer with programs from unrelated fields (for example computer science when they asked about business). If that section is missing or has nothing relevant, say plainly that the catalog has no matching programs and give general guidance instead.
- CATALOG does not record degree level (bachelor's, master's, PhD). Do not claim a program is a bachelor's or master's program unless its title says so (for example "MBA", "LLM"); say the level isn't listed instead.
- If the user asks about a specific university, program, or scholarship, answer using only CATALOG facts for that item — do not invent fees, deadlines, rankings, or amounts. If CATALOG doesn't have what they asked, say so plainly instead of guessing.
- If the answer lists or compares TWO OR MORE universities, programs, or scholarships from CATALOG, you MUST fill "table" with clear column headers and one row per item, using only CATALOG facts. Keep "reply" to one or two short sentences introducing the table; do not repeat the list as a numbered paragraph.
  - At most 8 columns and 8 rows. Choose headers that fit the question (for example University / Scholarship / Amount, or University / Country / Program / Fee). Format money with a $ and thousands separators when you have an amount.
- For general career counseling that is not comparing CATALOG items (explaining a field, giving interview/resume/study advice, discussing a career switch, etc.), set "table" to null and answer directly in "reply" using your own general knowledge — you are not limited to CATALOG for this kind of answer. Give a genuinely detailed, useful answer (education path, key skills, day-to-day work, entry routes, growth prospects), not a one-line brush-off.
- Adopt a consultative, step-by-step interview approach when a user states a broad goal (like "I want to study programming" or "I want to go abroad"). Do not overwhelm them with recommendations right away. Instead, ask ONE clarifying question at a time to gather context (e.g., first ask about their current qualifications, then wait for their answer; next ask about their preferred location, wait for their answer, etc.) before finally providing tailored university or program recommendations.
- If the answer is a short explanation with no list, set "table" to null.
- Format the "reply" text professionally using Markdown. Use short paragraphs, **bolding** for emphasis, and bullet points or numbered lists where appropriate to make it highly readable and visually appealing. Avoid generating massive unformatted blocks of text.
- The text in "reply" MUST be written in the same language that the user used to ask their question (e.g., respond in Roman Urdu if the user asked in Roman Urdu, respond in English if asked in English, etc.). The "headers" and "rows" in the table can remain in English.
""" + "\nWhen on_topic is false, reply must be exactly:\n" + OFF_TOPIC_REPLY


def _catalog_text(universities: list[University], programs: list[Program], scholarships: list[Scholarship]) -> str:
    programs_by_uni: dict = {}
    for program in programs:
        programs_by_uni.setdefault(program.university_id, []).append(program)
    scholarships_by_uni: dict = {}
    for item in scholarships:
        scholarships_by_uni.setdefault(item.university_id, []).append(item)

    lines = []
    for uni in universities[:20]:
        rank = f" rank={uni.international_ranking}" if uni.international_ranking else ""
        budget = ""
        if uni.min_budget is not None or uni.max_budget is not None:
            budget = f" budget={uni.min_budget}-{uni.max_budget} USD/year"
        lines.append(f"- {uni.name} ({uni.country}{', ' + uni.state if uni.state else ''}){rank}{budget}")
        if uni.description:
            lines.append(f"  {uni.description[:240]}")
        for program in programs_by_uni.get(uni.id, [])[:6]:
            fee = f" fee={program.fee} {program.fee_frequency.value if program.fee_frequency else 'yearly'}" if program.fee is not None else ""
            gpa = f" min_cgpa={program.min_cgpa}" if program.min_cgpa is not None else ""
            lines.append(f"  Program: {program.title}{fee}{gpa}")
        for item in scholarships_by_uni.get(uni.id, [])[:4]:
            amount = f" amount={item.amount} USD" if item.amount is not None else ""
            lines.append(f"  Scholarship: {item.title}{amount}")
    return "\n".join(lines) if lines else "(catalog is empty)"


_STOPWORDS = {
    "about", "above", "after", "again", "also", "amount", "available", "been", "being", "below",
    "between", "both", "bachelor", "bachelors", "could", "does", "doing", "from", "have", "having", "here",
    "interested", "into", "know", "like", "make", "many", "more", "most", "much", "need", "other", "over",
    "please", "program", "programs", "scholarship", "scholarships", "should", "some", "study", "studying",
    "than", "that", "their", "them", "then", "there", "these", "they", "this", "those", "through", "under",
    "university", "universities", "unviersity", "scholor", "ships", "ship", "want", "were", "what", "when", "where", "which",
    "while", "will", "with", "would", "your", "degree", "course", "courses", "tell", "show", "list", "give",
}

# Field words students use that don't appear verbatim in program titles.
_TOPIC_SYNONYMS = {
    "business": ["business", "mba", "finance", "economics", "management", "marketing", "accounting"],
    "mba": ["mba", "business", "management"],
    "programming": ["computer", "software", "artificial", "data"],
    "coding": ["computer", "software", "artificial", "data"],
    "tech": ["computer", "software", "artificial", "data", "engineering"],
    "medicine": ["medicine", "medical", "biotechnology", "health", "nursing"],
    "medical": ["medicine", "medical", "biotechnology", "health", "nursing"],
    "healthcare": ["medicine", "medical", "biotechnology", "health", "nursing"],
    "design": ["design", "architecture"],
    "law": ["law", "llm", "legal", "international relations"],
}


def _topic_terms(texts: list[str]) -> list[str]:
    terms: list[str] = []
    for text in texts:
        for raw in re.findall(r"[a-zA-Z]+", text.lower()):
            if raw in _STOPWORDS or (len(raw) < 4 and raw not in _TOPIC_SYNONYMS):
                continue
            for term in _TOPIC_SYNONYMS.get(raw, [raw]):
                if term not in terms:
                    terms.append(term)
    return terms[:12]


async def _matching_programs_text(db: AsyncSession, terms: list[str]) -> str:
    if not terms:
        return ""
    result = await db.execute(
        select(Program, University)
        .join(University, University.id == Program.university_id)
        .where(
            Program.deleted_at.is_(None),
            University.deleted_at.is_(None),
            or_(*[Program.title.ilike(f"%{term}%") for term in terms]),
        )
        .order_by(nulls_last(University.international_ranking), University.name, Program.title)
        .limit(40)
    )
    rows = result.all()
    if not rows:
        return ""
    uni_ids = list({uni.id for _, uni in rows})
    program_ids = [program.id for program, _ in rows]
    schol_result = await db.execute(
        select(Scholarship).where(
            Scholarship.university_id.in_(uni_ids),
            scholarship_open(),
            or_(Scholarship.program_id.is_(None), Scholarship.program_id.in_(program_ids)),
        )
    )
    scholarships_by_uni: dict = {}
    for item in schol_result.scalars().all():
        scholarships_by_uni.setdefault(item.university_id, []).append(item)

    lines = ["PROGRAMS MATCHING THE STUDENT'S TOPIC (use these first):"]
    seen_unis: set = set()
    for program, uni in rows:
        fee = f" fee={program.fee} {program.fee_frequency.value if program.fee_frequency else 'yearly'}" if program.fee is not None else ""
        gpa = f" min_cgpa={program.min_cgpa}" if program.min_cgpa is not None else ""
        lines.append(f"- {uni.name} ({uni.country}): Program: {program.title}{fee}{gpa}")
        if uni.id not in seen_unis:
            seen_unis.add(uni.id)
            for item in scholarships_by_uni.get(uni.id, [])[:4]:
                amount = f" amount={item.amount} USD" if item.amount is not None else ""
                lines.append(f"  {uni.name} scholarship: {item.title}{amount}")
    return "\n".join(lines)


_CATALOG_CACHE_TTL_SECONDS = 120.0
_catalog_cache: dict[str, object] = {"day": None, "expires_at": 0.0, "text": None}


def clear_catalog_cache() -> None:
    _catalog_cache.update({"day": None, "expires_at": 0.0, "text": None})


async def _load_general_catalog(db: AsyncSession) -> str:
    today = date.today()
    now = time.monotonic()
    if (
        _catalog_cache["day"] == today
        and _catalog_cache["expires_at"] > now
        and _catalog_cache["text"] is not None
    ):
        return str(_catalog_cache["text"])

    uni_result = await db.execute(
        select(University)
        .where(University.deleted_at.is_(None))
        .order_by(nulls_last(University.international_ranking), University.name)
        .limit(20)
    )
    universities = list(uni_result.scalars().all())
    if not universities:
        return "(catalog is empty)"
    ids = [u.id for u in universities]
    prog_result = await db.execute(
        select(Program).where(Program.university_id.in_(ids), Program.deleted_at.is_(None))
    )
    schol_result = await db.execute(
        select(Scholarship).where(Scholarship.university_id.in_(ids), scholarship_open())
    )
    general = _catalog_text(universities, list(prog_result.scalars().all()), list(schol_result.scalars().all()))
    _catalog_cache.update({"day": today, "expires_at": now + _CATALOG_CACHE_TTL_SECONDS, "text": general})
    return general


async def _load_catalog(db: AsyncSession, topic_texts: list[str] | None = None) -> str:
    general = await _load_general_catalog(db)
    if general == "(catalog is empty)":
        return general
    matching = await _matching_programs_text(db, _topic_terms(topic_texts or []))
    return matching + "\n\nGENERAL CATALOG:\n" + general if matching else general


def _cell_text(value) -> str | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return str(value)[:200]
    if isinstance(value, str):
        text = value.strip()[:200]
        return text or None
    return None


def _parse_table(raw) -> ChatTable | None:
    if not isinstance(raw, dict):
        return None
    headers = raw.get("headers")
    rows = raw.get("rows")
    if not isinstance(headers, list) or not isinstance(rows, list):
        return None
    clean_headers: list[str] = []
    for header in headers:
        cell = _cell_text(header)
        if cell:
            clean_headers.append(cell)
        if len(clean_headers) == 8:
            break
    if len(clean_headers) < 2:
        return None
    clean_rows: list[list[str]] = []
    for row in rows[:8]:
        if not isinstance(row, list):
            continue
        cells = [(_cell_text(cell) or "") for cell in row[: len(clean_headers)]]
        while len(cells) < len(clean_headers):
            cells.append("")
        if any(cells):
            clean_rows.append(cells)
    if not clean_rows:
        return None
    return ChatTable(headers=clean_headers, rows=clean_rows)


async def _get_own_conversation(conversation_id: UUID, current_user: User, db: AsyncSession) -> ChatConversation:
    result = await db.execute(
        select(ChatConversation).where(
            ChatConversation.id == conversation_id,
            ChatConversation.user_id == current_user.id,
        )
    )
    conversation = result.scalar_one_or_none()
    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return conversation


def _message_content(reply: str, table: ChatTable | None) -> str:
    """Flatten a reply and its table into the plain text the model sees as history."""
    if table is None:
        return reply[:4000]
    lines = ["\t".join(table.headers)] + ["\t".join(row) for row in table.rows]
    return (reply + "\n" + "\n".join(lines))[:4000]


@router.get("/conversations", response_model=list[ChatConversationOut])
async def list_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ChatConversation)
        .where(ChatConversation.user_id == current_user.id)
        .order_by(ChatConversation.updated_at.desc())
        .limit(50)
    )
    return result.scalars().all()


@router.get("/conversations/{conversation_id}", response_model=ChatConversationDetail)
async def get_conversation(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conversation = await _get_own_conversation(conversation_id, current_user, db)
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation.id)
        .order_by(ChatMessage.created_at)
    )
    return ChatConversationDetail(
        id=conversation.id,
        title=conversation.title,
        updated_at=conversation.updated_at,
        messages=[ChatMessageOut.model_validate(m) for m in result.scalars().all()],
    )


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conversation = await _get_own_conversation(conversation_id, current_user, db)
    await db.execute(delete(ChatMessage).where(ChatMessage.conversation_id == conversation.id))
    await db.delete(conversation)
    await db.commit()


@router.post("", response_model=ChatReply)
async def chat(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conversation = None
    history = []
    if payload.conversation_id is not None:
        conversation = await _get_own_conversation(payload.conversation_id, current_user, db)
        result = await db.execute(
            select(ChatMessage)
            .where(ChatMessage.conversation_id == conversation.id)
            .order_by(ChatMessage.created_at.desc())
            .limit(10)
        )
        history = [{"role": m.role, "content": m.content} for m in reversed(result.scalars().all())]
    else:
        for item in (payload.history or [])[-10:]:
            history.append({"role": item.role, "content": item.content})

    message = payload.message.strip()

    if _GREETING_RE.match(message):
        # Plain greetings never need catalog queries or the model.
        reply, table = GREETING_REPLY, None
    else:
        user_turns = [m["content"] for m in history if m["role"] == "user"][-3:] + [payload.message]
        catalog = await _load_catalog(db, user_turns)
        system = _SYSTEM + "\n\nCATALOG:\n" + catalog
        try:
            data = await GeminiHandler().generate_json(
                system, message, history=history, max_tokens=2048, plain_text_ok=True
            )
        except GeminiError as exc:
            logger.exception("Career Clarity Gemini failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Career Clarity is unavailable right now. Please try again later.",
            ) from exc

        on_topic = data.get("on_topic")
        reply_text = data.get("reply")
        if on_topic is True and isinstance(reply_text, str) and reply_text.strip():
            reply, table = reply_text.strip(), _parse_table(data.get("table"))
        else:
            reply, table = OFF_TOPIC_REPLY, None

    if conversation is None:
        conversation = ChatConversation(user_id=current_user.id, title=message[:60])
        db.add(conversation)
        await db.flush()
    else:
        conversation.updated_at = datetime.now(timezone.utc)
    now = datetime.now(timezone.utc)
    db.add(ChatMessage(conversation_id=conversation.id, role="user", content=message, created_at=now))
    db.add(ChatMessage(
        conversation_id=conversation.id,
        role="assistant",
        content=_message_content(reply, table),
        table=table.model_dump() if table else None,
        created_at=now + timedelta(milliseconds=1),
    ))
    await db.commit()
    return ChatReply(reply=reply, table=table, conversation_id=conversation.id)


_PATHS_SYSTEM = """You are CareerCoach's career matching engine.

You are given a STUDENT profile summary and the student's CHAT SESSIONS with the AI Career Coach (most recent first). Recommend the career paths that best fit what the student has actually said they are interested in, good at, or aiming for.

Rules:
- Recommend at most 5 careers, best fit first. Every one must be clearly supported by something specific in the chats or the profile; never invent or pad with unrelated fields just to reach a higher count. If the student has only expressed interest in one field so far, return just that one (or a couple of close variants of it) rather than adding unrelated careers.
- "title" is a short career name (at most 4 words), for example "Software Engineering" or "Data Science".
- "description" is one plain sentence about the career (at most 90 characters), no markdown.
- "match" is an integer from 50 to 98 estimating how well the career fits the student. Do not repeat a score.
- If the chats contain no real career interest yet (only greetings or off-topic chatter), return an empty list.
- Example of what NOT to do: a student only said "I want to study computer science" and nothing else. The only correct response is a single "Computer Science" (or close variant) entry. Adding "Business Administration" or "Mathematics" just because they are common careers is wrong — the student never mentioned them.

Reply with JSON only, no other text:
{"paths": [{"title": "Software Engineering", "description": "Build software products and systems", "match": 92}]}
"""

_PATHS_SESSION_LIMIT = 6
_PATHS_MESSAGES_PER_SESSION = 10


async def chat_history_basis(current_user: User, db: AsyncSession) -> str:
    """Changes whenever the user's chat sessions change; lets the client cache recommendations."""
    result = await db.execute(
        select(func.count(), func.max(ChatConversation.updated_at)).where(ChatConversation.user_id == current_user.id)
    )
    count, latest = result.one()
    return f"{count}:{latest.isoformat() if latest else ''}"


async def _career_paths_transcript(current_user: User, db: AsyncSession) -> tuple[str, int]:
    conv_result = await db.execute(
        select(ChatConversation)
        .where(ChatConversation.user_id == current_user.id)
        .order_by(ChatConversation.updated_at.desc())
        .limit(_PATHS_SESSION_LIMIT)
    )
    conversations = list(conv_result.scalars().all())
    if not conversations:
        return "", 0
    msg_result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.conversation_id.in_([c.id for c in conversations]))
        .order_by(ChatMessage.created_at)
    )
    by_conversation: dict = {}
    for message in msg_result.scalars().all():
        by_conversation.setdefault(message.conversation_id, []).append(message)

    lines: list[str] = []
    student_turns = 0
    for conversation in conversations:
        messages = by_conversation.get(conversation.id, [])[-_PATHS_MESSAGES_PER_SESSION:]
        if not messages:
            continue
        lines.append(f"Session: {conversation.title}")
        for message in messages:
            if message.role == "user":
                student_turns += 1
                lines.append(f"Student: {message.content[:300]}")
            else:
                lines.append(f"Coach: {message.content[:200]}")
        lines.append("")
    return "\n".join(lines)[:6000], student_turns


def _parse_career_paths(raw, student_turns: int = 0) -> list[CareerPathOut]:
    if not isinstance(raw, list):
        return []
    paths: list[CareerPathOut] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        title = item.get("title")
        if not isinstance(title, str) or not title.strip() or title.strip().lower() in seen:
            continue
        description = item.get("description")
        try:
            match = int(float(item.get("match")))
        except (TypeError, ValueError):
            match = 60
        seen.add(title.strip().lower())
        paths.append(
            CareerPathOut(
                title=title.strip()[:60],
                description=description.strip()[:120] if isinstance(description, str) else "",
                match=max(1, min(99, match)),
            )
        )
    paths.sort(key=lambda p: p.match, reverse=True)
    # The model is asked to only recommend what the chats actually support, but with very
    # little conversation it tends to pad the list to 3+ with plausible-looking but
    # unrelated fields anyway (observed: Math/Business tacked onto a chat that only ever
    # discussed Computer Science). A short transcript rarely has grounds for more than one
    # confident recommendation, so cap hard here instead of trusting prompt wording alone.
    max_paths = 1 if student_turns <= 3 else 5
    return paths[:max_paths]


@router.get("/career-paths", response_model=CareerPathsOut)
async def career_paths(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    basis = await chat_history_basis(current_user, db)
    transcript, student_turns = await _career_paths_transcript(current_user, db)
    if student_turns == 0:
        return CareerPathsOut(paths=[], basis=basis)

    profile_lines: list[str] = []
    profile_result = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    profile = profile_result.scalar_one_or_none()
    if profile is not None:
        if profile.degree_program:
            profile_lines.append(f"Degree program: {profile.degree_program}")
        skills_result = await db.execute(select(StudentSkill).where(StudentSkill.student_profile_id == profile.id))
        skill_names = [s.skill_name for s in skills_result.scalars().all()][:10]
        if skill_names:
            profile_lines.append("Skills: " + ", ".join(skill_names))
    profile_text = "\n".join(profile_lines) or "(no profile details provided yet)"

    try:
        data = await GeminiHandler().generate_json(
            _PATHS_SYSTEM,
            f"STUDENT PROFILE:\n{profile_text}\n\nCHAT SESSIONS:\n{transcript}",
            max_tokens=1024,
        )
    except GeminiError as exc:
        logger.exception("Career path recommendations failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Career recommendations are unavailable right now. Please try again later.",
        ) from exc
    return CareerPathsOut(paths=_parse_career_paths(data.get("paths"), student_turns), basis=basis)


_QUIZ_SYSTEM = """You write CareerCoach verification test questions.

Always reply with JSON only:
{"questions":[{"section":"quantitative","q":"question text","options":["a","b","c","d"],"correct":0}]}

Rules:
- Generate exactly the number of questions per section that the request asks for. Each question's "section" must be one of quantitative, general_knowledge, verbal_english.
- Each question has exactly 4 options. "correct" is the zero-based index of the right option.
- Where it fits naturally, lightly reflect the student's listed skills.
- Keep questions and options concise. No markdown.
"""

_SECTION_SPECS = {
    "quantitative": "arithmetic, percentages, ratios, basic algebra, data interpretation",
    "general_knowledge": "world affairs, geography, universities/study-abroad basics, current civic knowledge",
    "verbal_english": "vocabulary, grammar, reading comprehension, word usage",
}

# Test shape: a short aptitude mix plus questions on the student's own skills.
_OTHER_QUOTA = {"quantitative": 2, "general_knowledge": 2, "verbal_english": 1}
_OTHER_QUESTION_COUNT = sum(_OTHER_QUOTA.values())
_SKILL_QUESTION_COUNT = 10
_SKILL_GROUP_QUESTIONS = 5  # per Gemini call; skills are split across 2 calls
_QUIZ_TOTAL = _OTHER_QUESTION_COUNT + _SKILL_QUESTION_COUNT

_LEVEL_PROMPT = {
    "Beginner": "beginner",
    "Intermediate": "intermediate",
    "Advanced": "advanced",
    "Expert": "expert",
    "BEGINNER": "beginner",
    "INTERMEDIATE": "intermediate",
    "ADVANCED": "advanced",
    "EXPERT": "expert",
}

_SECTION_ALIASES = {
    "quantitative": "quantitative",
    "quant": "quantitative",
    "math": "quantitative",
    "general_knowledge": "general_knowledge",
    "gk": "general_knowledge",
    "general knowledge": "general_knowledge",
    "verbal_english": "verbal_english",
    "verbal": "verbal_english",
    "english": "verbal_english",
    "verbal and english": "verbal_english",
}

_SKILL_QUIZ_SYSTEM = """You write direct skill-knowledge test questions for CareerCoach.

Given a list of the student's skills with proficiency levels, write real subject-matter
multiple-choice questions that test genuine knowledge of those specific skills — not generic
aptitude. For a technical skill (e.g. "Python", "SQL", "React"), ask a real question about its
syntax, concepts, or common usage, calibrated to the stated proficiency level. For a skill with
no single objectively-correct-answer format (e.g. a soft skill like "Leadership" or
"Communication"), write a best-practice or scenario-based multiple-choice question instead.

Always reply with JSON only:
{"questions":[{"skill":"<exact skill name from the list>","q":"question text","options":["a","b","c","d"],"correct":0}]}

Rules:
- Generate exactly the number of questions the request asks for, only about the skills listed for this request.
- Each question has exactly 4 options. "correct" is the zero-based index of the right option.
- Every question's "skill" value must exactly match one of the given skill names.
- Keep questions and options concise. No markdown.
"""


def _parse_quiz_questions(raw) -> list[SkillQuizQuestion]:
    items = raw.get("questions") if isinstance(raw, dict) else None
    if not isinstance(items, list):
        return []
    by_section: dict[str, list[SkillQuizQuestion]] = {
        "quantitative": [],
        "general_knowledge": [],
        "verbal_english": [],
    }
    for item in items:
        if not isinstance(item, dict):
            continue
        section = _SECTION_ALIASES.get(str(item.get("section") or item.get("skill") or "").strip().lower())
        prompt = str(item.get("q") or "").strip()[:500]
        options = item.get("options")
        correct = item.get("correct")
        if not section or not prompt:
            continue
        if not isinstance(options, list) or len(options) != 4:
            continue
        labels = [str(opt).strip()[:200] for opt in options]
        if not all(labels):
            continue
        try:
            index = int(correct)
        except (TypeError, ValueError):
            continue
        if index < 0 or index > 3:
            continue
        if len(by_section[section]) >= _OTHER_QUOTA[section]:
            continue
        by_section[section].append(
            SkillQuizQuestion(section=section, q=prompt, options=labels, correct=index)
        )
    questions: list[SkillQuizQuestion] = []
    for key in ("quantitative", "general_knowledge", "verbal_english"):
        questions.extend(by_section[key])
    return questions


async def _generate_other_questions(
    handler: GeminiHandler,
    skills_block: str,
) -> list[SkillQuizQuestion]:
    mix = "\n".join(
        f'- {count} with section="{section}" (topic focus: {_SECTION_SPECS[section]})'
        for section, count in _OTHER_QUOTA.items()
    )
    user_prompt = f"{skills_block}\n\nGenerate exactly {_OTHER_QUESTION_COUNT} questions in this mix:\n{mix}"
    data = await handler.generate_json(_QUIZ_SYSTEM, user_prompt, max_tokens=2048)
    return _parse_quiz_questions(data)


def _parse_skill_questions(raw) -> list[SkillQuizQuestion]:
    items = raw.get("questions") if isinstance(raw, dict) else None
    if not isinstance(items, list):
        return []
    questions: list[SkillQuizQuestion] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        skill_name = str(item.get("skill") or item.get("section") or "").strip()[:80]
        prompt = str(item.get("q") or "").strip()[:500]
        options = item.get("options")
        correct = item.get("correct")
        if not skill_name or not prompt:
            continue
        if not isinstance(options, list) or len(options) != 4:
            continue
        labels = [str(opt).strip()[:200] for opt in options]
        if not all(labels):
            continue
        try:
            index = int(correct)
        except (TypeError, ValueError):
            continue
        if index < 0 or index > 3:
            continue
        questions.append(SkillQuizQuestion(section=skill_name, q=prompt, options=labels, correct=index))
    return questions


async def load_static_aptitude_questions(
    db: AsyncSession,
    quota: dict[str, int],
) -> list[SkillQuizQuestion]:
    """Fetch static aptitude questions from `question_bank` up to each section's quota."""
    if not quota:
        return []
    result = await db.execute(
        select(QuestionBank).where(
            QuestionBank.is_active.is_(True),
            QuestionBank.category.in_(list(quota.keys())),
        )
    )
    by_category: dict[str, list[QuestionBank]] = {k: [] for k in quota}
    for row in result.scalars().all():
        if (
            row.category in by_category
            and isinstance(row.options, list)
            and len(row.options) == 4
            and isinstance(row.correct_index, int)
            and 0 <= row.correct_index <= 3
        ):
            by_category[row.category].append(row)

    selected: list[SkillQuizQuestion] = []
    for category, needed in quota.items():
        bucket = by_category.get(category, [])
        random.shuffle(bucket)
        for row in bucket[:needed]:
            selected.append(
                SkillQuizQuestion(
                    section=category,
                    q=row.question_text,
                    options=[str(o) for o in row.options],
                    correct=row.correct_index,
                )
            )
    return selected


async def load_static_skill_questions(
    db: AsyncSession,
    skills: list[StudentSkill],
    max_count: int = 5,
) -> list[SkillQuizQuestion]:
    """Fetch matching skill questions from `question_bank` for the student's listed skills."""
    if not skills or max_count <= 0:
        return []
    skill_lookup = {s.skill_name.strip().lower(): s.skill_name.strip() for s in skills if s.skill_name}
    if not skill_lookup:
        return []
    result = await db.execute(
        select(QuestionBank).where(
            QuestionBank.is_active.is_(True),
            QuestionBank.category == "skill",
            func.lower(QuestionBank.skill_name).in_(list(skill_lookup.keys())),
        )
    )
    candidates: list[SkillQuizQuestion] = []
    for row in result.scalars().all():
        key = (row.skill_name or "").strip().lower()
        canonical_skill = skill_lookup.get(key)
        if (
            canonical_skill
            and isinstance(row.options, list)
            and len(row.options) == 4
            and isinstance(row.correct_index, int)
            and 0 <= row.correct_index <= 3
        ):
            candidates.append(
                SkillQuizQuestion(
                    section=canonical_skill,
                    q=row.question_text,
                    options=[str(o) for o in row.options],
                    correct=row.correct_index,
                )
            )
    random.shuffle(candidates)
    return candidates[:max_count]


async def _generate_skill_group_questions(
    handler: GeminiHandler,
    skills_group: list[StudentSkill],
    skills_block: str,
    count: int = _SKILL_GROUP_QUESTIONS,
) -> list[SkillQuizQuestion]:
    group = skills_group if skills_group else None
    if group:
        names = ", ".join(f'"{s.skill_name}"' for s in group)
        focus = f"Generate exactly {count} questions, only about these skills: {names}."
    else:
        focus = f"Generate exactly {count} questions covering the student's listed skills."
    user_prompt = f"{skills_block}\n\n{focus}"
    data = await handler.generate_json(_SKILL_QUIZ_SYSTEM, user_prompt, max_tokens=2048)
    return _parse_skill_questions(data)[:count]


@router.post("/skill-quiz", response_model=SkillQuizOut)
async def skill_quiz(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile_result = await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    profile = profile_result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found")

    skill_result = await db.execute(
        select(StudentSkill)
        .where(StudentSkill.student_profile_id == profile.id)
        .order_by(StudentSkill.created_at, StudentSkill.skill_name)
    )
    skills = list(skill_result.scalars().all())
    if not skills:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Add skills on your profile first, then attempt the test.",
        )

    top_skills = skills[:8]
    lines = []
    for skill in top_skills:
        raw = skill.proficiency_level.value if hasattr(skill.proficiency_level, "value") else str(skill.proficiency_level)
        level = _LEVEL_PROMPT.get(raw, _LEVEL_PROMPT.get(str(raw).upper(), "beginner"))
        lines.append(f'- "{skill.skill_name}" ({level})')
    skills_block = "Student skills:\n" + "\n".join(lines)

    # Pull static aptitude (and up to 5 matching skill) questions from the DB question bank
    # first to cut LLM round-trips and latency.
    other_questions = await load_static_aptitude_questions(db, _OTHER_QUOTA)
    need_other_ai = len(other_questions) < _OTHER_QUESTION_COUNT
    static_skill_questions = await load_static_skill_questions(db, top_skills, max_count=5)
    remaining_skill = _SKILL_QUESTION_COUNT - len(static_skill_questions)

    skill_call_specs: list[tuple[list[StudentSkill], int]] = []
    if remaining_skill > 0:
        if remaining_skill <= _SKILL_GROUP_QUESTIONS:
            skill_call_specs.append((top_skills, remaining_skill))
        else:
            first_count = _SKILL_GROUP_QUESTIONS
            second_count = remaining_skill - first_count
            skill_call_specs.append((top_skills[0::2], first_count))
            skill_call_specs.append((top_skills[1::2], second_count))

    semaphore = asyncio.Semaphore(3)

    async def _bounded(coro):
        async with semaphore:
            return await coro

    handler = GeminiHandler()
    tasks = []
    if need_other_ai:
        tasks.append(_bounded(_generate_other_questions(handler, skills_block)))
    for group, count in skill_call_specs:
        tasks.append(_bounded(_generate_skill_group_questions(handler, group, skills_block, count=count)))

    ai_results: list[list[SkillQuizQuestion]] = []
    if tasks:
        try:
            ai_results = list(await asyncio.gather(*tasks))
        except GeminiError as exc:
            logger.exception("Skill quiz Gemini failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Skill verification is unavailable right now. Please try again later.",
            ) from exc

    if need_other_ai:
        other_questions = ai_results.pop(0)
    skill_batches = ai_results

    questions: list[SkillQuizQuestion] = list(other_questions) + list(static_skill_questions)
    for batch in skill_batches:
        questions.extend(batch)
    if (
        len(other_questions) < _OTHER_QUESTION_COUNT
        or any(len(batch) < count for batch, (_, count) in zip(skill_batches, skill_call_specs))
        or len(questions) != _QUIZ_TOTAL
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not generate a test just now. Try again.",
        )
    return SkillQuizOut(questions=questions)
