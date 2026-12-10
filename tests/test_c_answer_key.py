"""Evaluate the actual authored prompt snippets using an independent C11 compiler."""
import os
import re
import shutil
import subprocess

import pytest

from evaluation.research import load_bank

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


def test_compiled_c_answer_key(tmp_path):
    compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
    if not compiler:
        pytest.skip("Install a C11 compiler for the independent answer-key test.")
    bank = list(load_bank(legacy_c_only=True).values())
    source = ["#include <stdio.h>"]
    for i, item in enumerate(bank):
        globals_, body, result = compile_unit(item)
        if globals_:
            # Per-item prefixes isolate the functions and file-scope variables.
            words = set(re.findall(r"\b(set|twice|diff|next|add|cap|f|g|eligible|update|clear|x|y)\b", globals_))
            body, globals_, result = [re.sub(r"\b\w+\b", lambda m: f"item{i}_{m[0]}" if m[0] in words else m[0], text)
                                      for text in (body, globals_, result)]
            if item.family == "functions-9":
                # The file-scope n and shadowing parameter may share the same translated spelling.
                globals_ = re.sub(r"\bn\b", f"item{i}_n", globals_)
            source.append(globals_)
        source.append(f"static double value_{i}(void) {{ {body}; return (double)({result}); }}")
    source.append("int main(void) {")
    source.extend(f'printf("%.10g\\n", value_{i}());' for i in range(len(bank)))
    source.append("return 0;}")
    path = tmp_path / "check_bank.c"
    binary = tmp_path / ("check_bank.exe" if os.name == "nt" else "check_bank")
    path.write_text("\n".join(source), encoding="utf-8")
    built = subprocess.run([compiler, "-std=c11", "-pedantic-errors", str(path), "-o", str(binary)],
                           text=True, capture_output=True, timeout=25)
    assert built.returncode == 0, built.stderr
    run = subprocess.run([str(binary)], check=True, text=True, capture_output=True, timeout=10)
    answers = run.stdout.splitlines()
    assert len(answers) == len(bank)
    for item, answer in zip(bank, answers, strict=True):
        assert float(answer) == float(item.options[item.answer].text), item.id
