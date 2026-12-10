"""Build and validate the C demonstration bank from authored item templates."""
from pathlib import Path
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from datasets.quality import Design
from datasets.content import FAMILIES, TAGS, TOPICS


class Option(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    text: str = Field(min_length=1, max_length=180)
    misconception: str | None = Field(default=None, min_length=1, max_length=180)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(pattern=r"^[a-z0-9-]{3,70}$")
    subject: str = Field(min_length=1)
    concept: str = Field(min_length=1)
    subtopic: str = Field(min_length=1, max_length=240)
    difficulty: int = Field(ge=1, le=3)
    family: str = Field(pattern=r"^[a-z0-9-]{3,70}$")
    kind: Literal["conceptual", "code output", "application"]
    pool: Literal["practice", "verification", "retention"]
    prompt: str = Field(min_length=1, max_length=2400)
    options: tuple[Option, Option, Option, Option]
    answer: int = Field(ge=0, le=3)
    explanation: str = Field(min_length=1, max_length=2400)
    prerequisites: tuple[str, ...]
    resources: tuple[str, ...] = Field(min_length=1)
    design: Design | None = None

    @field_validator("subject", "concept", "subtopic", "prompt", "explanation")
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError("Blank question metadata")
        return value.strip()

    @model_validator(mode="after")
    def valid_options(self):
        normalized = {option.text.strip().casefold() for option in self.options}
        if "" in normalized or len(normalized) != 4:
            raise ValueError("Options must be distinct and nonblank")
        for i, option in enumerate(self.options):
            if (i == self.answer) != (option.misconception is None):
                raise ValueError("Each distractor needs a misconception tag")
            if option.misconception is not None and not option.misconception.strip():
                raise ValueError("Blank misconception")
        if self.pool != "practice" and self.kind != "application":
            raise ValueError("Held-out questions must test application")
        return self


def validate_bank(questions, catalog=None, resource_concepts=None):
    if catalog is None:
        catalog = {key: ("C", set(parents)) for key, _, parents, _, _ in TOPICS}
    if resource_concepts is None:
        resource_concepts = {key: key for key in catalog}
    ids, prompts, families = set(), set(), {}
    for question in questions:
        subject, parents = catalog[question.concept]
        if question.subject != subject or set(question.prerequisites) != parents:
            raise ValueError(f"Invalid concept mapping for {question.id}")
        normalized = " ".join(question.prompt.casefold().split())
        if question.id in ids or normalized in prompts:
            raise ValueError(f"Duplicate question: {question.id}")
        scope = (question.concept, question.pool)
        if families.setdefault(question.family, scope) != scope:
            raise ValueError("Item family reused across pools or topics")
        if any(resource_concepts.get(resource) != question.concept for resource in question.resources):
            raise ValueError(f"Invalid resources for {question.id}")
        ids.add(question.id)
        prompts.add(normalized)
    return questions


def demo_bank():
    questions = []
    conceptual = {"Initialization", "Truth values", "Array length", "Dereference"}
    # Fixed, separated cases keep option values distinct and prompts reproducible.
    values = [(a, 3*a+2) for a in (3, 4, 5, 6, 7)]
    for concept, _, prerequisites, _, _ in TOPICS:
        for family_num, family in enumerate(FAMILIES[concept]):
            subtopic, difficulty, pool, prompt, answer, distractors, explanation = family
            for variant, (a, b) in enumerate(values):
                params = {"a": a, "b": b, "odd": 2*a+1}
                # These expressions are fixed application source, never read from imported data.
                options = [Option(text=str(eval(answer, {"__builtins__": {}}, params)))]
                options.extend(Option(text=str(eval(expr, {"__builtins__": {}}, params)), misconception=tag)
                               for expr, tag in zip(distractors, TAGS[concept][family_num], strict=True))
                shift = (family_num + variant) % 4
                options = options[-shift:] + options[:-shift] if shift else options
                family_id = f"{concept}-{family_num+1}"
                questions.append(Question(
                    id=f"{family_id}-{variant+1}", subject="C", concept=concept, subtopic=subtopic,
                    difficulty=difficulty, family=family_id, kind="application" if pool != "practice"
                    else "conceptual" if subtopic in conceptual else "code output",
                    pool=pool, prompt=prompt.format(**params), options=options, answer=shift,
                    explanation=explanation, prerequisites=prerequisites, resources=(concept,),
                ))
    return validate_bank(questions)


if __name__ == "__main__":
    path = Path(__file__).with_name("c_programming.json")
    path.write_text(json.dumps([q.model_dump() for q in demo_bank()], indent=2, ensure_ascii=False)+"\n",
                    encoding="utf-8")
    print(f"Generated {len(demo_bank())} demonstration questions.")
