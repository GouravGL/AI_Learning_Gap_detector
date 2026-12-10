"""Two-statement problems. The key is an exact truth set, with separate authored checks."""

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Claims:
    objective: str
    scenario: str
    statements: tuple[str, str]
    reasons: tuple[str, str]
    test: Callable[[int], tuple[bool, bool]]
    keys: tuple[int, ...]  # independently worked truth sets for n=3,4,5,6,7
    format: str


CLAIMS = {
    ("arrays", 2): Claims(
        "Check array bounds and partial initialization",
        "In C, int a[@] = {9}; declares an array. Judge each statement independently.",
        ("Reading a[@] accesses the final element.", "Reading a[1] produces zero."),
        (
            "Legal indices end one below the element count.",
            "An omitted integer initializer sets that slot to zero.",
        ),
        lambda n: (n < n, 1 < n),
        (2, 2, 2, 2, 2),
        "True or False",
    ),
    ("loops", 3): Claims(
        "Check the effect of continue on a loop",
        "A C loop visits integer indices from 0 through @ inclusive. Its body skips all even indices with continue and adds each remaining index to a total initially zero.",
        ("The total includes the upper bound.", "The total is at least nine."),
        (
            "The upper bound contributes exactly when it is odd.",
            "Sum the positive odd indices that the loop visits.",
        ),
        lambda n: (n % 2 == 1, sum(range(1, n + 1, 2)) >= 9),
        (1, 0, 3, 2, 3),
        "Multiple answer",
    ),
    ("py-index", 2): Claims(
        "Distinguish list aliasing and valid indexing",
        "In Python, a = list(range(@)) and b = a. Then b.append(8) runs.",
        ("The length of a stays unchanged.", "The element at index @ in a is now 8."),
        (
            "Both variables name the same list.",
            "Appending puts 8 at the former length, which is the new last index.",
        ),
        lambda n: (False, len(list(range(n))) == n),
        (2, 2, 2, 2, 2),
        "True or False",
    ),
    ("py-ranges", 2): Claims(
        "Check independent properties of a Python range",
        "Consider the Python sequence range(1, @, 2).",
        (
            "The value 3 is in the sequence.",
            "The sequence contains exactly two values.",
        ),
        (
            "Membership requires an odd value below the exclusive stop.",
            "Count the odd integers from one up to the exclusive stop.",
        ),
        lambda n: (3 in range(1, n, 2), len(range(1, n, 2)) == 2),
        (0, 3, 3, 1, 1),
        "Multiple answer",
    ),
    ("db-null", 2): Claims(
        "Test SQL null-counting rules",
        "A SQL column has exactly @ rows. One contains NULL, one contains zero, and every other row contains 7.",
        ("COUNT(column) ignores both NULL and zero.", "COUNT(*) includes all @ rows."),
        (
            "Only NULL is excluded by COUNT(column).",
            "COUNT(*) counts rows regardless of column contents.",
        ),
        lambda n: (False, len([None, 0] + [7] * (n - 2)) == n),
        (2, 2, 2, 2, 2),
        "True or False",
    ),
    ("db-joins", 3): Claims(
        "Predict join multiplicity and outer preservation",
        "Table L has keys 1 and 2, one row each. Table R has @ rows, all with key 1. Join on equality.",
        (
            "The inner join returns exactly two rows.",
            "The left join from L returns one more row than the inner join.",
        ),
        (
            "Each matching right row pairs with the single left row for key 1.",
            "The unmatched left key 2 adds one null-extended row.",
        ),
        lambda n: (n == 2, n + 1 > n),
        (2, 2, 2, 2, 2),
        "Multiple answer",
    ),
    ("ml-errors", 2): Claims(
        "Compare recall and precision using actual counts",
        "A classifier has @ true positives, 2 false positives and 3 false negatives.",
        ("Precision is greater than recall.", "Recall is at least one half."),
        (
            "Precision divides by TP+2, a smaller denominator than TP+3.",
            "Compare the number of true positives with the three false negatives.",
        ),
        lambda n: (n / (n + 2) > n / (n + 3), n >= 3),
        (3, 3, 3, 3, 3),
        "True or False",
    ),
    ("ml-loss", 3): Claims(
        "Compare signed and absolute prediction errors",
        "Two predictions have signed errors +@ and −5, using prediction minus observation.",
        ("Mean signed error is positive.", "Mean absolute error is at least five."),
        (
            "The sign depends on whether the positive error exceeds five.",
            "Average the two magnitudes and compare with five.",
        ),
        lambda n: (n - 5 > 0, n + 5 >= 10),
        (0, 0, 2, 3, 3),
        "Multiple answer",
    ),
    ("net-prefix", 2): Claims(
        "Distinguish address count from usable host count",
        "A conventional IPv4 subnet has @ host bits. Network and broadcast addresses are reserved.",
        (
            "The block has exactly 32 addresses.",
            "At least 14 addresses are available to hosts.",
        ),
        (
            "Block size is two raised to the number of host bits.",
            "Subtract two reservations before comparing with fourteen.",
        ),
        lambda n: (2**n == 32, 2**n - 2 >= 14),
        (0, 2, 3, 2, 2),
        "True or False",
    ),
    ("net-window", 3): Claims(
        "Check receiver and sender window constraints",
        "A flow has congestion window @ packets, receiver window 5 packets and 2 packets already in flight.",
        (
            "Three additional packets can be sent immediately.",
            "Increasing only the congestion window by one increases the current send allowance.",
        ),
        (
            "Subtract the two in-flight packets from the smaller window.",
            "Increasing congestion capacity helps only while it is below the receiver cap.",
        ),
        lambda n: (min(n, 5) - 2 >= 3, min(n + 1, 5) > min(n, 5)),
        (2, 2, 1, 1, 1),
        "Multiple answer",
    ),
}
