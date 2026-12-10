"""Authored, offline-only reference cases. All executable text in this module is fixed source."""

import sqlite3


def numeric_options(answer, candidates):
    choices = []
    for n in (*candidates, answer + 1, answer - 1, answer * 2, answer + 2):
        if n != answer and n not in choices:
            choices.append(n)
        if len(choices) == 3:
            return choices
    raise ValueError("Insufficient distinct alternatives")


def python_case(setup, expression, reason, level):
    def render(variant):
        n = 4 + variant * 3
        body = setup.replace("@", str(n)).replace("~", "\n")
        expression_text = expression.replace("@", str(n))
        program = (body + "\n" if body else "") + f"print({expression_text})"
        # Only this development fixture executes fixed expressions authored below.
        env = {}
        exec(body, env)
        answer = eval(expression_text, env)
        stem = f"What does the following Python 3 program print?\n\n```python\n{program}\n```"
        return (
            stem,
            answer,
            numeric_options(answer, [n, 0, 1, n - 1, n + 1]),
            reason,
            reason.split(".")[0],
            "Code output prediction",
            level,
        )

    return render


def python_set(lines):
    return [
        python_case(setup, expr, why, int(level))
        for setup, expr, why, level in (
            x.split("|") for x in lines.strip().splitlines()
        )
    ]


PYTHON = {
    "py-arithmetic": python_set("""
n = @|n + 3 * 2|Multiplication precedes addition.|1
n = @|(n + 3) * 2|Parentheses group the sum before multiplication.|1
n = @|n % 3|The remainder is what is left after removing groups of three.|1
n = @|2 ** 3 + n|Exponentiation precedes addition.|2
n = @|-(n ** 2)|The square is computed before negation.|2
n = @~n *= 2 + 1|n|The entire right operand is evaluated before the update.|2
n = @|(-n) // 3|Floor division rounds toward negative infinity.|2
n = @|divmod(n + 5, 3)[1]|The second component of divmod is the remainder.|2
n = @|n + 12 // 5 * 2|Division and multiplication associate left to right before addition.|2
n = @|2 ** (n % 3 + 1)|Evaluate the remainder and increment before exponentiation.|3
n = @~t = n~n += t // 2|n - t|The saved binding retains the original integer.|2
n = @|(-n) % 3|With a positive divisor Python returns a nonnegative remainder.|2
"""),
    "py-index": python_set("""
v = [@, 9, 13]|v[0]|Index zero selects the first element.|1
v = [2, @, 8]|v[-2]|The index minus two selects the penultimate element.|1
v = [@, 5, 8]~v[1] = v[0] + 2|v[1]|The right side is evaluated before writing the slot.|2
v = [2, @, 8]|v[v[0]]|The inner lookup supplies the index for the outer lookup.|2
v = [[3, @], [8, 2]]|v[0][1]|The first lookup selects a row and the second selects a column.|1
v = [1, @, 9]~v.insert(1, 3)|v[2]|Insertion shifts the original element one place right.|2
v = [@, 2, 9]~w = v~w[0] += 1|v[0]|Both names refer to one list.|2
v = [2, @, 3]~w = v.copy()~w[1] = 10|v[1]|A shallow copy has independent slots for these integer elements.|2
v = [@, 8, 1]~v[0], v[2] = v[2], v[0]|v[-1]|Both right-hand values are read before either slot is written.|2
v = [1, @, 8]~first = v.pop(0)|v[0] + first|Removing index zero shifts the remaining elements left.|2
v = [@, 5, 3]~v.reverse()|v[len(v)-1]|Reversal moves the original first element to the last index.|2
v = [[@]] * 2~v[0][0] += 2|v[1][0]|Sequence repetition copies the reference to the inner list.|3
"""),
    "py-ranges": python_set("""
|len(range(@))|A one-argument range begins at zero and excludes its stop.|1
|sum(range(@, @ + 3))|The three integers starting at the lower bound are included.|2
|len(range(1, @ + 3, 2))|Count the odd integers below the stop.|2
|sum(range(@, 0, -2))|A negative step visits decreasing values above the stop.|2
|len(range(@, 1))|A positive step cannot reach a smaller stop.|1
|list(range(1, @ + 2))[-1]|The final integer is one less than the exclusive stop.|1
s = 0~for i in range(@):~    if i % 2 == 0:~        s += 1|s|Only even loop indices increment the counter.|2
s = 0~for i in range(@):~    if i == 3:~        break~    s += i|s|The break exits before adding the matching index.|2
s = 0~for i in range(@):~    for j in range(i):~        s += 1|s|Sum the inner iteration counts across the outer loop.|3
v = list(range(@))~i = 0~for i in v:~    i += 1|v[-1]|Rebinding a loop variable leaves the list entries intact.|2
s = 0~for i in range(@):~    if i % 3 == 0:~        continue~    s += i|s|Continue skips the accumulation for multiples of three.|3
n = @~s = 0~for i in range(n):~    n += 1~    s += 1|s|The range is constructed once before the loop starts.|2
"""),
    "py-slices": python_set("""
v = list(range(@ + 5))|len(v[2:5])|The stop index is excluded.|1
v = list(range(@ + 5))|v[-3:][0]|The slice starts three positions from the end.|2
v = list(range(@ + 5))|len(v[::2])|Select every second element starting at zero.|2
v = [@, 2, 8]|v[::-1][0]|A negative step reverses the sequence.|1
v = list(range(@))|len(v[1:99])|The slice stop is clipped at the list boundary.|1
v = list(range(@))|len(v[3:1])|An increasing slice with stop before start is empty.|1
v = [@, 2, 3]~w = v[:]~w[0] += 2|v[0]|Slicing creates a separate list of integer references.|2
v = list(range(@))~v[1:3] = [9]|len(v)|Replacing two consecutive entries with one shortens the list by one.|2
v = list(range(@ + 4))|sum(v[1:6:2])|Indices one, three and five contribute to the sum.|2
v = list(range(@ + 3))|len(v[-2:0:-2])|Step backward by two while the index remains above zero.|3
v = list(range(@ + 2))~del v[::2]|len(v)|Deleting all even indices keeps the original odd-index entries.|2
v = [[@], [2]]~w = v[:]~w[0].append(9)|len(v[0])|The sliced outer list still refers to the same nested lists.|3
"""),
    "py-functions": python_set("""
def triple(x):~    return 3 * x|triple(@)|The call binds the argument to x before evaluation.|1
def adjust(x, k=2):~    return x + k|adjust(@)|Omitting the second argument uses its default.|1
def diff(a, b):~    return a - b|diff(b=2, a=@)|Keyword arguments bind by parameter name.|2
def inc(x):~    return x + 1|inc(inc(@))|The inner return value becomes the argument of the outer call.|2
def first(x):~    return x~    return 9|first(@)|The first return immediately ends the call.|1
def add(x):~    x += 2~n = @~add(n)|n|Rebinding a local integer leaves the caller's binding intact.|2
def record(v):~    v.append(8)~a = [@]~record(a)|len(a)|Mutation changes the list shared with the caller.|2
def record(v):~    v = v + [8]~a = [@]~record(a)|len(a)|Concatenation builds a new list that is bound locally.|2
def f(x, acc=[]):~    acc.append(x)~    return len(acc)~f(@)|f(9)|The default list is created once and reused by both calls.|3
n = @~def read():~    return n~n += 2|read()|The global name is resolved when the function runs.|2
def f(x):~    if x <= 1:~        return 1~    return 1 + f(x-2)|f(@)|Count recursive calls down to the base case.|3
def f(x):~    return x, x + 1~a, b = f(@)|b - a|Unpacking binds the two returned values in order.|2
"""),
}


def sql_set(lines, transactions=False):
    def case(spec):
        statement, reason, difficulty = spec.split("|")

        def render(variant):
            n = 4 + variant * 3
            with sqlite3.connect(":memory:") as db:
                if transactions:
                    db.executescript(
                        f"CREATE TABLE wallet(id INT PRIMARY KEY, amount INT); INSERT INTO wallet VALUES (1,{n}),(2,10);"
                    )
                    intro = f"The committed table `wallet(id, amount)` contains (1, {n}) and (2, 10). One SQLite connection runs these statements in order."
                else:
                    db.executescript(
                        f"CREATE TABLE A(k INT,v INT); CREATE TABLE B(k INT); INSERT INTO A VALUES (1,{n}),(1,NULL),(2,3),(3,NULL); INSERT INTO B VALUES (1),(1),(2),(4);"
                    )
                    intro = f"The tables contain these rows, including duplicates.\n\n| A.k | A.v |\n|---:|---:|\n|1|{n}|\n|1|NULL|\n|2|3|\n|3|NULL|\n\nTable B has one column `k` with values 1, 1, 2 and 4."
                sql = statement.replace("@", str(n)).replace("~", ";\n")
                statements = sql.split(";\n")
                for command in statements[:-1]:
                    db.execute(command)
                answer = db.execute(statements[-1]).fetchone()[0]
            return (
                intro
                + "\n\nWhat value does the final query return?\n\n```sql\n"
                + sql
                + ";\n```",
                answer,
                numeric_options(answer, [4, 2, 3, n, 0]),
                reason,
                reason.split(".")[0],
                "Practical application",
                int(difficulty),
            )

        return render

    return [case(line) for line in lines.strip().splitlines()]


SQL = {
    "db-cardinality": sql_set("""
SELECT COUNT(*) FROM A CROSS JOIN B|Each of four left rows pairs with four right rows.|1
SELECT COUNT(*) FROM A CROSS JOIN B WHERE A.v IS NOT NULL|Only two left rows survive the filter before pairing.|2
SELECT COUNT(*) FROM A CROSS JOIN B WHERE B.k=1|Both matching B rows pair with every A row.|2
SELECT COUNT(*) FROM A CROSS JOIN (SELECT DISTINCT k FROM B) b|Removing duplicate right keys reduces the number of pairs.|2
SELECT COUNT(*) FROM A CROSS JOIN B WHERE A.k=B.k|Only pairs sharing a key remain after filtering.|2
SELECT COUNT(*) FROM A CROSS JOIN B WHERE B.k>9|An empty input contributes no pairs.|1
SELECT COUNT(*) FROM A a1 CROSS JOIN A a2 WHERE a1.k<a2.k|Count ordered pairs satisfying the strict key comparison.|3
SELECT COUNT(*) FROM A CROSS JOIN B WHERE A.k<>B.k|Subtract all equal-key pairs from the full product.|3
SELECT SUM(A.v) FROM A CROSS JOIN B|Each non-NULL A value appears once per B row.|2
SELECT COUNT(*) FROM (SELECT DISTINCT A.k,B.k FROM A CROSS JOIN B)|Distinct key pairs use the number of distinct keys on each side.|3
SELECT COUNT(*) FROM A CROSS JOIN B CROSS JOIN (SELECT 1 UNION ALL SELECT 1) t|The third input doubles every pair.|2
SELECT COUNT(*) FROM A CROSS JOIN B WHERE A.k<=B.k|Count qualifying right rows separately for each left row.|3
"""),
    "db-null": sql_set("""
SELECT COUNT(v) FROM A|COUNT of a column excludes NULL values.|1
SELECT COUNT(*) FROM A WHERE v IS NULL|IS NULL selects the two missing values.|1
SELECT COUNT(*) FROM A WHERE v=NULL|Equality to NULL evaluates to unknown for every row.|2
SELECT COUNT(COALESCE(v,0)) FROM A|Replacing NULL with zero makes every expression non-NULL.|2
SELECT COUNT(DISTINCT v) FROM A|Distinct non-NULL values each contribute once.|2
SELECT COUNT(v+1) FROM A|Adding one to NULL still yields NULL.|2
SELECT SUM(CASE WHEN v IS NULL THEN 1 ELSE 0 END) FROM A|Conditional aggregation assigns one to missing values.|2
SELECT COUNT(*) FROM A WHERE v NOT IN (3,NULL)|A nonmatching value compared to a list containing NULL produces unknown.|3
SELECT COUNT(*) FROM A WHERE v>0 OR v IS NULL|The disjunction admits both positive and missing values.|2
SELECT COUNT(NULLIF(v,3)) FROM A|NULLIF converts the value three to NULL before counting.|3
SELECT COUNT(*)-COUNT(v) FROM A WHERE k=1|The difference counts missing measurements within the selected group.|2
SELECT COUNT(*) FROM A WHERE NOT (v=3)|Negation preserves unknown for a NULL comparison.|3
"""),
    "db-groups": sql_set("""
SELECT COUNT(*) FROM (SELECT k FROM A GROUP BY k)|Each distinct key produces one group.|1
SELECT COUNT(*) FROM A WHERE k=1|Both rows sharing key one are counted.|1
SELECT MAX(n) FROM (SELECT COUNT(*) n FROM A GROUP BY k)|The largest group has two rows.|2
SELECT COUNT(*) FROM (SELECT k FROM A GROUP BY k HAVING COUNT(*)>1)|HAVING removes groups after aggregation.|2
SELECT COUNT(*) FROM (SELECT v FROM A GROUP BY v)|All NULL values form a single group.|2
SELECT SUM(v) FROM A WHERE k=1|SUM skips missing measurements within the group.|1
SELECT COUNT(*) FROM (SELECT k FROM A WHERE v IS NOT NULL GROUP BY k)|WHERE removes rows before keys form groups.|2
SELECT SUM(n) FROM (SELECT COUNT(v) n FROM A GROUP BY k)|Summing grouped column counts recovers the total nonmissing observations.|2
SELECT COUNT(*) FROM (SELECT k FROM A GROUP BY k HAVING COUNT(v)=0)|A group containing only missing values has a zero column count.|3
SELECT COUNT(*) FROM (SELECT A.k FROM A JOIN B ON A.k=B.k GROUP BY A.k HAVING COUNT(*)>=2)|Join multiplicity changes the number of rows before HAVING.|3
SELECT MAX(s)-MIN(s) FROM (SELECT SUM(v) s FROM A GROUP BY k)|Aggregate extrema ignore the all-NULL group total.|3
SELECT COUNT(*) FROM (SELECT DISTINCT COUNT(*) FROM A GROUP BY k)|Different groups can have the same group size.|3
"""),
    "db-joins": sql_set("""
SELECT COUNT(*) FROM A LEFT JOIN B ON A.k=B.k|Each match contributes a row and each unmatched left row is preserved.|2
SELECT COUNT(B.k) FROM A LEFT JOIN B ON A.k=B.k|A NULL-extended right key contributes nothing to COUNT of that key.|2
SELECT COUNT(*) FROM A LEFT JOIN B ON A.k=B.k WHERE B.k IS NULL|The NULL filter isolates unmatched left rows.|2
SELECT COUNT(*) FROM A LEFT JOIN B ON A.k=B.k AND B.k=2|Right-side restrictions in ON retain unmatched left rows.|2
SELECT COUNT(*) FROM A LEFT JOIN B ON A.k=B.k WHERE B.k=2|A right-side WHERE filter removes NULL-extended rows.|2
SELECT COUNT(*) FROM B LEFT JOIN A ON A.k=B.k WHERE A.k IS NULL|Reversing the preserved side exposes unmatched B keys.|2
SELECT COUNT(*) FROM A LEFT JOIN (SELECT DISTINCT k FROM B) b ON A.k=b.k|Unique right keys allow at most one match for each left row.|2
SELECT SUM(COALESCE(A.v,0)) FROM A LEFT JOIN B ON A.k=B.k|A left value is repeated for each matching right row.|3
SELECT COUNT(DISTINCT A.k) FROM A LEFT JOIN B ON A.k=B.k|The left join retains every distinct left key.|1
SELECT COUNT(*) FROM A WHERE EXISTS (SELECT 1 FROM B WHERE B.k=A.k)|EXISTS retains a matching left row only once.|2
SELECT COUNT(*) FROM A LEFT JOIN B ON 1=0|With no matches each left row contributes one NULL-extended row.|1
SELECT COUNT(*) FROM A LEFT JOIN B ON A.k=B.k WHERE B.k=1 OR B.k IS NULL|The filter retains key-one matches as well as unmatched left rows.|3
"""),
    "db-transactions": sql_set(
        """
BEGIN~UPDATE wallet SET amount=amount+3 WHERE id=1~ROLLBACK~SELECT amount FROM wallet WHERE id=1|Rollback restores the committed value.|1
BEGIN~UPDATE wallet SET amount=amount+2 WHERE id=1~COMMIT~SELECT amount FROM wallet WHERE id=1|Commit makes the increment durable.|1
BEGIN~DELETE FROM wallet WHERE id=2~SELECT COUNT(*) FROM wallet|A transaction sees its own deletion.|1
BEGIN~INSERT INTO wallet VALUES(3,5)~ROLLBACK~SELECT COUNT(*) FROM wallet|A rolled-back insertion leaves the original row count.|2
BEGIN~UPDATE wallet SET amount=0~ROLLBACK~SELECT SUM(amount) FROM wallet|Both original balances survive the rollback.|2
BEGIN~UPDATE wallet SET amount=amount-2 WHERE id=1~UPDATE wallet SET amount=amount+2 WHERE id=2~COMMIT~SELECT SUM(amount) FROM wallet|A transfer preserves the sum across both accounts.|2
BEGIN~SAVEPOINT s~UPDATE wallet SET amount=8 WHERE id=1~ROLLBACK TO s~COMMIT~SELECT amount FROM wallet WHERE id=1|Rollback to a savepoint undoes later writes.|2
BEGIN~UPDATE wallet SET amount=amount+1 WHERE id=1~SAVEPOINT s~UPDATE wallet SET amount=0~ROLLBACK TO s~COMMIT~SELECT amount FROM wallet WHERE id=1|The update preceding the savepoint survives.|3
BEGIN~SAVEPOINT s~DELETE FROM wallet~RELEASE s~ROLLBACK~SELECT COUNT(*) FROM wallet|Releasing an inner savepoint does not commit the outer transaction.|3
BEGIN~UPDATE wallet SET amount=amount+1~COMMIT~BEGIN~DELETE FROM wallet~ROLLBACK~SELECT SUM(amount) FROM wallet|Rollback in a later transaction cannot undo an earlier commit.|3
BEGIN~UPDATE wallet SET amount=amount*2 WHERE id=1~UPDATE wallet SET amount=amount-1 WHERE id=1~COMMIT~SELECT amount FROM wallet WHERE id=1|The second update reads the transaction's already doubled balance.|2
BEGIN~DELETE FROM wallet WHERE id=2~INSERT INTO wallet VALUES(2,3)~ROLLBACK~SELECT amount FROM wallet WHERE id=2|Both replacement operations are undone as one transaction.|2
""",
        True,
    ),
}


def model_set(scenario, variants, lines):
    def case(spec, index):
        question, formula, reasoning = spec.split("|")

        def render(variant):
            data = variants[variant]
            answer = eval(
                formula,
                {
                    "__builtins__": {},
                    "abs": abs,
                    "min": min,
                    "max": max,
                    "sum": sum,
                    "len": len,
                },
                data,
            )
            if isinstance(answer, float) and answer.is_integer():
                answer = int(answer)
            rounded = (
                isinstance(answer, float) and abs(round(answer, 2) - answer) > 1e-9
            )
            if rounded:
                answer = round(answer, 2)
            alternatives = numeric_options(answer, [*data.values(), 0])
            stem = scenario.format(**data) + "\n\n" + question
            if rounded:
                stem += " Round to the nearest hundredth."
            if "identical serial links" in scenario:
                stem = stem.replace(
                    "\n\n",
                    "\n\n"
                    + " → ".join(
                        [
                            "Source",
                            *[f"Router {r}" for r in range(1, data["h"])],
                            "Destination",
                        ]
                    )
                    + "\n\n",
                    1,
                )
            if question.startswith("What is mean squared error"):
                stem += (
                    "\n\n$$\n"
                    + r"\mathrm{MSE}=\frac{1}{n}\sum_{i=1}^{n}(\hat{y}_i-y_i)^2"
                    + "\n$$"
                )
            if "divide" in question.lower() and "/27" in question:
                stem = stem.replace("original allocation", "original IPv4 allocation")
            reason = reasoning.format(**data) + f" The result is {answer}."
            # Each rating is authored for the reasoning steps in the corresponding case.
            difficulty_by_topic = {
                "train": "121222232222",
                "tp": "111222322222",
                "y": "112322332222",
                "lo": "122222322222",
                "a": "112222232222",
                "size": "112222332222",
                "h": "111212322332",
                "prefix": "122222323232",
                "base": "112122322232",
                "rw": "122222322232",
            }
            level = int(difficulty_by_topic[next(iter(data))][index])
            return (
                stem,
                answer,
                alternatives,
                reason,
                question,
                "Numerical problem solving",
                level,
            )

        render.reference = (formula, variants)
        return render

    return [case(line, i) for i, line in enumerate(lines.strip().splitlines())]


MODELS = {
    "ml-split": model_set(
        "A disjoint split contains {train} training, {val} validation and {test} test observations. Each person contributes exactly five observations, all assigned to the same partition.",
        [dict(train=60, val=20, test=20), dict(train=90, val=30, test=30)],
        """
How many observations are in the full dataset?|train+val+test|Add the sizes of the disjoint sets.
What percentage of all observations is held out for testing?|100*test/(train+val+test)|Divide the test count by the complete dataset size and multiply by 100.
How many people are represented in training?|train//5|Divide the training count by five observations per person.
If validation joins training after model selection, how many training observations are available?|train+val|Combine only the training and validation partitions.
How many people are excluded from fitting during initial training?|(val+test)//5|Both held-out sets are excluded from fitting.
If ten training records are removed, how many training records remain?|train-10|Only the training partition changes.
With five equal folds within training, how many records are in one fold?|train//5|Cross-validation divides the training partition into five equal parts.
How many records fit a model in one round of that five-fold training-only evaluation?|4*train//5|Four of the five folds supply fitting data.
How many additional training observations would double the training set while preserving both held-out sets?|train|Doubling requires one more copy of the current count in new observations.
If two validation people move into training, how many validation observations remain?|val-2*5|Moving whole people transfers ten observations.
If three entirely new people join the test set, what is its new observation count?|test+3*5|Three new groups contribute fifteen observations.
If every training record yields two additional augmentations, how many training examples result?|3*train|Each original contributes itself and two derived examples.
""",
    ),
    "ml-errors": model_set(
        "A binary classifier produced the following counts.\n\n|Actual / predicted|Positive|Negative|\n|---|---:|---:|\n|Positive|{tp}|{fn}|\n|Negative|{fp}|{tn}|",
        [dict(tp=36, fn=4, fp=9, tn=51), dict(tp=72, fn=8, fp=18, tn=102)],
        """
How many predictions were incorrect?|fp+fn|Errors occupy the off-diagonal cells.
How many actual positives were evaluated?|tp+fn|Sum the actual-positive row.
How many alerts did the classifier issue?|tp+fp|Every predicted positive triggers one alert.
What is recall as a percentage?|100*tp/(tp+fn)|Recall divides true positives by all actual positives.
What is precision as a percentage?|100*tp/(tp+fp)|Precision divides true positives by all alerts.
What percentage of predictions were correct?|100*(tp+tn)/(tp+fn+fp+tn)|Sum the diagonal before dividing by the sample size.
A missed positive costs 5 units and a false alert costs 2. What was total error cost?|5*fn+2*fp|Apply the distinct costs to the two error counts.
Two missed positives are corrected without other changes. What is the new number of correct predictions?|tp+tn+2|Each corrected miss moves one prediction onto the diagonal.
How many additional errors would an always-negative classifier make compared with this classifier?|tp+fn-fp-fn|Always predicting negative misses every actual positive.
How many correct negative predictions remain if three false alerts are corrected?|tn+3|Each corrected false positive becomes a true negative.
How many actual negatives are available to estimate specificity?|tn+fp|Specificity uses the entire actual-negative row.
If five true positives become misses and one false alert becomes correct, what is the change in total errors?|5-1|Five new misses outweigh one removed false alert.
""",
    ),
    "ml-loss": model_set(
        "Two measurements use the same unit. The observed values are {y} and {z}; predictions are {p} and {q}, respectively.",
        [dict(y=8, z=12, p=10, q=8), dict(y=12, z=17, p=15, q=12)],
        """
What is the first signed residual, defined as prediction minus observation?|p-y|Subtract the first observation from the first prediction.
What is the squared error on the second measurement?|(q-z)**2|Square the second residual.
What is the total absolute error?|abs(p-y)+abs(q-z)|Add the magnitudes of the two residuals.
What is mean squared error across the two measurements?|((p-y)**2+(q-z)**2)/2|Average the two squared residuals.
What is mean absolute error?|((p-y)+(z-q))/2|Average the magnitudes because the first error is positive and the second negative.
What is the mean signed residual?|((p-y)+(q-z))/2|Signed errors retain direction and can cancel.
If the first prediction increases by one, how much does its squared error increase?|(p+1-y)**2-(p-y)**2|Compare squared residuals before and after the change.
A weighted total gives the second squared error twice the first weight. What is that total?|(p-y)**2+2*(q-z)**2|Multiply each squared residual by its assigned weight.
If both predictions equal the first observation, what is the resulting total squared error?|(y-z)**2|The first error is zero and the second is the difference between observations.
If all measurements and predictions double, what is the new first squared error?|4*(p-y)**2|Scaling a residual by two scales its square by four.
What constant offset added to both predictions makes their mean signed residual zero?|((y-p)+(z-q))/2|Subtract the mean signed residual from every prediction.
What is the largest absolute error?|max(abs(p-y),abs(q-z))|Compare residual magnitudes across the two measurements.
""",
    ),
    "ml-scale": model_set(
        "A scaler uses the training minimum {lo} and maximum {hi}. Two new readings are {x} and {y}. Report scaled values on a 0–100 scale with no clipping.",
        [dict(lo=10, hi=50, x=20, y=40), dict(lo=20, hi=100, x=40, y=80)],
        """
What is the training range in original units?|hi-lo|Subtract the training minimum from the maximum.
What is the scaled first reading?|100*(x-lo)/(hi-lo)|Subtract the training minimum and divide by the range.
How far apart are the scaled readings?|100*(y-x)/(hi-lo)|Scaling differences divides them by the training range.
What original value maps to 50?|lo+(hi-lo)/2|The midpoint maps to fifty.
What scaled value corresponds to one full training range above the maximum?|200|Extrapolating one range past one hundred adds another hundred.
How many original units correspond to ten scaled points?|(hi-lo)/10|Ten points represent one tenth of the training range.
If the upper bound rises by one training range while the minimum stays fixed, what is the new scaled first reading?|50*(x-lo)/(hi-lo)|Doubling the denominator halves the scaled coordinate.
If all readings and training bounds increase by ten, what is the scaled second reading?|100*(y-lo)/(hi-lo)|Translation leaves both the shifted difference and range invariant.
What original reading maps to a scaled value of minus 25?|lo-(hi-lo)/4|Move one quarter range below the minimum.
What is the scaled mean of the two new readings?|100*((x+y)/2-lo)/(hi-lo)|A linear scaling preserves the average of scaled readings.
Before any rounding, what original value maps exactly to 75?|lo+3*(hi-lo)/4|Seventy-five points lie three quarters along the training interval.
What is the ratio of the scaled second reading to the scaled first reading?|(y-lo)/(x-lo)|The common training-range factor cancels.
""",
    ),
    "ml-knn": model_set(
        "From nearest to farthest, five training neighbors have labels A, B, B, A, B and distances {a}, {b}, {c}, {d}, {e}. All distances are positive. Use unweighted voting unless a question specifies a weight.",
        [dict(a=1, b=2, c=3, d=4, e=5), dict(a=2, b=4, c=6, d=8, e=10)],
        """
With k=3, how many votes does B receive?|2|The second and third nearest examples vote B.
With k=5, by how many votes does the winning class lead?|1|B has three votes and A has two.
What is the smallest radius that includes the three closest neighbors?|c|The third distance is the inclusion boundary.
What percentage of the five neighbors vote for A?|40|Two of five neighbors have label A.
After removing the nearest example, how many B votes occur among the three remaining nearest neighbors?|2|The new three nearest labels are B, B and A.
What is the sum of the distances of the two nearest B neighbors?|b+c|Identify B in sorted distance order before adding.
If weight is 12 divided by distance, what weight does the nearest A contribute?|12/a|Use the nearest A distance in the inverse-distance weight.
For k=3 and weight 12 divided by distance, what is B's total weight?|12/b+12/c|Sum weights from the two B neighbors inside the cutoff.
How many of the five neighbors remain inside a radius strictly less than the fourth distance?|3|A strict radius excludes the neighbor on its boundary.
If one new A example becomes the closest, how many A votes are in the new top three?|2|The new top three labels are A, A and B.
If the second example is relabeled A, how many B votes remain at k=5?|2|Relabeling transfers one vote from B to A.
How much farther is the nearest B than the nearest A?|b-a|Compare the closest example of each class.
""",
    ),
}

MODELS.update(
    {
        "net-bytes": model_set(
            "A file contains {size} kB of payload. A link transmits {rate} kbit/s. Each packet carries {payload} bytes of file data and {header} bytes of headers. Use decimal prefixes and ignore retransmissions.",
            [
                dict(size=12, rate=96, payload=1000, header=40),
                dict(size=24, rate=96, payload=1000, header=40),
            ],
            """
How many kilobits of payload are in the file?|8*size|Each byte contains eight bits.
How many full packets carry the file?|size*1000//payload|Divide file bytes by payload bytes per packet.
How many seconds would payload alone occupy the link?|8*size/rate|Divide payload kilobits by kilobits per second.
How many header bytes are transmitted for the entire file?|size*1000//payload*header|Multiply packet count by header bytes per packet.
How many bytes are on the wire for one full packet?|payload+header|Add file data and header bytes.
How many bytes per second can the link serialize?|rate*1000/8|Convert kilobits to bits before dividing by eight.
How many milliseconds are needed to serialize one entire packet?|(payload+header)*8/rate|Bits divided by kilobits per second gives milliseconds.
If payload per packet halves, how many header bytes does the file require?|size*2000//payload*header|Halving payload doubles the number of packet headers.
What is the total transmitted size in bytes including headers?|size*1000+(size*1000//payload)*header|Combine the file size and all per-packet headers.
If the data rate doubles, how many seconds does payload alone take?|4*size/rate|Doubling rate halves serialization time.
If each packet gains 20 more header bytes, how many additional bytes does the transfer use?|20*size*1000//payload|Multiply the header increase by the packet count.
What percentage overhead is added relative to payload size?|100*header/payload|Divide extra bytes by payload bytes per packet.
""",
        ),
        "net-delay": model_set(
            "A path has {h} identical serial links. Each packet requires {s} ms of serialization and {p} ms of propagation on each link. Each intermediate router adds {r} ms of processing. Use store-and-forward switching with no queueing.",
            [dict(h=3, s=4, p=2, r=1), dict(h=4, s=8, p=2, r=1)],
            """
What is total propagation time in milliseconds?|h*p|Propagation accumulates on every link.
How many intermediate routers lie between the endpoints?|h-1|A chain of links has one fewer intermediate router than links.
How many milliseconds does serialization contribute for one packet across all links?|h*s|Store-and-forward serializes the packet once per link.
What is the total router processing time in milliseconds?|(h-1)*r|Only intermediate routers add processing.
How long in milliseconds until the last bit reaches the first router?|s+p|Serialization and propagation both contribute on the first link.
If serialization time halves, what is total serialization time across the path?|h*s/2|Halve the per-link serialization term before multiplying by links.
What is the end-to-end time in milliseconds for a single packet?|h*(s+p)+(h-1)*r|Add link delays and intermediate processing.
What delay in milliseconds does one additional identical hop and router introduce?|s+p+r|Add one serialization, propagation and processing interval.
If processing vanishes, how much earlier in milliseconds does one packet arrive?|(h-1)*r|Only the intermediate processing terms disappear.
What is the symmetric round-trip time for two same-size packets with no endpoint wait?|2*(h*(s+p)+(h-1)*r)|A round trip traverses an identical path twice.
If the packet doubles in length, what is the new one-way delay in milliseconds?|h*(2*s+p)+(h-1)*r|Only serialization grows with packet length.
How much one-way time in milliseconds is saved if propagation per link decreases by one millisecond?|h|The saving occurs independently on each link.
""",
        ),
        "net-prefix": model_set(
            "A network administrator receives an aligned IPv4 /{prefix} block. The intended LANs use conventional network and broadcast reservations. All subnets in each question are equal in size.",
            [dict(prefix=24), dict(prefix=23)],
            """
How many bits identify hosts inside the allocation?|32-prefix|Subtract the prefix length from the 32-bit address width.
How many addresses does the entire block contain?|2**(32-prefix)|Every host-bit pattern corresponds to an address.
How many conventional usable host addresses are available without subdivision?|2**(32-prefix)-2|Reserve the network and broadcast address.
What prefix length produces four equal subnets?|prefix+2|Two borrowed bits distinguish four subnets.
How many addresses are in each of eight equal subnets?|2**(32-prefix-3)|Three extra prefix bits divide capacity by eight.
How many /28 subnets fit inside the allocation?|2**(28-prefix)|Count the address bits between the two prefix lengths.
If the allocation is divided into four LANs, how many usable host addresses are available in total?|2**(32-prefix)-8|Each of four LANs reserves two addresses.
How many additional usable addresses are lost by moving from two LANs to eight?|2*(8-2)|Six additional subnets introduce twelve additional reservations.
How many full /27 blocks remain after reserving the first half of the original allocation?|2**(27-prefix-1)|Halve the number of /27 blocks in the allocation.
What is the prefix length of the parent combining this block with its aligned adjacent sibling?|prefix-1|Two aligned siblings collapse one prefix bit.
How many /30 point-to-point subnets fit in one quarter of this allocation?|2**(30-prefix-2)|Two bits select the quarter before subdividing to /30.
How many addresses separate the starts of adjacent equal subnets after borrowing three bits?|2**(32-prefix-3)|Adjacent subnet bases differ by one subnet size.
""",
        ),
        "net-tcp": model_set(
            "A receiver expects TCP sequence number {base}. Segment A starts there with {a} payload bytes; B immediately follows with {b} bytes. No wraparound occurs. Use cumulative ACKs and assume out-of-order bytes are buffered.",
            [dict(base=1000, a=120, b=80), dict(base=4000, a=160, b=40)],
            """
What is the sequence number of the first byte of B?|base+a|The next segment starts immediately after A's payload.
What is the last sequence number covered by A?|base+a-1|Byte numbering starts at the segment's first sequence number.
What ACK follows complete in-order receipt of both segments?|base+a+b|A cumulative ACK names the next missing byte.
If B arrives first, what ACK does the receiver send?|base|A gap at the beginning prevents advancement.
If only the first ten bytes of A arrive contiguously, what is the resulting ACK?|base+10|Only contiguous bytes advance the acknowledgment.
How many distinct bytes are delivered after A arrives twice followed by B?|a+b|Duplicate sequence numbers do not add new stream bytes.
After both segments arrive, a FIN immediately follows the data. Which ACK acknowledges the FIN?|base+a+b+1|A FIN consumes one additional sequence position.
If the last twenty bytes of A are missing and all of B arrives, which ACK identifies the gap?|base+a-20|The cumulative ACK stops at the first missing byte.
If a retransmission starts thirty bytes into A, what is its first sequence number?|base+30|Add the stream offset to A's initial sequence number.
How many payload bytes remain unacknowledged after both segments are sent and an ACK of base plus A's length arrives?|b|The first ACK covers all of A and none of B.
If B overlaps A's final ten bytes instead of following it, what ACK follows receipt of both?|base+a+b-10|Deduct the duplicate overlap from contiguous unique bytes.
If B is buffered first and all of A then arrives, by how many bytes does the cumulative ACK advance at once?|a+b|Filling the gap makes both payloads contiguous.
""",
        ),
        "net-window": model_set(
            "A TCP sender has a receiver-advertised window of {rw} bytes and a congestion window of {cw} bytes. It has {used} unacknowledged bytes and an MSS of {mss} bytes. Ignore headers, wraparound and pacing.",
            [
                dict(rw=8000, cw=6000, used=2000, mss=1000),
                dict(rw=12000, cw=9000, used=3000, mss=1500),
            ],
            """
How many bytes may be in flight under the tighter of the two windows?|min(rw,cw)|Both limits apply simultaneously.
Under receiver flow control alone, how many additional bytes fit?|rw-used|Subtract outstanding data from the advertised window.
How many additional bytes can be sent immediately under both limits?|min(rw,cw)-used|Subtract outstanding data from the smaller window.
How many complete MSS-sized segments fit in that immediate allowance?|(min(rw,cw)-used)//mss|Divide available bytes by MSS and round down.
After one MSS of outstanding data is acknowledged, how many bytes remain outstanding?|used-mss|Acknowledged bytes leave the outstanding count.
If the advertised window becomes zero, how many new ordinary data bytes may be transmitted excluding probes?|0|A zero advertised window stops ordinary new data.
If congestion window halves, what additional sending allowance remains?|max(0,min(rw,cw/2)-used)|Apply both limits again after changing congestion state.
If the receiver increases its advertised window by one MSS, how many additional bytes can now be sent under both limits?|min(rw+mss,cw)-used|Raising a nonbinding limit leaves congestion control in effect.
If no ACK arrives and two more full segments are sent, what is the new outstanding byte count?|used+2*mss|Each transmitted segment consumes one MSS of window space.
How many more bytes must be acknowledged to reduce outstanding data to one MSS?|used-mss|Subtract the target outstanding value from the current amount.
If the receiver window shrinks to half the current outstanding count, what is the immediate new-data allowance?|max(0,used/2-used)|A negative calculated allowance is clamped to zero.
If both windows double while outstanding bytes stay fixed, what is the new sending allowance?|2*min(rw,cw)-used|Double the limiting window before subtracting existing data.
""",
        ),
    }
)

# Stem, keyed option, three distractors, and the teaching explanation.
CONCEPTS = {
    key: rows.strip().splitlines()
    for key, rows in {
        "variables": """
A C function declares a local integer without initializing it. Which change guarantees a starting value of zero on every call?|Initialize it in its declaration|Read it before assigning|Rename it to zero|Move its declaration to the end of the block|An explicit initializer runs each time execution reaches the declaration.
Which declaration stores a fractional measurement without first truncating it to an integer?|double x = 5.0 / 2;|double x = 5 / 2;|int x = 5.0 / 2;|int x = 2.5;|A floating operand makes the division floating point and double preserves its fractional result.
A loop must retain a local counter between function calls. Which declaration gives the counter the required storage duration?|static int count;|auto int count;|register int count;|const int count = 0;|A block-scope static object retains its value for the entire program.
What is the error in assuming that assigning a new value to an integer changes an earlier integer copy?|The two objects have independent storage|Assignment creates a reference automatically|Every integer is immutable|The earlier copy has static storage|Scalar assignment copies the value at that moment.
""",
        "operators": """
Which expression computes an integer remainder for two positive integers n and d?|n % d|n / d|n - d|n * d|The remainder operator returns the part left after integer division.
Which change preserves the fractional part when dividing two int variables a and b with b nonzero?|(double)a / b|(double)(a / b)|(int)(a / b)|a % b|Casting an operand before division changes the arithmetic used.
A counter advances twice in what should be a single update. Which expression increments it exactly once and yields its old value?|n++|++n|n + 1|n += 2|Postfix increment returns the previous value and then increments the stored value.
Which expression tests whether both integer readings are nonzero?|a && b|a + b|a == b|a % b|Logical AND tests the truth of both operands and yields zero or one.
""",
        "conditionals": """
Which test accepts exactly the integers from 10 through 20 inclusive?|x >= 10 && x <= 20|10 <= x <= 20|x > 10 && x < 20|x >= 10 || x <= 20|Two inclusive comparisons must both hold.
Which condition safely tests a nonzero denominator before evaluating integer division?|d != 0 && n / d > 2|n / d > 2 && d != 0|d == 0 && n / d > 2|n / d > 2 || d == 0|Short-circuit evaluation skips the quotient when d is zero.
An if followed by two else-if branches has several true conditions. Which bodies execute?|Only the first matching body|All matching bodies|Only the last matching body|Every body up to the final match|An if and its else-if alternatives select one branch.
A programmer writes if (x = 0) when intending to compare x with zero. What happens?|Zero is assigned and the condition is false|x is compared with zero|The compiler must reject the program|The condition is true for a previously nonzero x|Assignment changes x and its resulting zero value tests false.
""",
        "loops": """
Which loop visits each valid index of an array with n elements once, in increasing order, for positive n?|for (int i=0; i<n; ++i)|for (int i=1; i<=n; ++i)|for (int i=0; i<=n; ++i)|for (int i=n; i>0; --i)|Valid indices start at zero and end at n minus one.
A do-while loop begins with a false continuation condition. How often does its body execute before the first test?|Once|Zero times|Twice|Until the condition becomes true|A do-while evaluates its first condition after the body.
Inside a for loop, what follows a continue statement in the body?|The iteration expression, then the condition|The statement after the loop|The first statement of main|The body immediately with the same index|Continue transfers control to the for loop's iteration expression.
A search finds a match inside two nested loops. What does a single break in the inner loop terminate?|Only the inner loop|Both loops|The enclosing function|Only the current conditional|Break exits the nearest enclosing loop or switch.
""",
        "arrays": """
A function receives int a[] as a parameter. Which information must the caller normally provide to process the full array safely?|The number of elements|The size of a pointer|The value of a[0] twice|The number of nonzero elements|An array parameter is adjusted to a pointer and loses the original array length.
An array has capacity 8 and currently stores 5 readings at indices 0 through 4. Where should the next reading be appended?|Index 5|Index 4|Index 8|Index 6|The first unused index equals the current element count.
Which change fixes the upper boundary in a loop that writes a[i] for i from zero through n inclusive in an n-element array?|Use i < n|Start at one and keep i <= n|Use i <= n + 1|Change the element type to long|The highest valid subscript is n minus one.
Which declaration creates three integers, each initially zero, in a block?|int a[3] = {0};|int a[3];|int *a = 0;|int a = 3;|Partial aggregate initialization initializes all remaining elements to zero.
""",
        "functions": """
A function must replace the caller's integer value. What should the caller pass to a suitable function?|The integer's address|Its current value twice|Its sizeof result|The address of the function|A pointer parameter can identify the original object to update.
What does a return statement inside a loop in a function do?|Ends the entire function call|Ends only the current iteration|Restarts the caller|Skips to the next loop condition|Return transfers control directly to the caller.
A function returns a corrected integer. Which call stores that result in the caller's variable n?|n = correct(n);|correct(n);|correct(n + 0);|(void)correct(n);|The caller must assign the returned value to update its own variable.
Two local variables have the same name in different calls to a recursive function. What distinguishes them?|Each active call has its own automatic object|Both always name the same object|Only the outer call has storage|Naming them alike prevents recursion|Automatic local objects have a separate lifetime per active invocation.
""",
        "pointers": """
Given an initialized int x, which expression yields its address?|&x|*x|sizeof x|x + 1|The address-of operator produces a pointer to the object.
Two int pointers refer to the same object. What is the effect of writing through one of them?|A later read through the other sees the new value|Both pointers become null|Only a copy is modified|The pointers exchange addresses|Aliasing allows both pointers to access the same storage.
Which pointer can be formed for traversal of a nonempty array but cannot be dereferenced?|A pointer one past the final element|A pointer to the first element|A pointer to the last element|A pointer to the middle element|A one-past pointer is valid as a loop boundary but designates no element.
What is the lifetime error in returning the address of an ordinary local integer?|Its storage lifetime ends when the call returns|Its value is always zero|Its address has type int|It becomes a global variable|A later access through that pointer would use an object whose lifetime has ended.
""",
        "structures": """
Given a struct Point object p with member x, which expression accesses its x value?|p.x|p->x|x.p|p[x]|The dot operator selects a member of a structure object.
Which change to a structure parameter allows a function to update the caller's actual record?|Pass a pointer and write through it|Rename the parameter|Make a second local copy|Return without assigning|Writing through a pointer changes the caller's record.
A structure containing an int pointer is copied by assignment. What is true of the copied pointer member?|It holds the same address|It points to a deep copy|It becomes null|It points to the copied structure automatically|Structure assignment copies member values including pointer values.
A developer assumes sizeof a structure equals the sum of its member sizes. Which property can invalidate this?|Alignment padding|Member names|The number of local variables|The spelling of the typedef|Implementations may insert padding to meet alignment requirements.
""",
        "py-arithmetic": """
Which operator returns the remainder of dividing one positive integer by another in Python?|%|//|/|**|Remainder and floor division return different parts of an integer division.
Which change guarantees floating-point division of two positive Python integers?|Use /|Use //|Use %|Use divmod alone|True division returns a floating-point quotient.
Why can -5 // 2 differ from truncating -5 / 2 to an integer?|Flooring moves toward negative infinity|Flooring rounds to the nearest even integer|Truncation also moves toward negative infinity|Integer division always rounds upward|Flooring and truncation disagree for negative nonintegral quotients.
""",
        "py-index": """
An index equals the length of a nonempty Python list. What happens when it is read?|IndexError is raised|The last item is returned|None is returned|The list grows automatically|The final valid nonnegative index is length minus one.
Which index consistently retrieves the last item of a nonempty list?|-1|0|len(values)|-len(values)|Negative indexing counts backward from the end.
What is the error in expecting b = a to copy a Python list?|Both names refer to the same list|Assignment copies only its first item|Assignment creates a tuple|Lists cannot have multiple names|Assignment binds another name to the same object.
""",
        "py-ranges": """
Which range enumerates every valid index of a list of length n in order?|range(n)|range(1,n+1)|range(n+1)|range(n,0)|The stop is excluded and the default start is zero.
What is the error in range(5, 0, 0)?|The step cannot be zero|The start must be zero|The stop must exceed five|Negative traversal is unsupported|A zero step cannot define progression and raises ValueError.
Which change visits numbers in descending order from n through 1?|Use range(n,0,-1)|Use range(n,1)|Use range(0,n,-1)|Use range(n,1,-1)|A negative step moves down and the exclusive stop zero retains one.
""",
        "py-slices": """
What happens when a list slice extends beyond its final index?|The endpoint is clipped|IndexError is always raised|Missing slots become None|The list is extended|Slicing clips endpoints to the available sequence.
Which slice returns a list in reverse order?|v[::-1]|v[-1:]|v[:0]|v[1::]|A step of minus one traverses the whole sequence backward.
Which change removes the first entry while leaving the source list intact?|Assign v[1:] to a new name|Call v.pop(0)|Use del v[0]|Assign v[0] = None|A slice creates a new outer list without mutating the original.
""",
        "py-functions": """
A Python function reaches its final line without executing return. What object does the caller receive?|None|Zero|An empty tuple|The last expression automatically|An implicit return supplies None.
Which change avoids sharing a default list between independent calls?|Use None and construct a list inside the function|Rename the default list|Return the shared list twice|Use a longer name for the function|Default argument objects are evaluated once when the function is defined.
What is the error in using print(value) as a replacement for return value?|Printing writes output but returns None|Printing returns a string copy|Return always prints implicitly|Printing can only accept integers|The output stream is separate from the function's returned object.
""",
        "db-cardinality": """
Which relationship describes a CROSS JOIN?|Every left row pairs with every right row|Only equal keys pair|Only unmatched rows appear|Repeated values are removed|A Cartesian product has no implicit key predicate.
What happens to a Cartesian product if either input is empty?|It has zero rows|It preserves the nonempty side|It emits one NULL row|It raises a cardinality error|No pair can be formed from an empty input.
Which change can reduce duplicate output key pairs without altering either input table?|SELECT DISTINCT on the output keys|ORDER BY both keys|Rename the tables|Reverse column order|DISTINCT collapses identical projected tuples.
""",
        "db-null": """
Which aggregate counts rows even when every value of column x is NULL?|COUNT(*)|COUNT(x)|SUM(x)|AVG(x)|COUNT(*) counts rows independently of column values.
Which predicate selects rows where x is missing?|x IS NULL|x = NULL|x <> NULL|x = 0|Missingness requires an IS NULL test.
What is the error in replacing NULL by zero before computing the average of recorded readings?|The denominator can now include missing readings|The table gains rows|COUNT(*) decreases|All real zeros disappear|Substitution makes formerly missing values participate in the average.
""",
        "db-groups": """
Which clause filters groups based on their aggregate count?|HAVING|WHERE before grouping|ORDER BY|DISTINCT alone|HAVING filters aggregate groups.
A report needs one row per department and month. Which grouping is appropriate?|Group by department and month|Group by department only|Group by month only|Group by individual employee ID|The grouping key determines the granularity of the report.
Which change reduces the input rows before grouping?|Add a WHERE predicate|Add ORDER BY after grouping|Rename the aggregate|Use a column alias|WHERE restricts the rows used to construct aggregates.
""",
        "db-joins": """
A report must retain customers with zero orders. Which join should start from customers?|LEFT JOIN orders|INNER JOIN orders|CROSS JOIN orders|Join only customers in an order subquery|A left join preserves customers lacking an order match.
Which expression counts matched orders per customer when order IDs are non-NULL?|COUNT(orders.id)|COUNT(*)|COUNT(customers.id)|SUM(1)|The NULL-extended right row must contribute zero to the count.
What is the error in assuming one left row always produces one output row?|Several right rows may match it|Left joins prohibit duplicate keys|Every right row is unique|NULL keys match all right rows|A join emits one row for every matching pair.
""",
        "db-transactions": """
Which instruction makes a transaction's writes permanent under normal durable transaction semantics?|COMMIT|ROLLBACK|SELECT|SAVEPOINT|Commit establishes the durable transaction boundary.
Which property requires both halves of a funds transfer to succeed together?|Atomicity|Index selectivity|Sort stability|Cardinality|An atomic unit commits or rolls back as a whole.
A saved checkpoint within a transaction is released. Can the enclosing transaction still roll back its writes?|Yes, until the outer commit|No, release commits the database|Only if the writes were reads|Only after another commit|Releasing an inner savepoint leaves the outer transaction active.
""",
        "ml-split": """
Patients have repeated visits. Which split most directly evaluates generalization to new patients?|Keep all visits from each patient in one partition|Randomize visits individually|Duplicate visits across partitions|Split after oversampling the full dataset|Group separation prevents related observations leaking across the split.
Which subset should normally drive hyperparameter selection?|Validation|Final test|Deployment traffic labels by default|The union of validation and final test|Validation supports selection while the final test estimates generalization.
What is the error in normalizing features using all rows before splitting?|Held-out statistics influence training|Scaling creates new observations|Labels all become continuous|Every model becomes linear|Estimate preprocessing parameters on training data only.
""",
        "ml-errors": """
A truly positive example receives a negative prediction. Which cell contains it?|False negative|True negative|False positive|True positive|The example belongs to the actual-positive row and predicted-negative column.
Which metric answers what fraction of actual positives was detected?|Recall|Precision|Specificity|Negative predictive value|Recall conditions on actual positives.
Which change typically increases the set of positive predictions for a fixed score model?|Lower the positive threshold|Raise the positive threshold|Shuffle evaluation rows|Rename the positive label without changing predictions|Lowering the threshold admits additional scores as positive.
""",
        "ml-loss": """
Why does squared error give large residuals more influence than absolute error?|Its penalty grows quadratically|It ignores all negative residuals|It caps every loss at one|It divides by the prediction|Squaring increases the relative contribution of larger residuals.
Which metric is expressed in the original unit of the target?|Root mean squared error|Mean squared error|Sum of squared residuals|Variance of residuals|Taking a square root restores the original unit.
What is the error in reporting the mean signed residual as the typical error magnitude?|Opposite signs can cancel|Errors cannot be negative|It counts correct classifications|It always equals absolute error|Bias and error magnitude answer different questions.
""",
        "ml-scale": """
All training values of a feature are identical. What fails in the usual min–max formula?|The denominator is zero|The numerator is always one|The minimum exceeds the maximum|The number of samples doubles|The training range is zero and needs an explicit constant-feature policy.
A test value exceeds the training maximum. What can occur without clipping?|Its scaled value exceeds one on a 0–1 scale|Its scaled value is forced to one|The model must refit the scaler|Its scaled value becomes negative|Linear extrapolation can extend beyond the training interval.
Which statistics should transform a later test reading?|The training minimum and maximum|Each test row's own extrema|The test labels|The combined test and training extrema|Using training parameters avoids changing the learned representation at evaluation.
""",
        "ml-knn": """
What is a common result of leaving distance-based features on very different numerical scales?|A large-scale feature can dominate distance|Neighbor labels become continuous|Every distance becomes zero|The training sample count changes|Feature units affect the contribution each coordinate makes to distance.
In ordinary unweighted k-nearest-neighbor classification, which observations vote?|The k closest training examples|All examples of the majority class|Only the closest positive example|The k most distant examples|Selection is by distance before counting class votes.
What is the error in assuming odd k always rules out a multiclass vote tie?|More than two classes can tie|Odd numbers have no median|Voting needs probability scores|All distances must be negative|Three neighbors with three different labels produce a tie.
""",
        "net-bytes": """
A line rate is given in bits per second. Which conversion gives bytes per second?|Divide by eight|Multiply by eight|Divide by one thousand regardless of units|Multiply by packet length|Each byte consists of eight bits.
Which measurement best describes application goodput?|Delivered application payload per unit time|All transmitted bits including retransmissions|Propagation speed in the medium|The number of headers per frame|Goodput excludes protocol overhead and duplicate transmissions.
Which change increases header overhead for a fixed file when header size stays fixed?|Use smaller packet payloads|Increase link speed|Reduce propagation delay|Change the file name|More packets are required and each carries a header.
""",
        "net-delay": """
Which component depends directly on physical path length and signal speed?|Propagation delay|Serialization delay|Processing delay|Queueing delay|Propagation measures travel time through the medium.
Which change reduces serialization delay for a fixed-size packet?|Increase link bit rate|Shorten the cable only|Change the destination name|Increase the queue length|Serialization time is packet length divided by link rate.
What is the error in assuming a faster link eliminates all latency?|Propagation and processing can still contribute|Propagation is identical to serialization|Queueing is always negative|Higher rates increase packet size|Bandwidth changes only selected components of end-to-end delay.
""",
        "net-prefix": """
Two equal-size IPv4 prefixes can be summarized exactly by one shorter prefix under which condition?|They are adjacent aligned siblings|They have any identical final octet|They use different host counts|Their addresses share only the first bit|A parent prefix contains precisely its two aligned child prefixes.
Which change halves the address capacity of an IPv4 prefix?|Increase its prefix length by one|Decrease its prefix length by one|Double the MTU|Change its default gateway|One fewer host bit halves the number of possible addresses.
What is the error in always subtracting two from the number of IPv4 addresses?|Usability depends on subnet conventions and prefix type|IPv4 has only two host bits|All multicast addresses are host addresses|Every subnet has exactly two addresses|Conventional LAN reservations do not apply identically to all prefix uses.
""",
        "net-tcp": """
What does a cumulative TCP acknowledgment ordinarily identify?|The next byte expected in order|The most recently transmitted segment number|The total segment count|The sender's advertised MSS|Acknowledgments advance over a contiguous prefix of sequence space.
What is the error in counting a retransmitted segment twice as delivered stream data?|Sequence numbers identify duplicate bytes|ACKs count packets rather than bytes|Every retransmission opens a new stream|TCP cannot retransmit data|Repeated sequence space represents the same byte positions.
Which control flag consumes sequence space even with no data?|FIN|ACK alone|PSH alone|URG alone|FIN occupies a sequence position marking stream closure.
""",
        "net-window": """
What resource does the advertised TCP receive window protect?|Receiver buffer capacity|Router routing table space|The sender's IP address pool|Packet time-to-live|Flow control limits outstanding data according to the receiver's capacity.
Which window limits transmission in response to network congestion?|The congestion window|Only the advertised receive window|The application read buffer|The IP header length|Congestion control limits traffic based on network conditions.
What is the error in using only the larger of receive and congestion windows?|Both constraints must be respected|The two windows are always equal|Both count only packets|The receiver window never changes|The effective bound is the smaller window.
""",
    }.items()
}
