"""Reviewed transfer tasks for guided C11 practice. Each entry has an independently calculated key."""

CASES = {
    "variables": [
        (
            "int x = 8;\n    { int x = 3; x += 2; }\n    x -= 1;",
            "x",
            7,
            [4, 5, 9],
            "The nested declaration shadows the outer x. Only the final decrement changes the outer value.",
        ),
        (
            "int total = 0;\n    for (int i=0; i<3; ++i) { static int count = 1; total += count++; }",
            "total",
            6,
            [3, 4, 9],
            "The same static counter contributes one, two and three on successive visits.",
        ),
    ],
    "operators": [
        (
            "int n = 4;\n    int before = n++;\n    int after = ++n;",
            "after - before",
            2,
            [0, 1, 3],
            "The postfix expression stores four before incrementing. Prefix increment then yields six.",
        ),
        (
            "unsigned int flags = 10;\n    flags ^= 6;\n    flags &= 5;",
            "(int)flags",
            4,
            [0, 6, 12],
            "Binary 1010 XOR 0110 gives 1100. Keeping the bits selected by 0101 leaves 0100.",
        ),
    ],
    "conditionals": [
        (
            "int n=3, hits=0;\n    if (n>0 || ++hits) hits += 2;",
            "hits",
            2,
            [0, 1, 3],
            "The true left operand skips the increment. The if body then adds two.",
        ),
        (
            "int total=0;\n    for (int n=0; n<4; ++n) {\n        switch(n % 3) { case 0: total += 1; break; case 1: total += 2; default: total += 3; }\n    }",
            "total",
            10,
            [7, 8, 12],
            "Cases zero, one, two and zero contribute one, five, three and one. Case one falls through.",
        ),
    ],
    "loops": [
        (
            "int n=19, count=0;\n    while (n>1) { n /= 2; ++count; }",
            "count",
            4,
            [3, 5, 9],
            "Integer halving gives nine, four, two and one. The next test ends the loop.",
        ),
        (
            "int hits=0;\n    for (int i=1; i<=4; ++i) {\n        for (int j=0; j<i; ++j) { if (j==2) break; ++hits; }\n    }",
            "hits",
            7,
            [4, 6, 10],
            "Each inner loop stops before counting j equal to two. The four passes contribute one, two, two and two.",
        ),
    ],
    "arrays": [
        (
            "int row[4] = {[2]=7,8};",
            "row[1]+row[3]",
            8,
            [0, 7, 15],
            "Index two is designated. The next initializer fills index three and the omitted entries are zero.",
        ),
        (
            "int a[]={1,2,3,4};\n    for (int i=1;i<4;++i) a[i]+=a[i-1];",
            "a[3]-a[1]",
            7,
            [2, 5, 10],
            "The updates create prefix sums one, three, six and ten. Subtract the second sum from the fourth.",
        ),
    ],
    "functions": [
        (
            "int x=3;\n    int y=twice(x+1);",
            "x+y",
            11,
            [7, 8, 12],
            "The argument four is doubled. The caller's x stays three.",
            "static int twice(int n) { return 2*n; }",
        ),
        (
            "int x=4;\n    int y=sum_down(x);",
            "x+y",
            10,
            [6, 8, 14],
            "The recursive calls add four and two, then return zero. The caller's four is added once more.",
            "static int sum_down(int n) { return n<=0 ? 0 : n+sum_down(n-2); }",
        ),
    ],
    "pointers": [
        (
            "int a[]={2,5,9};\n    int *p=a+1;\n    ++*p;",
            "a[1]",
            6,
            [3, 5, 9],
            "The increment applies to the element selected by p, originally five.",
        ),
        (
            "int a[]={2,4,8};\n    int *p=a;\n    int previous=*p++;\n    *p += previous;",
            "a[0]+a[1]",
            8,
            [4, 6, 10],
            "Postfix increment moves the pointer after reading two. The second element becomes six.",
        ),
    ],
    "structures": [
        (
            "struct Point { int x,y; } p={3,5};\n    struct Point q=p;\n    q.y=p.x+1;",
            "p.y+q.y",
            9,
            [8, 10, 12],
            "Copying the structure gives q its own integer members. The sum uses the original five and the new four.",
        ),
        (
            "int n=3;\n    struct Box { int value; int *link; } a={2,&n};\n    struct Box b=a;\n    b.value+=2;\n    *b.link+=b.value;",
            "a.value+*a.link",
            9,
            [5, 7, 11],
            "The integer members are independent. Both pointer members identify n, which changes from three to seven.",
        ),
    ],
}
