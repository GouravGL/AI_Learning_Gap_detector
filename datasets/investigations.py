"""Authored case studies. Each wrong option models a specific alternative reasoning path."""

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Worked:
    prompt: str
    steps: tuple[str, ...]
    answer: int | str
    distractions: tuple[tuple[int | str, str], ...]


@dataclass(frozen=True)
class Investigation:
    objective: str
    format: str
    work: Callable[[int], Worked]
    keys: tuple[str, ...]  # Independently worked reference answers in setting order.


SETTINGS = (3, 7)


def groups(n):
    return Worked(
        f"A lab collected two readings from each of {n} people. Its goal is to predict for new people. One reading per person goes into training and the other into testing. How many test people are unseen in training?",
        (
            f"There are {n} test readings from {n} people.",
            "Find the intersection of the patient IDs. Every test ID occurs in training.",
            "To measure generalization to new people, assign all readings for a person to the same partition.",
        ),
        0,
        (
            (n, "Counts test rows as unseen people"),
            (2 * n, "Counts the complete dataset"),
            (1, "Counts the number of held-out readings per person"),
        ),
    )


def alerts(n):
    return Worked(
        f"A classifier first detects 4 positives and raises 2 false alarms. A lower threshold adds {n} true alerts and 1 false alert. How many alerts must a reviewer now inspect?",
        (
            "Keep the original six alerts.",
            f"Add {n} additional true alerts and one additional false alert.",
            f"The review queue has 6 + {n} + 1 = {7 + n} entries.",
        ),
        7 + n,
        (
            (4 + n, "Counts only true positives"),
            (6 + n, "Leaves out the new false positive"),
            (3, "Counts only false positives"),
        ),
    )


def weighted_loss(n):
    return Worked(
        f"A model's errors on two sites are reported as mean squared errors. Site A has 2 cases with MSE 4. Site B has {n} cases with MSE 1. What is the pooled SUM of squared errors before dividing by the combined case count?",
        (
            "Recover each site's error total by multiplying its mean by its sample count.",
            f"Site A contributes 2 × 4 = 8. Site B contributes {n} × 1 = {n}.",
            f"The pooled numerator is {8 + n}. The pooled mean would divide that by {2 + n}.",
        ),
        8 + n,
        (
            (8, "Includes the first site only"),
            (2 + n, "Reports the denominator"),
            (8 * n, "Multiplies the site totals"),
        ),
    )


def scaling(n):
    return Worked(
        f"A sensor's training minimum is 2 and its training maximum is 6. A new measurement is {n}. Apply the fitted min–max transform without clipping. Express the result in hundredths (100 means 1.00).",
        (
            "The fitted range is 6 − 2 = 4.",
            f"The distance above the training minimum is {n} − 2 = {n - 2}.",
            f"One raw unit corresponds to 25 hundredths, giving {25 * (n - 2)} hundredths.",
        ),
        25 * (n - 2),
        (
            (25 * n, "Scales the raw measurement without centering"),
            (100 * (n - 2), "Subtracts the minimum but omits division by the range"),
            (n - 2, "Gives the raw centered value in sensor units"),
        ),
    )


def vote(n):
    votes = (n - 1) // 2
    return Worked(
        f"In a distance-sorted training set the nearest {n} neighbors alternate Red, Blue, Red, Blue, starting with Red. The query point is unlabelled. How many Blue votes are cast using ordinary unweighted k-nearest neighbors with k={n}?",
        (
            f"Keep exactly the first {n} labeled neighbors.",
            f"One Blue occurs in every complete pair, giving {votes} Blue votes.",
            "The unpaired last neighbor is Red. The query supplies no vote.",
        ),
        votes,
        (
            (votes + 1, "Counts Red voters instead of Blue"),
            (n, "Counts every neighbor as Blue"),
            (0, "Counts only the single closest neighbor"),
        ),
    )


def overhead(n):
    return Worked(
        f"Two instruments report file sizes. One reads {n} kB, using 1,000 bytes per kB. The other reads {n} KiB, using 1,024 bytes per KiB. By how many bytes is the second reading larger?",
        (
            "Compare the readings in bytes.",
            "One KiB exceeds one kB by 1,024 − 1,000 = 24 bytes.",
            f"For {n} units, the difference is {n} × 24 = {24 * n} bytes.",
        ),
        24 * n,
        (
            (24, "Compares only one unit"),
            (1000 * n, "Reports the entire decimal reading"),
            (1024 * n, "Reports the entire binary reading"),
        ),
    )


def parallel_paths(n):
    return Worked(
        f"At time zero a client starts two independent network requests. Request A takes 2 ms outbound and 3 ms back. Request B takes {n} ms outbound and 1 ms back. The client needs BOTH replies, then performs 2 ms of local work. At what time is it finished?",
        (
            f"The round trips finish at 5 ms and {n + 1} ms.",
            "Both requests started together, so wait for the later reply.",
            f"Add local work to the critical path: {max(5, n + 1)} + 2 = {max(5, n + 1) + 2} ms.",
        ),
        max(5, n + 1) + 2,
        (
            (5 + n + 1 + 2, "Serializes two independent concurrent requests"),
            (max(5, n + 1), "Omits the local work"),
            (min(5, n + 1) + 2, "Starts local work when only the first reply arrives"),
        ),
    )


def subnets(n):
    return Worked(
        f"A /24 network is divided into equal IPv4 subnets by borrowing {n} host bits. How many distinct subnet prefixes can the administrator assign? Count prefixes, including all-zero and all-one subnet numbers.",
        (
            f"The borrowed bits form a {n}-bit subnet number.",
            "Every bit can independently be zero or one.",
            f"There are 2^{n} = {2**n} prefix choices.",
        ),
        2**n,
        (
            (2 ** (8 - n), "Counts addresses per subnet"),
            (2**n - 2, "Subtracts two host reservations from a prefix count"),
            (24 + n, "Reports the new prefix length"),
        ),
    )


def wrap_sequence(n):
    return Worked(
        f"A TCP sender's next sequence number is 2³² − 2. It sends {n} data bytes followed by a FIN. All are received in sequence. Which acknowledgment number should be sent, using the 32-bit sequence space?",
        (
            f"Starting at 2³² − 2, the {n} data bytes advance the next position by {n}.",
            "FIN consumes one additional position in TCP sequence space.",
            f"Reduce the result modulo 2³²: the next missing byte position is {n - 1}.",
        ),
        n - 1,
        (
            (n - 2, "Omits the sequence position consumed by FIN"),
            (2**32 + n - 1, "Omits wraparound at the sequence-space boundary"),
            (n + 1, "Counts from zero instead of the specified starting position"),
        ),
    )


def scaled_window(n):
    return Worked(
        f"A TCP connection has negotiated a window scale of {n} for the receiver. A later ACK carries a window field of 4. Decode it by multiplying by 2 to the power of the scale. With 16 bytes in flight and no tighter congestion limit, how many more bytes may be sent?",
        (
            f"The scale factor is 2^{n} = {2**n}.",
            f"The decoded receive window is 4 × {2**n} = {4 * 2**n} bytes.",
            f"Subtract 16 outstanding bytes, leaving {4 * 2**n - 16} bytes.",
        ),
        4 * 2**n - 16,
        (
            (4 * 2**n, "Reports the whole window instead of its free space"),
            (4, "Reads the encoded field as a byte count"),
            (2**n, "Reports the scale factor"),
        ),
    )


def duplicates(n):
    return Worked(
        f"Two SQL tables each contain {n} rows, all with the same non-NULL key. First take SELECT DISTINCT key on the LEFT table only. An inner join then matches equal keys. How many result rows are returned?",
        (
            "DISTINCT leaves one copy of the key on the left.",
            f"All {n} rows on the right still match it.",
            f"The result has 1 × {n} rows.",
        ),
        n,
        (
            (n * n, "Joins before deduplicating the left input"),
            (1, "Deduplicates both inputs"),
            (2 * n, "Adds input cardinalities instead of counting pairs"),
        ),
    )


def null_filter(n):
    return Worked(
        f"A table contains {n} NULL readings, two readings of 0 and one reading of 8. How many rows satisfy WHERE reading <> 0?",
        (
            "For a NULL reading the comparison is UNKNOWN; WHERE keeps only TRUE.",
            "Both zeros fail the comparison.",
            "The one reading of 8 passes.",
        ),
        1,
        (
            (n + 1, "Treats unknown comparisons as true"),
            (n, "Counts missing readings"),
            (2, "Counts rows equal to zero"),
        ),
    )


def groups_after(n):
    return Worked(
        f"There are {n} shops. Each shop has two orders for 2 units and one order for 6 units. The query filters quantity > 2, groups by shop and keeps groups with COUNT(*) >= 2. How many shops appear?",
        (
            "Filter individual orders before forming groups.",
            f"Each of the {n} shops has only its 6-unit order left.",
            "Each surviving group has count one, so none meets the threshold.",
        ),
        0,
        (
            (n, "Applies the group test to unfiltered orders"),
            (3 * n, "Reports the original order count"),
            (1, "Reports the count per surviving input group"),
        ),
    )


def join_filter(n):
    return Worked(
        f"A database has {n} customers. Only customer 1 has orders: two open and one closed. A LEFT JOIN puts status = 'open' in its ON clause. How many rows does SELECT COUNT(*) count after the join?",
        (
            "Customer 1 contributes two matching rows.",
            f"Each of the other {n - 1} customers contributes one NULL-extended row.",
            f"COUNT(*) includes both kinds of rows: 2 + {n - 1} = {n + 1}.",
        ),
        n + 1,
        (
            (2, "Treats the ON condition as a post-join filter"),
            (n, "Counts customers rather than joined rows"),
            (n + 2, "Includes the closed order"),
        ),
    )


def snapshot(n):
    return Worked(
        f"A SQLite database in WAL mode holds balance 10. Reader R begins a read transaction and reads 10. Writer W adds {n} and commits. R reads again within its existing transaction, ends it, then reads in a new transaction. Which pair does R see on these last two reads?",
        (
            "R's first SELECT establishes its read snapshot.",
            f"The writer commits {10 + n}, but the old snapshot continues to show 10.",
            f"A new read transaction sees the committed balance {10 + n}.",
        ),
        f"10 then {10 + n}",
        (
            (
                f"{10 + n} then {10 + n}",
                "Refreshes a snapshot before the read transaction ends",
            ),
            ("10 then 10", "Keeps the old snapshot after starting a new transaction"),
            (f"{10 + n} then 10", "Reverses the order of the old and new snapshots"),
        ),
    )


def remainder(n):
    return Worked(
        f"A timer starts at minute 0 of a 5-minute repeating cycle. What does Python print when looking back {n} minutes?\n\n```python\nprint((-{n}) % 5)\n```",
        (
            "A remainder with a positive divisor lies in 0 through 4.",
            f"The floor quotient is {(-n) // 5}.",
            f"Subtract five times that quotient from −{n} to get {(-n) % 5}.",
        ),
        (-n) % 5,
        (
            ((-n) // 5, "Reports the floor quotient instead of the remainder"),
            (n % 5, "Moves forward in time"),
            (-n, "Skips wrapping around the cycle"),
        ),
    )


def list_iteration(n):
    return Worked(
        f"A programmer meant to remove all values below 20. Trace what this loop actually prints.\n\n```python\nitems = [{n}, {n + 1}, {n + 2}, 99]\nfor value in items:\n    if value < 20:\n        items.remove(value)\nprint(sum(items))\n```",
        (
            f"Removing {n} shifts {n + 1} into index zero, but the iterator next visits index one.",
            f"The value at index one is now {n + 2}, which is also removed.",
            f"The surviving numbers are {n + 1} and 99, whose sum is {100 + n}.",
        ),
        100 + n,
        (
            (99, "Assumes every original element was visited"),
            (101 + n, "Skips the third original value instead of the second"),
            (3 * n + 102, "Assumes removal does not change the iterated list"),
        ),
    )


def cleanup(n):
    return Worked(
        f"A loop uses an else clause to record whether it exhausted the search. What does it print?\n\n```python\nlast = -1\nfor value in range({n}):\n    if value == 4:\n        break\nelse:\n    last = value\nprint(last)\n```",
        (
            f"The range runs from 0 through {n - 1}.",
            "The loop else executes only on normal exhaustion. A break skips it.",
            f"Here the loop {'breaks at 4 and leaves last at −1' if n > 4 else 'finishes and assigns the final value to last'}.",
        ),
        -1 if n > 4 else n - 1,
        (
            (n, "Uses the exclusive stop as the last value"),
            (4, "Assigns the search target to last"),
            (0, "Uses the first value without tracing the assignment"),
        ),
    )


def slicing(n):
    return Worked(
        f"A programmer replaces a slice with one value. What length does the list have afterwards?\n\n```python\nitems = list(range({n}+2))\nitems[1:{n}] = [99]\nprint(len(items))\n```",
        (
            f"The original length is {n + 2}.",
            f"The half-open slice selects {n - 1} elements.",
            f"Remove {n - 1} and insert one: {n + 2} − {n - 1} + 1 = 4.",
        ),
        4,
        (
            (n + 2, "Assumes slice replacement preserves length"),
            (3, "Treats the stop index as included"),
            (1, "Counts only the replacement list"),
        ),
    )


def closure(n):
    return Worked(
        f"Trace the values captured in two Python functions. What does the final line print?\n\n```python\nx = {n}\nlate = lambda: x\nsaved = lambda x=x: x\nx += 4\nprint(late() - saved())\n```",
        (
            f"Defining saved evaluates its default argument now, when x is {n}.",
            f"Calling late looks up x after the update and sees {n + 4}.",
            f"The difference is {n + 4} − {n} = 4.",
        ),
        4,
        (
            (0, "Resolves both references at the same time"),
            (-4, "Subtracts the later value from the earlier one"),
            (2 * n + 4, "Adds the two returned values"),
        ),
    )


def c_guard(n):
    return Worked(
        f"A C program searches a sorted array of {n} integers. No element equals key. Which condition safely stops the loop before an out-of-bounds read? The index i starts at zero and increases by one each time.",
        (
            "Legal indices run from zero through the length minus one.",
            "C evaluates the left operand of && first. If it is false, the right operand is skipped.",
            "Check the index before reading the array so the final unsuccessful search stops safely.",
        ),
        f"i < {n} && a[i] != key",
        (
            (f"a[i] != key && i < {n}", "Reads the array before checking the bound"),
            (f"i <= {n} && a[i] != key", "Includes the one-past-the-end index"),
            (f"i < {n} || a[i] != key", "Uses OR where both conditions must hold"),
        ),
    )


# Keys are separately worked examples. The verifier also executes the displayed Python
# or checks the SQL result against a fresh database for applicable families.
def precision_at_site(n):
    from fractions import Fraction

    return Worked(
        f"At a new site, a model detects all {n} positive cases. Exactly one in four of 12 negative cases also triggers an alert. What fraction of the alerts are true positives?",
        (
            "The 12 actual negatives produce 12 / 4 = 3 false alerts.",
            f"There are {n} true alerts and {n + 3} alerts in total.",
            f"Precision is true alerts divided by all alerts: {n}/{n + 3}.",
        ),
        str(Fraction(n, n + 3)),
        (
            ("1", "Reports sensitivity among actual positives"),
            ("3/4", "Reports specificity among actual negatives"),
            (
                str(Fraction(n, n + 12)),
                "Divides by everyone tested instead of everyone flagged",
            ),
        ),
    )


def time_split(n):
    return Worked(
        f"At the end of day {n + 3}, a forecaster trains using records from days 1 through {n + 3}. Each training target requires the NEXT two full days of observations. How many records already have a fully observed target?",
        (
            f"The last available observation is on day {n + 3}.",
            f"For a record on day d the target needs data through day d + 2, so the last eligible d is {n + 1}.",
            f"Counting from day 1 gives {n + 1} eligible records.",
        ),
        n + 1,
        (
            (n + 3, "Includes records whose labels need future observations"),
            (n + 2, "Checks only one future day"),
            (2, "Counts omitted records instead of eligible ones"),
        ),
    )


def weighted_vote(n):
    other_weighted = "Blue" if n < 5 else "Red"
    return Worked(
        f"A query has one Red neighbor at distance 1 and {n} Blue neighbors each at distance 5. Use all those neighbors. Compare the predicted class under uniform votes and under inverse-distance weights (1/d). Choose the pair in that order.",
        (
            f"Uniform voting gives Blue {n} votes against one Red.",
            f"The weighted Red total is 1. The weighted Blue total is {n}/5.",
            f"The weighted prediction is {'Blue' if n > 5 else 'Red'}.",
        ),
        "Blue then " + ("Blue" if n > 5 else "Red"),
        (
            ("Red then Red", "Uses only the nearest point in both decisions"),
            ("Red then Blue", "Uses only the closest point for the uniform vote"),
            (
                "Blue then " + other_weighted,
                "Ignores the sum of the inverse-distance weights",
            ),
        ),
    )


STUDIES = {
    ("arrays", 3): Investigation(
        "Repair an unsafe search guard",
        "Debugging",
        c_guard,
        ("i < 3 && a[i] != key", "i < 7 && a[i] != key"),
    ),
    ("ml-split", 1): Investigation(
        "Separate people from repeated observations",
        "Scenario reasoning",
        groups,
        ("0", "0"),
    ),
    ("ml-errors", 2): Investigation(
        "Reconstruct a review queue after a threshold change",
        "Practical application",
        alerts,
        ("10", "14"),
    ),
    ("ml-loss", 3): Investigation(
        "Pool unequal validation batches",
        "Multi-step numerical problem",
        weighted_loss,
        ("11", "15"),
    ),
    ("ml-scale", 3): Investigation(
        "Apply a frozen transform outside training bounds",
        "Boundary analysis",
        scaling,
        ("25", "125"),
    ),
    ("ml-knn", 1): Investigation(
        "Count votes inside a distance-ranked neighbourhood",
        "Conceptual reasoning",
        vote,
        ("1", "3"),
    ),
    ("ml-knn", 3): Investigation(
        "Compare uniform and distance-weighted votes",
        "Exam-level comparison",
        weighted_vote,
        ("Blue then Red", "Blue then Blue"),
    ),
    ("ml-errors", 3): Investigation(
        "Recover precision at a site with known prevalence",
        "Decision analysis",
        precision_at_site,
        ("1/2", "7/10"),
    ),
    ("ml-split", 3): Investigation(
        "Purge training records with unavailable future labels",
        "Temporal reasoning",
        time_split,
        ("4", "8"),
    ),
    ("net-bytes", 1): Investigation(
        "Compare decimal and binary size reports",
        "Practical application",
        overhead,
        ("72", "168"),
    ),
    ("net-delay", 3): Investigation(
        "Find the critical path of concurrent requests",
        "Multi-step numerical problem",
        parallel_paths,
        ("7", "10"),
    ),
    ("net-prefix", 1): Investigation(
        "Count subnet prefixes after borrowing bits",
        "Conceptual reasoning",
        subnets,
        ("8", "128"),
    ),
    ("net-tcp", 3): Investigation(
        "Trace a FIN across sequence-number wraparound",
        "Scenario reasoning",
        wrap_sequence,
        ("2", "6"),
    ),
    ("net-window", 2): Investigation(
        "Decode an advertised window before computing its free space",
        "Boundary analysis",
        scaled_window,
        ("16", "496"),
    ),
    ("db-cardinality", 1): Investigation(
        "Predict join size after one-sided deduplication",
        "Practical application",
        duplicates,
        ("3", "7"),
    ),
    ("db-null", 1): Investigation(
        "Filter unknown SQL comparisons",
        "Conceptual reasoning",
        null_filter,
        ("1", "1"),
    ),
    ("db-groups", 2): Investigation(
        "Trace WHERE before HAVING", "Query reasoning", groups_after, ("0", "0")
    ),
    ("db-joins", 3): Investigation(
        "Trace a filter in an outer join condition",
        "Query reasoning",
        join_filter,
        ("4", "8"),
    ),
    ("db-transactions", 3): Investigation(
        "Compare a retained read snapshot with a fresh transaction",
        "Scenario reasoning",
        snapshot,
        ("10 then 13", "10 then 17"),
    ),
    ("py-arithmetic", 1): Investigation(
        "Wrap a backwards timer with a positive modulus",
        "Practical application",
        remainder,
        ("2", "3"),
    ),
    ("py-index", 3): Investigation(
        "Diagnose skipped elements during list iteration",
        "Debugging",
        list_iteration,
        ("103", "107"),
    ),
    ("py-ranges", 2): Investigation(
        "Trace loop exhaustion and break separately",
        "Programming dry run",
        cleanup,
        ("2", "-1"),
    ),
    ("py-slices", 1): Investigation(
        "Count elements after slice replacement", "Code tracing", slicing, ("4", "4")
    ),
    ("py-functions", 3): Investigation(
        "Distinguish late name lookup from a captured default",
        "Programming dry run",
        closure,
        ("4", "4"),
    ),
}
