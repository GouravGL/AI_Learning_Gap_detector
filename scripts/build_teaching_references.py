"""Build immutable teaching references from repository-authored cases, never from uploads."""

import ast
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys

from scripts.assessment_cases import MODELS
from scripts.build_assessment_bank import build


def fingerprint(prompt, options, explanation):
    return sha256(
        json.dumps([prompt, options, explanation], ensure_ascii=False).encode()
    ).hexdigest()


def python_trace(program):
    frames = []

    def trace(frame, event, arg):
        if frame.f_code.co_filename == "<authored example>" and event == "line":
            values = ", ".join(
                f"{k}={v!r}"
                for k, v in frame.f_locals.items()
                if not k.startswith("_")
                and isinstance(v, (int, float, str, tuple, list, dict))
            )
            frames.append(
                [
                    str(frame.f_lineno),
                    program.splitlines()[frame.f_lineno - 1].strip(),
                    values[:200] or "—",
                ]
            )
        return trace

    printed = io.StringIO()
    previous = sys.gettrace()
    try:
        with redirect_stdout(printed):
            sys.settrace(trace)
            exec(compile(program, "<authored example>", "exec"), {})
    finally:
        sys.settrace(previous)
    trace_rows = (
        frames
        if len(frames) <= 15
        else frames[:8] + [["…", "Intermediate iterations omitted", "…"]] + frames[-6:]
    )
    return printed.getvalue().strip(), trace_rows


def main():
    refs = {}
    for q in build():
        correct = q.options[q.answer]
        ref = {
            "fingerprint": fingerprint(q.prompt, q.options, q.explanation),
            "answer": correct,
        }
        match = re.search(r"```python\n(.*?)\n```", q.prompt, re.S)
        if match:
            output, trace = python_trace(match[1])
            assert output == correct, q.id
            ref["trace"] = trace
        if q.concept in MODELS and q.id.startswith("studio-"):
            index, variant = map(int, q.id.split("-")[-2:])
            if index < len(MODELS[q.concept]):
                case = MODELS[q.concept][index]
                formula, data = case.reference
                values = data[variant]

                class Substitute(ast.NodeTransformer):
                    def visit_Name(self, node):
                        return (
                            ast.Constant(value=values[node.id])
                            if node.id in values
                            else node
                        )

                numeric = Substitute().visit(ast.parse(formula, mode="eval"))
                result = eval(
                    compile(
                        ast.fix_missing_locations(numeric), "<authored formula>", "eval"
                    ),
                    {
                        "__builtins__": {},
                        "abs": abs,
                        "min": min,
                        "max": max,
                        "sum": sum,
                        "len": len,
                    },
                )
                assert abs(float(correct) - result) < 0.00501
                partials = []
                for node in ast.walk(numeric):
                    if isinstance(node, ast.BinOp) and node is not numeric.body:
                        value = eval(
                            compile(
                                ast.Expression(node), "<authored subexpression>", "eval"
                            ),
                            {
                                "__builtins__": {},
                                "abs": abs,
                                "min": min,
                                "max": max,
                                "len": len,
                                "sum": sum,
                            },
                        )
                        line = f"{ast.unparse(node)} = {value:.6g}"
                        if line not in partials:
                            partials.append(line)
                ref["intermediate"] = list(reversed(partials[:4]))
                ref["calculation"] = [
                    ast.unparse(ast.parse(formula, mode="eval")),
                    ast.unparse(numeric),
                    correct,
                ]
        refs[q.id] = ref
    path = Path(__file__).resolve().parents[1] / "datasets/teaching_references.json"
    path.write_text(json.dumps(refs, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(len(refs), "item references")


if __name__ == "__main__":
    main()
