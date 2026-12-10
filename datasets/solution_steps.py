"""Worked solutions for repository-owned template families.

These format small, authored derivations. They do not interpret or execute code
from stored questions at runtime. The manifest builder separately executes the
authored programs and queries or checks an independent reference.
"""


def division(dividend, divisor):
    """Derive the floor quotient using magnitudes before checking Python's result."""
    if divisor == 0:
        raise ZeroDivisionError("Zero cannot be used as a divisor.")
    magnitude = abs(dividend) // abs(divisor)
    truncated = -magnitude if (dividend < 0) != (divisor < 0) else magnitude
    quotient = truncated - int(
        (dividend < 0) != (divisor < 0) and dividend != divisor * truncated
    )
    remainder = dividend - divisor * quotient
    if (quotient, remainder) != divmod(dividend, divisor):
        raise ValueError("Floor-division reference disagreement.")
    return quotient, remainder, truncated


def division_solution(n, negative):
    divisor, dividend = (3, -(n * 3 + 1)) if negative else (4, n * 4 + 3)
    q, r, truncated = division(dividend, divisor)
    operator = "−" if negative else "+"
    result = q - r if negative else q + r
    grouping = (
        f"{n} × 3 = {n * 3}, then {n * 3} + 1 = {-dividend}. The leading minus gives {dividend}."
        if negative
        else f"{n} × 4 = {n * 4}; adding 3 gives {dividend}."
    )
    rounding = (
        f"{dividend} ÷ {divisor} is between {q} and {truncated}. Floor division rounds down to {q}; truncating toward zero would give {truncated}."
        if negative
        else f"Floor division takes the whole-number quotient: {divisor} × {q} = {divisor * q}, and the next group would exceed {dividend}."
    )
    return {
        "foundation": "divmod(a, b) returns two integers: the floor quotient and the remainder.",
        "steps": [
            grouping,
            rounding,
            f"Find the remainder: {dividend} − ({divisor} × {q}) = {r}. Check: {divisor} × ({q}) + {r} = {dividend}.",
            f"Substitute into the print expression: ({q}) {operator} {r} = {result}.",
        ],
        "answer": str(result),
        "selected_reasons": {
            str(
                n
            ): f"{n} is an input to the expression. The program prints the {'difference' if negative else 'sum'} of the quotient and remainder.",
        }
        if n != result
        else {},
        "worked_example": "Try divmod(-7, 3). Since −7 lies between −9 and −6, the quotient is −3. Starting at −9, add 2 to get −7, so the remainder is 2.",
        "alternate_example": "Think of positions spaced three apart on a number line. For −4, the last multiple of 3 at or below it is −6 (two groups of 3 to the left of zero). Move 2 steps right to −4. Thus divmod(-4, 3) gives (−2, 2).",
        "technique": "Check a = b × q + r. With a positive divisor, the remainder is at least zero and less than the divisor.",
    }


def code_steps(topic, level, n):
    """Intermediate values for the original C, SQL and Python practice cases."""
    total = sum(range(1, n + 1))
    odd_fee = 3 if n % 2 == 0 else 5
    rows = ", ".join(str(i) for i in range(n))
    lookup = {
        "variables": [
            [
                f"Initialize price to {n}; copying it initializes copy to {n}.",
                f"printf reads copy and prints {n}.",
            ],
            [
                f"x and before both start at {n}.",
                f"x += 3 changes x to {n + 3}; before stays {n}.",
                f"Add the new and saved values: {n + 3} + {n} = {2 * n + 3}.",
            ],
            [
                f"Outer x and total start at {n}.",
                f"The inner x is {n}+2 = {n + 2}; total becomes {2 * n + 2}.",
                f"After the block, x refers to the outer {n}; subtract {n} from {2 * n + 2} to get {n + 2}.",
            ],
        ],
        "operators": [
            [
                f"pieces = 2 × {n} + 1 = {2 * n + 1}.",
                f"Both operands are integers. Dividing {2 * n + 1} by 2 gives {n} complete pairs with one left over. printf prints {n}.",
            ],
            [
                f"a = 3 × {n} + 2 = {3 * n + 2}.",
                f"a/3 gives {n}; a%3 gives 2.",
                f"Add them: {n} + 2 = {n + 2}.",
            ],
            [
                f"x starts at {n}. In 0 && ++x, the false left operand skips the increment and sets a to 0.",
                "x > 0 is true, so || skips the second increment and sets b to 1.",
                f"x stays {n}; {n} + 0 + 1 = {n + 1}.",
            ],
        ],
        "conditionals": [
            [
                f"x and the threshold are both {n}, so x >= {n} is true.",
                f"bonus changes from 0 to 2; print {n} + 2 = {n + 2}.",
            ],
            [
                f"x starts at {n}. Because {n} > 1, add 3 to get {n + 3}.",
                f"Compare the updated {n + 3} with {n + 1}; the second condition is true.",
                f"Subtract 1 and print {n + 2}.",
            ],
            [
                f"{n} > 1, so enter the outer block. The remainder of {n} divided by 2 is {n % 2}.",
                f"The inner if/else sets fee to {odd_fee}.",
                f"Print {n} + {odd_fee} = {n + odd_fee}.",
            ],
        ],
        "loops": [
            [
                f"i starts at 1. The test i < {n} allows i through {n - 1}, then stops at {n}.",
                f"c gains 1 for each of those {n - 1} visits, so the output is {n - 1}.",
            ],
            [
                f"The inclusive bound lets i run from 1 through {n}. Starting at s = 0, add each visited index.",
                f"Adding {' + '.join(map(str, range(1, n + 1)))} gives {total}.",
            ],
            [
                f"For i = 0 through {n - 1}, j runs from 0 through i. The test removes the one case j = i.",
                f"The rows therefore contribute {rows} pairs respectively.",
                f"Their sum is {n * (n - 1) // 2}.",
            ],
        ],
        "arrays": [
            [
                f"The initializers evaluate to [{n}, {2 * n}, {n + 1}] at indices 0, 1 and 2.",
                f"Index 1 selects the second initializer, {2 * n}.",
                f"printf reads that slot and prints {2 * n}.",
            ],
            [
                f"The array starts as [{n}, 2, 4].",
                f"a[1] += a[0] replaces its 2 with 2 + {n} = {n + 2}; a[2] is the unchanged last slot, holding 4.",
                f"Add {n + 2} and 4 to get {n + 6}.",
            ],
            [
                f"Start at [{n}, 2, 9]. i = 1 copies a[0] into a[1], leaving [{n}, {n}, 9].",
                f"i = 2 now reads the updated a[1]; the array becomes [{n}, {n}, {n}].",
                f"Print {n} + {n} = {2 * n}.",
            ],
        ],
        "functions": [
            [
                f"Call fee with {n}, so its parameter x is {n}.",
                f"It returns {n} + 2 = {n + 2}, which printf prints.",
            ],
            [
                f"The inner call f({n}) computes 2 × {n} − 1 = {2 * n - 1}.",
                f"The outer call uses {2 * n - 1} as x and returns 2 × {2 * n - 1} − 1 = {4 * n - 3}.",
            ],
            [
                f"Calls descend from f({n}) to base case f(1), which returns 1.",
                f"Unwind by adding the waiting arguments: {' + '.join(map(str, range(1, n + 1)))} = {total}.",
            ],
        ],
        "pointers": [
            [
                f"a holds {n} and p receives &a, the address of a.",
                f"*p reads the value at that address, so printf prints {n}.",
            ],
            [
                f"p and q both hold &a, where a starts at {n}.",
                f"Writing through *q adds 2 to a, yielding {n + 2}.",
                f"*p and a now both read {n + 2}; their sum is {2 * n + 4}.",
            ],
            [
                "saved holds &a. pp holds the address of p, so *pp = &b replaces p's destination.",
                f"*p += 4 changes b from {n + 1} to {n + 5}. a remains {n}.",
                f"*saved + b = {n} + {n + 5} = {2 * n + 5}.",
            ],
        ],
        "structures": [
            [
                f"The initializer assigns 1 to member a and {n} to member b.",
                f"p.b selects the named member b, so the output is {n}.",
            ],
            [
                f"The struct copy starts with a.n = b.n = {n}.",
                f"Updating b.n gives {n + 3}; a.n remains {n}.",
                f"The sum is {n} + {n + 3} = {2 * n + 3}.",
            ],
            [
                f"Copy a into b. Both pointer members hold &x, while each v is a separate integer initialized to {n}.",
                f"*b.p += 2 changes x to {n + 2}. b.v++ leaves a.v at {n}.",
                f"Print {n} + {n + 2} = {2 * n + 2}.",
            ],
        ],
        "db-cardinality": [
            [
                f"The input rows are [{n}, {n}, 1]. WHERE x = {n} drops the row containing 1.",
                "The two equal values are still two rows; COUNT(*) returns 2.",
            ],
            [
                f"The rows are [{n}, {n}, 1, 2]. COUNT(*) returns 4.",
                f"The distinct values are {n}, 1 and 2. Add 4 + 3 = 7.",
            ],
            [
                f"WHERE a.x > 1 keeps the two left rows with x = {n}. Each has two equal-key partners.",
                f"The join yields four copies of {n} in a.x; SUM returns {4 * n}.",
            ],
        ],
        "db-null": [
            [
                f"The values are [{n}, NULL, 1]. SUM skips the missing value.",
                f"Add the known values: {n} + 1 = {n + 1}.",
            ],
            [
                f"COALESCE feeds [{n}, 2, 0] to SUM, giving {n + 2}.",
                f"COUNT(v) uses the original [{n}, NULL, 0]. It counts {n} and zero, so add 2 to get {n + 4}.",
            ],
            [
                f"Group 1 contains only NULL and produces NULL. Group 2 produces {n}.",
                f"The outer COALESCE changes the first group result to 3; SUM returns 3 + {n} = {n + 3}.",
            ],
        ],
        "db-groups": [
            [
                f"WHERE g = 1 keeps values {n} and 2. It drops 8 from group 2.",
                f"SUM returns {n} + 2 = {n + 2}.",
            ],
            [
                f"Group 1 has [{n}, 1]; group 2 has [2].",
                f"Only group 1 has COUNT(*) > 1. Its SUM is {n} + 1 = {n + 1}.",
            ],
            [
                "HAVING keeps groups 1 and 2, each with two rows. Group 3 has one row and is dropped.",
                f"Group 1 spans {n} − 2 = {n - 2}; group 2 spans 3 − 1 = 2.",
                f"Adding the spans gives {n - 2} + 2 = {n}.",
            ],
        ],
        "db-joins": [
            [
                f"The left key 1 joins only to right key 1, which carries value {n}.",
                f"SELECT b.v reads {n}; the right row with key 2 contributes nothing.",
            ],
            [
                f"The left row (1, {n}) has two matching right rows, both with key 1.",
                f"The key 2 row has no match. SUM adds {n} + {n} = {2 * n}.",
            ],
            [
                f"Left key 1 matches values {n} and 1. Left key 2 has no match but remains with b.v = NULL.",
                f"COALESCE turns NULL into 4. SUM adds {n} + 1 + 4 = {n + 5}.",
            ],
        ],
        "db-transactions": [
            [
                f"INSERT stores {n}. The update adds one, leaving {n + 1}.",
                f"COMMIT retains the update; SELECT returns {n + 1}.",
            ],
            [
                f"Add two to {n}, then record savepoint s with v = {n + 2}.",
                f"The multiplication sets v to {3 * (n + 2)}, but ROLLBACK TO s discards that change.",
                f"COMMIT keeps {n + 2}; that is the selected value.",
            ],
            [
                f"Savepoint a records {n}. The addition and doubling set v to {n + 5} and then {2 * (n + 5)}.",
                f"Releasing b does not protect those changes from ROLLBACK TO a, which restores {n}.",
                f"Subtract one and commit. SELECT reads {n - 1}.",
            ],
        ],
        "py-arithmetic": [
            [
                f"Evaluate {n} + 5 first. points becomes {n + 5}.",
                f"print subtracts 2 from points: {n + 5} − 2 = {n + 3}.",
            ]
        ],
        "py-index": [
            [
                f"items contains [2, {n}, 9], indexed from zero.",
                f"Index 1 selects the middle value, {n}.",
            ],
            [
                f"Inserting 5 before index 0 changes the list to [5, {n}, 2, 9].",
                f"Index 1 reads {n}; index −1 reads 9. Their sum is {n + 9}.",
            ],
            [
                f"b = a.copy() copies the outer list. Both a[0] and b[0] still refer to the same inner list [{n}].",
                f"Appending through b[0] changes that list to [{n}, 3].",
                f"sum(a[0]) therefore adds {n} + 3 = {n + 3}.",
            ],
        ],
        "py-ranges": [
            [
                f"The stop is {n} + 2 = {n + 2}. range includes 2 through {n + 1}, excluding {n + 2}.",
                f"Index −1 selects the last element, {n + 1}.",
            ],
            [
                f"range({n}) has {n} values starting at 0; range(1, {n}) omits 0 and has {n - 1}.",
                f"Add the lengths: {n} + {n - 1} = {2 * n - 1}.",
            ],
            [
                f"For each i from 0 through {n - 1}, j visits 0 through i. The condition excludes j = i.",
                f"The rows contribute {rows} ones; sum adds them to {n * (n - 1) // 2}.",
            ],
        ],
        "py-slices": [
            [
                f"v[1:3] takes indices 1 and 2, yielding [{n}, 3]. Index 3 is excluded.",
                f"Index 0 of the slice is {n}.",
            ],
            [
                f"The original list runs from 0 through {2 * n}. A stride of 2 keeps the even positions.",
                f"The kept indices are {', '.join(map(str, range(0, 2 * n + 1, 2)))}. Their count is {n + 1}.",
            ],
            [
                f"a = v[:2] copies [{n}, 1]. Replacing the two slots 1 and 2 with one element makes v = [{n}, {n}, 3].",
                f"sum(a) is {n + 1} and len(v) is 3. The print expression gives {n + 4}.",
            ],
        ],
        "py-functions": [
            [
                f"cost({n}) binds x to {n}.",
                f"The function returns x + 4 = {n + 4}; print receives that integer.",
            ],
            [
                f"a is {n}. bump receives that value and rebinds its local x to {n + 2}.",
                f"a remains {n}, so a + bump(a) = {n} + {n + 2} = {2 * n + 2}.",
            ],
            [
                f"The first call adds {n} to the shared default list and returns {n} into a.",
                f"The second call appends 2 to the same list, now [{n}, 2], and returns {n + 2} into b.",
                f"a is a saved integer. Adding it to b gives {2 * n + 2}.",
            ],
        ],
    }
    cases = lookup.get(topic)
    return cases[level - 1] if cases and level <= len(cases) else []


def extra_steps(topic, level, variant, n):
    return {
        ("arrays", 1, 1): [
            f"The array declaration contains {n} integers. Dividing its byte size by one element's byte size gives {n} elements.",
            f"Indices start at zero, so the last is {n} − 1 = {n - 1}.",
        ],
        ("arrays", 1, 2): [
            f"Index 2 is explicitly initialized to {n}. The other three positions are initialized to zero.",
            f"Read a[2] and a[0]: {n} + 0 = {n}.",
        ],
        ("arrays", 1, 3): [
            f"The array starts as [{n}, 1]. Assigning to index 1 makes it [{n}, 4].",
            f"Add the unchanged first value and new second value: {n} + 4 = {n + 4}.",
        ],
        ("arrays", 1, 4): [
            f"k is 2 and the array is [7, 1, {n + 2}].",
            f"Use the value of k as the index. a[2] holds {n + 2}.",
        ],
        ("arrays", 2, 1): [
            f"Save a[2] = 9 before replacing it with a[0] = {n}.",
            f"Copy the saved 9 into a[0]. The array is now [9, 2, {n}].",
            f"Subtract a[2] from a[0]: 9 − {n} = {9 - n}.",
        ],
        ("arrays", 2, 2): [
            f"Inspect the list [{n}, 2, {n}, 1] in order at threshold {n}.",
            f"Indices 0 and 2 qualify by equality. The other two values are below {n}; count is 2.",
        ],
        ("arrays", 3, 1): [
            f"At i = 1, a[1] becomes 2 + 4 = 6. At i = 0, the new 6 is read, giving a[0] = {n + 6}.",
            f"Subtract the shared suffix: {n + 6} − 6 = {n}.",
        ],
        ("py-index", 2, 1): [
            f"Deleting index 0 removes 1 and moves {n} and 8 into indices 0 and 1.",
            f"The new v[0] is {n} and the list length is 2. Add them to get {n + 2}.",
        ],
        ("db-null", 1, 1): [
            f"The rows contain [{n}, 0, NULL, NULL]. COUNT(v) counts the first two because both cells have a value.",
            "The zero counts as a value; the two NULL cells are skipped. The count is 2.",
        ],
    }.get((topic, level, variant), [])


def numeric_steps(topic, level, n):
    """Explicit subcalculations where one substitution hides multiple decisions."""
    return {
        (
            "ml-split",
            2,
        ): f"Remove 20 test rows from {20 * n}, leaving {20 * (n - 1)}. Half of those rows, {10 * (n - 1)}, enter fitting.",
        (
            "ml-split",
            3,
        ): f"There are {2 * n} distinct rows. Each appears in {n - 1} training fits. Multiply {2 * n} × {n - 1} = {2 * n * (n - 1)} training-row appearances.",
        (
            "ml-errors",
            3,
        ): f"Corrected misses save {n} × 3 = {3 * n} units. The two new false alarms cost 2 × 2 = 4. The net saving is {3 * n} − 4 = {3 * n - 4}.",
        (
            "ml-loss",
            3,
        ): f"Old loss: {n}² + 1 = {n * n + 1}. New residuals are {n - 1} and −2, so new loss is {n - 1}² + 4 = {(n - 1) ** 2 + 4}. Subtract new loss from old loss to get {2 * n - 4}.",
        (
            "ml-scale",
            3,
        ): f"Invert the first standardization: the raw value is 2 + 4 × {n} = {2 + 4 * n}. With the second scaler, subtract 4 to get {4 * n - 2}, then divide by 2 to get {2 * n - 1}.",
        (
            "ml-knn",
            2,
        ): f"The three distances are {n - 1}, 1 and 4. Choose the closest point, at {n + 1}, then read its target 7. The target is the prediction.",
        (
            "ml-knn",
            3,
        ): f"Remove target 2. The targets used in the new prediction are {n}, 4 and 8. Their sum before averaging is {n + 12}.",
        (
            "net-bytes",
            2,
        ): f"One payload has 12 − 4 = 8 bytes. Multiply by {n} packets to get {8 * n} payload bytes.",
        (
            "net-bytes",
            3,
        ): f"Payload totals {10 * n + 1} bytes. There are {n + 1} headers, giving {3 * (n + 1)} header bytes. The link sends {13 * n + 4} bytes overall.",
        (
            "net-delay",
            3,
        ): f"The first packet arrives after 2 + 2 = 4 ms. The other {n - 1} packets arrive at 2 ms intervals, adding {2 * (n - 1)} ms. Total: {2 * n + 2} ms.",
        (
            "net-prefix",
            3,
        ): f"The original block contains {2**n} addresses. Two subnets each reserve a network and broadcast address. Subtract 4 to get {2**n - 4} usable addresses.",
        (
            "net-tcp",
            3,
        ): f"The new segment fills bytes 40 through {39 + n}. Buffered bytes {40 + n} and {41 + n} now follow without a gap. The next expected byte is {42 + n}.",
        (
            "net-window",
            2,
        ): f"The smaller allowed window is {n} packets, since {n} is below 8. Subtract the 2 already in flight and send at most {n - 2} more.",
        (
            "net-window",
            3,
        ): f"The ACK leaves {n} − 2 = {n - 2} packets in flight. Compare the windows: {n + 1} is smaller than {n + 3}. The remaining allowance is {n + 1} − {n - 2} = 3 packets.",
    }.get((topic, level))
