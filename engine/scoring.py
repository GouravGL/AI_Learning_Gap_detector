"""Reproducible topic scoring and Wilson intervals."""
from dataclasses import dataclass
from functools import lru_cache
from numbers import Integral
import math
import tomllib

import numpy as np
from scipy.stats import norm
from pydantic import BaseModel, Field, model_validator

from database.store import ROOT

INSUFFICIENT = "Insufficient evidence"
GAP = "Significant learning gap"
REVISION = "Needs revision"
DEVELOPING = "Developing"
PROVISIONAL = "Provisionally mastered"
MASTERED = "Mastery verified"


class Policy(BaseModel):
    progression_items: int = Field(default=3, ge=3, le=10)
    minimum_items: int = Field(ge=3)
    recent_items: int = Field(ge=3)
    significant_below: float = Field(gt=0, lt=1)
    revision_below: float = Field(gt=0, lt=1)
    verification_ready: float = Field(gt=0, le=1)
    minimum_wrong_items: int = Field(ge=2)
    interval_level: float = Field(gt=0, lt=1)
    high_confidence: int = Field(ge=2, le=5)
    low_confidence: int = Field(ge=1, le=4)
    quick_seconds: float = Field(gt=0)
    repeated_misconception_items: int = Field(ge=2)
    verification_items: int = Field(ge=2)
    verification_pass: float = Field(gt=0.5, le=1)
    retention_items: int = Field(ge=2)
    retention_pass: float = Field(gt=0.5, le=1)
    retention_days: int = Field(ge=1)
    adaptive_items: int = Field(ge=3)
    diagnostic_items: int = Field(ge=3)
    strong_above: float = Field(default=0.85, gt=0, le=1)
    bkt_initial: float = Field(default=0.20, gt=0, lt=1)
    bkt_learn: float = Field(default=0.20, gt=0, lt=1)
    bkt_guess: float = Field(default=0.25, gt=0, lt=1)
    bkt_slip: float = Field(default=0.10, gt=0, lt=1)

    @model_validator(mode="after")
    def ordered_thresholds(self):
        if (not self.significant_below < self.revision_below <= self.verification_ready
                or self.strong_above <= self.revision_below
                or self.bkt_guess + self.bkt_slip >= 1
                or self.low_confidence >= self.high_confidence
                or self.recent_items < self.minimum_items
                or self.recent_items < self.minimum_wrong_items):
            raise ValueError("Invalid learning policy thresholds")
        return self


@lru_cache
def load_policy():
    with (ROOT / "config.toml").open("rb") as handle:
        return Policy.model_validate(tomllib.load(handle)["learning"])


@dataclass(frozen=True)
class Estimate:
    attempts: int
    count: int
    accuracy: float | None
    low: float | None
    high: float | None
    score: float | None
    status: str


def observed_classification(estimate, policy):
    if not estimate.count:
        return "Not assessed", False
    if estimate.status == INSUFFICIENT or estimate.count < policy.minimum_items:
        return INSUFFICIENT, False
    thresholds = (policy.significant_below, policy.revision_below, policy.strong_above)
    labels = ("Critical gap", "Needs improvement", "Developing mastery", "Strong performance")
    band = sum(estimate.accuracy >= boundary for boundary in thresholds)
    uncertain = any(estimate.low < boundary < estimate.high for boundary in thresholds)
    return labels[band], uncertain


@lru_cache(maxsize=16)
def _wilson_z(level):
    return float(norm.ppf((1 + level) / 2))


def wilson(success, count, level=0.95):
    if not isinstance(count, Integral) or not isinstance(success, Integral) or not 0 <= success <= count:
        raise ValueError("Successes and trials must be whole numbers with 0 <= successes <= trials.")
    if not 0 < level < 1:
        raise ValueError("Confidence level must lie between zero and one.")
    if not count:
        return None, None
    z = _wilson_z(level)
    p = success / count
    scale = 1 + z*z/count
    midpoint = (p + z*z/(2*count)) / scale
    half_width = (z / scale) * math.sqrt(p*(1-p)/count + z*z/(4*count*count))
    return max(0., midpoint - half_width), min(1., midpoint + half_width)


def score_topic(responses, policy=None, *, certified=False):
    policy = policy or load_policy()
    first = {}
    for row in responses:
        question = row["evidence_id"] if "evidence_id" in row.keys() else row["question"]
        first.setdefault(question, row)
    count = len(first)
    if not count:
        return Estimate(0, 0, None, None, None, None, INSUFFICIENT)
    successes = sum(row["correct"] for row in first.values())
    low, high = wilson(successes, count, policy.interval_level)
    recent = list(first.values())[-policy.recent_items:]
    # Confidence guides follow-up, never the grade or proficiency estimate.
    weights = [1 + 0.15*(row["difficulty"]-1) for row in recent]
    score = float(np.average([row["correct"] for row in recent], weights=weights))
    wrong = sum(not row["correct"] for row in recent)
    status = INSUFFICIENT
    independent_patterns = {row["family"] if "family" in row.keys() else row["question"] for row in first.values()}
    if count >= policy.minimum_items and len(independent_patterns) >= 3:
        if wrong >= policy.minimum_wrong_items and score < policy.significant_below:
            status = GAP
        elif wrong >= policy.minimum_wrong_items and score < policy.revision_below:
            status = REVISION
        else:
            status = MASTERED if certified else DEVELOPING
    return Estimate(len(responses), count, successes/count, low, high, score, status)
