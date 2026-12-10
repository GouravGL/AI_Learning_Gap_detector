"""Per-concept Bayesian Knowledge Tracing."""

from dataclasses import dataclass


@dataclass(frozen=True)
class BKT:
    initial: float = 0.2
    learn: float = 0.2
    guess: float = 0.25
    slip: float = 0.1

    def __post_init__(self):
        if (
            any(
                not 0 < p < 1 for p in (self.initial, self.learn, self.guess, self.slip)
            )
            or self.guess + self.slip >= 1
        ):
            raise ValueError(
                "BKT probabilities must be in (0,1) with an identifiable observation model."
            )

    def trace(self, outcomes):
        estimate = self.initial
        for correct in outcomes:
            estimate = self.update(estimate, correct)
        return estimate

    def predict(self, mastery):
        if not 0 <= mastery <= 1:
            raise ValueError("Knowledge probability must be in [0,1].")
        return mastery * (1 - self.slip) + (1 - mastery) * self.guess

    def update(self, mastery, correct):
        if not 0 <= mastery <= 1:
            raise ValueError("Knowledge probability must be in [0,1].")
        if correct not in (0, 1):
            raise ValueError("A BKT observation must be binary.")
        known = (1 - self.slip) if correct else self.slip
        unknown = self.guess if correct else (1 - self.guess)
        posterior = mastery * known / (mastery * known + (1 - mastery) * unknown)
        return posterior + (1 - posterior) * self.learn
