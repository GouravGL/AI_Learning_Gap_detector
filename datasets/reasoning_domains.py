"""Small, executable subject models. Only these authored operations run on learner inputs."""

from dataclasses import dataclass
from math import ceil, comb
from typing import Callable


@dataclass(frozen=True)
class Rule:
    name: str
    meaning: str
    expression: str
    evaluate: Callable[[int, int], int]


@dataclass(frozen=True)
class Domain:
    setup: str
    inputs: tuple[str, str]
    rules: tuple[Rule, ...]

    def case(self, point):
        return ", ".join(
            f"{label} = {value}" for label, value in zip(self.inputs, point)
        )


def domain(setup, labels, *rules):
    return Domain(setup, labels, tuple(Rule(*r) for r in rules))


DOMAINS = {
    "arrays": domain(
        "A C array has n + k int elements. Its first n elements are initialized to 7 and its remaining k elements to 0. In this exercise sizeof(int) is 4.",
        ("n", "k"),
        (
            "Capacity",
            "The number of element slots in the array.",
            "n + k",
            lambda n, k: n + k,
        ),
        (
            "Last index",
            "The largest valid zero-based index.",
            "n + k - 1",
            lambda n, k: n + k - 1,
        ),
        (
            "First zero index",
            "The index immediately following the explicitly filled prefix.",
            "n",
            lambda n, k: n,
        ),
        (
            "Storage bytes",
            "The size of the whole array in bytes.",
            "4 * (n + k)",
            lambda n, k: 4 * (n + k),
        ),
        (
            "Element sum",
            "The sum of all initialized and zero-filled elements.",
            "7 * n",
            lambda n, k: 7 * n,
        ),
    ),
    "variables": domain(
        "In C, the following statements run in order: int original = n; int copy = original; original += k; int twice = 2 * copy;",
        ("n", "k"),
        (
            "Original after update",
            "The updated value of the first variable.",
            "n + k",
            lambda n, k: n + k,
        ),
        (
            "Independent copy",
            "The saved value before the addition.",
            "n",
            lambda n, k: n,
        ),
        ("Doubled snapshot", "Twice the copied value.", "2 * n", lambda n, k: 2 * n),
        (
            "Update amount",
            "The difference between the updated variable and its saved copy.",
            "original - copy",
            lambda n, k: k,
        ),
        (
            "Combined value",
            "The sum of the updated variable and the doubled snapshot.",
            "original + twice",
            lambda n, k: 3 * n + k,
        ),
    ),
    "operators": domain(
        "A C expression uses positive integer operands n and k. Evaluate each listed expression using C integer arithmetic.",
        ("n", "k"),
        (
            "Integer quotient",
            "The whole groups of size k that fit in n.",
            "n / k",
            lambda n, k: n // k,
        ),
        (
            "Remainder",
            "The units left after taking whole groups.",
            "n % k",
            lambda n, k: n % k,
        ),
        (
            "Parenthesized product",
            "Twice the sum of both operands.",
            "2 * (n + k)",
            lambda n, k: 2 * (n + k),
        ),
        (
            "Precedence result",
            "Add n after multiplying k by two.",
            "n + k * 2",
            lambda n, k: n + 2 * k,
        ),
        (
            "Comparison value",
            "The integer truth value of n being strictly larger.",
            "n > k",
            lambda n, k: int(n > k),
        ),
    ),
    "conditionals": domain(
        "A ticket costs n credits. A threshold k controls discounts. Each policy below is evaluated separately using C expressions.",
        ("n", "k"),
        (
            "Strict threshold",
            "Charge only the excess above the threshold.",
            "n > k ? n-k : 0",
            lambda n, k: max(n - k, 0),
        ),
        (
            "Capped charge",
            "Charge the smaller of the price and the threshold.",
            "n < k ? n : k",
            min,
        ),
        (
            "Minimum charge",
            "Charge at least the threshold amount.",
            "n < k ? k : n",
            max,
        ),
        (
            "Distance to threshold",
            "Measure the absolute difference irrespective of which is larger.",
            "n >= k ? n-k : k-n",
            lambda n, k: abs(n - k),
        ),
        (
            "Equality branch",
            "Return one exactly when the two amounts are equal.",
            "n == k",
            lambda n, k: int(n == k),
        ),
    ),
    "loops": domain(
        "A C loop visits i = 0 through n-1. Consider the operations on those iterations with positive k.",
        ("n", "k"),
        (
            "Iteration count",
            "How many times the body executes.",
            "++count on every visit",
            lambda n, k: n,
        ),
        (
            "Last visited index",
            "The final value of i inside the body.",
            "last = i",
            lambda n, k: n - 1,
        ),
        (
            "Multiples visited",
            "How many visited indices are divisible by k, including zero.",
            "if (i % k == 0) ++count",
            lambda n, k: (n - 1) // k + 1,
        ),
        (
            "Accumulator total",
            "The sum of the visited indices.",
            "total += i",
            lambda n, k: n * (n - 1) // 2,
        ),
        (
            "Updates past cutoff",
            "How many visits reach or pass k.",
            "if (i >= k) ++count",
            lambda n, k: max(n - k, 0),
        ),
    ),
    "functions": domain(
        "In C, int f(int t) returns 2*t+1, and int g(int t) returns t+k (k is a fixed global). Both take their argument by value.",
        ("n", "k"),
        (
            "Single call",
            "Call f on the original input.",
            "f(n)",
            lambda n, k: 2 * n + 1,
        ),
        ("Offset call", "Call g on the original input.", "g(n)", lambda n, k: n + k),
        (
            "Offset before doubling",
            "Pass the result of g into f.",
            "f(g(n))",
            lambda n, k: 2 * (n + k) + 1,
        ),
        (
            "Offset after doubling",
            "Pass the result of f into g.",
            "g(f(n))",
            lambda n, k: 2 * n + 1 + k,
        ),
        (
            "Caller value",
            "The original n after both functions return without assignments to n.",
            "n after f(g(n))",
            lambda n, k: n,
        ),
    ),
    "pointers": domain(
        "A C int array has n+k+1 elements. Each holds its own index. Let p=&a[n] and end=&a[n+k]. Each int occupies 4 bytes.",
        ("n", "k"),
        ("Dereferenced value", "The element stored at p.", "*p", lambda n, k: n),
        (
            "Offset read",
            "Read the in-bounds element k positions after p.",
            "p[k]",
            lambda n, k: n + k,
        ),
        (
            "Element distance",
            "Pointer subtraction within this array, in elements.",
            "end - p",
            lambda n, k: k,
        ),
        (
            "Byte displacement",
            "Number of bytes from a[0] to the element at p.",
            "4 * (p - a)",
            lambda n, k: 4 * n,
        ),
        (
            "Remaining capacity",
            "Number of readable elements from p through the last slot, inclusive.",
            "end - p + 1",
            lambda n, k: k + 1,
        ),
    ),
    "structures": domain(
        "A C struct has int fields x and y. Set a={n,k}, copy b=a, then do b.x += b.y; a.y=0. The struct contains no pointers.",
        ("n", "k"),
        (
            "Original x",
            "The first field in the original after copying.",
            "a.x",
            lambda n, k: n,
        ),
        (
            "Updated copy x",
            "The first field modified in the copy.",
            "b.x",
            lambda n, k: n + k,
        ),
        (
            "Copied y",
            "The second field preserved by the independent copy.",
            "b.y",
            lambda n, k: k,
        ),
        (
            "Copy field sum",
            "The sum of the two fields in b after the update.",
            "b.x + b.y",
            lambda n, k: n + 2 * k,
        ),
        (
            "Field comparison",
            "Whether the updated first field is smaller than twice the saved second field.",
            "b.x < 2*b.y",
            lambda n, k: int(n + k < 2 * k),
        ),
    ),
    "py-arithmetic": domain(
        "Python 3 processes a negative balance -n and a positive group size k. All inputs are integers.",
        ("n", "k"),
        (
            "Floor quotient",
            "The quotient rounded toward negative infinity.",
            "(-n) // k",
            lambda n, k: (-n) // k,
        ),
        (
            "Nonnegative residue",
            "What remains after subtracting the floor quotient times k from -n.",
            "(-n) % k",
            lambda n, k: (-n) % k,
        ),
        (
            "Whole positive groups",
            "How many complete groups fit in the magnitude of the balance.",
            "n // k",
            lambda n, k: n // k,
        ),
        (
            "Smallest multiple covering n",
            "The least multiple of k at least as large as n.",
            "-((-n) // k) * k",
            lambda n, k: ceil(n / k) * k,
        ),
        (
            "Distance to zero after one group",
            "Magnitude after adding one group to the negative balance.",
            "abs(-n + k)",
            lambda n, k: abs(-n + k),
        ),
    ),
    "py-functions": domain(
        "Python defines twice(t)=2*t and offset(t, amount=3)=t+amount. Each returns its result without modifying other state.",
        ("n", "k"),
        (
            "Default argument",
            "Use the default amount when only n is supplied.",
            "offset(n)",
            lambda n, k: n + 3,
        ),
        (
            "Keyword override",
            "Replace the default amount with k.",
            "offset(n, amount=k)",
            lambda n, k: n + k,
        ),
        (
            "Outer doubling",
            "Double the result of adding the override.",
            "twice(offset(n, k))",
            lambda n, k: 2 * (n + k),
        ),
        (
            "Outer default",
            "Apply the default offset after doubling.",
            "offset(twice(n))",
            lambda n, k: 2 * n + 3,
        ),
        (
            "Two returned values",
            "Sum two separate calls to twice.",
            "twice(n) + twice(k)",
            lambda n, k: 2 * n + 2 * k,
        ),
    ),
    "py-index": domain(
        "A Python list starts as [n, k, n+k]. Set alias = values and saved = values.copy(). Then run alias.insert(0, k+1).",
        ("n", "k"),
        (
            "Inserted front",
            "The new first value through the original name.",
            "values[0]",
            lambda n, k: k + 1,
        ),
        (
            "Shifted original",
            "The value at index 1 after insertion.",
            "values[1]",
            lambda n, k: n,
        ),
        (
            "Last element",
            "The value read using a negative index.",
            "alias[-1]",
            lambda n, k: n + k,
        ),
        (
            "Copied middle",
            "The middle value of the saved list.",
            "saved[1]",
            lambda n, k: k,
        ),
        (
            "Shifted pair sum",
            "Sum the two values addressed by indices 0 and 2 after insertion.",
            "values[0] + values[2]",
            lambda n, k: 2 * k + 1,
        ),
    ),
    "py-ranges": domain(
        "Python constructs r = range(0, n, k), with n and k positive.",
        ("n", "k"),
        (
            "Length",
            "Number of integers emitted before reaching the exclusive stop.",
            "len(r)",
            lambda n, k: len(range(0, n, k)),
        ),
        (
            "Final value",
            "Last emitted integer.",
            "r[-1]",
            lambda n, k: range(0, n, k)[-1],
        ),
        (
            "Accumulated sum",
            "Sum of all emitted integers.",
            "sum(r)",
            lambda n, k: sum(range(0, n, k)),
        ),
        (
            "First omitted stride",
            "Next stride value following the final emitted integer.",
            "r[-1] + k",
            lambda n, k: range(0, n, k)[-1] + k,
        ),
        (
            "Endpoint membership",
            "One if n-1 appears and zero otherwise.",
            "int(n-1 in r)",
            lambda n, k: int(n - 1 in range(0, n, k)),
        ),
    ),
    "py-slices": domain(
        "Let s = list(range(n+k)). The slice stop is exclusive and all indices below use Python 3 semantics.",
        ("n", "k"),
        (
            "Prefix length",
            "Number of items before index n.",
            "len(s[:n])",
            lambda n, k: n,
        ),
        (
            "Suffix length",
            "Number of items from index n onward.",
            "len(s[n:])",
            lambda n, k: k,
        ),
        (
            "Reversed start",
            "First value in the reversed suffix that starts at index n in the original.",
            "s[n:][::-1][0]",
            lambda n, k: n + k - 1,
        ),
        (
            "Strided length",
            "How many items survive a stride of k.",
            "len(s[::k])",
            lambda n, k: len(range(0, n + k, k)),
        ),
        (
            "Middle sum",
            "Sum of the values with indices from k through k+n-1.",
            "sum(s[k:k+n])",
            lambda n, k: sum(range(k, k + n)),
        ),
    ),
    "db-cardinality": domain(
        "Table A has n rows and table B has k rows. Each row has a distinct ID within its own table. The tables share no column names.",
        ("n", "k"),
        (
            "Cartesian size",
            "Every A row paired with every B row.",
            "COUNT(*) from A CROSS JOIN B",
            lambda n, k: n * k,
        ),
        (
            "Union-all size",
            "Stack the IDs without removing duplicates.",
            "COUNT(*) after UNION ALL of the ID columns",
            lambda n, k: n + k,
        ),
        (
            "Chosen left row",
            "Pairs remaining after filtering A to one known ID.",
            "one A row CROSS JOIN all of B",
            lambda n, k: k,
        ),
        (
            "Ordered distinct self-pairs",
            "Pairs of different A rows where order is significant.",
            "A joined to A on unequal IDs",
            lambda n, k: n * (n - 1),
        ),
        (
            "Unordered self-pairs",
            "Pairs of A rows with the smaller ID listed first.",
            "A joined to A on left.id < right.id",
            lambda n, k: comb(n, 2),
        ),
    ),
    "db-groups": domain(
        "A sales table has two departments. A has n rows of amount 2, and B has k rows of amount 3. No fields are NULL.",
        ("n", "k"),
        (
            "Largest group size",
            "The largest COUNT(*) among departments.",
            "MAX of the two department counts",
            max,
        ),
        (
            "Group A revenue",
            "Total sales amount in department A.",
            "SUM(amount) WHERE dept='A'",
            lambda n, k: 2 * n,
        ),
        (
            "Overall revenue",
            "Total sales over all rows.",
            "SUM(amount)",
            lambda n, k: 2 * n + 3 * k,
        ),
        (
            "Qualifying departments",
            "Number of departments with at least three rows.",
            "count groups HAVING COUNT(*) >= 3",
            lambda n, k: int(n >= 3) + int(k >= 3),
        ),
        (
            "Within-group pairs",
            "Number of unordered distinct row pairs in the same department.",
            "sum of count*(count-1)/2 over groups",
            lambda n, k: comb(n, 2) + comb(k, 2),
        ),
    ),
    "db-joins": domain(
        "Customers comprise n customers with exactly two orders each, plus k customers with no orders. Every order belongs to one customer and its ID is non-NULL.",
        ("n", "k"),
        (
            "Inner join rows",
            "Rows containing an actual customer-order match.",
            "customers INNER JOIN orders on customer ID",
            lambda n, k: 2 * n,
        ),
        (
            "Left join rows",
            "All matches plus a NULL-extended row per unmatched customer.",
            "customers LEFT JOIN orders on customer ID",
            lambda n, k: 2 * n + k,
        ),
        (
            "Unmatched customers",
            "Customers excluded by an inner join.",
            "left join filtered to order_id IS NULL",
            lambda n, k: k,
        ),
        (
            "Distinct matched customers",
            "Number of different customer IDs among the matches.",
            "COUNT(DISTINCT customer_id) among orders",
            lambda n, k: n,
        ),
        (
            "Distinct preserved customers",
            "Different customers represented by the customer-preserving join.",
            "COUNT(DISTINCT customer.id) after left join",
            lambda n, k: n + k,
        ),
    ),
    "db-null": domain(
        "Column v contains n NULLs, k zeros and one value of 6; the table contains no other rows.",
        ("n", "k"),
        (
            "Physical row count",
            "Count every row, including a row whose v is NULL.",
            "COUNT(*)",
            lambda n, k: n + k + 1,
        ),
        (
            "Known-value count",
            "Count the rows whose v is non-NULL.",
            "COUNT(v)",
            lambda n, k: k + 1,
        ),
        (
            "Null frequency",
            "Count only rows satisfying the null predicate.",
            "COUNT(*) WHERE v IS NULL",
            lambda n, k: n,
        ),
        (
            "Imputed total",
            "Replace each missing value by 2 before summing.",
            "SUM(COALESCE(v,2))",
            lambda n, k: 2 * n + 6,
        ),
        (
            "Zero frequency",
            "Count only rows that compare equal to zero.",
            "COUNT(*) WHERE v=0",
            lambda n, k: k,
        ),
    ),
    "db-transactions": domain(
        "One account begins at n credits. In a single transaction it gains k, creates savepoint S, then triples the balance. Ignore other transactions. Each proposed ending starts from that same sequence.",
        ("n", "k"),
        (
            "Commit all",
            "Keep the addition and tripling.",
            "COMMIT",
            lambda n, k: 3 * (n + k),
        ),
        (
            "Rollback all",
            "Discard both writes and recover the initial balance.",
            "ROLLBACK",
            lambda n, k: n,
        ),
        (
            "Rollback to savepoint",
            "Keep the earlier addition, undo the tripling and commit.",
            "ROLLBACK TO S; COMMIT",
            lambda n, k: n + k,
        ),
        (
            "Replace after savepoint",
            "Undo tripling, subtract 1 and commit.",
            "ROLLBACK TO S; subtract 1; COMMIT",
            lambda n, k: n + k - 1,
        ),
        (
            "Net committed increase",
            "Difference between fully committed and initial balances.",
            "final after COMMIT minus original",
            lambda n, k: 2 * n + 3 * k,
        ),
    ),
    "ml-errors": domain(
        "A binary classifier yields n true positives, k false positives, 2 false negatives and 3 true negatives. Positive is the class of interest.",
        ("n", "k"),
        (
            "Predicted positives",
            "All cases the model labels positive.",
            "TP + FP",
            lambda n, k: n + k,
        ),
        (
            "Actual positives",
            "All cases with a positive reference label.",
            "TP + FN",
            lambda n, k: n + 2,
        ),
        (
            "Errors",
            "All disagreements between prediction and reference.",
            "FP + FN",
            lambda n, k: k + 2,
        ),
        (
            "Correct decisions",
            "Both types of correct classification.",
            "TP + TN",
            lambda n, k: n + 3,
        ),
        (
            "Weighted error cost",
            "Penalty of three per missed positive and one per false alarm.",
            "3*FN + FP",
            lambda n, k: 6 + k,
        ),
    ),
    "ml-knn": domain(
        "A one-dimensional query lies at n. Training points P, Q, R are located at 0, k and 2*k. Use absolute distance; coincident distances remain ties.",
        ("n", "k"),
        (
            "Distance to P",
            "Absolute difference from the coordinate of P.",
            "abs(n-0)",
            lambda n, k: n,
        ),
        (
            "Distance to Q",
            "Absolute difference from the coordinate of Q.",
            "abs(n-k)",
            lambda n, k: abs(n - k),
        ),
        (
            "Distance to R",
            "Absolute difference from the coordinate of R.",
            "abs(n-2*k)",
            lambda n, k: abs(n - 2 * k),
        ),
        (
            "Nearest distance",
            "Smallest of the three training-point distances.",
            "minimum of the three distances",
            lambda n, k: min(n, abs(n - k), abs(n - 2 * k)),
        ),
        (
            "Radius neighbors",
            "Number of training points no farther away than k.",
            "count distances <= k",
            lambda n, k: sum(abs(n - v) <= k for v in (0, k, 2 * k)),
        ),
    ),
    "ml-loss": domain(
        "For two regression examples the signed residuals (prediction minus target) are +n and -k. Both have unit weight unless stated.",
        ("n", "k"),
        (
            "Signed error sum",
            "Add the residuals before taking magnitudes.",
            "n - k",
            lambda n, k: n - k,
        ),
        (
            "Absolute error sum",
            "Sum the two absolute residuals.",
            "n + k",
            lambda n, k: n + k,
        ),
        (
            "Squared error sum",
            "Square each residual separately and sum.",
            "n*n + k*k",
            lambda n, k: n * n + k * k,
        ),
        ("Worst absolute error", "The larger absolute residual.", "max(n,k)", max),
        (
            "Weighted squared error sum",
            "Give the second example weight two before summing squared errors.",
            "n*n + 2*k*k",
            lambda n, k: n * n + 2 * k * k,
        ),
    ),
    "ml-scale": domain(
        "A training feature has minimum k and range 10. A new raw value is k+n. Scaling uses the training bounds, with no clipping unless requested.",
        ("n", "k"),
        (
            "Training maximum",
            "The upper endpoint used during fit.",
            "minimum + range",
            lambda n, k: k + 10,
        ),
        (
            "Translated coordinate",
            "Distance from the fitted minimum.",
            "raw - training minimum",
            lambda n, k: n,
        ),
        (
            "Scaled percentage",
            "The min-max coordinate multiplied by 100.",
            "100*(raw-minimum)/10",
            lambda n, k: 10 * n,
        ),
        (
            "Clipped percentage",
            "Limit the scaled percentage to the fitted interval.",
            "min(100, max(0, scaled percentage))",
            lambda n, k: min(100, 10 * n),
        ),
        (
            "Extrapolation distance",
            "Raw units above the fitted maximum, or zero inside the interval.",
            "max(0, raw - training maximum)",
            lambda n, k: max(0, n - 10),
        ),
    ),
    "ml-split": domain(
        "A stratified dataset has 4*n positive and 4*k negative records. Reserve exactly one quarter of each class for testing; all other records train the model.",
        ("n", "k"),
        (
            "Held-out positives",
            "Positive records reserved for testing.",
            "positive count / 4",
            lambda n, k: n,
        ),
        (
            "Training negatives",
            "Negative records that remain after the holdout.",
            "3 * negative count / 4",
            lambda n, k: 3 * k,
        ),
        (
            "Test size",
            "All records in the stratified holdout.",
            "one quarter of all records",
            lambda n, k: n + k,
        ),
        (
            "Training size",
            "All records available to fit the model.",
            "three quarters of all records",
            lambda n, k: 3 * (n + k),
        ),
        (
            "Positive training surplus",
            "Training positives minus training negatives, retaining the sign.",
            "positive train count - negative train count",
            lambda n, k: 3 * (n - k),
        ),
    ),
    "net-bytes": domain(
        "A link sends n packets, each containing k payload bytes and 2 header bytes. Ignore framing gaps. Eight bits make one byte.",
        ("n", "k"),
        ("Payload bytes", "Total user data delivered.", "n*k", lambda n, k: n * k),
        ("Header overhead", "Total bytes spent on headers.", "2*n", lambda n, k: 2 * n),
        (
            "Wire bytes",
            "Count both payload and headers.",
            "n*(k+2)",
            lambda n, k: n * (k + 2),
        ),
        (
            "Wire bits",
            "Convert the entire transmitted byte count to bits.",
            "8*n*(k+2)",
            lambda n, k: 8 * n * (k + 2),
        ),
        (
            "Packet bits",
            "Number of bits in one complete packet.",
            "8*(k+2)",
            lambda n, k: 8 * (k + 2),
        ),
    ),
    "net-delay": domain(
        "A store-and-forward path has n identical links. Sending one packet takes k milliseconds per link; each link adds 2 milliseconds of propagation. No queueing or processing delays.",
        ("n", "k"),
        (
            "Serialization total",
            "Time spent transmitting one packet at all links, in ms.",
            "n*k",
            lambda n, k: n * k,
        ),
        (
            "Propagation total",
            "Time in propagation across this path, in ms.",
            "2*n",
            lambda n, k: 2 * n,
        ),
        (
            "First packet arrival",
            "Time until the last bit of the first packet arrives, in ms.",
            "n*(k+2)",
            lambda n, k: n * (k + 2),
        ),
        (
            "Second packet arrival",
            "Last-bit arrival time of a second back-to-back packet in the pipeline, in ms.",
            "first packet time + k",
            lambda n, k: n * (k + 2) + k,
        ),
        (
            "Intermediate routers",
            "Forwarding nodes strictly between endpoints.",
            "link count minus one",
            lambda n, k: n - 1,
        ),
    ),
    "net-prefix": domain(
        "An IPv4 address block has prefix length /24. Split it into equal subnets by borrowing k host bits (1 to 6). Inspect subnet number n modulo the subnet count, with zero-based numbering.",
        ("n", "k"),
        (
            "Subnet count",
            "Number of equal child subnets.",
            "2 to the power of k",
            lambda n, k: 2**k,
        ),
        ("Child prefix", "New prefix length in bits.", "24+k", lambda n, k: 24 + k),
        (
            "Block size",
            "Addresses in each child subnet, including endpoints.",
            "256 / subnet count",
            lambda n, k: 256 // 2**k,
        ),
        (
            "Usable hosts",
            "Child addresses excluding network and broadcast.",
            "block size minus two",
            lambda n, k: 256 // 2**k - 2,
        ),
        (
            "Network offset",
            "Offset of the chosen child's network address from the original base.",
            "(n modulo subnet count) * block size",
            lambda n, k: n % (2**k) * (256 // 2**k),
        ),
    ),
    "net-tcp": domain(
        "A TCP receiver initially expects byte 100. It accepts n contiguous data bytes, then a segment of k more contiguous data bytes. No SYN, FIN, wraparound or loss occurs.",
        ("n", "k"),
        (
            "First cumulative ACK",
            "First byte still needed after segment one.",
            "100+n",
            lambda n, k: 100 + n,
        ),
        (
            "Last byte of first segment",
            "Inclusive final sequence position of the first payload.",
            "100+n-1",
            lambda n, k: 99 + n,
        ),
        (
            "Second cumulative ACK",
            "Next expected position after both payloads.",
            "100+n+k",
            lambda n, k: 100 + n + k,
        ),
        (
            "Delivered payload",
            "Distinct application bytes after the two contiguous segments.",
            "n+k",
            lambda n, k: n + k,
        ),
        (
            "Second segment last byte",
            "Inclusive final sequence position of both payloads.",
            "100+n+k-1",
            lambda n, k: 99 + n + k,
        ),
    ),
    "net-window": domain(
        "A sender's congestion window allows n segments, its receiver window allows k, and it already has one segment outstanding. Ignore pacing and partial segments.",
        ("n", "k"),
        (
            "Effective window",
            "The binding upper limit on outstanding segments.",
            "min(n,k)",
            min,
        ),
        (
            "New send allowance",
            "How many additional segments can be sent immediately.",
            "min(n,k)-1",
            lambda n, k: min(n, k) - 1,
        ),
        (
            "Flow-control slack",
            "How much larger the receiver window is than the effective window.",
            "k-min(n,k)",
            lambda n, k: max(0, k - n),
        ),
        (
            "Congestion-control slack",
            "How much larger the congestion window is than the effective window.",
            "n-min(n,k)",
            lambda n, k: max(0, n - k),
        ),
        (
            "Receiver-limited indicator",
            "One if receiver flow control imposes a strictly smaller limit than congestion control, otherwise zero.",
            "int(k < n)",
            lambda n, k: int(k < n),
        ),
    ),
}


# Supply intermediate work on foundational questions whose raw scenario otherwise
# requires an extra reasoning step. Transfer and design tasks omit these aids.
SCAFFOLDS = {
    ("arrays", 3): lambda n, k: f"The array contains {n + k} slots of 4 bytes each.",
    ("variables", 4): lambda n, k: (
        f"After updating, original is {n + k} and twice is {2 * n}."
    ),
    ("functions", 2): lambda n, k: f"The inner call g(n) has already returned {n + k}.",
    ("functions", 3): lambda n, k: (
        f"The inner call f(n) has already returned {2 * n + 1}."
    ),
    ("structures", 3): lambda n, k: f"The copy now has x={n + k} and y={k}.",
    ("structures", 4): lambda n, k: (
        f"Compare the copy's x={n + k} with twice its y={2 * k}."
    ),
    ("py-arithmetic", 3): lambda n, k: (
        f"The number of groups needed to cover n is {ceil(n / k)}."
    ),
    ("py-functions", 2): lambda n, k: f"The inner offset call returned {n + k}.",
    ("py-functions", 3): lambda n, k: f"The inner doubling call returned {2 * n}.",
    ("py-index", 4): lambda n, k: f"The two selected slots contain {k + 1} and {k}.",
    ("py-ranges", 2): lambda n, k: f"The emitted values are {list(range(0, n, k))}.",
    ("py-ranges", 3): lambda n, k: (
        f"The final emitted integer is {range(0, n, k)[-1]}."
    ),
    ("py-slices", 4): lambda n, k: f"The slice contains {list(range(k, k + n))}.",
    ("db-cardinality", 4): lambda n, k: (
        f"There are {n * (n - 1)} ordered pairs of different rows. Each unordered pair occurs twice."
    ),
    ("db-groups", 2): lambda n, k: f"The department subtotals are {2 * n} and {3 * k}.",
    ("db-groups", 4): lambda n, k: (
        f"The two departments contribute {comb(n, 2)} and {comb(k, 2)} pairs."
    ),
    ("db-joins", 1): lambda n, k: (
        f"The matched customers contribute {2 * n} order rows."
    ),
    ("db-transactions", 0): lambda n, k: f"The balance at the savepoint is {n + k}.",
    ("db-transactions", 4): lambda n, k: (
        f"The final committed balance is {3 * (n + k)}."
    ),
    ("ml-loss", 2): lambda n, k: f"The two squared errors are {n * n} and {k * k}.",
    ("ml-loss", 4): lambda n, k: (
        f"The weighted contributions are {n * n} and {2 * k * k}."
    ),
    ("ml-knn", 3): lambda n, k: (
        f"The three distances are {n}, {abs(n - k)} and {abs(n - 2 * k)}."
    ),
    ("ml-knn", 4): lambda n, k: (
        f"The three distances are {n}, {abs(n - k)} and {abs(n - 2 * k)}."
    ),
    ("ml-split", 4): lambda n, k: (
        f"There are {3 * n} training positives and {3 * k} training negatives."
    ),
    ("net-bytes", 3): lambda n, k: (
        f"The packets together occupy {n * (k + 2)} wire bytes."
    ),
    ("net-delay", 3): lambda n, k: (
        f"The first packet arrives at {n * (k + 2)} ms. The pipeline then produces one packet every {k} ms."
    ),
    ("net-prefix", 3): lambda n, k: (
        f"The child block contains {256 // 2**k} total addresses."
    ),
    ("net-prefix", 4): lambda n, k: (
        f"The selected child index is {n % 2**k}, and block size is {256 // 2**k}."
    ),
    ("net-tcp", 4): lambda n, k: (
        f"The first unreceived position after both segments is {100 + n + k}."
    ),
    ("net-window", 2): lambda n, k: f"The effective window is {min(n, k)} segments.",
    ("net-window", 3): lambda n, k: f"The effective window is {min(n, k)} segments.",
}


def scaffold(topic, skill, point):
    aid = SCAFFOLDS.get((topic, skill))
    return aid(*point) if aid else ""
