"""Locally available revision notes and authored demonstration item families."""

# Key, title, direct prerequisites, offline core concept and practice guidance.
TOPICS = [
    ("variables", "Variables and data types", (), "An int stores whole numbers. Assignment replaces the stored value. A conversion from double to int discards the fractional part when the result is representable.", "Trace each assignment in a table. Predict the type and value before running the code."),
    ("operators", "Operators and expressions", ("variables",), "Multiplication and division bind more tightly than addition. Integer division truncates toward zero. Remainder gives what is left after integer division.", "Evaluate each subexpression in parentheses and record the operand types."),
    ("conditionals", "Conditional statements", ("operators",), "A zero condition is false and a nonzero condition is true. An if/else chain takes the first matching branch. The operators && and || combine conditions.", "Trace one value below, at and above each boundary."),
    ("loops", "Loops", ("conditionals",), "for and while check a condition before each iteration. do-while checks after the body. The loop condition and the update together determine the number of iterations.", "List the counter at each condition check, including the final false check."),
    ("arrays", "Arrays", ("loops",), "An array of n elements has indices 0 through n − 1. Explicit partial initialization sets the remaining elements to zero.", "Draw an index row above an element row and trace each read and write."),
    ("functions", "Functions", ("variables", "operators"), "C passes arguments by value. A function can return a computed result. A parameter or block-local variable has its own scope.", "Write argument values beside the parameters and trace the returned value separately."),
    ("pointers", "Pointers", ("arrays", "functions"), "The & operator takes an address. The * operator dereferences a pointer. Pointer arithmetic within an array moves by elements.", "Draw one box per object and use arrows to trace address, dereference and mutation."),
    ("structures", "Structures", ("arrays", "pointers"), "A structure groups named members. Use . with the object and -> through a structure pointer. Structure assignment copies member values.", "Draw a record with one cell per member and trace copies and aliases separately."),
]

# Subtopic, difficulty (1–3), pool, stem, correct expression, three distractors,
# rationale. Expressions use small integers and mirror the C operation in the stem.
FAMILIES = {
    "variables": [
        ("Assignment", 1, "practice", "After `int x = {a}; x = {b};`, what is x?", "b", ("a", "a+b", "0"), "Assignment replaces x with the value on the right."),
        ("Initialization", 1, "practice", "At file scope, what is the value of `x` after `int x; int y = {a};`?", "0", ("a", "-a", "a+1"), "An object with static storage duration and no explicit initializer starts as zero."),
        ("Integer conversion", 2, "practice", "What is n after `int n = {a}.75;`?", "a", ("a+1", "75", "0"), "Conversion to int truncates the fractional part."),
        ("Copying values", 2, "practice", "What is y after `int x = {a}; int y = x; x = {b};`?", "a", ("b", "a+b", "0"), "The assignment to y copies x's value at that moment."),
        ("Negative conversion", 2, "verification", "An offset sensor stores `double raw = -{a}.75;` in `int offset = raw;`. What offset is stored?", "-a", ("-a-1", "a", "0"), "Dropping the fractional part moves this negative value toward zero."),
        ("Block scope", 2, "retention", "A counter starts at `int n = {a};`. The next block is `{{ int n = {b}; n++; }}`. What is the outer n afterward?", "a", ("b", "b+1", "a+1"), "The inner declaration creates a separate object that shadows the outer one."),
    ],
    "operators": [
        ("Precedence", 1, "practice", "What is the value of `{a} + {b} * 2`?", "a+b*2", ("(a+b)*2", "a+b+2", "a*b*2"), "Multiplication is evaluated before addition."),
        ("Integer quotient", 1, "practice", "What is the integer result of `{odd} / 2`?", "a", ("a+1", "odd", "1"), "Both operands are integers, so the fractional part is discarded."),
        ("Remainder", 2, "practice", "What is the value of `{odd} % 2`?", "1", ("a", "0", "odd"), "An odd positive integer leaves remainder one on division by two."),
        ("Postincrement", 3, "practice", "What value is assigned to y in `int x = {a}; int y = x++;`?", "a", ("a+1", "a-1", "0"), "Postincrement yields the old value, then increments x."),
        ("Packing", 3, "verification", "A program packs {odd} items in boxes of 2. What does `({odd} + 2 - 1) / 2` report?", "a+1", ("a", "odd", "1"), "Adding one before dividing an odd count accounts for its partially filled box."),
        ("Negative division", 2, "retention", "A report evaluates `-{odd} / 2` with integer operands. What is the result?", "-a", ("-a-1", "a", "1"), "Signed integer division truncates toward zero."),
    ],
    "conditionals": [
        ("Inclusive limits", 1, "practice", "What is x after `int x = {a}; if (x >= {a}) x = {b};`?", "b", ("a", "0", "b+1"), "Greater-than-or-equal includes equality."),
        ("Truth values", 1, "practice", "What is y after `int y = {a}; if (-1) y = {b};`?", "b", ("a", "-1", "0"), "Any nonzero integer condition is true."),
        ("Branch order", 2, "practice", "What is y after `int x = {a}; int y = 0; if (x > 1) y = {b}; else if (x > 0) y = {a};`?", "b", ("a", "0", "a+b"), "Only the first true branch in the chain runs."),
        ("Short-circuit", 3, "practice", "What is x after `int x = {a}; if (0 && ++x) x = {b};`?", "a", ("a+1", "b", "0"), "A false left operand of && prevents evaluation of the right operand."),
        ("Closed range", 2, "verification", "A device enables a feature when `reading > {a} && reading <= {b}`. For reading = {a}, what does the condition yield?", "0", ("1", "a", "b"), "The lower boundary is excluded, so the conjunction is false."),
        ("Fallback logic", 2, "retention", "A handler runs `int code; if ({a} > {b} || {a} == {a}) code = {a}; else code = {b};`. What code is assigned?", "a", ("b", "0", "1"), "Logical OR succeeds if either comparison is true."),
    ],
    "loops": [
        ("Exclusive bound", 1, "practice", "How many iterations does `for (int i = 0; i < {a}; ++i) {{ }}` run?", "a", ("a+1", "a-1", "0"), "The counter visits 0 through the bound minus one."),
        ("Exit control", 1, "practice", "What is x after `int x = {a}; do {{ ++x; }} while (x < 0);`?", "a+1", ("a", "0", "a-1"), "The body executes once before the first condition check."),
        ("Step size", 2, "practice", "How many iterations does `for (int i = 0; i < {odd}; i += 2) {{ }}` run?", "a+1", ("a", "odd", "1"), "The visited indices are the even integers from zero through the largest even number below the bound."),
        ("Break", 3, "practice", "What is count after `int count = 0; for (int i = 0; i < {b}; ++i) {{ if (i == {a}) break; ++count; }}`?", "a", ("a+1", "b", "0"), "The break exits before incrementing count on that iteration."),
        ("Batch loop", 2, "verification", "A device sends a signal on each iteration of `for (int i = {a}; i <= {b}; ++i)`. How many signals are sent?", "b-a+1", ("b-a", "b", "a+b"), "An inclusive integer range contains upper minus lower plus one items."),
        ("Skipped iterations", 3, "retention", "How many packets are processed if `for (int i = 1; i <= {odd}; ++i)` skips processing with `if (i % 2 == 0) continue;`?", "a+1", ("a", "odd", "1"), "continue skips the even indices. The range contains one more odd number than even numbers."),
    ],
    "arrays": [
        ("Zero-based index", 1, "practice", "What is `x[1]` after `int x[] = {{{a}, {b}, {odd}}};`?", "b", ("a", "odd", "0"), "Index one refers to the second element."),
        ("Partial initialization", 1, "practice", "What is `x[1]` after `int x[{a}] = {{{b}}};`?", "0", ("b", "a", "-b"), "Initializer values fill the first elements and the remainder are zero."),
        ("Array length", 2, "practice", "In the same block as `int x[{a}];`, what is `sizeof x / sizeof x[0]`?", "a", ("a-1", "1", "0"), "The total size divided by the size of one member gives the member count."),
        ("Distinct elements", 2, "practice", "After `int x[] = {{{a}, {b}}}; x[0] = x[1] + 1;`, what is x[1]?", "b", ("b+1", "a", "a+1"), "Assigning to index zero leaves index one unchanged."),
        ("Last reading", 3, "verification", "A sensor stores {a} samples in `int samples[{a}]`. Which index accesses the newest sample when values are appended in order across all positions?", "a-1", ("a", "1", "a+1"), "The last valid subscript in a fully populated array is its length minus one."),
        ("Array traversal", 3, "retention", "What is sum after `int x[] = {{{a}, {b}, {odd}}}; int sum = 0; for (int i = 1; i < 3; ++i) sum += x[i];`?", "b+odd", ("a+b+odd", "a+b", "odd"), "The loop starts at index one and sums the second and third elements."),
    ],
    "functions": [
        ("Value parameters", 1, "practice", "Given `void set(int x) {{ x = {b}; }}`, what is n after `int n = {a}; set(n);`?", "a", ("b", "a+b", "0"), "The parameter is a local copy of the argument."),
        ("Return value", 1, "practice", "What does `twice({a})` return if `int twice(int x) {{ return 2 * x; }}`?", "2*a", ("a", "a+1", "0"), "The argument is assigned to x, and the return expression doubles it."),
        ("Argument order", 2, "practice", "What does `diff({b}, {a})` return given `int diff(int left, int right) {{ return left - right; }}`?", "b-a", ("a-b", "a+b", "0"), "Arguments initialize parameters by position."),
        ("Nested calls", 3, "practice", "What does `next(next({a}))` yield with `int next(int x) {{ return x + 1; }}`?", "a+2", ("a+1", "a", "2*a+1"), "The inner return value becomes the outer argument."),
        ("Return assignment", 2, "verification", "A C inventory program runs `n = add(n, {a});` from n = {b}. The function `int add(int amount, int extra) {{ return amount + extra; }}` runs. What is n now?", "a+b", ("b", "a", "b-a"), "The return value is explicitly assigned back to n."),
        ("Early return", 3, "retention", "What does `cap({b})` return if `int cap(int x) {{ if (x > {a}) return {a}; return x; }}`?", "a", ("b", "0", "a+b"), "The first return terminates execution when the input exceeds the limit."),
    ],
    "pointers": [
        ("Dereference", 1, "practice", "What is `*p` after `int x = {a}; int *p = &x;`?", "a", ("a+1", "0", "-a"), "Dereferencing p reads the object whose address was assigned to it."),
        ("Write through pointer", 1, "practice", "What is x after `int x = {a}; int *p = &x; *p = {b};`?", "b", ("a", "0", "b+1"), "Writing through p changes x."),
        ("Reassignment", 2, "practice", "What is x after `int x = {a}, y = {b}; int *p = &x; p = &y; *p = 0;`?", "a", ("b", "0", "a+1"), "Reassigning p changes its target. The write now changes y."),
        ("Array pointer arithmetic", 2, "practice", "What is `*(p + 1)` after `int x[] = {{{a}, {b}, {odd}}}; int *p = x;`?", "b", ("a", "odd", "0"), "Adding one advances p by one int element."),
        ("Output parameter", 3, "verification", "A function `void clear(int *out) {{ *out = {b}; }}` is called with `clear(&count)` when count is {a}. What value remains in count?", "b", ("a", "0", "a+b"), "The pointer value is copied, yet dereferencing it writes to the caller's object."),
        ("Aliasing", 3, "retention", "What is `*q` after `int x = {a}, y = {b}; int *p = &x, *q = p; p = &y; *q += 1;`?", "a+1", ("b", "b+1", "a"), "q still points to x after p is reassigned."),
    ],
    "structures": [
        ("Member access", 1, "practice", "What is `p.y` after `struct Point {{ int x, y; }} p = {{{a}, {b}}};`?", "b", ("a", "0", "a+b"), "Positional initializers follow the declaration order."),
        ("Designated initializer", 2, "practice", "What is `p.x` after `struct Point {{ int x, y; }} p = {{.y = {b}}};`?", "0", ("b", "a", "1"), "The designator initializes y and the remaining member is zero-initialized."),
        ("Structure copy", 2, "practice", "What is `q.x` after `struct P {{ int x; }} p = {{{a}}}, q = p; p.x = {b};`?", "a", ("b", "0", "a+b"), "Initializing q from p copies member values."),
        ("Structure pointer", 3, "practice", "What is `p.x` after `struct P {{ int x; }} p = {{{a}}}; struct P *ptr = &p; ptr->x = {b};`?", "b", ("a", "0", "b+1"), "The arrow operator writes a member of the pointed-to structure."),
        ("Record update", 3, "verification", "Given `struct Stock {{ int count; }} s = {{{a}}}, backup = s; s.count += {b};`, what is `backup.count`?", "a", ("a+b", "b", "0"), "Changing the live record leaves the copied record's member unchanged."),
        ("Indexed records", 3, "retention", "A program initializes `struct Row {{ int score; }} rows[] = {{{{{a}}}, {{{b}}}, {{{odd}}}}};`. What is `rows[2].score`?", "odd", ("a", "b", "0"), "Select the third structure with index two, then read its score."),
    ],
}

# One tag per distractor, in option order before rotation. Shared tags identify
# reasoning that can recur across families within the same topic.
TAGS = {
    "variables": [("Uses stale stored value", "Combines values during assignment", "Assumes a zero reset"), ("Copies an unrelated value", "Copies an unrelated value", "Copies an unrelated value"), ("Rounds instead of truncating", "Retains fractional digits as integer", "Assumes a zero reset"), ("Treats a value copy as an alias", "Combines values during assignment", "Assumes a zero reset"), ("Rounds instead of truncating", "Loses the sign", "Assumes a zero reset"), ("Confuses nested scopes", "Confuses nested scopes", "Confuses nested scopes")],
    "operators": [("Ignores precedence", "Misreads the operator", "Misreads the operator"), ("Rounds instead of truncating", "Uses the dividend as the result", "Confuses quotient and remainder"), ("Confuses quotient and remainder", "Assumes every division is exact", "Uses the dividend as the result"), ("Uses the updated value too soon", "Uses the wrong update direction", "Assumes a zero result"), ("Drops the incomplete group", "Uses the dividend as the result", "Confuses quotient and remainder"), ("Rounds instead of truncating", "Loses the sign", "Confuses quotient and remainder")],
    "conditionals": [("Misreads an inclusive boundary", "Assumes a zero reset", "Adds an implicit increment"), ("Treats a negative integer as false", "Uses the condition as the assigned value", "Assumes a zero reset"), ("Executes the later branch", "Misses a true condition", "Executes both branches"), ("Ignores short-circuit evaluation", "Misses a false condition", "Uses the condition as the assigned value"), ("Misreads an inclusive boundary", "Uses operands as truth results", "Uses operands as truth results"), ("Requires both sides of OR", "Uses the condition as the assigned value", "Uses the condition as the assigned value")],
    "loops": [("Miscounts a range boundary", "Miscounts a range boundary", "Skips the whole loop"), ("Checks a do-while condition too early", "Uses the condition as the assigned value", "Uses the wrong update direction"), ("Miscounts a range boundary", "Ignores the step size", "Stops after one iteration"), ("Counts the break iteration", "Ignores break", "Skips the whole loop"), ("Miscounts a range boundary", "Ignores the starting value", "Combines boundaries as a sum"), ("Miscounts a range boundary", "Ignores continue", "Stops after one iteration")],
    "arrays": [("Uses one-based indexing", "Reads a neighboring index", "Assumes an initialized element is zero"), ("Copies the first initializer everywhere", "Confuses length and element value", "Uses an unrelated value"), ("Confuses last index and length", "Counts a single element", "Assumes an array has no size"), ("Writes to the wrong element", "Reads a neighboring index", "Writes to the wrong element"), ("Confuses last index and length", "Reads a neighboring index", "Confuses last index and length"), ("Ignores the starting index", "Reads a neighboring index", "Misses an iteration")],
    "functions": [("Treats a value copy as an alias", "Combines argument and parameter", "Assumes a zero reset"), ("Ignores the returned expression", "Misreads the operator", "Assumes a zero result"), ("Reverses argument positions", "Misreads the operator", "Assumes a zero result"), ("Ignores the inner call", "Ignores the returned expression", "Misreads the operator"), ("Ignores the returned expression", "Drops an argument", "Misreads the operator"), ("Ignores the early return", "Assumes a zero result", "Combines argument and return values")],
    "pointers": [("Adds an implicit increment", "Assumes a zero reset", "Reads an unrelated value"), ("Misses a write through a pointer", "Assumes a zero reset", "Adds an implicit increment"), ("Confuses pointer targets", "Confuses pointer targets", "Adds an implicit increment"), ("Ignores pointer arithmetic", "Reads a neighboring index", "Assumes a zero result"), ("Misses a write through a pointer", "Assumes a zero reset", "Combines values during assignment"), ("Treats a pointer copy as an alias to the pointer", "Confuses pointer targets", "Misses a write through a pointer")],
    "structures": [("Reverses member order", "Assumes an initialized member is zero", "Combines member values"), ("Ignores the member designator", "Uses an unrelated value", "Assumes true is the default initializer"), ("Treats a value copy as an alias", "Assumes a zero reset", "Combines member values"), ("Misses a write through a pointer", "Assumes a zero reset", "Adds an implicit increment"), ("Treats a value copy as an alias", "Confuses a delta with a member value", "Assumes a zero reset"), ("Reads a neighboring index", "Uses one-based indexing", "Assumes an initialized member is zero")],
}

# Additional held-out applications vary the operation as well as the numeric inputs.
EXTRA = {
    "variables": [
        ("Fractional operands", 3, "verification", "A planner stores `int n = {a}.75 + 1.5;`. What is n?", "a+2", ("a+1", "a+3", "a"), "The double expression is evaluated before the final truncation."),
        ("Value snapshot", 2, "verification", "A recorder uses `int now = {a}; int saved = now + 1; now = {b};`. What is saved?", "a+1", ("b", "b+1", "a"), "The saved integer records the result of the expression at assignment time."),
        ("Successive conversions", 3, "retention", "A calibration routine uses `int n = {a}.75; double d = n + 0.5;`. What is d?", "a+0.5", ("a+1.25", "a", "a+1.5"), "The first conversion truncates before the second expression runs."),
        ("Independent counters", 2, "retention", "A recorder executes `int n = {a}, last = {b}; last = n; n += 2;`. What is last?", "a", ("a+2", "b", "b+2"), "Assignment copies the value, and later changes to n leave last alone."),
    ],
    "operators": [
        ("Mixed quotient", 3, "verification", "A reporting expression is `{odd} / 2 + 0.5`. What is its value?", "a+0.5", ("a+1.0", "a", "odd+0.5"), "The division takes place with integer operands before addition with double."),
        ("Position within a group", 2, "verification", "A ring buffer uses index `({odd} + 2) % 4`. What index does it use?", "(odd+2)%4", ("2", "4", "odd"), "Add the offset first, then take the remainder on division by four."),
        ("Capacity threshold", 3, "retention", "A file estimate evaluates `{b} - {a} * 2 + 1`. What value does it yield?", "b-a*2+1", ("(b-a)*2+1", "b-a+3", "b-(a*2+1)"), "Evaluate multiplication first, then apply subtraction and addition left to right."),
        ("Arithmetic update", 2, "retention", "A counter runs `int n = {a}, saved = ++n + 2;`. What is saved?", "a+3", ("a+2", "a+1", "a"), "Prefix increment updates the stored value before yielding its value."),
    ],
    "conditionals": [
        ("Ordered thresholds", 3, "verification", "A status handler has `int x = {b}, code; if (x > {a}) code = {a}; else if (x > 0) code = {b}; else code = 0;`. Which code is assigned?", "a", ("b", "0", "a+b"), "The first matching threshold picks the only branch executed."),
        ("Guard expression", 3, "verification", "Given `int x = {a}, status; if (x > 0 || ++x > {b}) status = x;`, what is status after the branch?", "a", ("a+1", "b", "0"), "The true left operand makes the right operand unnecessary."),
        ("Nested decisions", 3, "retention", "A recorder runs `int x = {a}, status = 0; if (x > 0) {{ if (x > {b}) status = {b}; else status = {a}; }}`. What is status?", "a", ("b", "0", "a+b"), "The outer test passes and the inner test enters its else branch."),
        ("Exact match", 2, "retention", "A gate accepts input `x != {a} && x < {b}`. What result does this expression yield for x = {a}?", "0", ("1", "a", "b"), "The inequality is false at equality, making the conjunction false."),
    ],
    "loops": [
        ("Counting down", 2, "verification", "A timer beeps while `for (int n = {odd}; n >= 1; n -= 2)` runs. How many beeps occur?", "a+1", ("a", "odd", "1"), "The descending odd sequence includes one and contains a plus one elements."),
        ("Budget exhaustion", 3, "verification", "Given `int budget = {odd}, used = 0; while (budget >= 2) {{ budget -= 2; ++used; }}`, what is used?", "a", ("a+1", "1", "odd"), "Each complete unit uses two. A remainder of one stops the loop."),
        ("Nested loop count", 3, "retention", "A check runs once in the inner body of `for (int i = 0; i < {a}; ++i) for (int j = 0; j < 2; ++j)`. How many checks run?", "2*a", ("a", "a+2", "2*(a+1)"), "Each of the a outer iterations has two inner iterations."),
        ("Repeat until bound", 2, "retention", "Given `int n = {a}; do {{ n += 2; }} while (n < {a} + 1);`, what value does n finish with?", "a+2", ("a", "a+1", "a+4"), "The body adds two once, making the next condition false."),
    ],
    "arrays": [
        ("Reading an overwritten index", 2, "verification", "A filter uses `int v[] = {{{a}, {b}, {odd}}}; v[2] = v[0] + 1;`. What is the final v[2]?", "a+1", ("a", "b", "odd"), "The third element receives the first element plus one."),
        ("Count from total bytes", 3, "verification", "In the scope where `int v[{a}];` is declared, what does `sizeof v / sizeof *v - 1` return as the last index?", "a-1", ("a", "a+1", "1"), "The size ratio recovers the number of elements. Subtract one for the final index."),
        ("Index from data", 3, "retention", "A lookup uses `int v[] = {{2, {a}, {b}}};`. What is `v[v[0]]`?", "b", ("a", "2", "0"), "The inner subscript produces two, selecting the third element."),
        ("Partial array update", 2, "retention", "Given `int v[{a}] = {{{b}}}; v[1] += 2;`, what is v[1]?", "2", ("b", "b+2", "0"), "The second element starts at zero and is incremented by two."),
    ],
    "functions": [
        ("Result used as another argument", 3, "verification", "Given `int f(int x) {{ return x + 2; }}` and `int g(int x) {{ return 3*x; }}`, what is `g(f({a}))`?", "3*(a+2)", ("3*a+2", "a+2", "3*a"), "The outer call triples the inner call's complete result."),
        ("Returned comparison", 2, "verification", "Given `int eligible(int score, int limit) {{ return score >= limit; }}`, what is `eligible({a}, {a})`?", "1", ("0", "a", "-1"), "Equality satisfies the comparison and a true relational expression yields one."),
        ("Parameter shadowing", 3, "retention", "Given file-scope `int n = {a}; int f(int n) {{ return n + 1; }}`, what is `f({b})`?", "b+1", ("a+1", "b", "a"), "The name inside f refers to the parameter initialized by the caller."),
        ("Discarded return", 2, "retention", "A caller executes `int n = {a}; update(n);` where `int update(int x) {{ return x + 2; }}`. What is n after the call?", "a", ("a+2", "a+1", "0"), "The value returned by update is discarded and no assignment changes n."),
    ],
    "pointers": [
        ("Pointer cursor", 3, "verification", "A cursor runs `int v[] = {{{a}, {b}, {odd}}}; int *p = &v[2]; --p;`. What is *p?", "b", ("odd", "a", "b-1"), "Decrementing p moves to the preceding element without changing its value."),
        ("Indirect copy", 3, "verification", "A routine runs `int x = {a}, y = {b}; int *p = &x, *q = &y; *p = *q + 1;`. What is x?", "b+1", ("a", "a+1", "b"), "The value read through q is incremented and stored through p."),
        ("Combined offset", 3, "retention", "What is `*(p - 1)` after `int v[] = {{{a}, {b}, {odd}}}; int *p = &v[2];`?", "b", ("a", "odd", "b-1"), "Subtract one element from the address of the last array entry."),
        ("Value read before write", 2, "retention", "Given `int x = {a}; int *p = &x; int snapshot = *p; *p += {b};`, what is snapshot?", "a", ("a+b", "b", "0"), "Dereferencing in the initializer copies the current integer into snapshot."),
    ],
    "structures": [
        ("Read through record pointer", 2, "verification", "Given `struct Pair {{ int a, b; }} x = {{{a}, {b}}}; struct Pair *p = &x;`, what is `p->a + 1`?", "a+1", ("b+1", "a", "a+b"), "Read the first named member through the pointer, then add one."),
        ("Named fields and order", 2, "verification", "Given `struct Point {{ int x, y; }} p = {{.y = {a}, .x = {b}}};`, what is `p.x - p.y`?", "b-a", ("a-b", "a+b", "0"), "Named designators determine the member values even when their order is reversed."),
        ("Member update through an array", 3, "retention", "Given `struct P {{ int n; }} rows[] = {{{{{a}}}, {{{b}}}}}; struct P *p = rows; (p+1)->n += 1;`, what is rows[1].n?", "b+1", ("b", "a+1", "a"), "The advanced pointer targets the second record and increments its n field."),
        ("Snapshot after member change", 3, "retention", "Given `struct P {{ int x, y; }} p = {{{a}, {b}}}, q = p; p.x = p.y;`, what is `q.y - q.x`?", "b-a", ("0", "a-b", "a+b"), "q retains the original fields after p changes."),
    ],
}
for topic, applications in EXTRA.items():
    FAMILIES[topic].extend(applications)
    TAGS[topic].extend(
        {
            "variables": ("Uses the wrong conversion or stored value", "Uses the wrong conversion or stored value", "Drops an update"),
            "operators": ("Uses the wrong evaluation order", "Confuses quotient and remainder", "Uses the wrong evaluation order"),
            "conditionals": ("Executes the wrong branch", "Uses the condition as the assigned value", "Uses the wrong boundary or branch"),
            "loops": ("Miscounts a range boundary", "Ignores the loop condition or update", "Miscounts a range boundary"),
            "arrays": ("Reads a neighboring index", "Confuses last index and length", "Misses an element initialization or update"),
            "functions": ("Ignores the returned expression", "Misreads argument or return values", "Assumes a zero result"),
            "pointers": ("Confuses pointer targets", "Misses a write through a pointer", "Reads a neighboring index"),
            "structures": ("Reverses member order", "Reads a neighboring index", "Combines member values"),
        }[topic] for _ in applications
    )
