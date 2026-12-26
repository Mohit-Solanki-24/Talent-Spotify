from typing import Literal

from pydantic import BaseModel, Field


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    question: str = Field(max_length=2000)
    history: list[Message] = []


class Source(BaseModel):
    filename: str
    page: int | None = None
    section: str | None = None
    snippet: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    standalone_question: str
