"""Second independent forms. Each line specifies a different task, its manual key and feedback."""

# The placeholder @ is replaced by a newline before displaying a program.
C = {
    "variables": """
int x=17; double d=x/4.0;|d>4.2|1|0,4,17|Division in double gives 4.25, so the comparison succeeds.
int x=3; int y=x; x=y+4; y+=x;|y|10|3,7,14|The copy begins at three and the later addition uses the updated seven.
int x=3; { int y=x+1; x=y*y; }|x|16|3,4,12|The assignment writes the outer x from the inner y equal to four.
int x=9; int *p=&x; x=4;|*p|4|0,5,9|The pointer designates the same object after its value changes.
int x=3; const int initial=x; x*=initial+1;|x-initial|9|0,3,12|The saved const object retains three while x becomes twelve.
double n=2.8; int x=(int)n;|x+(int)(2*n)|7|6,8,9|Independent truncations give two and five. Converting before multiplication would change the result.
""",
    "operators": """
int a=6,b=3;|(a & b) == 2|1|0,2,3|Binary 110 AND 011 is 010. The equality comparison therefore produces one.
int n=5;|!(n%2) + !0|1|0,2,5|The odd remainder is nonzero, so its negation is zero. Negating zero gives one.
unsigned n=13;|(int)((n>>1)&3u)|2|1,3,6|Right shift gives six, then the mask retains only the two low bits.
int a=17,b=5;|(a/b)*b+a%b|17|2,15,22|The quotient contributes fifteen and the remainder contributes two.
int i=0; int yes=0 && ++i;|i+yes|0|1,2,3|The right operand is skipped and the logical result is zero.
int x=4; int y=(x+=2,x*3);|y-x|12|2,6,18|The comma sequences the addition before multiplication. Subtract six from eighteen.
""",
    "conditionals": """
int x=-2; int y=x<0 ? -x : x+1;|y|2|-2,-1,3|Only the true arm is evaluated, so negating minus two gives two.
int v=0; switch(2) {case 1: v=2; break; default: v=3; case 3: v+=4;}|v|7|0,3,4|The unmatched selector enters default and falls through to the following case.
int n=1,x=0; if(n) { if(n<0) x=3; } else x=4;|x|0|1,3,4|Braces attach else to the outer test. Its true branch contains a false inner test.
int n=2,h=0; if(n-- > 2) h=9; else if(n==1) h=4;|h+n|5|2,4,10|The first comparison uses two, then n decreases to one and selects the second branch.
int a=4,b=4; int code=(a>b)?1:(a==b?2:3);|code|2|0,1,3|The outer comparison is false and equality selects the inner true arm.
int x=5,y=0; if(x&1) y+=2; if(x&4) y+=3;|y|5|0,2,3|The two independent tests both succeed because bits zero and two are set.
""",
    "loops": """
int n=0; for(int i=1;i<=8;i*=2) n+=i;|n|15|7,8,16|The loop visits the powers one, two, four and eight.
int i=0,n=0; do { n+=i; ++i; } while(i*i<10);|n|6|3,4,10|The body visits indices zero through three. Four squared ends the loop.
int i=7; while(i>0) { if(i%3==0) break; --i; }|i|6|0,3,7|Seven decreases once. Six is divisible by three and ends the search.
int n=23,digits=0; do { n/=10; ++digits; } while(n);|digits|2|0,1,3|Two integer divisions remove both decimal digits before the loop stops.
int a[]={2,4,1,0,9}; int s=0; for(int i=0;a[i];++i) s+=a[i];|s|7|4,9,16|The zero sentinel stops accumulation before the final nine.
int hits=0; for(int i=0;i<4;++i) for(int j=i+1;j<4;++j) ++hits;|hits|6|4,10,16|Only pairs with a smaller first index count. The contributions are three, two and one.
""",
    "arrays": """
int a[2][3]={{1,2},{4}};|a[0][2]+a[1][0]|4|0,3,6|The omitted third element of row zero is zero and the first element of row one is four.
char s[]="abc";|(int)sizeof s|4|1,3,5|The array stores three letters and their terminating null character.
int a[]={2,4,6}; int tmp=a[0]; a[0]=a[2]; a[2]=tmp;|a[0]-a[2]|4|-4,0,8|The temporary preserves two while the endpoint elements exchange positions.
int a[]={1,2,3,4}; for(int i=3;i>0;--i) a[i]=a[i-1];|a[1]+a[3]|4|2,5,6|Backward traversal shifts the original elements one place and preserves unread data.
int a[]={8,3,5,2}; int k=0; for(int i=1;i<4;++i) if(a[i]<a[k]) k=i;|k|3|0,2,8|The loop stores the index of the smallest value, which is three.
int a[][2]={{1,2},{3,4},{5,6}};|(int)(sizeof a/sizeof a[0])|3|2,5,6|Dividing total size by one row counts rows, independent of the byte size of int.
""",
    "functions": """
int x=5;|remaining(x)|2|0,1,5|The function returns immediately on the first successful branch.|static int remaining(int n){if(n>3)return n-3;return n;}
int n=4;|combine(n,3)|11|7,10,14|The first argument binds to a and is doubled before the second argument is added.|static int combine(int a,int b){return 2*a+b;}
int a=next(); int b=next();|b-a|2|0,1,4|The local static increases by two on each completed call.|static int next(void){static int x=1;x+=2;return x;}
int n=5;|f(n)+n|8|3,5,10|Each call returns one plus the result for two fewer until the nonpositive base case.|static int f(int n){return n<=0?0:1+f(n-2);}
int a=4,b=1; swap(&a,&b);|10*a+b|14|11,41,44|Writing through the two addresses exchanges their original values.|static void swap(int *x,int *y){int t=*x;*x=*y;*y=t;}
int n=4; int result=adjust(&n);|result+n|14|8,10,16|The function changes n to five and returns nine. The addition takes place after the call.|static int adjust(int *p){++*p;return *p+4;}
""",
    "pointers": """
int a[]={3,5,8,13}; int *p=a+3,*q=a+1;|(int)(p-q)|2|3,8,10|Pointer subtraction within one array counts element positions.
int a=2,b=5; int *p=&a; int **pp=&p; *pp=&b; **pp=7;|a+b|9|4,7,12|Changing p through pp redirects the final write to b while a remains two.
int a[]={4,7,1}; int *p=a+2;|p[-1]|7|1,4,8|A negative subscript moves back one element from the valid third element.
int a=2,b=7; int *p=&a,*q=p; p=&b; *q+=3;|a+b|12|7,9,14|Reassigning p leaves q pointing to a. The two objects end as five and seven.
int n=4; const int *p=&n; n+=2;|*p|6|0,2,4|The pointer restricts writes through p. The mutable underlying object can still change through n.
int a[]={2,6,8}; int *end=a+3;|*--end|8|2,3,6|Predecrement moves the one-past pointer onto the final element before dereferencing.
""",
    "structures": """
struct Point{int x,y;}; struct Point p={.y=6,.x=2};|10*p.x+p.y|26|8,22,62|Designators bind by member name regardless of their textual order.
struct Pair{int a[2];}; struct Pair p={{3,5}},q=p; q.a[1]=9;|p.a[1]|5|3,9,14|An embedded array is copied as part of structure assignment.
struct V{int x;}; struct V a[]={ {2},{4},{7} }; struct V *p=a+1;|p[1].x|7|2,4,6|The pointer starts on the second record and the subscript advances one record.
struct Time{int h,m;}; struct Time t={1,58}; t.m+=5; t.h+=t.m/60; t.m%=60;|100*t.h+t.m|203|103,163,263|Five minutes produces a carry of one hour, leaving three minutes.
struct Cell{int n; struct Cell *next;}; struct Cell b={7,0},a={2,&b};|a.n+a.next->n|9|2,7,14|The link selects the second record, whose value is added to the first record's value.
struct Box{struct{int x,y;} p; int scale;}; struct Box b={{2,3},4};|b.scale*(b.p.y-b.p.x)|4|1,8,20|Select the two nested coordinates before multiplying their difference by the outer scale.
""",
}

PY = {
    "py-arithmetic": """
x=round(2.5)@print(x)|2|1,3,5|An exact halfway case rounds to the nearest even integer.
print(20 % 6 * 3)|6|2,8,18|Remainder and multiplication have equal precedence and group from left to right.
print(2 ** 3 ** 2)|512|64,36,256|Exponentiation groups from the right, so the exponent is nine.
print(int(-7 / 2))|-3|-4,3,4|Conversion to int truncates toward zero even for a negative nonintegral value.
print(abs(-4) ** 2 - abs(-4 ** 2))|0|-32,16,32|The first term is sixteen. The second applies absolute value to minus sixteen.
print(sum(divmod(17, 5)))|5|2,3,15|The quotient and remainder are three and two, and sum adds both.
""",
    "py-index": """
v=[False,True,False]@print(v.index(True))|1|0,2,3|index returns the zero-based position of the first matching value.
a=[3,4,3]@a.remove(3)@print(a[0])|4|0,1,3|remove deletes the first matching value, shifting four into the first slot.
a=[8,6,4,2]@print(a[-len(a)])|8|0,2,4|The negative length is the valid negative index for the first element.
v=[10,20,30]@answer=sum(x for i,x in enumerate(v) if i%2==0)@print(answer)|40|20,30,60|Only the elements at indices zero and two enter the sum.
v=[2,7,4]@i=max(range(len(v)),key=v.__getitem__)@print(i)|1|0,2,7|The key compares list values, while max returns the corresponding index.
a=[[1,2],[3,4]]@c,r=0,1@print(a[r][c])|3|1,2,4|Row one is the second nested list and column zero selects its first element.
""",
    "py-ranges": """
print(7 in range(1, 8, 3))|True|False,7,3|The sequence visits one, four and seven, so membership succeeds.
print(range(2, 13, 3)[-1])|11|9,12,13|The final generated value below thirteen is eleven.
print(sum(1 for a,b in zip(range(5),range(2))))|2|0,5,7|zip stops at its shorter input, yielding two pairs.
print(range(3, 20, 4).index(11))|2|3,8,11|Eleven is the third generated element, at zero-based position two.
print(sum(range(2, 12, 3)[1:3]))|13|7,10,16|The range contains two, five, eight and eleven. The slice selects five and eight.
print(len(set(range(0, 8, 2)) & set(range(3, 8))))|2|1,3,4|Only four and six are in both ranges.
""",
    "py-slices": """
v=[2,4,6,8]@v[1:1]=[5]@print(v[2])|4|2,5,6|An empty slice inserts the new item before the old index one.
v=[0,1,2,3,4]@v[::2]=[7,8,9]@print(v[2])|8|2,7,9|Extended assignment puts the three new values at indices zero, two and four.
s='abcdef'@print(s[1:5][::2])|bd|ac,be,ce|The first slice is bcde and the second takes its first and third letters.
v=[2,4,6,8]@print(sum(v[:-1]))|12|6,18,20|The negative stop excludes only the final eight.
print(len('ABCDE'[-1:-1:-1]))|0|1,4,5|Equal start and stop yield an empty slice for either direction.
v=[1,2,3,4,5]@del v[1:4:2]@print(sum(v))|9|6,10,15|Deleting original indices one and three removes two and four.
""",
    "py-functions": """
def add(x,*,step):@    return x+step@print(add(4,step=3))|7|1,4,12|The required keyword-only parameter receives three.
def collect(first,*more):@    return first+len(more)@print(collect(5,8,9))|7|3,5,22|The extra arguments form a tuple of length two.
def make(n):@    return lambda x:x+n@print(make(3)(4))|7|3,4,12|The returned function retains access to the enclosing n equal to three.
def emit(n):@    yield n@    yield n+2@g=emit(4)@next(g)@print(next(g))|6|2,4,10|The generator resumes after its first yield and produces six.
def update(a):@    a[0],a[1]=a[1],a[0]@v=[2,5]@update(v)@print(v[0])|5|0,2,7|The function mutates the caller's list by exchanging its two entries.
def f(n):@    if n==0:@        return 1@    return n*f(n-1)@print(f(4))|24|4,10,16|The recursive product multiplies four, three, two and one.
""",
}

# All queries include their own data in a common table expression.
SQL = {
    "db-cardinality": """
WITH a(k) AS (VALUES(1),(2),(2)), b(k) AS (VALUES(2)) SELECT COUNT(*) FROM a WHERE EXISTS (SELECT 1 FROM b WHERE b.k=a.k)|2|1,3,6|EXISTS preserves both qualifying left rows without multiplying by matches.
WITH a(k) AS (VALUES(1),(2)), b(k) AS (VALUES(3),(4),(5)) SELECT COUNT(*) FROM (SELECT k FROM a UNION ALL SELECT k FROM b)|5|2,3,6|UNION ALL stacks rows so the cardinalities add.
WITH a(k) AS (VALUES(1),(1),(2)) SELECT COUNT(*) FROM a a1 JOIN a a2 ON a1.k=a2.k|5|3,4,9|The two ones form four ordered pairs and the single two adds one.
WITH a(k) AS (VALUES(1),(2),(3)) SELECT COUNT(*) FROM (SELECT k FROM a LIMIT 2) l CROSS JOIN a|6|2,3,9|The limited input contains two rows before pairing with three.
WITH a(k) AS (VALUES(1),(1),(2)), b(k) AS (VALUES(1),(2),(3)) SELECT COUNT(*) FROM (SELECT k FROM a INTERSECT SELECT k FROM b)|2|1,3,6|INTERSECT emits one row per distinct common key.
WITH a(k) AS (VALUES(1),(2),(3)), b(k) AS (VALUES(2)) SELECT COUNT(*) FROM a WHERE NOT EXISTS(SELECT 1 FROM b WHERE a.k=b.k)|2|0,1,3|Only the left keys one and three lack a match.
""",
    "db-null": """
WITH r(v) AS (VALUES(5),(NULL)) SELECT COALESCE(SUM(v),0) FROM r WHERE v>9|0|1,5,NULL|SUM on empty input is NULL and COALESCE replaces it with zero.
WITH r(x,y) AS (VALUES(NULL,2),(3,NULL),(4,5)) SELECT COUNT(x+y) FROM r|1|0,2,3|Addition yields NULL when either operand is missing, leaving one non-NULL sum.
WITH r(v) AS (VALUES(NULL),(0),(2)) SELECT COUNT(NULLIF(v,0)) FROM r|1|0,2,3|NULLIF removes zero in addition to the already missing entry.
WITH r(v) AS (VALUES(1),(NULL),(3)) SELECT COUNT(*) FROM r WHERE v NOT IN (1,NULL)|0|1,2,3|The unmatched non-NULL value produces unknown because the comparison list contains NULL.
WITH r(v) AS (VALUES(NULL),(NULL),(2),(2)) SELECT COUNT(*) FROM (SELECT DISTINCT v FROM r)|2|0,1,4|DISTINCT retains one NULL row and one row for the value two.
WITH r(v) AS (VALUES(2),(NULL),(4)) SELECT AVG(COALESCE(v,0)) FROM r|2.0|0,3,6|Replacing the missing value keeps three rows in the denominator.
""",
    "db-groups": """
WITH r(k,v) AS (VALUES(1,4),(1,7),(2,3)) SELECT MAX(s) FROM (SELECT SUM(v) s FROM r GROUP BY k)|11|3,7,14|The group sums are eleven and three, and the outer aggregate selects eleven.
WITH r(k) AS (VALUES(NULL),(NULL),(2)) SELECT COUNT(*) FROM (SELECT k FROM r GROUP BY k)|2|0,1,3|All NULL grouping keys belong to one group and two forms a second group.
WITH r(k,v) AS (VALUES(1,1),(1,5),(2,4)) SELECT COUNT(*) FROM (SELECT k FROM r WHERE v>2 GROUP BY k HAVING COUNT(*)>1)|0|1,2,3|Filtering removes the first row before grouping, leaving only singleton groups.
WITH r(k,v) AS (VALUES(1,4),(1,4),(2,4),(2,7)) SELECT SUM(n) FROM (SELECT COUNT(DISTINCT v) n FROM r GROUP BY k)|3|1,2,4|The groups have one and two distinct values respectively.
WITH r(k,v) AS (VALUES(1,4),(1,6),(2,9)) SELECT MAX(v)-MIN(v) FROM r WHERE k=1|2|4,5,10|Only the first group's values contribute to the within-group range.
WITH r(k,v) AS (VALUES(1,0),(1,2),(2,2)) SELECT SUM(CASE WHEN v>0 THEN 1 ELSE 0 END) FROM r WHERE k=1|1|0,2,3|After selecting key one, only one value satisfies the conditional aggregate.
""",
    "db-joins": """
WITH a(k) AS (VALUES(1),(2)), b(k,v) AS (VALUES(1,NULL)) SELECT COUNT(b.k) FROM a LEFT JOIN b ON b.k=a.k|1|0,2,3|COUNT of the right key detects the matched row even though its payload is NULL.
WITH a(k) AS (VALUES(1),(2)), b(k,v) AS (VALUES(1,0)) SELECT COUNT(*) FROM a LEFT JOIN b ON b.k=a.k AND b.v=1|2|0,1,3|The ON predicate rejects the match but the left join preserves each left row.
WITH a(k) AS (VALUES(NULL),(1)), b(k) AS (VALUES(NULL),(1)) SELECT COUNT(*) FROM a JOIN b ON a.k=b.k|1|0,2,4|The ordinary equality predicate matches the ones but not the two NULL keys.
WITH a(k) AS (VALUES(1),(2)), b(k) AS (VALUES(1),(1)) SELECT SUM(CASE WHEN b.k IS NULL THEN 1 ELSE 0 END) FROM a LEFT JOIN b ON a.k=b.k|1|0,2,3|Only the unmatched left key produces a NULL-extended row.
WITH a(k) AS (VALUES(1),(2)), b(k) AS (VALUES(1),(1)), c(k) AS (VALUES(1),(1)) SELECT COUNT(*) FROM a LEFT JOIN b ON a.k=b.k LEFT JOIN c ON b.k=c.k|5|2,3,4|The first key expands to four match combinations and the unmatched second key remains once.
WITH a(k) AS (VALUES(1),(2)), b(k) AS (VALUES(1),(1)) SELECT COUNT(*) FROM a LEFT JOIN (SELECT DISTINCT k FROM b) t ON a.k=t.k|2|1,3,4|Deduplication limits the right relation to one match per key, preserving two left rows.
""",
    "db-transactions": """
CREATE TABLE t(v INT); BEGIN; INSERT INTO t VALUES(3); SELECT COUNT(*) FROM t|1|0,2,3|A connection can read its own uncommitted insert.
CREATE TABLE t(v INT); BEGIN; INSERT INTO t VALUES(3); COMMIT; BEGIN; UPDATE t SET v=8; ROLLBACK; SELECT v FROM t|3|0,5,8|The first commit survives the rollback of the later transaction.
CREATE TABLE t(v INT); BEGIN; INSERT INTO t VALUES(4); SAVEPOINT s; INSERT INTO t VALUES(6); ROLLBACK TO s; INSERT INTO t VALUES(1); COMMIT; SELECT SUM(v) FROM t|5|4,7,11|Rolling back to the savepoint removes six but permits the following insert.
CREATE TABLE t(v INT); BEGIN; INSERT INTO t VALUES(1); SAVEPOINT a; INSERT INTO t VALUES(2); SAVEPOINT b; INSERT INTO t VALUES(4); ROLLBACK TO a; COMMIT; SELECT SUM(v) FROM t|1|3,5,7|Returning to the earlier savepoint discards both subsequent inserts.
CREATE TABLE t(v INT); SAVEPOINT outermost; INSERT INTO t VALUES(7); RELEASE outermost; BEGIN; DELETE FROM t; ROLLBACK; SELECT v FROM t|7|0,1,NULL|Releasing the outermost savepoint commits the insert. A later rolled-back deletion preserves it.
CREATE TABLE t(v INT); BEGIN; INSERT INTO t VALUES(2),(3); UPDATE t SET v=4 WHERE v=2; COMMIT; SELECT SUM(v) FROM t|7|4,5,8|The transaction atomically commits a changed first value and the unchanged second value.
""",
}

DECISIONS = {
    "ml-split": """
A hospital wants performance on patients it has never seen. Each patient contributes several scans. Which split estimates that target most directly?|Hold out entire patients|Split scans independently|Put one scan per patient in each set|Use all scans for tuning and reporting|Patient-level separation keeps correlated scans from the same person on opposite sides of evaluation.
A forecasting model will predict next month's demand from earlier months. Which evaluation preserves that order?|Train on earlier months and test on later months|Shuffle all days first|Split by even and odd row number|Tune using the final month's outcomes|A chronological holdout simulates the information available at forecast time.
A team selected a threshold using its test labels. Which data can now support an independent final estimate?|A fresh untouched holdout|The same threshold-selection labels|The training set with the new threshold|The most accurate test fold|Threshold choice is model selection and uses up the independence of those labels.
A training fold needs imputation. Which procedure keeps its validation fold independent?|Fit the imputer on that training fold|Fit it on all folds before splitting|Fit it jointly on training and test features|Choose the imputer using test accuracy|Imputation parameters must be estimated using only data available in the training fold.
A rare outcome vanishes from some random folds of independent patient records. Which change best preserves prevalence across folds?|Stratify the folds by outcome|Duplicate test positives into training|Use only majority-class validation records|Discard folds with low accuracy|Stratification distributes classes proportionally while maintaining disjoint records.
An image and a slightly rotated copy appear in different splits. Which change addresses this source of optimistic evaluation?|Split original images before augmentation|Add more rotations to validation|Increase the classification threshold|Shuffle the augmented rows again|Derivatives of one original must stay within its assigned partition.
""",
    "ml-errors": """
A screening service wants to reduce missed cases and accepts more follow-up tests. Which metric directly measures the fraction of cases detected?|Recall|Precision|Specificity|Overall accuracy|Recall uses all actual positives as its denominator.
A fraud analyst manually reviews every alert. Which quantity measures the fraction of reviews that find fraud?|Precision|Recall|False-positive rate|Negative predictive value|Precision measures true fraud among the alerted transactions.
A test set has 990 negatives and 10 positives. Predicting negative for everyone yields 99% accuracy. Which observation exposes the failure?|Positive-class recall is zero|Specificity is zero|Every negative is an alert|All predictions are false positives|The classifier misses every actual positive despite its high aggregate accuracy.
The threshold on a fixed set of scores rises. Positive predictions require a score at least the threshold. Which change is impossible?|The number of positive predictions increases|The number of false positives falls|The number of true positives falls|The number of predicted positives stays fixed|Raising the threshold can only remove members of the predicted-positive set.
Two models have identical accuracy. Missing one positive costs 20 times as much as one false alert. Which comparison supports deployment?|Compare 20 times misses plus false alerts|Choose the larger number of predicted positives|Choose the higher raw correct count|Compare the number of true negatives alone|Weighting the two error types by their consequences produces the relevant total cost.
A report averages recall separately for each class with equal class weight. Which result does it report?|Macro-averaged recall|Recall weighted by class support|Precision of the largest class|Overall count of correct labels|Macro averaging gives each class one equal contribution regardless of prevalence.
""",
    "ml-loss": """
A model's errors are measured in dollars. Which metric returns to dollars after averaging squared errors?|Root mean squared error|Mean squared error|Sum of squared errors|Mean squared percentage error|The square root restores the original unit.
Two residuals are equal in magnitude and opposite in sign. Which quantity necessarily equals zero?|Mean signed residual|Mean absolute error|Mean squared error|Maximum absolute error|Opposite signed errors cancel in their arithmetic mean.
For constant predictions on a fixed training set, which statistic minimizes the sum of squared errors?|Arithmetic mean of the observations|Median of absolute residuals|Largest observation|Midrange regardless of distribution|Expanding the squared-error objective shows its minimum occurs at the sample mean.
A few very large residuals dominate a squared-error score. Which replacement reduces their relative influence while retaining original units?|Mean absolute error|Fourth-power error|Maximum squared error|Sum of squared errors|Absolute loss grows linearly with magnitude while squared loss grows quadratically.
One model has lower MSE than another on the same observations. Which statement follows for RMSE?|It also has lower RMSE|Their RMSE values must be equal|It must have lower MAE|Every individual residual must be smaller|Square root is strictly increasing for nonnegative inputs and preserves the MSE ranking.
Fold A has 10 observations and fold B has 90. How should their MSEs be combined to obtain MSE over all 100 observations?|Weight each fold by its observation count|Take the unweighted mean of the two MSEs|Average the square roots and square the result|Use only the larger fold's score|Aggregate MSE weights each individual squared residual equally.
""",
    "ml-scale": """
A training feature has minimum equal to maximum. What should the preprocessing design explicitly handle?|A zero denominator in min–max scaling|A negative sample count|An automatically missing target|A reversal of feature order|A constant feature has zero training range, so direct range division is undefined.
A fitted scaler maps a new reading to 1.2 on a nominal zero-to-one scale. Without clipping, what does that imply?|The new reading exceeds the training maximum|Its raw value must be negative|The model was fitted twice|The feature lies inside the training range|Positive linear extrapolation above one occurs beyond the fitted maximum.
A deployment receives one new record at a time. Which scaler should transform each record?|The scaler fitted on training data|A new scaler fitted to each individual record|A scaler fitted to future outcomes|One chosen by the record's predicted class|Reusing the training transform preserves the model's coordinate system.
An extreme high outlier enters the fitted training range. What happens to gaps between unchanged ordinary readings on a zero-to-one min–max scale?|They shrink|They expand|They become negative|They all become exactly zero|The same raw differences are divided by a larger range.
The same strictly increasing affine scale is applied to every value of one feature. Which property is preserved?|The rank order of those values|Their raw unit of measurement|Their original pairwise distances|Their original mean|A positive affine transformation preserves ordering while changing location or scale.
A team needs scale estimates that resist a few extreme readings. Which pair of statistics best matches that objective?|Median and interquartile range|Minimum and maximum|Maximum and arithmetic mean|Range and maximum absolute value|Central quantiles are less sensitive to a few extreme observations than the endpoints.
""",
    "ml-knn": """
Two candidate neighbors are equally distant at the selection boundary. What makes predictions reproducible across runs?|Specify a deterministic tie-breaking rule|Increase all distances by one|Discard all test examples|Count the test label as a vote|A documented tie rule resolves which sample enters or how tied votes are decided.
One neighbor has distance zero under inverse-distance weighting. What must the implementation define?|How exact matches are handled|Which negative distance to assign|Which test label to use|How to remove the feature with the largest index|Direct inversion of zero is undefined and exact matches need an explicit policy.
A validation set will choose the neighborhood size. Which evaluation should report performance after choosing k?|An untouched test set|The best observed validation score alone|Training accuracy with k equal to one|The smallest validation fold|Selecting k uses validation information and final assessment needs independent data.
A single mislabeled neighbor lies next to a query surrounded by many correctly labeled samples. Which change can reduce sensitivity to that one neighbor?|Consider a larger k and validate it|Use only that nearest observation|Treat query labels as training labels|Remove every example from the majority class|A larger neighborhood can dilute an isolated erroneous vote, subject to validation.
A query has very distant nearest neighbors compared with the training neighborhood distances. What should a decision system consider?|Flagging the prediction as weakly supported|Declaring the majority vote certainly correct|Assigning the largest class probability as one|Retraining on the predicted label immediately|A vote can be unanimous even when the query is remote from observed training examples.
For unweighted regression with k neighbors, which aggregation gives the usual point prediction?|Mean of the selected neighbors' target values|Most frequent predicted class name|Mean distance to the neighbors|Target value of the farthest training sample|K-nearest-neighbor regression averages target values of the selected local examples.
""",
    "net-bytes": """
A file transfer retransmits part of the file. Which measurement counts each useful delivered byte once?|Application goodput|Raw line rate|Total transmitted payload including duplicates|Sum of incoming and outgoing ACK bytes|Goodput measures unique useful data delivered per unit time.
A link runs at 10 Mbit/s. Which statement correctly interprets a 1 MiB payload?|It contains 1,048,576 bytes before headers|It contains exactly one million bits|It contains one million bytes by definition|It already includes link-layer headers|The binary prefix Mi denotes two to the twentieth, while line-rate prefixes are commonly decimal.
A final packet carries only 100 payload bytes but uses the same fixed header as full packets. How should it affect byte accounting?|Count the short payload and one complete header|Round its payload up to the maximum in every protocol|Drop its header from the total|Count the entire file twice|A partial payload still incurs its own header under the stated packet format.
Two links in series have rates 100 and 10 Mbit/s. For a long transfer with no cross traffic, which link limits steady throughput?|The 10 Mbit/s link|The 100 Mbit/s link|Both rates added together|The arithmetic mean of the rates|Every delivered bit must traverse the slower link.
A block header shrinks but the payload and packet count stay fixed. Which quantity falls?|Wire bytes for the transfer|Application bytes delivered|Packet count|Nominal link bit rate|The saving equals the header reduction multiplied by packet count.
An ACK travels on a separate full-duplex reverse channel. Which accounting is appropriate for forward-link utilization?|Count the forward frames on that channel|Add all reverse ACK bytes to forward bytes|Count ACKs as original file data|Subtract ACK bytes from payload size|The two physical directions have separate transmission resources in this model.
""",
    "net-delay": """
A packet waits behind several frames that already occupy an output queue. Which delay grows?|Queueing delay|Propagation delay|Nominal serialization time of its own bits|Speed-of-light transit through the cable|Waiting for earlier transmissions is queueing.
The first bit has left the sender but has not yet reached its neighbor. Which interval describes its travel?|Propagation delay|Queue residence time|Complete-packet serialization time|Receiver application processing time|Propagation measures movement of the signal through the medium.
Two store-and-forward routers process a stream of packets. Why can several packets take less time than multiplying one-packet latency by packet count?|Different links can carry different packets concurrently|All propagation delays vanish after packet one|The first packet uses no serialization time|The routers eliminate every header|Pipelining overlaps work on different links.
A packet is shortened while path length and signaling speed stay fixed. Which delay term directly decreases?|Serialization delay|Propagation delay|Distance traveled|Processing time fixed by assumption|Sending fewer bits at the same bit rate shortens serialization.
Forward and reverse paths have different delays. What additional assumption would be needed to estimate one-way delay as half RTT?|The two directional delays are equal|Both endpoints use the same IP version|The packet has a checksum|The paths have the same number of names|Half a round trip estimates an individual direction only under a symmetry assumption.
A new store-and-forward link is added with no queueing. Which contribution belongs to the extra link for one fixed-size packet?|One additional serialization and propagation interval|Only the old path's propagation time|Only an extra application timeout|Zero because the packet size stays fixed|Every new link must transmit the packet and carry its signal to the next endpoint.
""",
    "net-prefix": """
A routing table contains matching /16 and /24 routes. Which one normally wins under longest-prefix matching?|The /24|The /16|The route with the smallest host address|The route with the largest block|The longer matching prefix is more specific.
An administrator tries to aggregate two adjacent /24s that cross a /23 alignment boundary. What is the problem?|Their union is not exactly one aligned /23|Every adjacent pair is automatically a /23|A /23 holds fewer addresses than a /24|The addresses must be converted to IPv6 first|An exact aggregate must share all parent prefix bits.
A point-to-point link uses a /31 under RFC 3021 addressing. How are its two addresses used?|Both can identify endpoints|Both are always reserved|Only the lower address can be assigned|Four endpoint addresses are available|The point-to-point convention permits both addresses as endpoints.
A router advertises a /32 for an IPv4 destination. What does that route identify?|One individual address|One conventional 254-host LAN|Every prefix in its first octet|Two adjacent addresses|All 32 address bits are fixed.
A LAN needs 50 conventional host addresses. Which is the smallest suitable block among these choices?|/26|/27|/28|/25|A /26 offers 62 conventional usable addresses. A /25 also fits but is larger.
A host applies its subnet mask to both its own address and a destination. Equal network portions normally indicate what?|The destination is on the same configured subnet|Both devices have the same host address|The destination is necessarily reachable|The link has no router|Matching prefix bits establish logical subnet membership but do not prove connectivity.
""",
    "net-tcp": """
A capture shows two segments with identical sequence ranges. Which field is needed to recognize the duplicate byte positions?|Sequence number together with payload length|Arrival timestamp alone|IP time-to-live alone|Advertised receive window alone|Sequence start and byte count define the interval in the TCP byte stream.
A connection receives an out-of-order segment above a gap. What may SACK convey beyond the cumulative ACK?|A received block above the gap|A change in the initial sequence number|The application's final message boundary|A guarantee that every missing byte was lost|Selective acknowledgment identifies received noncontiguous ranges.
A pure TCP ACK carries no payload, SYN or FIN. How does it affect the sender's sequence space?|It consumes no sequence positions|It consumes one position|It consumes the advertised window size|It consumes the ACK number in bytes|Only data and sequence-consuming control flags advance sequence space.
A sender retransmits the same payload after a timeout. What sequence range should represent those same stream bytes?|Their original sequence range|A fresh range after all outstanding bytes|Sequence numbers starting from zero|A range determined by the new timestamp|Retransmission refers to the same stream offsets.
TCP delivers bytes from two adjacent sender writes in one receiver read. Which property explains this?|TCP provides an ordered byte stream|Each send call is one preserved message|ACKs define application message boundaries|The receiver must undo the TCP checksum|TCP preserves order and data, while application framing defines message boundaries.
A TCP sequence number reaches the maximum 32-bit value and then advances by one. What numerical value comes next?|Zero|One|The previous initial sequence number|The maximum value again|TCP sequence arithmetic is modulo two to the thirty-second power.
""",
    "net-window": """
A receiver window is large, but the congestion window is smaller. Which change alone can increase the effective bound?|Increase the congestion window while it remains limiting|Increase only the receive window|Increase only the application read request|Increase the ACK number without advancing data|The effective in-flight bound is the minimum of both windows.
The receive window becomes zero. What can allow the sender to discover that it later reopened?|TCP's persist mechanism and window probes|Ignoring flow control for normal data|Increasing only the congestion window|Changing the destination IP|A persist mechanism prevents indefinite waiting when a window update is lost.
Outstanding bytes exceed a newly reduced congestion window. What should the sender do with ordinary new data?|Wait for enough outstanding data to be acknowledged|Send the negative allowance as a packet|Retransmit all outstanding bytes immediately solely to free window|Increase the receiver window locally|Already in-flight data remain outstanding, and new transmission waits for allowance.
A receiver application reads buffered bytes while the network path remains unchanged. What may increase as a result?|The advertised receive window|The negotiated IP address width|The number of sequence numbers consumed by an ACK|The physical link bit rate|Free buffer space can be advertised to the peer.
The allowed byte window remains fixed and MSS decreases. Which quantity can increase for the same number of permitted bytes?|The number of full-sized segments|The permitted data bytes|The receiver buffer capacity|The byte sequence-space width|A smaller segment size divides the same byte allowance into more segments.
A sender has plenty of window but no application data ready. What does the open window establish?|Permission to send up to the available allowance|An obligation to fill every permitted byte|A guarantee of full path bandwidth|A guarantee that the receiver has consumed all previous data|A window is a bound on transmission and does not create application data.
""",
}


def transfer_items():
    from scripts.build_assessment_bank import Item

    for language, topics in [
        ("c", C),
        ("python", PY),
        ("sql", SQL),
        ("decision", DECISIONS),
    ]:
        for topic, group in topics.items():
            for i, line in enumerate(group.strip().splitlines()):
                parts = line.split("|")
                if language == "c":
                    body, expr, key, alternatives, reason, *decl = parts
                    code = "#include <stdio.h>\n\n" + (decl[0] + "\n\n" if decl else "")
                    code += (
                        "int main(void) {\n    "
                        + body
                        + '\n    printf("%d\\n", '
                        + expr
                        + ");\n    return 0;\n}"
                    )
                    prompt = (
                        "What does this C11 program print?\n\n```c\n" + code + "\n```"
                    )
                elif language in ("python", "sql"):
                    code, key, alternatives, reason = parts
                    code = (
                        code.replace("@", "\n")
                        if language == "python"
                        else code.replace("; ", ";\n") + ";"
                    )
                    stem = (
                        "What does this Python 3 program print?"
                        if language == "python"
                        else "On a fresh SQLite database, what does the final query return?"
                    )
                    prompt = stem + f"\n\n```{language}\n{code}\n```"
                else:
                    prompt, key, *answers, reason = parts
                if language != "decision":
                    answers = alternatives.split(",")
                choices = [key, *answers]
                assert len(set(choices)) == 4 and len(choices) == 4, (topic, choices)
                offset = (len(topic) + i) % 4
                choices = choices[-offset:] + choices[:-offset] if offset else choices
                reasons = (
                    ERRORS[topic][i].split("|")
                    if topic in ERRORS
                    else [
                        f"Assumes the following answer applies here: {v}"
                        for v in answers
                    ]
                )
                by_choice = dict(zip(answers, reasons, strict=True))
                tags = [by_choice.get(v) for v in choices]
                kind = {
                    "c": "Code output prediction",
                    "python": "Code output prediction",
                    "sql": "Practical application",
                    "decision": "Scenario-based reasoning",
                }[language]
                bloom = "Analyze" if language != "decision" else "Apply"
                level = 2 if i in (0, 1, 3) else 3
                if language == "decision":
                    level = 2
                    if topic.startswith("ml-") and i in (2, 4):
                        bloom = (
                            "Evaluate"
                            if any(
                                w in prompt.lower()
                                for w in (
                                    "comparison",
                                    "which data",
                                    "which evaluation",
                                    "best ",
                                    "should",
                                    "which pair",
                                )
                            )
                            else "Analyze"
                        )
                    if (
                        "which property" in prompt.lower()
                        or "which statement" in prompt.lower()
                    ):
                        kind = "Comparison"
                family = f"transfer-{topic}-{i + 1}"
                yield Item(
                    family,
                    topic,
                    prompt,
                    choices,
                    offset,
                    reason,
                    level,
                    family,
                    "verification" if i < 3 else "retention",
                    bloom,
                    kind,
                    reason.split(".")[0][:150],
                    "Independent transfer casebook",
                    tags,
                )


# One rationale per incorrect option, in authored order, before choices are rotated.
ERRORS = {
    "variables": [
        "Truncates before comparing|Reports the integer part|Reports the original input",
        "Keeps the earlier copied value|Reports x instead of y|Doubles the updated x",
        "Discards an assignment from nested scope|Reports y before squaring|Multiplies x by y",
        "Assumes a pointer starts at zero|Uses the size of the change|Treats a pointer as a saved copy",
        "Assumes const follows x|Reports the saved value|Omits the final subtraction",
        "Truncates before the multiplication|Rounds each positive conversion|Rounds the doubled value upward",
    ],
    "operators": [
        "Confuses bitwise and logical operations|Reports the masked value|Reports the second operand",
        "Treats both negations as false|Treats both negations as true|Reports the original operand",
        "Applies an incorrect final mask|Reports the mask itself|Omits masking after the shift",
        "Reports just the remainder|Drops the remainder term|Adds the divisor instead of the remainder",
        "Evaluates the skipped increment|Executes the increment and assumes true|Counts operand values as the truth result",
        "Reports only the increment|Reports the updated x|Omits subtraction of x",
    ],
    "conditionals": [
        "Keeps the original sign|Evaluates the unused false arm|Increments the magnitude",
        "Assumes no matching case skips default|Assumes default ends the switch|Skips the default assignment",
        "Confuses the condition with its effect|Assumes the inner test succeeds|Associates else with the inner if",
        "Keeps the initial condition value|Omits the final sum|Treats postfix comparison as true",
        "Uses a Boolean instead of the selected branch|Selects the greater branch for a tie|Ignores the equality branch",
        "Assumes neither mask matches|Evaluates only the first if|Evaluates only the second if",
    ],
    "loops": [
        "Excludes the final power of two|Reports the last index|Reports the next unvisited power",
        "Omits the last qualifying index|Counts visits instead of summing values|Includes the failing index",
        "Ignores the early break|Skips the first multiple encountered|Breaks before testing divisibility",
        "Counts only nonzero quotients after division|Misses the last digit|Counts the terminating test as a digit",
        "Counts entries instead of adding values|Uses the value after the sentinel|Ignores the sentinel",
        "Counts outer iterations only|Includes pairs with equal indices|Counts every ordered pair",
    ],
    "arrays": [
        "Assumes the entire second row is empty|Uses a column count as a value|Adds both initialized row prefixes",
        "Counts only one char|Omits the null terminator|Adds two terminators",
        "Reverses the final subtraction|Overwrites the first value before saving it|Adds the endpoints",
        "Propagates a single value forward|Uses an adjacent unchanged pair|Ignores the shift",
        "Keeps the initial index|Returns the smallest value|Returns the first value",
        "Counts columns|Adds array dimensions|Counts scalar elements instead of rows",
    ],
    "functions": [
        "Assumes a missing default value|Uses a Boolean comparison as the result|Continues after return",
        "Adds arguments without doubling|Doubles the wrong argument|Doubles the complete sum",
        "Reinitializes the static object on each call|Assumes unit increments|Counts both increments in the difference",
        "Omits the outer addition|Reports the input alone|Adds the input twice",
        "Overwrites the saved temporary|Leaves caller values unchanged|Copies the larger value to both locations",
        "Ignores writes through the pointer|Returns only twice the new value|Adds the full magnitude of the update twice",
    ],
    "pointers": [
        "Reports the ending index|Treats an element difference as a byte distance|Subtracts pointed-to values",
        "Leaves both references on the first object|Reports the last write alone|Assumes both objects become seven",
        "Reads the current element|Moves back two elements|Adds an offset to the element value",
        "Reports the unchanged second object|Ignores the saved alias|Redirects both pointers together",
        "Treats const as a zero initializer|Reports only the increment|Assumes read-only access freezes the object",
        "Selects the first element|Reports the array length|Moves back twice",
    ],
    "structures": [
        "Adds fields instead of packing decimal digits|Uses x in both positions|Ignores designated member names",
        "Reads the first array entry|Treats an embedded array as a shared pointer|Adds both record values",
        "Reads the base of the original array|Ignores the subscript after advancing|Adds neighboring values",
        "Drops the hour carry|Keeps an unnormalized minute count|Carries the hour without reducing minutes",
        "Ignores the linked record|Omits the first record|Counts the linked record twice",
        "Omits the scale member|Scales the first coordinate|Adds the nested coordinates",
    ],
    "py-arithmetic": [
        "Rounds toward the next lower integer twice|Rounds a tie away from zero|Reports the doubled input",
        "Stops after the remainder|Changes the order of operators|Multiplies before taking the remainder",
        "Groups the powers left to right|Squares the product|Uses eight as the outer exponent",
        "Uses floor division|Drops the negative sign|Rounds the magnitude upward",
        "Applies unary minus after the absolute value|Omits the subtraction|Adds the magnitudes",
        "Uses only the remainder|Uses only the quotient|Reconstructs the divisible part",
    ],
    "py-index": [
        "Starts counting matches at index zero|Uses one-based indexing|Counts all list elements",
        "Reports the removed position|Returns the new list length minus one|Leaves the first matching value in place",
        "Confuses the index with the value|Chooses the last element|Moves back only two positions",
        "Keeps odd-indexed elements|Omits the first selected element|Sums all positions",
        "Always returns the first position|Uses one-based indexing|Returns the maximum value rather than its index",
        "Always selects the first row|Reverses row and column|Ignores the selected column",
    ],
    "py-ranges": [
        "Excludes a reachable interior value|Returns the searched number|Returns its one-based position",
        "Uses the step as an endpoint offset|Assumes the last value is stop minus one|Includes the exclusive stop",
        "Assumes unequal lengths prevent pairing|Uses the longer iterable length|Adds the lengths",
        "Uses one-based indexing|Reports the offset from the start|Reports the searched value",
        "Reports an unselected range member|Uses the positional stop as a value|Includes the excluded slice index",
        "Omits a shared boundary value|Includes an odd number|Counts the entire first range",
    ],
    "py-slices": [
        "Leaves the first slot unchanged and reads it|Reads the inserted item|Replaces an old item instead of inserting",
        "Leaves the middle slot unchanged|Applies only the first replacement|Copies the final replacement too early",
        "Applies the stride to the original string|Takes endpoints of the intermediate slice|Starts the second slice at index one",
        "Reports the last included value|Omits the first instead of last element|Includes the excluded final element",
        "Includes the stop position|Assumes almost the whole string is returned|Treats negative step as full reversal",
        "Sums the deleted elements|Removes both even-valued and adjacent items|Ignores the deletion",
    ],
    "py-functions": [
        "Subtracts the keyword argument|Ignores the keyword-only binding|Multiplies the parameters",
        "Counts all arguments only|Ignores the variadic arguments|Adds the extra values instead of their count",
        "Returns the captured value alone|Ignores the enclosing binding|Multiplies the captured value and argument",
        "Reports the increment alone|Restarts the generator at the first yield|Sums both yielded values",
        "Uses a missing return value as an index|Treats mutation as local rebinding|Adds the entries",
        "Returns the starting argument|Adds the recursive factors|Squares the first argument",
    ],
    "db-cardinality": [
        "Deduplicates qualifying left rows|Keeps all left rows|Multiplies by unrelated right rows",
        "Uses the smaller input count|Uses the larger input count|Multiplies input counts",
        "Counts original rows|Omits the singleton pair|Includes unequal-key pairs",
        "Counts only the limited input|Counts only the unlimited input|Applies LIMIT after the product",
        "Counts keys unique to the right input|Retains duplicate occurrences|Concatenates both inputs",
        "Excludes every left key|Counts matches instead of nonmatches|Ignores the existence predicate",
    ],
    "db-null": [
        "Counts an empty aggregate as one|Uses data excluded by WHERE|Ignores the fallback value",
        "Assumes any NULL invalidates every row|Counts rows with a single non-NULL operand|Treats NULL as zero before addition",
        "Discards the nonzero value|Counts zero after NULLIF|Uses row count rather than expression count",
        "Ignores NULL in the membership list|Treats unknown as true|Skips the exclusion predicate",
        "Drops both groups|Omits NULL from SELECT DISTINCT|Counts original rows",
        "Uses only the replacement value|Retains the old non-NULL denominator|Returns the sum",
    ],
    "db-groups": [
        "Chooses the smaller group sum|Chooses the largest single value|Sums all groups together",
        "Drops all grouped rows|Assumes NULL never forms a group|Creates a group per NULL row",
        "Counts before filtering rows|Ignores HAVING|Counts original input rows",
        "Counts a shared value only once overall|Counts groups instead of within-group distinct values|Ignores DISTINCT",
        "Reports the group minimum|Uses the range over both keys|Reports the sum",
        "Skips the row with a positive value|Counts both values unconditionally|Counts all rows across groups",
    ],
    "db-joins": [
        "Tests the nullable payload rather than the join key|Counts the NULL-extended left row|Adds match and input counts",
        "Applies ON like a post-join filter|Keeps only a previously matching left key|Keeps the rejected match as an extra row",
        "Treats all comparisons as unknown|Matches NULL to NULL using ordinary equality|Pairs every left and right key",
        "Excludes NULL-extended rows|Counts the duplicate matches|Counts all output rows",
        "Assumes one result per left row|Ignores multiplication in the second join|Drops the unmatched key",
        "Drops the unmatched left row|Retains duplicate right keys|Pairs all rows as a product",
    ],
    "db-transactions": [
        "Assumes an uncommitted write is hidden from its own connection|Counts a single insert twice|Uses the inserted value as a row count",
        "Rolls back the prior commit|Reports the difference instead of the surviving value|Keeps the rolled-back update",
        "Omits the write after rollback to savepoint|Keeps the wrong pair of inserts|Retains the rolled-back insert",
        "Keeps the write after the earlier savepoint|Keeps the newest write instead of rolling it back|Retains all writes",
        "Keeps the later deletion|Returns row count instead of value|Treats rollback as deletion of the committed value",
        "Reports the updated value alone|Ignores the update|Applies the update to both rows",
    ],
}
