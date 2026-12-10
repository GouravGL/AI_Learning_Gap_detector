"""Repository-authored practice cases. @ is a small integer parameter, never learner input.

Each entry specifies a distinct task, a program or word problem, a reasoning step and
an answer formula. The build verifies every parameter against a separate oracle.
C bodies have stdio available; a vertical bar separates file-scope definitions.
"""

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Case:
    objective: str
    body: str
    reasoning: str
    answer: Callable[[int], int]


C = Case
CASES = {
    "variables": [
        C(
            "Read an initialized local variable",
            'int price=@; int copy=price; printf("%d",copy);',
            "Assignment copies the current integer value into a separate object.",
            lambda n: n,
        ),
        C(
            "Trace a saved value across updates",
            'int x=@, before=x; x+=3; printf("%d",x+before);',
            "The original snapshot survives the update. Add the new and original values.",
            lambda n: 2 * n + 3,
        ),
        C(
            "Distinguish shadowed state from outer state",
            'int x=@, total=x; { int x=total+2; total+=x; } printf("%d",total-x);',
            "The inner x adds two to the outer value. After its block ends, the subtraction reads the outer x.",
            lambda n: n + 2,
        ),
    ],
    "operators": [
        C(
            "Find the integer quotient",
            'int pieces=2*@+1; printf("%d",pieces/2);',
            "Integer division of positive values discards a remaining half.",
            lambda n: n,
        ),
        C(
            "Combine a quotient and remainder",
            'int a=3*@+2; printf("%d",a/3+a%3);',
            "The quotient counts complete groups of three. Add the two leftovers.",
            lambda n: n + 2,
        ),
        C(
            "Trace short-circuit evaluation with a side effect",
            'int x=@; int a=(0 && ++x); int b=(x>0 || ++x); printf("%d",x+a+b);',
            "Both right operands are skipped. The first logical result is zero and the second is one.",
            lambda n: n + 1,
        ),
    ],
    "conditionals": [
        C(
            "Choose a branch at its boundary",
            'int x=@, bonus=0; if(x>=@) bonus=2; printf("%d",x+bonus);',
            "Equality satisfies the inclusive comparison, so the bonus applies.",
            lambda n: n + 2,
        ),
        C(
            "Trace two successive decisions",
            'int x=@; if(x>1) x+=3; if(x>@+1) x-=1; printf("%d",x);',
            "The second comparison reads x after the first update.",
            lambda n: n + 2,
        ),
        C(
            "Identify which if owns the else",
            'int x=@, fee=1; if(x>1) { if(x%2==0) fee=3; else fee=5; } printf("%d",x+fee);',
            "The inner decision assigns the fee by parity after the outer condition succeeds.",
            lambda n: n + (3 if n % 2 == 0 else 5),
        ),
    ],
    "loops": [
        C(
            "Count visits to an exclusive bound",
            'int c=0; for(int i=1;i<@;++i) ++c; printf("%d",c);',
            "The counter visits one through the bound minus one.",
            lambda n: n - 1,
        ),
        C(
            "Sum the first positive indices",
            'int s=0; for(int i=1;i<=@;++i) s+=i; printf("%d",s);',
            "Add each index from one up to and including the bound.",
            lambda n: n * (n + 1) // 2,
        ),
        C(
            "Count pairs after excluding diagonal cases",
            'int pairs=0; for(int i=0;i<@;++i) for(int j=0;j<=i;++j) if(j!=i) ++pairs; printf("%d",pairs);',
            "Row i contributes i pairs after removing its diagonal. Sum the row counts.",
            lambda n: n * (n - 1) // 2,
        ),
    ],
    "arrays": [
        C(
            "Read a zero-based array position",
            'int a[]={@, 2*@, @+1}; printf("%d",a[1]);',
            "Index one selects the second initializer.",
            lambda n: 2 * n,
        ),
        C(
            "Trace a write using a neighboring slot",
            'int a[]={@, 2, 4}; a[1]+=a[0]; printf("%d",a[1]+a[2]);',
            "Update slot one using slot zero, then add the unchanged last slot.",
            lambda n: n + 6,
        ),
        C(
            "Trace overlapping writes in a forward shift",
            'int a[]={@,2,9}; for(int i=1;i<3;++i) a[i]=a[i-1]; printf("%d",a[1]+a[2]);',
            "Each read sees the preceding write. Both destinations acquire the original first value.",
            lambda n: 2 * n,
        ),
    ],
    "functions": [
        C(
            "Read a returned value",
            'static int fee(int x){return x+2;}|printf("%d",fee(@));',
            "The argument binds to x and the returned value includes the fee.",
            lambda n: n + 2,
        ),
        C(
            "Compose two function calls",
            'static int f(int x){return 2*x-1;}|printf("%d",f(f(@)));',
            "Use the inner result as the input to the outer call.",
            lambda n: 4 * n - 3,
        ),
        C(
            "Accumulate a recursive return",
            'static int f(int x){return x<=1?1:x+f(x-1);}|printf("%d",f(@));',
            "The base case returns one. Each waiting call adds its own argument.",
            lambda n: n * (n + 1) // 2,
        ),
    ],
    "pointers": [
        C(
            "Read through a pointer",
            'int a=@; int *p=&a; printf("%d",*p);',
            "Dereferencing p reads the integer at the stored address.",
            lambda n: n,
        ),
        C(
            "Track two aliases after a write",
            'int a=@; int *p=&a,*q=p; *q+=2; printf("%d",*p+a);',
            "Both pointers refer to a. The expression reads the updated value twice.",
            lambda n: 2 * (n + 2),
        ),
        C(
            "Trace a pointer reassignment through indirection",
            'int a=@, b=@+1; int *p=&a, *saved=p; int **pp=&p; *pp=&b; *p+=4; printf("%d",*saved+b);',
            "Reassigning p changes its destination. The saved pointer still reads a, while b receives the increment.",
            lambda n: 2 * n + 5,
        ),
    ],
    "structures": [
        C(
            "Select a named record member",
            'struct P{int a,b;}; struct P p={1,@}; printf("%d",p.b);',
            "Member b is initialized from the second value.",
            lambda n: n,
        ),
        C(
            "Distinguish a struct copy from its original",
            'struct P{int n;}; struct P a={@},b=a; b.n+=3; printf("%d",a.n+b.n);',
            "The copied integer member changes independently of the original.",
            lambda n: 2 * n + 3,
        ),
        C(
            "Distinguish copied members from shared pointees",
            'struct R{int v;int *p;}; int x=@; struct R a={x,&x},b=a; *b.p+=2; b.v++; printf("%d",a.v+*a.p);',
            "The pointer copies address the same x. The value member of a keeps its original integer.",
            lambda n: 2 * n + 2,
        ),
    ],
    "py-arithmetic": [
        C(
            "Evaluate an integer difference",
            "points = @ + 5\nprint(points - 2)",
            "Subtract two from the updated total.",
            lambda n: n + 3,
        ),
        C(
            "Decompose an amount into groups",
            "n = @ * 4 + 3\nq, r = divmod(n, 4)\nprint(q + r)",
            "The quotient counts full groups and the remainder counts extra units.",
            lambda n: n + 3,
        ),
        C(
            "Reconstruct a negative floor quotient",
            "q, r = divmod(-(@ * 3 + 1), 3)\nprint(q - r)",
            "The remainder must be nonnegative. The quotient is one below minus the parameter and the remainder is two.",
            lambda n: -n - 3,
        ),
    ],
    "py-index": [
        C(
            "Select a list element",
            "items = [2, @, 9]\nprint(items[1])",
            "Index one means the second position.",
            lambda n: n,
        ),
        C(
            "Trace an insertion and indexing",
            "items = [@, 2, 9]\nitems.insert(0, 5)\nprint(items[1] + items[-1])",
            "Insertion moves the original first element to index one. The final element remains nine.",
            lambda n: n + 9,
        ),
        C(
            "Track aliasing inside a copied list",
            "a = [[@], [2]]\nb = a.copy()\nb[0].append(3)\nprint(sum(a[0]))",
            "A shallow copy shares the inner list. Appending through b changes the list read through a.",
            lambda n: n + 3,
        ),
    ],
    "py-ranges": [
        C(
            "Find the last included index",
            "print(list(range(2, @ + 2))[-1])",
            "The final included value is one below the exclusive stop.",
            lambda n: n + 1,
        ),
        C(
            "Combine two bounded ranges",
            "print(len(range(@)) + len(range(1, @)))",
            "The first range contains one more index than the second.",
            lambda n: 2 * n - 1,
        ),
        C(
            "Count nested ranges with a removed diagonal",
            "print(sum(1 for i in range(@) for j in range(i + 1) if i != j))",
            "For each i, exactly i earlier indices remain. Add these counts.",
            lambda n: n * (n - 1) // 2,
        ),
    ],
    "py-slices": [
        C(
            "Find the first element of a slice",
            "v = [1, @, 3, 9]\nprint(v[1:3][0])",
            "The slice starts at index one, and its first result occupies index zero.",
            lambda n: n,
        ),
        C(
            "Determine the length of a strided slice",
            "v = list(range(2 * @ + 1))\nprint(len(v[::2]))",
            "Even indices begin at zero and include the last index.",
            lambda n: n + 1,
        ),
        C(
            "Trace slice assignment with a saved copy",
            "v = [@, 1, 2, 3]\na = v[:2]\nv[1:3] = [@]\nprint(sum(a) + len(v))",
            "The copy holds the original first two values. Replacing two slots with one shortens v to three.",
            lambda n: n + 4,
        ),
    ],
    "py-functions": [
        C(
            "Bind a positional argument",
            "def cost(x):\n    return x + 4\nprint(cost(@))",
            "Use the given argument in the return expression.",
            lambda n: n + 4,
        ),
        C(
            "Distinguish local assignment from caller state",
            "def bump(x):\n    x += 2\n    return x\na = @\nprint(a + bump(a))",
            "Local rebinding does not change a in the caller.",
            lambda n: 2 * n + 2,
        ),
        C(
            "Trace repeated calls with a captured mutable default",
            "def add(x, seen=[]):\n    seen.append(x)\n    return sum(seen)\na = add(@)\nb = add(2)\nprint(a + b)",
            "Both calls append to the same default list. The first returned integer remains unchanged.",
            lambda n: 2 * n + 2,
        ),
    ],
    "db-cardinality": [
        C(
            "Count rows after concatenation",
            "WITH t(x) AS (VALUES (@),(@),(1)) SELECT COUNT(*) FROM t WHERE x=@;",
            "Both matching rows contribute, even though their values coincide.",
            lambda n: 2,
        ),
        C(
            "Compare rows with distinct values",
            "WITH t(x) AS (VALUES (@),(@),(1),(2)) SELECT COUNT(*) + COUNT(DISTINCT x) FROM t;",
            "Count four rows, then three distinct values and add the counts.",
            lambda n: 7,
        ),
        C(
            "Track multiplicity after filtering a self-join",
            "WITH t(x) AS (VALUES (@),(@),(1)) SELECT SUM(a.x) FROM t a JOIN t b ON a.x=b.x WHERE a.x>1;",
            "Each of two matching rows joins to both matching rows, contributing the parameter four times.",
            lambda n: 4 * n,
        ),
    ],
    "db-null": [
        C(
            "Aggregate known values",
            "WITH t(v) AS (VALUES (@),(NULL),(1)) SELECT SUM(v) FROM t;",
            "SUM adds the two non-NULL values.",
            lambda n: n + 1,
        ),
        C(
            "Distinguish a missing value from zero",
            "WITH t(v) AS (VALUES (@),(NULL),(0)) SELECT SUM(COALESCE(v,2))+COUNT(v) FROM t;",
            "COALESCE substitutes two in the sum. COUNT(v) counts the two originally known values.",
            lambda n: n + 4,
        ),
        C(
            "Trace null handling across two aggregates",
            "WITH t(g,v) AS (VALUES (1,NULL),(1,NULL),(2,@)), s AS (SELECT SUM(v) AS a FROM t GROUP BY g) SELECT SUM(COALESCE(a,3)) FROM s;",
            "The all-NULL group produces NULL, which the outer query replaces with three.",
            lambda n: n + 3,
        ),
    ],
    "db-groups": [
        C(
            "Sum one selected group",
            "WITH t(g,v) AS (VALUES (1,@),(1,2),(2,8)) SELECT SUM(v) FROM t WHERE g=1;",
            "Only rows belonging to group one enter the sum.",
            lambda n: n + 2,
        ),
        C(
            "Filter groups by row count",
            "WITH t(g,v) AS (VALUES (1,@),(1,1),(2,2)) SELECT SUM(v) FROM t GROUP BY g HAVING COUNT(*)>1;",
            "Form groups first. Only the two-row group survives HAVING.",
            lambda n: n + 1,
        ),
        C(
            "Combine filtered group aggregates",
            "WITH t(g,v) AS (VALUES (1,@),(1,2),(2,1),(2,3),(3,9)), s AS (SELECT MIN(v) AS a, MAX(v) AS b FROM t GROUP BY g HAVING COUNT(*)=2) SELECT SUM(b-a) FROM s;",
            "Keep the two paired groups, subtract each minimum from its maximum, then sum the differences.",
            lambda n: n,
        ),
    ],
    "db-joins": [
        C(
            "Read a matched row",
            "WITH a(k) AS (VALUES (1)), b(k,v) AS (VALUES (1,@),(2,9)) SELECT b.v FROM a JOIN b ON a.k=b.k;",
            "Only the equal key contributes its value.",
            lambda n: n,
        ),
        C(
            "Accumulate a one-to-many join",
            "WITH a(k,v) AS (VALUES (1,@)), b(k) AS (VALUES (1),(1),(2)) SELECT SUM(v) FROM a JOIN b ON a.k=b.k;",
            "The left value appears once per matching right row.",
            lambda n: 2 * n,
        ),
        C(
            "Account for null-extended outer rows",
            "WITH a(k) AS (VALUES (1),(2)), b(k,v) AS (VALUES (1,@),(1,1)) SELECT SUM(COALESCE(b.v,4)) FROM a LEFT JOIN b ON b.k=a.k;",
            "The matched key contributes two values. The unmatched key contributes a NULL replaced with four.",
            lambda n: n + 5,
        ),
    ],
    "db-transactions": [
        C(
            "Read a committed change",
            "CREATE TABLE t(v INTEGER); INSERT INTO t VALUES (@); BEGIN; UPDATE t SET v=v+1; COMMIT; SELECT v FROM t;",
            "COMMIT keeps the increment.",
            lambda n: n + 1,
        ),
        C(
            "Track rollback to a savepoint",
            "CREATE TABLE t(v INTEGER); INSERT INTO t VALUES (@); BEGIN; UPDATE t SET v=v+2; SAVEPOINT s; UPDATE t SET v=v*3; ROLLBACK TO s; COMMIT; SELECT v FROM t;",
            "Rollback to the savepoint keeps the earlier addition and discards the multiplication.",
            lambda n: n + 2,
        ),
        C(
            "Trace nested savepoints and an outer rollback",
            "CREATE TABLE t(v INTEGER); INSERT INTO t VALUES (@); BEGIN; SAVEPOINT a; UPDATE t SET v=v+5; SAVEPOINT b; UPDATE t SET v=2*v; RELEASE b; ROLLBACK TO a; UPDATE t SET v=v-1; COMMIT; SELECT v FROM t;",
            "Releasing b does not make its writes independent of a. Rolling back to a restores the original value before the final subtraction.",
            lambda n: n - 1,
        ),
    ],
}
# Extra foundational array tasks support a longer first lesson without repeated prompts.
ARRAY_STARTERS = [
    C(
        "Locate the last valid index",
        'int a[@]={0}; printf("%d",(int)(sizeof a/sizeof a[0])-1);',
        "The element count is the total size divided by one element's size. The last index is one smaller.",
        lambda n: n - 1,
    ),
    C(
        "Read an explicitly initialized slot",
        'int a[4]={[2]=@}; printf("%d",a[2]+a[0]);',
        "The designated slot receives the value. The omitted first slot is zero-initialized.",
        lambda n: n,
    ),
    C(
        "Update one element without changing its neighbor",
        'int a[]={@,1}; a[1]=4; printf("%d",a[0]+a[1]);',
        "Keep the first value and use the replacement value for the second.",
        lambda n: n + 4,
    ),
    C(
        "Read an element by an index variable",
        'int k=2; int a[]={7,1,@+2}; printf("%d",a[k]);',
        "First read k, then use its value as the index of the third slot.",
        lambda n: n + 2,
    ),
]

# Each independent reference row below gives the expected results for inputs 3..7.
# These fixed examples are separate from the callable used by the online generator.
NUMERIC = {
    "ml-split": [
        (
            C(
                "Count held-out observations",
                "A dataset has @ equal folds of 10 observations. One fold is held out. How many observations remain for training?",
                "Remove exactly one fold and multiply the remaining fold count by ten.",
                lambda n: 10 * (n - 1),
            ),
            [20, 30, 40, 50, 60],
        ),
        (
            C(
                "Partition after reserving a final test set",
                "A dataset has @ batches of 20 rows. Reserve one whole batch for a final test and use half the remaining rows for fitting. How many rows enter fitting?",
                "First remove the test batch. Only then take half of the remaining rows.",
                lambda n: 10 * (n - 1),
            ),
            [20, 30, 40, 50, 60],
        ),
        (
            C(
                "Count repeated training exposure without counting unique rows twice",
                "In @-fold cross-validation there are 2 observations per fold. Across all fits, how many training-row appearances are there?",
                "Each of the 2n distinct rows participates in n minus one training folds.",
                lambda n: 2 * n * (n - 1),
            ),
            [12, 24, 40, 60, 84],
        ),
    ],
    "ml-errors": [
        (
            C(
                "Count incorrect predictions",
                "There are @ false positives and 2 false negatives. How many predictions are wrong?",
                "Errors consist of the two disjoint off-diagonal counts.",
                lambda n: n + 2,
            ),
            [5, 6, 7, 8, 9],
        ),
        (
            C(
                "Recover a confusion-matrix cell",
                "A classifier marks @ cases positive. Two are true positives. How many of the marked cases are false positives?",
                "Among predicted positives, subtract the correctly predicted positives.",
                lambda n: n - 2,
            ),
            [1, 2, 3, 4, 5],
        ),
        (
            C(
                "Compare decision costs after changing a threshold",
                "A lower threshold corrects @ false negatives but adds two false positives. A missed positive costs 3 units; a false alarm costs 2. By how many units does total cost fall?",
                "The threshold saves three units per corrected miss and incurs four units for the two extra alarms.",
                lambda n: 3 * n - 4,
            ),
            [5, 8, 11, 14, 17],
        ),
    ],
    "ml-loss": [
        (
            C(
                "Read absolute error",
                "A prediction is @ units above an observation. What is its absolute error in units?",
                "Absolute error measures the magnitude of the difference.",
                lambda n: n,
            ),
            [3, 4, 5, 6, 7],
        ),
        (
            C(
                "Combine an overestimate and an underestimate",
                "Two residuals (prediction minus observation) are +@ and -2. What is their total absolute error?",
                "Take each magnitude before adding. Opposite signs do not cancel.",
                lambda n: n + 2,
            ),
            [5, 6, 7, 8, 9],
        ),
        (
            C(
                "Compare losses after a bias correction",
                "Residuals are +@ and -1. Subtract 1 from both predictions. By how much does the total squared error decrease?",
                "Compare the old squared errors n² and 1 with the new squared errors (n−1)² and 4.",
                lambda n: 2 * n - 4,
            ),
            [2, 4, 6, 8, 10],
        ),
    ],
    "ml-scale": [
        (
            C(
                "Center a feature",
                "The mean is 2. A row has value @. What is its centered value?",
                "Subtract the training mean from the observed value.",
                lambda n: n - 2,
            ),
            [1, 2, 3, 4, 5],
        ),
        (
            C(
                "Reverse a standardized value",
                "A standardized score is @. Training mean is 10 and standard deviation is 2. What was the raw value?",
                "Multiply the score by its training standard deviation, then add the mean.",
                lambda n: 2 * n + 10,
            ),
            [16, 18, 20, 22, 24],
        ),
        (
            C(
                "Transfer between two scaling references",
                "A point scores @ under a scaler with mean 2 and standard deviation 4. What score does that same raw point receive using mean 4 and standard deviation 2?",
                "Invert the first scale to recover the raw value, then subtract the new mean and divide by the new deviation.",
                lambda n: 2 * n - 1,
            ),
            [5, 7, 9, 11, 13],
        ),
    ],
    "ml-knn": [
        (
            C(
                "Find distance on one axis",
                "Two points on a line have coordinates @ and 1. What is their distance?",
                "Take the magnitude of the difference between the coordinates.",
                lambda n: n - 1,
            ),
            [2, 3, 4, 5, 6],
        ),
        (
            C(
                "Select the nearest training response",
                "On a number line a query is at @. Training points at 1, @+1 and @+4 have numeric targets 9, 7 and 2 respectively. What does unweighted 1-nearest-neighbor regression predict?",
                "Compare the three distances. The point one unit away supplies its target, seven.",
                lambda n: 7,
            ),
            [7, 7, 7, 7, 7],
        ),
        (
            C(
                "Recompute a neighbor sum after removing a training point",
                "For a 3-nearest-neighbor regressor, the three closest targets are @, 2 and 4. Removing the closest point (target 2) brings in the fourth neighbor (target 8). What is the new sum of the three targets before averaging?",
                "Keep the two surviving targets and substitute the fourth neighbor for the removed point.",
                lambda n: n + 12,
            ),
            [15, 16, 17, 18, 19],
        ),
    ],
    "net-bytes": [
        (
            C(
                "Convert octets to bits",
                "A field occupies @ octets. How many bits does it contain?",
                "Each octet contains eight bits.",
                lambda n: 8 * n,
            ),
            [24, 32, 40, 48, 56],
        ),
        (
            C(
                "Separate payload from repeated headers",
                "Each of @ packets carries 12 bytes including a 4-byte header. How many payload bytes arrive in total?",
                "Subtract the header per packet, then multiply by the packet count.",
                lambda n: 8 * n,
            ),
            [24, 32, 40, 48, 56],
        ),
        (
            C(
                "Count overhead with a partial final segment",
                "A message has @ full 10-byte payloads plus one final payload of 1 byte. Every packet gets a 3-byte header. How many bytes are transmitted including headers?",
                "The last short segment needs its own header. Add all payload bytes and all n+1 headers.",
                lambda n: 13 * n + 4,
            ),
            [43, 56, 69, 82, 95],
        ),
    ],
    "net-delay": [
        (
            C(
                "Identify one-way travel time",
                "A link has propagation delay @ ms in each direction. Ignoring all other delays, how many ms does a round trip take?",
                "Add the outward and return propagation times.",
                lambda n: 2 * n,
            ),
            [6, 8, 10, 12, 14],
        ),
        (
            C(
                "Combine transmission and propagation",
                "Serialization takes @ ms and propagation takes 3 ms. For one packet on one link with no queues, when in ms does the last bit arrive after sending starts?",
                "The last bit first finishes serialization and then propagates.",
                lambda n: n + 3,
            ),
            [6, 7, 8, 9, 10],
        ),
        (
            C(
                "Calculate completion time in a pipeline",
                "A batch of @ packets crosses two identical store-and-forward links. Each link takes 2 ms per packet with zero propagation and queuing beyond serialization. After how many ms has the last packet arrived?",
                "The first packet needs two link transmissions. Each later packet emerges two milliseconds after the previous one.",
                lambda n: 2 * n + 2,
            ),
            [8, 10, 12, 14, 16],
        ),
    ],
    "net-prefix": [
        (
            C(
                "Recover an IPv4 prefix length",
                "An IPv4 subnet leaves @ host bits. How many prefix bits does it have?",
                "IPv4 addresses contain 32 bits. Subtract the host-bit count.",
                lambda n: 32 - n,
            ),
            [29, 28, 27, 26, 25],
        ),
        (
            C(
                "Calculate usable addresses",
                "A conventional IPv4 subnet has @ host bits. Excluding its network and broadcast addresses, how many host addresses remain?",
                "There are two choices for each host bit. Remove the two reserved addresses.",
                lambda n: 2**n - 2,
            ),
            [6, 14, 30, 62, 126],
        ),
        (
            C(
                "Account for reservations after splitting a block",
                "A conventional IPv4 block with @ host bits is split into two equal subnets. Reserving network and broadcast in each, how many usable addresses remain across both subnets?",
                "The split preserves the total address count but makes four reservations across the two subnets.",
                lambda n: 2**n - 4,
            ),
            [4, 12, 28, 60, 124],
        ),
    ],
    "net-tcp": [
        (
            C(
                "Read the next byte sequence number",
                "A TCP segment starts at byte 100 and contains @ data bytes. With no SYN or FIN, what byte number comes next?",
                "Advance the initial sequence number by the data byte count.",
                lambda n: 100 + n,
            ),
            [103, 104, 105, 106, 107],
        ),
        (
            C(
                "Interpret a cumulative TCP acknowledgment",
                "A receiver expects byte 20. It receives @ consecutive new bytes beginning at 20, then a duplicate of that segment. What cumulative ACK number should it send?",
                "The duplicate adds no new consecutive bytes. ACK the first byte still missing.",
                lambda n: 20 + n,
            ),
            [23, 24, 25, 26, 27],
        ),
        (
            C(
                "Advance an acknowledgment across buffered data",
                "A receiver expects byte 40 but has already buffered the two bytes starting at 40+@. Now @ bytes starting at 40 arrive. What is the next expected byte number?",
                "The new data fills the hole. The two buffered bytes are now contiguous and advance the acknowledgment too.",
                lambda n: 42 + n,
            ),
            [45, 46, 47, 48, 49],
        ),
    ],
    "net-window": [
        (
            C(
                "Count remaining send slots",
                "A sender can have @ packets outstanding. Two are already outstanding. How many additional whole packets may it send?",
                "Subtract the occupied slots from the allowed total.",
                lambda n: n - 2,
            ),
            [1, 2, 3, 4, 5],
        ),
        (
            C(
                "Choose the binding window constraint",
                "A sender has congestion window @ packets and advertised receive window 8 packets. Two packets remain in flight. How many new packets can be sent immediately?",
                "Use the smaller of the two windows, then subtract in-flight packets.",
                lambda n: n - 2,
            ),
            [1, 2, 3, 4, 5],
        ),
        (
            C(
                "Recalculate send allowance after an ACK and window change",
                "A flow starts with @ packets in flight. An ACK covers two. The new receive window is @+1 packets and congestion window is @+3 packets. How many new packets can be sent immediately?",
                "The receive window is smaller. Subtract the remaining n−2 in-flight packets from n+1.",
                lambda n: 3,
            ),
            [3, 3, 3, 3, 3],
        ),
    ],
}


EXTRA_CASES = {
    ("arrays", 2): [
        C("Compare two positions after a swap", 'int a[]={@,2,9}; int tmp=a[2]; a[2]=a[0]; a[0]=tmp; printf("%d",a[0]-a[2]);', "Save the last value before copying. The first and last positions exchange values.",lambda n:9-n),
        C("Count values that survive a filter", 'int a[]={@,2,@,1}; int count=0; for(int i=0;i<4;++i) if(a[i]>=@) ++count; printf("%d",count);',"Trace each comparison. The two copies of the threshold qualify; one and two fall below it.",lambda n:2)],
    ("arrays", 3): [C("Accumulate a suffix sum in place",'int a[]={@,2,4}; for(int i=1;i>=0;--i) a[i]+=a[i+1]; printf("%d",a[0]-a[1]);',"Working backward accumulates the suffixes. Subtracting the second suffix leaves the original first value.",lambda n:n)],
    ("py-index", 2): [C("Track a value after removing an earlier slot","v = [1, @, 8]\ndel v[0]\nprint(v[0] + len(v))","Deleting the first slot shifts the remaining two values to the left.",lambda n:n+2)],
    ("db-null", 1): [C("Count populated cells","WITH t(v) AS (VALUES (@),(0),(NULL),(NULL)) SELECT COUNT(v) FROM t;","COUNT(v) includes zero and the positive value and skips both NULLs.",lambda n:2)],
}
def families():
    from datasets.investigations import STUDIES
    from datasets.concept_claims import CLAIMS
    from datasets.foundation_cases import FOUNDATIONS
    for (topic, variant), case in FOUNDATIONS.items():
        yield topic, 1, variant, case
    for (topic, level), study in STUDIES.items():
        yield topic, level, 20, study
    for (topic, level), case in CLAIMS.items():
        yield topic, level, 10, case
    for topic, cases in CASES.items():
        for level, case in enumerate(cases, 1):
            yield topic, level, 0, case
    for i, case in enumerate(ARRAY_STARTERS, 1):
        yield "arrays", 1, i, case
    for (topic,level), cases in EXTRA_CASES.items():
        for index,case in enumerate(cases,1):
            yield topic,level,index,case
    for topic, cases in NUMERIC.items():
        for level, (case, _) in enumerate(cases, 1):
            yield topic, level, 0, case

# n denotes the case parameter. Numeric lessons display this rule with the actual input.
RULES = {
    "ml-split": ("(n-1)*10", "(20*n-20)//2", "(2*n)*(n-1)"),
    "ml-errors": ("n+2", "n-2", "3*n-2*2"),
    "ml-loss": ("abs(n)", "abs(n)+abs(-2)", "(n**2+1)-((n-1)**2+4)"),
    "ml-scale": ("n-2", "2*n+10", "(4*n+2-4)//2"),
    "ml-knn": ("abs(n-1)", "7", "n+4+8"),
    "net-bytes": ("8*n","(12-4)*n","10*n+1+3*(n+1)"),
    "net-delay": ("2*n","n+3","2*2+2*(n-1)"),
    "net-prefix": ("32-n","2**n-2","2**n-2*2"),
    "net-tcp": ("100+n","20+n","40+n+2"),
    "net-window": ("n-2","min(n,8)-2","min(n+1,n+3)-(n-2)"),
}
