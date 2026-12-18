from typing import Literal

from pydantic import BaseModel, Field


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=3000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=8)
    page_path: str = Field(default="/", max_length=500)
    screen_context: str = Field(default="", max_length=12000)


class ChatResponse(BaseModel):
    answer: str
    model: str
