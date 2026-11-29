from datetime import datetime
from typing import Annotated, List, Literal, Optional

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Cell = Annotated[str, Field(max_length=200)]


class ChatHistoryItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    history: Optional[List[ChatHistoryItem]] = Field(default=None, max_length=10)
    conversation_id: Optional[UUID] = None


class ChatTable(BaseModel):
    headers: List[Cell] = Field(min_length=2, max_length=8)
    rows: List[List[Cell]] = Field(min_length=1, max_length=8)


class ChatReply(BaseModel):
    reply: str
    table: Optional[ChatTable] = None
    conversation_id: Optional[UUID] = None


class ChatConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    updated_at: datetime


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: Literal["user", "assistant"]
    content: str
    table: Optional[ChatTable] = None
    created_at: datetime


class ChatConversationDetail(ChatConversationOut):
    messages: List[ChatMessageOut]


class CareerPathOut(BaseModel):
    title: str = Field(min_length=1, max_length=60)
    description: str = Field(default="", max_length=120)
    match: int = Field(ge=0, le=100)


class CareerPathsOut(BaseModel):
    paths: List[CareerPathOut]
    basis: str = ""


class SkillQuizQuestion(BaseModel):
    section: str = Field(min_length=1, max_length=80)
    q: str = Field(min_length=1, max_length=500)
    options: List[str] = Field(min_length=4, max_length=4)
    correct: int = Field(ge=0, le=3)


class SkillQuizOut(BaseModel):
    questions: List[SkillQuizQuestion] = Field(min_length=15, max_length=15)
