"""Synthetic numerical exercises with independently specified answer formulas."""
from dataclasses import dataclass
from typing import Callable

from datasets.bank import Option, Question, validate_bank


@dataclass(frozen=True)
class Exercise:
    slug: str
    title: str
    inputs: str
    question: str
    answer: Callable[[int, int], int]
    rule: str
    distractors: tuple[Callable[[int, int], int], ...]
    tags: tuple[str, ...]


SUBJECTS = {
    "PY": ("Python Programming", (
        Exercise("py-arithmetic", "Integer arithmetic", "a={a}, b={b}.",
                 "What is the value of a + 2 * b?", lambda a,b: a+2*b, "Multiplication happens before addition.",
                 (lambda a,b: (a+2)*b, lambda a,b: a+b, lambda a,b: a*b),
                 ("Left-to-right evaluation", "Omitted multiplication", "Omitted addition")),
        Exercise("py-index", "List indexing", "values = list(range({a}, {end})).",
                 "What is values[b] when b = {b}?", lambda a,b: a+b, "Python indices start at zero.",
                 (lambda a,b: a+b-1, lambda a,b: a+b+1, lambda a,b: b),
                 ("One-based indexing", "Off-by-one offset", "Index mistaken for value")),
        Exercise("py-ranges", "Range and loops", "Use range({a}, {end}, 2).",
                 "How many values does the range produce?", lambda a,b: b, "The stop is excluded and the step is two.",
                 (lambda a,b: b+1, lambda a,b: 2*b, lambda a,b: a+b),
                 ("Inclusive stop", "Ignored step", "Added start to count")),
        Exercise("py-slices", "Sequence slicing", "data is a list with exactly {end} items.",
                 "How many items does data[{a}:{slice_end}] return?", lambda a,b: b, "A slice includes its start and excludes its stop.",
                 (lambda a,b: b+1, lambda a,b: b-1, lambda a,b: a+b),
                 ("Inclusive stop", "Exclusive start", "Stop index mistaken for length")),
        Exercise("py-functions", "Function calls", "def scale(x, k): return x * k + k",
                 "What does scale({a}, {b}) return?", lambda a,b: a*b+b, "Bind arguments in order. Multiply, then add k.",
                 (lambda a,b: a*b, lambda a,b: a*b+a, lambda a,b: a+b),
                 ("Omitted final addition", "Reversed arguments", "Replaced multiplication with addition")),
    )),
    "DB": ("Database Management Systems", (
        Exercise("db-cardinality", "Cross joins", "One table has {a} rows and another has {b} rows.",
                 "How many rows does their CROSS JOIN return?", lambda a,b: a*b, "A cross join emits every pair of rows.",
                 (lambda a,b: a+b, lambda a,b: a, lambda a,b: b),
                 ("Confused joins with union", "Ignored right cardinality", "Ignored left cardinality")),
        Exercise("db-null", "SQL NULL and COUNT", "There are {a} NULL values and {b} non-NULL values in column x.",
                 "What does SELECT COUNT(x) return?", lambda a,b: b, "COUNT(column) counts non-NULL values.",
                 (lambda a,b: a+b, lambda a,b: a, lambda a,b: 0),
                 ("Confused COUNT(column) with COUNT(*)", "Counted NULL rows only", "Treated NULL as invalidating aggregate")),
        Exercise("db-groups", "Grouping and aggregation",
                 "There are exactly {a} distinct department ids and exactly {b} rows per department.",
                 "How many rows are returned by SELECT department_id, COUNT(*) FROM staff GROUP BY department_id?",
                 lambda a,b: a, "GROUP BY emits one row for each distinct key.",
                 (lambda a,b: a*b, lambda a,b: b, lambda a,b: a+b),
                 ("Counted original rows", "Used group size as result size", "Added unrelated counts")),
        Exercise("db-joins", "Outer joins", "A left table has {a} rows. Each row matches exactly {b} right rows except one, which matches none.",
                 "How many rows does the LEFT JOIN produce?", lambda a,b: (a-1)*b+1,
                 "Every match contributes a row. A left row with no match still contributes one row.",
                 (lambda a,b: (a-1)*b, lambda a,b: a*b, lambda a,b: a),
                 ("Dropped unmatched left row", "Assumed every row matches", "Assumed one result per left row")),
        Exercise("db-transactions", "Transactions and rollbacks", "An account holds {a} units. A transaction adds {b} units, then rolls back.",
                 "What balance does another session see after rollback?", lambda a,b: a,
                 "Rollback discards the uncommitted update.",
                 (lambda a,b: a+b, lambda a,b: a-b, lambda a,b: b),
                 ("Treated rollback as commit", "Subtracted an update that was never committed", "Used the delta as the balance")),
    )),
    "ML": ("Machine Learning", (
        Exercise("ml-split", "Train and test splits", "A dataset has {end} distinct observations. {a} are used for training and {b} for validation.",
                 "How many observations remain for a disjoint test set?", lambda a,b: b,
                 "Subtract training and validation counts from the total.",
                 (lambda a,b: 2*b, lambda a,b: a+b, lambda a,b: a+2*b),
                 ("Forgot validation set", "Forgot training set", "Reused the full dataset")),
        Exercise("ml-errors", "Confusion matrices", "A binary classifier has {a} false positives and {b} false negatives.",
                 "How many incorrect predictions were made?", lambda a,b: a+b,
                 "False positives and false negatives are disjoint errors.",
                 (lambda a,b: a, lambda a,b: b, lambda a,b: a*b),
                 ("Ignored false negatives", "Ignored false positives", "Multiplied disjoint counts")),
        Exercise("ml-loss", "Squared error", "A model predicts {slice_end} units. The observed value is {a} units.",
                 "What is the squared error for this prediction?", lambda a,b: b*b,
                 "Subtract the observed value from the prediction and square the residual.",
                 (lambda a,b: b, lambda a,b: (a+b)**2, lambda a,b: (b-1)**2),
                 ("Used absolute error", "Squared the prediction", "Off-by-one residual")),
        Exercise("ml-scale", "Min-max scaling", "A feature has training minimum {a} and maximum {scale_max}. Its new value is {scale_value}.",
                 "Express the min-max scaled value as a percentage of the training range.", lambda a,b: 25*(b-1),
                 "Subtract the minimum and divide by the training range, then multiply by 100.",
                 (lambda a,b: 100, lambda a,b: 0, lambda a,b: 25*(b-1)//2),
                 ("Confused midpoint with maximum", "Confused midpoint with minimum", "Divided by twice the range")),
        Exercise("ml-knn", "Nearest neighbors", "Neighbors are ordered by distance. The first {b} have label A and the next {a} have label B.",
                 "If all listed neighbors vote, how many votes does label B receive?", lambda a,b: a,
                 "Unweighted nearest neighbors count one vote per neighbor of the class.",
                 (lambda a,b: b, lambda a,b: a+b, lambda a,b: a-b),
                 ("Counted the other label", "Counted all neighbors", "Used the margin instead of votes")),
    )),
    "NET": ("Computer Networks", (
        Exercise("net-bytes", "Units and throughput", "A link sends {a} bytes each second for {b} seconds.",
                 "How many bytes does it transmit, ignoring overhead?", lambda a,b: a*b,
                 "Multiply rate by elapsed time to obtain data transferred.",
                 (lambda a,b: a+b, lambda a,b: a, lambda a,b: 8*a*b),
                 ("Added rate and time", "Ignored duration", "Reported bits instead of bytes")),
        Exercise("net-delay", "Multi-hop latency", "A path has {a} hops. Each hop adds {b} ms of forwarding delay.",
                 "What is the total forwarding delay in milliseconds?", lambda a,b: a*b,
                 "Serial forwarding delays add once per hop.",
                 (lambda a,b: b, lambda a,b: a+b, lambda a,b: (a-1)*b),
                 ("Counted only one hop", "Added incompatible units", "Missed one hop")),
        Exercise("net-prefix", "IPv4 addressing", "An IPv4 prefix has {b} host bits.",
                 "How many total addresses are in the prefix, including network and broadcast addresses?",
                 lambda a,b: 2**b, "Every host bit can be 0 or 1, giving two to the power of the host-bit count.",
                 (lambda a,b: 2**b-2, lambda a,b: 2**b+2, lambda a,b: 2**(b-1)),
                 ("Subtracted reserved addresses", "Added two reserved addresses", "Omitted one host bit")),
        Exercise("net-tcp", "TCP byte sequencing", "A TCP segment begins at sequence {a} and carries {b} bytes. No control flags consume sequence space.",
                 "What cumulative ACK number should the receiver send after exactly this contiguous data?",
                 lambda a,b: a+b, "The acknowledgment number is the next expected byte sequence.",
                 (lambda a,b: a+b-1, lambda a,b: a, lambda a,b: b),
                 ("Acknowledged last byte instead of next", "Reused the segment start", "Forgot starting sequence")),
        Exercise("net-window", "Sliding windows", "A sender's TCP flow-control window is {slice_end} bytes. {a} bytes are outstanding.",
                 "How many more bytes can it send under flow control alone?", lambda a,b: b,
                 "Subtract outstanding bytes from the advertised window.",
                 (lambda a,b: a, lambda a,b: a+b, lambda a,b: 2*a+b),
                 ("Used outstanding bytes as capacity", "Ignored outstanding data", "Added outstanding data")),
    )),
}

FRAMINGS = {
    "practice": (
        "Solve this exercise.", "Check a classmate’s result.", "Trace this case step by step.",
        "Compute the result before checking your notes.", "Choose the value you would record.",
        "Work out the result under the conditions given.",
    ),
    "verification": (
        "Apply the rule to a new case.", "Check this independent scenario.",
        "Work out the result for this case unaided.", "Predict the outcome for this new input.",
        "Determine the result before checking any reference.",
    ),
    "retention": (
        "Recall the relevant rule and apply it to this case.", "Check whether you can still solve this case.",
        "Evaluate this later example from memory.",
    ),
}


def material():
    mapping, questions = {}, []
    for subject, (title, exercises) in SUBJECTS.items():
        for index, item in enumerate(exercises):
            parents = (exercises[index-1].slug,) if subject == "PY" and index in (2,3) else ()
            mapping[item.slug] = (subject, set(parents))
            for pool, framings in FRAMINGS.items():
                start = {"practice": 0, "verification": 6, "retention": 11}[pool]
                for i, framing in enumerate(framings):
                    n = start + i
                    a, b = 10 + n, 2 + n % 4
                    if item.slug == "net-prefix":
                        b = 3 + n
                    if item.slug == "ml-scale":
                        b = 2 + n % 3
                    args = dict(a=a, b=b, end=a+2*b, slice_end=a+b, scale_max=a+4, scale_value=a+b-1)
                    answer = item.answer(a,b)
                    distractors = [formula(a,b) for formula in item.distractors]
                    options = [Option(text=str(answer)), *(Option(text=str(value), misconception=tag)
                                for value,tag in zip(distractors,item.tags,strict=True))]
                    rotation = n % 4
                    options = options[-rotation:] + options[:-rotation] if rotation else options
                    key = f"{item.slug}-{pool}-{i+1}"
                    scenario = item.inputs.format(**args)
                    questions.append(Question(id=key, subject=subject, concept=item.slug, subtopic=item.title,
                        difficulty=1+i%3 if pool == "practice" else 2+i%2,
                        family=key, pool=pool, kind="application", answer=rotation,
                        prompt=f"{framing} {scenario} {item.question.format(**args)}", options=tuple(options),
                        explanation=f"{item.rule} The result is {answer}.",
                        prerequisites=parents, resources=(item.slug,)))
    return mapping, validate_bank(questions, mapping)


def seed_extra(db):
    from database.store import insert_question

    if db.execute("SELECT COUNT(*) FROM subjects WHERE id IN ('PY','DB','ML','NET')").fetchone()[0] == 4:
        return
    mapping, questions = material()
    for subject, (title, exercises) in SUBJECTS.items():
        if db.execute("SELECT 1 FROM subjects WHERE id=?", (subject,)).fetchone():
            continue
        # A teacher may already have chosen this display title in a pre-release database.
        if db.execute("SELECT 1 FROM subjects WHERE LOWER(title)=LOWER(?)", (title,)).fetchone():
            title += " (demo)"
        db.execute("INSERT INTO subjects VALUES (?,?)", (subject,title))
        for item in exercises:
            db.execute("INSERT INTO concepts VALUES (?,?,?)", (item.slug,subject,item.title))
            db.executemany("INSERT INTO prerequisites VALUES (?,?)", ((item.slug,p) for p in mapping[item.slug][1]))
            db.execute("INSERT INTO learning_resources VALUES (?,?,?,?,?)",
                       (item.slug,item.slug,item.title + " · revision notes",item.rule,
                        "Explain the rule in your own words, then apply it to new values."))
        for question in questions:
            if question.subject == subject:
                insert_question(db, question, "Synthetic demonstration · authored rule and fixtures")
