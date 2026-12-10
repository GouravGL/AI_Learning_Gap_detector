"""Development-only adapter for the original, authored C fixtures."""
import re

# Expected expression to observe after executing the corresponding item stem.
RESULTS = {
    "variables": ["x", "x", "n", "y", "offset", "n", "n", "saved", "d", "last"],
    "operators": [None, None, None, "y", None, None, None, None, None, "saved"],
    "conditionals": ["x", "y", "y", "x", None, "code", "code", "status", "status", None],
    "loops": ["count", "x", "count", "count", "count", "count", "count", "used", "count", "n"],
    "arrays": ["x[1]", "x[1]", None, "x[1]", "last", "sum", "v[2]", None, None, "v[1]"],
    "functions": ["n", None, None, None, "n", None, None, None, None, "n"],
    "pointers": ["*p", "x", "x", None, "count", "*q", "*p", "x", None, "snapshot"],
    "structures": [None] * 8 + ["rows[1].n", None],
}


def compile_unit(item):
    parts = re.findall(r"`([^`]+)`", item.prompt)
    topic, number = item.family.split("-")
    n = int(number)
    result = RESULTS[topic][n-1]
    globals_ = ""
    body = ""
    if topic == "variables" and n == 2:
        globals_ = parts[1]
    elif topic in {"operators", "conditionals"} and result is None:
        result = parts[0]
        if topic == "conditionals":
            name = "reading" if n == 5 else "x"
            value = re.search(rf"\b{name} = (\d+)", item.prompt)[1]
            body = f"int {name} = {value};"
    elif topic == "loops" and n in {1, 3, 5, 6, 7, 9}:
        inner = parts[0].split("{")[0]
        if n == 6:
            inner += "{" + parts[1] + " ++count;}"
        else:
            inner += " {++count;}"
        body = "int count = 0;" + inner
    elif topic == "arrays" and n == 5:
        body = (parts[0] + "; int last = -1;"
                "for (int i = 0; i < (int)(sizeof samples / sizeof *samples); ++i) { samples[i] = i; last = i; }")
    elif topic == "arrays" and n in {3, 8, 9}:
        body, result = parts
    elif topic == "functions":
        if n == 1:
            globals_, body = parts
        elif n in {2, 3, 4, 6}:
            result, globals_ = parts
        elif n == 5:
            globals_ = parts[1]
            initial = re.search(r"from n = (\d+)", item.prompt)[1]
            body = f"int n = {initial}; " + parts[0]
        elif n == 7:
            globals_, result = " ".join(parts[:2]), parts[2]
        elif n in {8, 9}:
            globals_, result = parts
        else:
            body, globals_ = parts
    elif topic == "pointers" and n == 5:
        globals_, invocation = parts
        initial = re.search(r"count is (\d+)", item.prompt)[1]
        body = f"int count = {initial}; {invocation};"
    elif topic in {"arrays", "pointers", "structures"} and result is None:
        body, result = (parts if parts[0].endswith(";") else parts[::-1])
    elif topic == "variables" and n in {5, 6}:
        body = " ".join(parts)
    else:
        body = parts[-1]
    return globals_, body, result
