"""Foundational cases for single-concept sessions. Grading and teaching inputs are disjoint."""

from datasets.investigations import Investigation, Worked


def stratify(n):
    return Worked(
        f"A labeled table has {4 * n} positive rows and {8 * n} negative rows. A stratified holdout takes exactly one quarter of each class. How many positive rows go in the holdout?",
        (
            f"Start with the {4 * n} positive rows.",
            "Apply the holdout fraction to that class.",
            f"One quarter of {4 * n} is {n}. The negative rows form their own stratum.",
        ),
        n,
        (
            (2 * n, "Counts held-out negatives"),
            (3 * n, "Counts the entire holdout"),
            (4 * n, "Includes all positive rows"),
        ),
    )


def tuning(n):
    return Worked(
        f"A student compares {n} candidate models on one validation set, selects one, then evaluates it once on an untouched test set. How many of the {n + 1} evaluation runs are used to choose the model?",
        (
            "The validation set is used while choosing among candidates.",
            f"Each of the {n} candidates contributes one validation run.",
            "The final test run estimates performance after the choice has been made.",
        ),
        n,
        (
            (1, "Counts the final test run"),
            (n + 1, "Includes the final held-out test"),
            (0, "Assumes validation has no role in the choice"),
        ),
    )


def retransmit(n):
    return Worked(
        f"A TCP receiver has delivered the data bytes at sequence numbers 100 through {99 + n}, inclusive. An identical segment carrying exactly those same bytes arrives again. How many additional bytes does the application receive from this duplicate?",
        (
            f"The first segment delivered {n} bytes.",
            "Compare the byte positions, including the last position.",
            "Every position is already present. The duplicate contributes zero new application bytes.",
        ),
        0,
        (
            (n, "Counts the retransmission as new data"),
            (2 * n, "Counts both transmissions"),
            (1, "Counts segments as bytes"),
        ),
    )


def gap(n):
    return Worked(
        f"A TCP receiver's next expected byte is {100 + n}. It receives a segment starting at {101 + n}, while byte {100 + n} is still missing. What cumulative acknowledgment number does it return?",
        (
            "A cumulative ACK names the first byte still needed.",
            f"The new segment starts after the gap at {100 + n}.",
            f"The cumulative ACK stays at {100 + n} until that byte arrives.",
        ),
        100 + n,
        (
            (101 + n, "Acknowledges the out-of-order segment's first byte"),
            (99 + n, "Returns the last contiguous byte"),
            (102 + n, "Advances past the missing byte"),
        ),
    )


def defaults(n):
    return Worked(
        f"A counter stores two readings, NULL and {n}. The query SELECT SUM(COALESCE(v, 2)) FROM readings substitutes a default for each missing reading. What numeric result does it return?",
        (
            "Apply COALESCE to each row before summing.",
            f"The inputs to SUM become 2 and {n}.",
            f"Their sum is {n + 2}.",
        ),
        n + 2,
        (
            (n, "Ignores the missing reading instead of applying its default"),
            (2, "Uses only the default"),
            (2 * n, "Substitutes the existing reading for NULL"),
        ),
    )


def copy_slice(n):
    return Worked(
        f"A Python list is sliced before the copy changes. What integer is printed?\n\n```python\nvalues = [{n}, 10]\npart = values[:1]\npart[0] = 1\nprint(values[0])\n```",
        (
            f"The original first slot contains {n}.",
            "The slice makes a separate list. Reassigning its slot changes only the slice.",
            f"Reading the first slot of the original list still returns {n}.",
        ),
        n,
        (
            (1, "Treats the copied outer list as an alias"),
            (10, "Reads the last slot"),
            (0, "Reports the index instead of the value"),
        ),
    )


# Expected results were worked separately for the five published settings.
FOUNDATIONS = {
    ("ml-split", 30): Investigation(
        "Allocate a stratified holdout",
        "Practical application",
        stratify,
        ("3", "4", "5", "6", "7"),
    ),
    ("ml-split", 31): Investigation(
        "Separate model selection from final testing",
        "Scenario analysis",
        tuning,
        ("3", "4", "5", "6", "7"),
    ),
    ("net-tcp", 30): Investigation(
        "Recognize retransmitted application bytes",
        "Practical application",
        retransmit,
        ("0",) * 5,
    ),
    ("net-tcp", 31): Investigation(
        "Acknowledge a missing byte",
        "Scenario analysis",
        gap,
        ("103", "104", "105", "106", "107"),
    ),
    ("db-null", 30): Investigation(
        "Apply a default before aggregation",
        "Query reasoning",
        defaults,
        ("5", "6", "7", "8", "9"),
    ),
    ("py-slices", 30): Investigation(
        "Distinguish a slice copy from its source",
        "Code tracing",
        copy_slice,
        ("3", "4", "5", "6", "7"),
    ),
}
