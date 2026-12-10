"""Data contracts. The authenticated principal is supplied by the service, never the model."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

Intent = Literal["diagnose","mistake","example","practice","plan","concept","unknown"]
Level = Literal["auto","simple","detailed"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class Topic(Contract):
    concept: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")


class Turn(Topic):
    question: str = Field(min_length=1, max_length=600)
    local_ai: bool = True


class State(Topic):
    student: int = Field(gt=0)
    subject: str
    event: Literal["assessment","incorrect","retention","question"]
    intent: Intent
    level: Level = "auto"
    local_ai: bool = False
    assessment_history: list[int] = []
    practice_history: list[int] = []
    mastery: dict[str,str] = {}
    proficiency: float | None = Field(None, ge=0, le=1)
    uncertainty: tuple[float,float] | None = None
    misconceptions: list[str] = []
    prerequisite_weaknesses: list[str] = []
    learning_objectives: list[str] = []
    resources: list[str] = []
    pending_mastery: list[int] = []
    pending_retention: list[int] = []
    evidence: list[str] = []
    answer: str = ""
    action: Literal["review","practice","continue","verify","retention"] = "review"
    blocked: bool = False
    response_id: int | None = None


class SessionTool(Contract):
    session: int = Field(gt=0)


class Source(Contract):
    ref: str
    text: str


class Decision(Contract):
    summary: str = Field(min_length=1,max_length=1000)
    sources: list[str] = []
    fallback: bool = False
