"""Compile model-authored measurement queries. No model text or code is executed."""

from dataclasses import dataclass
from random import Random

from datasets.bank import Question
from datasets.concept_generation import subject_of
from datasets.reasoning_domains import DOMAINS
from datasets.reasoning_oracle import observe
from datasets.reasoning_tasks import Task, number_options

AGGREGATES = ("sum", "minimum", "maximum", "spread")
FUNCTIONS = (sum, min, max, lambda values: max(values) - min(values))
COMPARISONS = ("at most", "at least")


@dataclass(frozen=True)
class Program:
    topic: str
    level: int
    output: int
    filter_by: int
    direction: int
    aggregate: int
    pivot: int
    points: tuple

    @property
    def key(self):
        commands = f"{self.level}{self.output}{self.filter_by}{self.direction}{self.aggregate}{self.pivot}"
        return f"query-{self.topic}-{commands}-" + "".join(
            f"{n:x}{k:x}" for n, k in self.points
        )

    @property
    def family(self):
        # Ignore operands that do not change the cognitive operation, and all concrete values.
        if self.level == 1:
            return f"query-{self.topic}-threshold-{self.output}"
        return f"query-{self.topic}-{self.level}-{self.output}-{self.filter_by}-{self.aggregate}"

    @classmethod
    def read(cls, key):
        topic, cmd, points = key[6:].rsplit("-", 2)
        if not key.startswith("query-") or len(cmd) != 6 or len(points) != 8:
            raise ValueError("Invalid composed query")
        return cls(
            topic,
            *map(int, cmd),
            tuple((int(points[i], 16), int(points[i + 1], 16)) for i in range(0, 8, 2)),
        )

    def compile(self):
        if (
            self.topic not in DOMAINS
            or self.level not in (1, 2, 3)
            or self.output not in range(5)
            or self.filter_by not in range(5)
            or self.output == self.filter_by
            or self.aggregate not in range(4)
            or self.direction not in (0, 1)
            or self.pivot not in range(4)
        ):
            raise ValueError("Invalid problem operations")
        if len(self.points) != 4 or len(set(self.points)) != 4:
            raise ValueError("Use four distinct cases")
        domain = DOMAINS[self.topic]
        if any(len(pt) != 2 for pt in self.points):
            raise ValueError("Use pairs")
        ref = [observe(self.topic, *pt) for pt in self.points]
        output, gate = domain.rules[self.output], domain.rules[self.filter_by]
        readings = [output.evaluate(*pt) for pt in self.points]
        selectors = [gate.evaluate(*pt) for pt in self.points]
        if readings != [r[self.output] for r in ref] or selectors != [
            r[self.filter_by] for r in ref
        ]:
            raise ValueError("Subject replay disagrees with program")
        title = output.name.lower()
        predicate = gate.name.lower()
        prompt = domain.setup + "\n\n"
        label = AGGREGATES[self.aggregate]
        descriptions = {
            "sum": "sum",
            "minimum": "minimum",
            "maximum": "maximum",
            "spread": "spread (maximum minus minimum)",
        }
        if self.level == 1:
            compare = (
                (lambda v, t: v <= t) if self.direction == 0 else (lambda v, t: v >= t)
            )
            pivots = [
                i
                for i in range(4)
                if 0
                < sum(compare(v, readings[i]) for j, v in enumerate(readings) if j != i)
                < 3
            ]
            if not pivots:
                raise ValueError("The threshold must separate the other records")
            pivot = pivots[self.pivot % len(pivots)]
            bound = readings[pivot]
            others = [j for j in range(4) if j != pivot]
            prompt += f"The worksheet reports **{title}** for four records. {output.meaning}\n\n"
            prompt += "\n".join(
                f"- Record {j + 1}: {domain.case(pt)} → {readings[j]}"
                for j, pt in enumerate(self.points)
            )
            prompt += f"\n\nUse record {pivot + 1} as the reference. How many of the other three readings are **{COMPARISONS[self.direction]}** the reference reading? Enter a whole number."
            qualified = [j + 1 for j in others if compare(readings[j], bound)]
            answer = len(qualified)
            expected = sum(
                (ref[j][self.output] - ref[pivot][self.output])
                * (1 if self.direction == 0 else -1)
                <= 0
                for j in others
            )
            steps = [
                f"The reference is record {pivot + 1}, with {title} equal to {bound}.",
                f"Compare the other three readings {[readings[j] for j in others]} with {bound}. The matching records are {qualified}, so the count is {answer}.",
            ]
        else:
            levels = sorted(set(selectors))
            if len(levels) < 2:
                raise ValueError("Filter does not discriminate")
            # Interior bounds always include at least one record and exclude another.
            bounds = levels[:-1] if self.direction == 0 else levels[1:]
            bounds = [
                v
                for v in bounds
                if len(
                    {
                        r
                        for r, g in zip(readings, selectors)
                        if (g <= v if self.direction == 0 else g >= v)
                    }
                )
                >= 2
            ]
            if not bounds:
                raise ValueError(
                    "The chosen input records do not distinguish multiple retained readings"
                )
            bound = bounds[self.pivot % len(bounds)]
            include = [
                i
                for i, v in enumerate(selectors)
                if (v <= bound if self.direction == 0 else v >= bound)
            ]
            if len(include) < 2:
                raise ValueError("Aggregation must combine multiple records")
            selected = [readings[i] for i in include]
            if len(set(selected)) < 2:
                raise ValueError("Aggregation must compare informative records")
            result = FUNCTIONS[self.aggregate](selected)
            prompt += "\n".join(
                f"- Record {i + 1}: {domain.case(pt)}"
                for i, pt in enumerate(self.points)
            )
            prompt += f"\n\nKeep records with **{predicate} {COMPARISONS[self.direction]} {bound}**. Find the {descriptions[label]} of **{title}** among the retained records."
            steps = [
                f"Apply {gate.expression} to the four records: {selectors}. The filter retains records {', '.join(str(i + 1) for i in include)}.",
                f"Use {output.expression} on those records to get {selected}. Their {label} is {result}.",
            ]
            reference_values = sorted(
                r[self.output]
                for r in ref
                if (
                    r[self.filter_by] <= bound
                    if self.direction == 0
                    else r[self.filter_by] >= bound
                )
            )

            def independent(values):
                return (sum(values), values[0], values[-1], values[-1] - values[0])[
                    self.aggregate
                ]

            expected = independent(reference_values)
            answer = result
            if self.level == 3:
                remaining = [readings[i] for i in range(4) if i not in include]
                revised = FUNCTIONS[self.aggregate](remaining)
                if revised == result:
                    raise ValueError(
                        "The two filter policies must yield different statistics"
                    )
                complement = "greater than" if self.direction == 0 else "less than"
                prompt += f" A second policy instead keeps records with {predicate} strictly {complement} {bound}. Report the **signed change** in the statistic, second policy minus first."
                answer = revised - result
                reverse = sorted(
                    row[self.output]
                    for row in ref
                    if (
                        row[self.filter_by] > bound
                        if self.direction == 0
                        else row[self.filter_by] < bound
                    )
                )
                expected = independent(reverse) - expected
                steps += [
                    f"The second policy selects the other records, with readings {remaining}. Their {label} is {revised}.",
                    f"The signed change is {revised} − ({result}) = {answer}.",
                ]
            prompt += f" Enter a whole number.\n\nMeasurement definitions: **{output.name}** — {output.meaning} **{gate.name}** — {gate.meaning}"
        if answer != expected:
            raise ValueError("Reference evaluation disagrees")
        opts = number_options(answer, readings + selectors)
        Random(self.key).shuffle(opts)
        reasons = tuple(
            " ".join(steps)
            if s == str(answer)
            else f"{s} does not satisfy the requested calculation. {steps[-1]}"
            for s in opts
        )
        q = Question(
            id=self.key,
            family=self.family,
            subject=subject_of(self.topic),
            concept=self.topic,
            difficulty=self.level,
            subtopic=f"{output.name} · "
            + (
                "Interpret a reference threshold"
                if self.level == 1
                else f"{label} filtered by {predicate}"
            ),
            kind="application",
            pool="practice",
            prompt=prompt,
            explanation=" ".join(steps),
            answer=opts.index(str(answer)),
            options=tuple(
                {
                    "text": s,
                    "misconception": None
                    if s == str(answer)
                    else f"Recheck {title} in the requested calculation",
                }
                for s in opts
            ),
            prerequisites=(),
            resources=(self.topic,),
        )
        return Task(
            q,
            tuple(steps),
            reasons,
            f"For {domain.case(self.points[0])}, {output.expression} gives {readings[0]}.",
            output.meaning,
            f"How does {title} change from record 1 to record 2?",
        )

    def descriptor(self, source):
        q = self.compile().question
        return dict(
            id=q.id,
            concept=q.concept,
            family=q.family,
            difficulty=q.difficulty,
            objective=q.subtopic,
            item_type="Numerical answer",
            generated=True,
            tags=frozenset(o.misconception for o in q.options if o.misconception),
            prompt=q.prompt,
            source=source,
            goal="query",
        )
