"""Structural checks for teacher-reviewed drafts. No submitted code is evaluated."""

import re
from decimal import Decimal, InvalidOperation
from functools import reduce
from operator import add, sub, mul, truediv
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

Bloom = Literal["Remember", "Understand", "Apply", "Analyze", "Evaluate", "Create"]
ItemType = Literal[
    "Conceptual understanding",
    "Practical application",
    "Code output prediction",
    "Error identification",
    "Code debugging",
    "Numerical problem solving",
    "Scenario-based reasoning",
    "Logical reasoning",
    "Comparison",
    "Misconception-targeted",
]


class Calculation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    operation: Literal["sum", "difference", "product", "quotient", "mean"]
    operands: tuple[Decimal, ...] = Field(min_length=2, max_length=12)
    decimal_places: int = Field(ge=0, le=8)

    def check(self, option):
        if any(
            not x.is_finite() or abs(x) > Decimal("1e12") or x.as_tuple().exponent < -12
            for x in self.operands
        ):
            raise ValueError("Use finite, bounded calculation inputs.")
        operators = {
            "sum": add,
            "difference": sub,
            "product": mul,
            "quotient": truediv,
            "mean": add,
        }
        try:
            result = reduce(operators[self.operation], self.operands)
            if self.operation == "mean":
                result /= len(self.operands)
            observed = Decimal(option.strip())
            if result.quantize(Decimal(1).scaleb(-self.decimal_places)) != observed:
                raise ValueError("The reference calculation disagrees with the answer.")
        except (InvalidOperation, ArithmeticError) as exc:
            raise ValueError("The numerical reference cannot be verified.") from exc


class Design(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
    objective: str = Field(min_length=10, max_length=240)
    bloom: Bloom
    item_type: ItemType
    rationales: tuple[str, str, str, str]
    source: str = Field(min_length=1, max_length=240)
    source_quote: str = Field(min_length=12, max_length=400)
    calculation: Calculation | None = None
    approval_status: Literal["pending", "approved"] = "pending"

    @field_validator("rationales")
    @classmethod
    def meaningful_rationales(cls, values):
        if (
            any(len(v.strip()) < 10 for v in values)
            or len(set(v.casefold().strip() for v in values)) != 4
        ):
            raise ValueError("Explain the reasoning behind each choice separately.")
        return values


def fingerprint(prompt):
    return " ".join(re.findall(r"[\w]+|[^\w\s]", prompt.casefold()))
