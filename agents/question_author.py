"""Author a bounded subject-data query with a local or explicitly enabled hosted model."""

import os
from pydantic import BaseModel, ConfigDict, Field

from ai import providers
from datasets.authored_problem import Program, AGGREGATES
from datasets.reasoning_domains import DOMAINS
from engine.question_diversity import diverse


class Point(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    n: int = Field(ge=1, le=12)
    k: int = Field(ge=1, le=6)


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    fields: str
    direction: int = Field(ge=0, le=1)
    aggregate: int = Field(ge=0, le=3)
    pivot: int = Field(ge=0, le=3)
    cases: list[Point] = Field(min_length=4, max_length=4)


def enabled():
    provider = os.getenv(
        "LEARNING_GAP_AI_PROVIDER",
        "offline" if os.getenv("LEARNING_GAP_ENV") == "production" else "ollama",
    )
    return provider == "ollama" or (
        provider == "hosted" and os.getenv("LEARNING_GAP_QUESTION_HOSTED") == "1"
    )


def author(prefs, options, history, *, gaps=(), previous=(), encountered=()):
    provider = os.getenv(
        "LEARNING_GAP_AI_PROVIDER",
        "offline" if os.getenv("LEARNING_GAP_ENV") == "production" else "ollama",
    )
    if not enabled():
        return None
    topic = prefs.topics[0]
    if topic not in DOMAINS or prefs.mode in {
        "Diagnostic Assessment",
        "Mastery Challenge",
    }:
        return None
    level = {
        "Easy": 1,
        "Medium": 2,
        "Hard": 3,
        "Mixed": next((i + 1 for i, w in enumerate(prefs.mix) if w), 1),
    }[prefs.difficulty]
    rows = [r for r in history if r["concept"] == topic]
    data = dict(
        subject=prefs.subject,
        concept=topic,
        difficulty=level,
        objective=prefs.objective or "Apply the concept in a fresh problem",
        setup=DOMAINS[topic].setup,
        skills=[r.name for r in DOMAINS[topic].rules],
        aggregates=list(AGGREGATES),
        previous_patterns=list(
            dict.fromkeys([r["family"] for r in rows] + list(previous))
        )[-24:],
        recent_questions=[
            {
                "objective": r["subtopic"],
                "pattern": r["family"],
                "excerpt": r.get("prompt", "")[:240],
            }
            for r in rows[-4:]
        ],
        misses=[r["subtopic"] for r in rows[-12:] if not r["correct"]],
        correct=sum(r["correct"] for r in rows),
        attempts=len(rows),
        skill_gaps=list(gaps)[:4],
    )
    schema = Draft.model_json_schema()
    schema["properties"]["fields"]["enum"] = [
        f"{a}/{b}" for a in range(5) for b in range(5) if a != b
    ]
    data["available_objectives"] = list(
        dict.fromkeys(
            o["objective"]
            for o in options
            if o["difficulty"] == level and o["concept"] == topic
        )
    )[:12]
    instruction = (
        "Write a new question as an executable measurement query over FOUR original scenarios. Invent four distinct records {n,k} with n from 1 to 12 and k from 1 to 6. "
        "Specify fields as output index/filter index, e.g. 2/0. Select the aggregation by index and direction (0 at most, 1 at least), and a pivot 0..3. "
        "Easy classifies supplied output readings against a reference. Medium aggregates selected observations. Hard compares aggregate outcomes under complementary eligibility policies. "
        "Vary inputs meaningfully; filtering must retain two or three records with distinct results. Consider the student's previous patterns and mistakes. Only return the query; a separate engine proves its answer."
    )
    for _ in range(2):
        try:
            draft = Draft.model_validate_json(
                providers.draft_json(
                    instruction,
                    data,
                    schema,
                    os.getenv("LEARNING_GAP_OLLAMA_MODEL", "llama3"),
                )
            )
            output, gate = map(int, draft.fields.split("/"))
            spec = Program(
                topic,
                level,
                output,
                gate,
                draft.direction,
                draft.aggregate,
                draft.pivot,
                tuple((p.n, p.k) for p in draft.cases),
            )
            item = spec.descriptor(
                ("Ollama" if provider == "ollama" else "Hosted model")
                + " · verified composition"
            )
            if (
                not diverse([item], encountered)
                or spec.family in data["previous_patterns"]
                or (prefs.objective and item["objective"] != prefs.objective)
            ):
                raise ValueError(
                    "Choose a new reasoning operation within the requested objective"
                )
            return item
        except (OSError, TimeoutError):
            return None
        except (ValueError, TypeError, KeyError, IndexError) as error:
            data["revision"] = "Use a different composition. " + str(error)[:160]
    return None
