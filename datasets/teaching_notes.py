"""Short transferable examples, with a second example and explicit limits for each rule."""

# Worked transfers for advanced lessons. These examples remain outside every graded pool.
TRANSFER_EXAMPLES = {
    "variables": (
        "A counter starts at 4. Save its value, add 3 to the counter, then replace the counter with twice the saved value. What remains?",
        (
            "The saved integer still holds 4 after the counter reaches 7.",
            "The final assignment reads the snapshot and stores 8 in the counter.",
        ),
    ),
    "operators": (
        "A C program stores 7 / 2 in a double and later doubles it. Will it recover 7?",
        (
            "Both operands of the division are integers, giving 3 before assignment.",
            "The double holds 3.0, so doubling gives 6.0. Using 7.0 / 2 would preserve the half.",
        ),
    ),
    "conditionals": (
        "A discount routine first checks whether a price is at least 50, then checks for at least 100 in an else-if. Why does a price of 120 receive the smaller discount?",
        (
            "120 satisfies the first condition, which prevents evaluating the second.",
            "Check the larger threshold first and trace 49, 50, 99 and 100 to verify both boundaries.",
        ),
    ),
    "loops": (
        "An outer loop visits 1, 2 and 3. The inner loop runs once per positive integer strictly below the outer value. How many inner iterations occur?",
        (
            "The three inner counts are 0, 1 and 2.",
            "Adding these counts gives 3. Multiplying the loop bounds would count pairs that never occur.",
        ),
    ),
    "arrays": (
        "Shift [4, 7, 9] right by one place in the same array, keeping its first element. Which write should happen first?",
        (
            "Copy index 1 into index 2 while index 1 still holds 7.",
            "Then copy index 0 into index 1. The result is [4, 4, 7]. A left-to-right copy would repeat 4 in every slot.",
        ),
    ),
    "functions": (
        "A C function increments its integer argument and returns it. A caller calls it twice on the same variable, initially 8, and discards both results. What changes?",
        (
            "Each call receives a new copy of 8 and returns 9.",
            "The caller still holds 8. Assigning the first return value before the second call would give the second call a different input.",
        ),
    ),
    "pointers": (
        "Two pointers initially refer to the same integer x. Reassign the second pointer to y and write 12 through the first. Which object changes?",
        (
            "Reassigning the second pointer changes only the address stored in that pointer.",
            "The first still points to x, so x becomes 12 and y keeps its previous value.",
        ),
    ),
    "structures": (
        "A C structure has an integer count and a pointer to an integer. Copy the structure, increase the copied count, then write through the copied pointer.",
        (
            "The integer count is copied by value, so the original count stays the same.",
            "The two pointer members still identify the same live integer. Both structures can observe the new pointee value.",
        ),
    ),
    "py-arithmetic": (
        "Split −7 into a quotient and remainder with divisor 3 in Python.",
        (
            "Floor division rounds down, so the quotient is −3.",
            "Choose the remainder that restores the input: 3 × (−3) + 2 = −7, so the remainder is 2.",
        ),
    ),
    "py-index": (
        "For a three-item list, someone proposes its length as the last positive index. Check the proposal against negative indexing.",
        (
            "Positive indices run from 0 through 2, so index 3 raises IndexError.",
            "Index −1 translates to 3 − 1 = 2 and reads the final item.",
        ),
    ),
    "py-ranges": (
        "Predict list(range(8, 1, -3)) and decide whether changing the stop to 2 changes the result.",
        (
            "With stop 1 the values are 8, 5 and 2. The next value is already below the stop.",
            "Stop 2 excludes 2 itself, leaving 8 and 5.",
        ),
    ),
    "py-slices": (
        "Compare s[::-1] with s[3:-1:-1] when s is 'abcd'.",
        (
            "The omitted negative-step stop in the first slice allows the traversal through index 0, producing 'dcba'.",
            "The explicit −1 in the second slice names index 3. The start and exclusive stop coincide, producing an empty string.",
        ),
    ),
    "py-functions": (
        "A Python function appends 2 to a list argument, then assigns a fresh empty list to its parameter. A caller passes [1]. What does the caller see?",
        (
            "Appending mutates the shared list to [1, 2].",
            "Rebinding the local parameter leaves the caller's reference pointing at [1, 2].",
        ),
    ),
    "db-cardinality": (
        "A column holds A, A, B and NULL. Compare SELECT DISTINCT with COUNT(DISTINCT column).",
        (
            "SELECT DISTINCT returns three rows, one for each of A, B and NULL.",
            "COUNT(DISTINCT column) ignores NULL and returns 2.",
        ),
    ),
    "db-null": (
        "A table has three rows with scores 6, NULL and 12. Compare AVG(score) with SUM(score) divided by the full row count.",
        (
            "AVG uses two non-NULL inputs and returns 18 / 2 = 9.",
            "Dividing the same sum by all three rows gives 6, which treats the missing value like zero in the denominator.",
        ),
    ),
    "db-groups": (
        "Teams A and B have scores [2, 8] and [5, 5]. Compare filtering scores above 5 before grouping with filtering group totals above 5.",
        (
            "A WHERE score > 5 filter keeps only the 8, leaving one group.",
            "Grouping first gives two totals of 10. HAVING SUM(score) > 5 keeps both groups.",
        ),
    ),
    "db-joins": (
        "Two customers have respectively two and zero matching orders. How do COUNT(*) and COUNT(order_id) differ after a LEFT JOIN by customer?",
        (
            "The join produces two matches for the first customer and one NULL-extended row for the second.",
            "Grouped COUNT(*) gives 2 and 1. Counting the non-NULL order key gives 2 and 0.",
        ),
    ),
    "db-transactions": (
        "Inside one transaction, add 5 to a balance, create a savepoint, then subtract 2. Roll back to the savepoint and commit.",
        (
            "Rolling back to the savepoint reverses only the subtraction.",
            "Commit preserves the earlier increase. A starting balance of 10 ends at 15.",
        ),
    ),
    "ml-split": (
        "A dataset contains ten readings from each patient. How would a random row split distort an evaluation meant to predict on new patients?",
        (
            "Readings from one patient could appear in both sets and share patient-specific signals.",
            "Split by patient before fitting or preprocessing, then evaluate on patients held out as a group.",
        ),
    ),
    "ml-errors": (
        "A screening model detects 8 of 10 positive cases and flags 6 additional negative cases. Why do recall and precision differ?",
        (
            "Recall uses all actual positive cases, giving 8 / 10.",
            "Precision uses all 14 positive predictions, giving 8 / 14. The six false positives affect this denominator.",
        ),
    ),
    "ml-loss": (
        "Two models have residuals [0, 4] and [2, 2]. Which does mean squared error prefer?",
        (
            "The mean absolute errors tie at 2.",
            "Mean squared errors are (0 + 16) / 2 = 8 and (4 + 4) / 2 = 4. The second model avoids the larger single miss.",
        ),
    ),
    "ml-scale": (
        "Training values span 10 to 20. A held-out value is 25. Where does the training min–max transform place it?",
        (
            "Fit the transform only on training data and compute (25 − 10) / (20 − 10) = 1.5.",
            "A held-out value can lie outside [0, 1]. Recomputing the range on the held-out set would change the evaluation procedure.",
        ),
    ),
    "ml-knn": (
        "At query (0, 0), candidate A is (3, 0) and B is (0, 2). How does halving the scale of the first coordinate affect Euclidean nearest neighbor?",
        (
            "The original distances are 3 and 2, so B is nearer.",
            "After the scale change, A is at distance 1.5 and B remains at 2. The predicted neighbor switches to A.",
        ),
    ),
    "net-bytes": (
        "A 1,000-byte payload receives a 40-byte header. How much link time does the complete packet occupy at 8 Mb/s, ignoring other overhead?",
        (
            "Add the header before converting units: 1,040 bytes equal 8,320 bits.",
            "Divide by 8,000,000 bits/s to obtain 0.00104 seconds, or 1.04 ms.",
        ),
    ),
    "net-delay": (
        "A 2,000-bit packet crosses two 1 Mb/s store-and-forward links. Each link adds 3 ms propagation. When does the last bit arrive?",
        (
            "Serializing all bits takes 2 ms per link, and the router waits for the full packet.",
            "With no queuing or processing delay, add both link totals: 2 × (2 + 3) = 10 ms.",
        ),
    ),
    "net-prefix": (
        "An IPv4 address ends in .130 inside a /26 block. Find its block within the enclosing /24.",
        (
            "Six host bits give blocks of 64 addresses starting at .0, .64, .128 and .192.",
            "The address lies in .128 through .191, with .128 as the network address.",
        ),
    ),
    "net-tcp": (
        "A receiver expects byte 1000 and first receives bytes 1100–1199, then 1000–1099. What cumulative acknowledgments can it send if it buffers both ranges?",
        (
            "Before the gap is filled, the next missing byte is still 1000.",
            "Once the two ranges are contiguous, the next missing byte is 1200 and the cumulative acknowledgment can advance to 1200.",
        ),
    ),
    "net-window": (
        "A sender may have 12 kB outstanding and currently has 9 kB unacknowledged. A cumulative ACK covers 4 kB. How much can it send now if both window limits stay fixed?",
        (
            "Outstanding data falls from 9 to 5 kB.",
            "The remaining headroom is 12 − 5 = 7 kB, including both the earlier 3 kB and the 4 kB just freed.",
        ),
    ),
}

# Foundation | worked example | contrasting example | useful rule and its scope
NOTES = {
    "variables": (
        "A variable names a place where a value can be stored.",
        "A score starts at 7. Assign 4 to it and the next read gives 4.",
        "Copy 7 into another integer before changing the score. That copy still contains 7.",
        "Draw a box per object. This only works if two names do not point to the same object.",
    ),
    "operators": (
        "An operator tells the computer which calculation to perform on its inputs.",
        "Two integer operands in C give 9 / 4 = 2. Two complete groups fit.",
        "With 9.0 / 4, the floating operand keeps the fraction and the result is 2.25.",
        "Mark the operand types before calculating. A cast after integer division cannot restore a fraction.",
    ),
    "conditionals": (
        "A condition chooses a path by testing whether an expression is true.",
        "With a pass mark of 5, score >= 5 accepts 5 itself.",
        "With score > 5, a score of 5 goes down the other branch.",
        "Test below, at and above each boundary. Check branch order when several conditions overlap.",
    ),
    "loops": (
        "A loop repeats its body while its test permits another iteration.",
        "Starting at i=1, while i<4 with one increment visits 1, 2 and 3.",
        "Start at 4 with the same while test. The first test fails and the body runs zero times.",
        "Write test, body, update in order. A do-while checks after the body.",
    ),
    "arrays": (
        "An array stores several elements of the same type in numbered slots. The first slot is zero.",
        "In int a[4]={8,3}, slots 0 and 1 hold 8 and 3. The remaining initialized-array slots hold 0.",
        "In int b[]={4,9,2}, b[2] reads the third slot, which holds 2.",
        "Write indices above values. Omitted initializer elements become zero, but a local uninitialized array has no such guarantee.",
    ),
    "functions": (
        "A function takes arguments, works with its parameters and may return a result.",
        "A C function receiving int n gets a copy. Adding 1 to its local 3 leaves the caller's integer at 3.",
        "Return n+1 and assign that returned value in the caller. The caller now stores 4.",
        "Separate the local parameter from the returned result. Writing through a valid pointer can affect the caller.",
    ),
    "pointers": (
        "A pointer stores an address. Dereferencing it accesses the object at that address.",
        "If p=&x and x=5, then *p=8 stores 8 in x.",
        "If q=p, writing through q also changes x because the two pointers contain the same address.",
        "Draw arrows from pointers to live objects. An address must be valid for the operation.",
    ),
    "structures": (
        "A structure groups named members into one value.",
        "Copy a structure containing int count=6 into b. Setting b.count to 2 leaves the original count at 6.",
        "Copy a structure containing a pointer. The pointer is copied, so both may still refer to the same object.",
        "Distinguish copying a member from copying what a pointer member refers to.",
    ),
    "py-arithmetic": (
        "An expression combines values. Grouping and operator precedence decide which operation happens first.",
        "In 3 + 4 * 2, make two groups of four, then add three to get 11.",
        "In (3 + 4) * 2 the parentheses make seven first, so the result is 14.",
        "Group expressions explicitly. Floor division of a negative value rounds down.",
    ),
    "py-index": (
        "A list contains ordered slots. An index selects one slot.",
        "For a=[6,8,5], a[1] selects 8 because counting starts at 0.",
        "a[-1] selects 5 because negative indexing starts from the end.",
        "Label slots from zero and from minus one at the right. A single out-of-range index raises an error.",
    ),
    "py-ranges": (
        "A range is a sequence of integers. It includes its start and stops before its stop value.",
        "range(2,8,2) visits 2, 4 and 6. Adding another step would reach the excluded stop.",
        "range(6,1,-2) visits 6, 4 and 2. The next value, zero, crosses the stop.",
        "Write the first value and keep adding the step. Check its sign before deciding if the range is empty.",
    ),
    "py-slices": (
        "A slice selects part of a sequence using start, stop and step.",
        "For a=[7,8,9,10], a[1:3] returns [8,9]. Slot 3 is excluded.",
        "a[::-1] reads the same values in reverse order to produce [10,9,8,7].",
        "Mark the excluded stop first. A negative step changes the default bounds.",
    ),
    "py-functions": (
        "A call binds argument values to parameter names and runs the function until it returns.",
        "If double(x) returns x+x, double(3) returns 6 to its caller.",
        "Calling double(double(2)) first produces 4, then 8.",
        "Trace a separate frame for each call. Mutable arguments may be shared between frames.",
    ),
    "db-cardinality": (
        "Cardinality is a count of rows. A projection can keep duplicates unless DISTINCT is specified.",
        "Rows with keys 1,1,3 give COUNT(*) = 3 and COUNT(DISTINCT key) = 2.",
        "After WHERE key=1, two rows remain even though both show the same value.",
        "Count rows after filtering. COUNT(column) also excludes NULL values.",
    ),
    "db-null": (
        "NULL represents missing information. A comparison with NULL normally produces unknown.",
        "For values 2, NULL, 6, COUNT(*) counts three rows while COUNT(value) counts two known values.",
        "AVG(value) uses the two known values: (2+6)/2 = 4.",
        "Use IS NULL to find missing values. Replacing NULL with zero changes sums or averages in some queries.",
    ),
    "db-groups": (
        "GROUP BY creates one group per distinct grouping key; aggregates summarize each group.",
        "Sales A:2, A:5, B:3 become A:7, B:3 with SUM(amount) grouped by seller.",
        "HAVING SUM(amount)>4 retains A after grouping; WHERE amount>4 retains only the individual sale of 5 before grouping.",
        "Filter rows with WHERE, groups with HAVING. Check which quantity is being compared.",
    ),
    "db-joins": (
        "A join combines rows by matching a condition on both tables.",
        "If two orders match customer 7, joining that customer to orders produces two rows.",
        "A customer with no orders produces no inner-join row. A left join preserves that customer once.",
        "Count matching pairs per key. Keys with duplicates on both sides multiply.",
    ),
    "db-transactions": (
        "A transaction groups changes so they can be committed or rolled back together.",
        "Start with 20, subtract 3 inside a transaction, then roll back. The stored balance returns to 20.",
        "Commit the subtraction instead and a later transaction reads 17, absent other changes.",
        "Draw a boundary at each commit. Rollback cannot undo an earlier committed transaction.",
    ),
    "ml-split": (
        "Training data fits parameters, validation data helps choose settings, and test data measures performance on unseen cases.",
        "A split of 12, 4 and 4 records contains 20 records. The test share is 4/20 = 20%.",
        "If each patient contributes two records, keep both in one partition so patient-specific clues cannot cross the split.",
        "Identify the unit being counted. Records and independent people may have different totals.",
    ),
    "ml-errors": (
        "Compare a predicted class with the actual class. A false positive is an alert for a negative case.",
        "With 3 true alerts and 1 false alert, precision is 3/(3+1) = 75%.",
        "With the same 3 true alerts and 2 missed positives, recall is 3/(3+2) = 60%.",
        "Ask which group forms the denominator: issued alerts for precision, actual positives for recall. Zero denominators need explicit handling.",
    ),
    "ml-loss": (
        "Loss measures how far a prediction is from its target. Squaring makes either sign contribute a positive error.",
        "Predict 3 and 7 for targets 2 and 5. Errors are 1 and 2. Mean squared error is (1+4)/2 = 2.5.",
        "Predict 1 for a target of 2. The error is −1 and its square is 1.",
        "Subtract, square, then average for MSE. Averaging before squaring can cancel opposite errors.",
    ),
    "ml-scale": (
        "Scaling changes the units of a feature so values can be compared on a chosen scale.",
        "With minimum 2 and maximum 10, map 6 to (6−2)/(10−2) = 0.5.",
        "Using the same training range, 14 maps to 1.5. An unseen value can fall outside the original range.",
        "Fit scaling on training data. If maximum equals minimum, choose a constant-feature convention.",
    ),
    "ml-knn": (
        "Nearest-neighbor prediction uses labels or values from the closest training observations.",
        "On a number line, 6 is one unit from 5 and three from 9. With k=1 the label at 5 wins.",
        "With k=3 and nearest labels A,B,B, an unweighted majority vote returns B.",
        "Sort distances before voting. Scaling, distance ties and neighbor weighting can change the outcome.",
    ),
    "net-bytes": (
        "Eight bits make one byte. Network line rates usually measure bits per second.",
        "Sending 500 bytes at 2000 bits/s takes 500×8/2000 = 2 seconds of transmission time.",
        "At the same speed, 250 bytes takes 1 second, before propagation or headers.",
        "Write units next to each number. Decimal kB and binary KiB differ.",
    ),
    "net-delay": (
        "Transmission delay puts bits onto a link. Propagation delay is the signal's travel time.",
        "An 800-bit packet at 400 bits/s needs 2 s to transmit. Add 0.1 s propagation for the last bit to arrive at 2.1 s.",
        "Across two identical store-and-forward links, one packet takes 2×2.1 = 4.2 s, ignoring queuing.",
        "Draw the last bit crossing each link. Pipelined packets can overlap across links.",
    ),
    "net-prefix": (
        "An IPv4 address has 32 bits. A prefix fixes network bits and leaves host bits variable.",
        "A /29 leaves 32−29=3 host bits. Three binary choices of position give 2³=8 addresses.",
        "Splitting a /28 into /30 blocks borrows two more bits and yields four blocks of four addresses.",
        "Count total addresses first. Traditional usable-host subtraction has exceptions for /31 and /32.",
    ),
    "net-tcp": (
        "TCP numbers bytes. A cumulative ACK names the next byte the receiver expects in order.",
        "A segment starting at byte 100 carrying 4 bytes covers 100–103. The next expected byte is 104.",
        "If 100–103 is missing but 104–107 arrives, the cumulative ACK can still indicate 100.",
        "Draw a half-open byte interval. SYN and FIN also consume sequence space.",
    ),
    "net-window": (
        "A sending window bounds how much data may be outstanding before acknowledgments arrive.",
        "A 6000-byte window with 2000 bytes in flight has room for 4000 more, if other limits allow.",
        "With receiver window 6000 and congestion window 3000, the smaller limit allows only 3000 outstanding bytes.",
        "Use the tighter limit before subtracting in-flight data. Loss recovery and window changes can alter the allowance.",
    ),
}

# Focused counterexamples for distractors that name an operation rather than a misconception.
FOCUS = {
    "studio-py-functions-21-0": (
        "Consider def remember(x, bag=[]). The list is created when Python defines remember. If the first call appends 4, a second call that omits bag starts with [4], even if you rename bag.",
        "Use a default of None. Inside the function, create [] when bag is None. Two independent calls now create two distinct lists.",
        "Ask when the object is created. An immutable default such as 0 is safe here because it cannot accumulate list mutations.",
    ),
    "studio-py-functions-20-0": (
        "A function that prints 7 displays a value on screen. Assign its result to x and x holds None if the function reaches its end.",
        "A function that returns 7 lets the caller use that number in 7 + 1 without printing anything.",
        "Separate what the function displays from what it returns. A bare return also returns None.",
    ),
    "studio-db-cardinality-20-0": (
        "Pair two colors with three sizes. A CROSS JOIN produces six pairs because each color appears with every size.",
        "One color paired with zero available sizes produces zero rows.",
        "Multiply the two row counts for an unfiltered Cartesian product. A filtering condition can reduce it.",
    ),
    "studio-db-joins-21-0": (
        "After a LEFT JOIN, a customer with no orders still has one output row. Its order ID is NULL. COUNT(*) gives 1 while COUNT(order_id) gives 0.",
        "A customer with two matching non-NULL order IDs contributes two to either count.",
        "Count the matched side’s non-NULL key. Counting a nullable attribute can miss real orders.",
    ),
    "studio-conditionals-20-0": (
        "Try x=25. The first comparison in 10 <= x <= 20 becomes 1 in C. Then 1 <= 20 succeeds, even though 25 is outside the interval.",
        "Using x >= 10 && x <= 20, the second comparison fails for 25 and both checks succeed for 10.",
        "Write a comparison for each boundary and combine them. C and Python treat chained comparisons differently.",
    ),
    "studio-loops-21-0": (
        "Start a counter at 9 and use a do-while loop that increments it and repeats while it is below 5. Its first action changes 9 to 10; then the test stops it.",
        "Put the same test before the body in a while loop. Starting at 9, the body never executes.",
        "Mark the first test on a timeline. break and return can leave a loop earlier.",
    ),
    "studio-py-ranges-21-0": (
        "A step of zero would leave the next value equal to the current value. Python rejects range(5,0,0) immediately with ValueError.",
        "A step of −2 makes progress: range(5,0,-2) visits 5, 3 and 1.",
        "A nonzero step is required even when the range would otherwise be empty.",
    ),
    "studio-py-index-20-0": (
        "Put three names in a list. Its length is 3 but its occupied slots are 0, 1 and 2. A read at index 3 raises IndexError.",
        "An end bound in a slice may equal the length: a[0:3] returns those three occupied slots.",
        "Separate a single index from an exclusive slice boundary. They have different out-of-range rules.",
    ),
    "studio-db-groups-20-0": (
        "Suppose two rows belong to A and one belongs to B. GROUP BY creates groups of sizes 2 and 1. HAVING COUNT(*) > 1 keeps A.",
        "WHERE department='B' operates earlier; it removes A’s rows before any counts exist.",
        "Count after grouping, then filter group results with HAVING.",
    ),
    "studio-net-prefix-0-0": (
        "Think of the 32 address bits as labeled boxes. In a /28, 28 boxes are fixed and the four remaining boxes can vary.",
        "For a /30 network two boxes vary. Those two bits have four possible combinations: 00, 01, 10 and 11.",
        "Subtract the prefix length from 32 to count bits. Raise two to that result only when counting addresses.",
    ),
}
