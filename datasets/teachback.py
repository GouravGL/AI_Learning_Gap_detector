"""Short ungraded prediction prompts. The answers refer only to the example in this turn."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Probe:
    question: str
    choices: tuple[str, str]
    answer: int
    reason: str


DIVMOD_PROBE = Probe(
    "For divmod(-11, 4), what are the quotient and remainder?",
    ("(-3, 1)", "(-2, -3)"),
    0,
    "The floor quotient is −3. The identity 4 × (−3) + 1 = −11 gives remainder 1, which lies between 0 and 3.",
)


PROBES = {
    "variables": Probe(
        "A C program saves score = 7 into copy, then changes score to 9. What does copy hold?",
        ("7", "9"),
        0,
        "An integer assignment stores a value in a separate object. Changing score later does not write to copy.",
    ),
    "operators": Probe(
        "Two C integers store 7 and 2. The program divides them before assigning to a double. What is stored?",
        ("3.5", "3.0"),
        1,
        "Both inputs to the division are integers. The quotient is already 3 when it is converted to double.",
    ),
    "conditionals": Probe(
        "A ticket is free for age < 6. A child turns six today. Does the free branch run?",
        ("Yes", "No"),
        1,
        "Six equals the boundary. The strict comparison accepts only ages below six.",
    ),
    "loops": Probe(
        "A while loop starts at i = 4 and tests i < 4 before its first iteration. How often does its body run?",
        ("Zero times", "Once"),
        0,
        "The first test fails before the body is entered. A do-while would test after the body.",
    ),
    "arrays": Probe(
        "Three boxes in a C array hold 8, 2 and 6. Which value is in the box labeled index 1?",
        ("8", "2"),
        1,
        "Label the boxes 0, 1 and 2 from left to right. The middle box has label 1 and holds 2.",
    ),
    "functions": Probe(
        "A C function accepts an int, changes the local parameter, and returns nothing. Does the caller's original integer change?",
        ("Yes", "No"),
        1,
        "The parameter receives a copy. A write to the local copy leaves the caller's object untouched.",
    ),
    "pointers": Probe(
        "In C, p points to x and q is set equal to p. Writing 7 through q changes which object?",
        ("x", "A separate integer copy"),
        0,
        "Copying the pointer copies the address. Both addresses lead to x.",
    ),
    "structures": Probe(
        "Copy a C structure whose only member is an integer. Then change the member in the copy. What happens to the original?",
        ("Its integer changes too", "It keeps its old integer"),
        1,
        "The copy has its own integer member. A pointer member would require a separate check of its pointee.",
    ),
    "py-arithmetic": Probe(
        "On a five-position cycle, start at zero and move back one step. What is Python's (-1) % 5?",
        ("4", "−1"),
        0,
        "The remainder for a positive divisor is nonnegative. Going back one wraps to position 4.",
    ),
    "py-index": Probe(
        "Two Python names point to the same list. You append 4 through the second name. Does the first see 4?",
        ("Yes", "No"),
        0,
        "The names refer to one list. Appending mutates that list in place.",
    ),
    "py-ranges": Probe(
        "Place a marker on every value in range(2, 6, 2). Is there a marker on 6?",
        ("Yes", "No"),
        1,
        "The markers land on 2 and 4. The stop is excluded even when the step lands exactly on it.",
    ),
    "py-slices": Probe(
        "Slice 'abcd' using [1:3]. Which letters are copied?",
        ("bc", "bcd"),
        0,
        "Indices 1 and 2 contribute b and c. Index 3 is the stopping boundary.",
    ),
    "py-functions": Probe(
        "A function prints 7 and reaches its end without return. What is assigned by x = f()?",
        ("7", "None"),
        1,
        "Printing sends text to the output. Falling off the end returns None to the caller.",
    ),
    "db-cardinality": Probe(
        "A cafe pairs each of two drinks with each of three snacks. How many rows would the cross join produce?",
        ("5", "6"),
        1,
        "There are three choices for the first drink and three for the second. Count pairs by multiplying.",
    ),
    "db-null": Probe(
        "A column contains 5, NULL and 0. What does COUNT(column) return?",
        ("2", "3"),
        0,
        "COUNT(column) counts the 5 and the zero. NULL represents a missing value and contributes nothing.",
    ),
    "db-groups": Probe(
        "Two orders from Kim and one from Lee are grouped by customer. How many group rows appear before HAVING?",
        ("2", "3"),
        0,
        "Kim's two orders share a key and form one group. Lee forms the second group.",
    ),
    "db-joins": Probe(
        "In a LEFT JOIN, a customer has no matching order. What happens to the customer row?",
        ("It disappears", "It appears with NULL order columns"),
        1,
        "A left join preserves left-side rows. Missing matches supply NULLs on the right.",
    ),
    "db-transactions": Probe(
        "A balance is 9 before a transaction. The transaction adds 4, then rolls back entirely. What balance remains?",
        ("9", "13"),
        0,
        "The increase was inside the rolled-back transaction. The earlier committed value stays in effect.",
    ),
    "net-bytes": Probe(
        "A link sends one byte in one second. How many bits per second is that?",
        ("1", "8"),
        1,
        "A byte consists of eight bits. Convert the payload units before comparing the rates.",
    ),
    "net-delay": Probe(
        "A larger packet travels the same distance on the same link. Which delay grows?",
        ("Serialization", "Propagation"),
        0,
        "Putting more bits onto the wire takes longer at a fixed rate. Signal travel time depends on distance and propagation speed.",
    ),
    "net-prefix": Probe(
        "An IPv4 block has two host bits. How many distinct bit patterns do those two bits allow?",
        ("2", "4"),
        1,
        "Write them down: 00, 01, 10, 11. Reserving addresses changes usable hosts, not the number of patterns.",
    ),
    "net-tcp": Probe(
        "A receiver is waiting for byte 30 and receives byte 31 first. Which number does a cumulative ACK still request?",
        ("30", "32"),
        0,
        "Byte 30 is the first hole. Later data alone cannot move the contiguous boundary past it.",
    ),
    "net-window": Probe(
        "A sender can have four packets outstanding and already has three in flight. How many more can it send now?",
        ("4", "1"),
        1,
        "Three of the four slots are occupied. Subtract the outstanding packets from the effective limit.",
    ),
    "ml-split": Probe(
        "You want to predict for people never seen during training. May two visits by the same person be split between train and test?",
        ("Yes", "No"),
        1,
        "Shared person-specific information can make the test too easy. Assign each person to a single partition.",
    ),
    "ml-errors": Probe(
        "Of five actual positive cases, a model finds four. Which rate can you compute from that information alone?",
        ("Recall", "Precision"),
        0,
        "Recall has actual positives in its denominator, so it is four fifths. Precision also needs the number of false alarms.",
    ),
    "ml-loss": Probe(
        "Two predictions miss their targets by +2 and −2. How do their squared errors compare?",
        ("Equal", "The positive miss is larger"),
        0,
        "Both squares are 4. Squaring removes the sign while preserving the size of the miss.",
    ),
    "ml-scale": Probe(
        "Training values run from 10 to 20. Under their fitted min–max transform, which value maps to zero?",
        ("0", "10"),
        1,
        "Subtract the fitted minimum before dividing by the range. The minimum has zero distance from itself.",
    ),
    "ml-knn": Probe(
        "Three equally weighted nearest neighbors have labels Red, Blue and Blue. Which class wins?",
        ("Red", "Blue"),
        1,
        "Each neighbor supplies one vote. Blue has two of the three votes.",
    ),
}
