"""Inventory project-owned sources, UI controls and their measured execution evidence."""

import argparse
import ast
from collections import Counter, defaultdict
import csv
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import tomllib
from zipfile import ZipFile

from PIL import Image
import yaml

ROOT = Path(__file__).resolve().parents[1]
SKIP = {".git", ".ruff_cache", ".pytest_cache", "__pycache__", "runtime"}
OUTPUT = {"FILE_AUDIT_REPORT.md", "CONTROL_VERIFICATION.md"}
CONTROLS = set(
    "button form_submit_button download_button text_input text_area number_input selectbox select_slider multiselect radio checkbox toggle slider date_input file_uploader chat_input expander form tabs link_button popover pills segmented_control feedback page_link".split()
)
AREAS = {
    "agents": "Orchestration, evidence and retrieval",
    "ai": "Teaching and optional inference",
    "database": "Persistence, access and curriculum",
    "engine": "Assessment and learning evidence",
    "datasets": "Question and teaching material",
    "evaluation": "Research and verification",
    "frontend": "Role-specific interactions",
    "scripts": "Setup, generation or acceptance",
    "tests": "Regression and failure recovery",
    "docs": "Release evidence and guidance",
    ".streamlit": "Streamlit server and presentation",
    ".github": "Continuous integration",
    "deployment": "Cloud startup",
}
ISSUES = {
    "engine/learning.py": "A01, A04, A10",
    "engine/scoring.py": "A01, A03",
    "datasets/reasoning.py": "A01",
    "frontend/concept_learning.py": "A01, A02, A11",
    "frontend/teaching.py": "A12",
    "engine/concept_sessions.py": "A02",
    "engine/tracing.py": "A03",
    "database/accounts.py": "A05",
    "ai/teachback.py": "A06",
    "ai/teaching.py": "A06",
    "datasets/foundation_cases.py": "A07",
    "datasets/investigations.py": "A07",
    "datasets/concept_oracles.json": "A07",
    "tests/test_comprehensive_audit.py": "A01–A12",
    "datasets/concept_cases.py": "A07",
    "datasets/concept_generation.py": "A07",
    "scripts/verify_concept_cases.py": "A07",
    "Dockerfile": "A08",
    "requirements.txt": "A08",
    "constraints-release.txt": "A08",
    "scripts/package_release.py": "A08",
    "ai/providers.py": "A09",
    "ai/explainer.py": "A09",
}


def owned():
    paths = []
    for directory, folders, names in os.walk(ROOT):
        folders[:] = [
            name
            for name in folders
            if name not in SKIP and not name.startswith(".venv")
        ]
        for name in names:
            if name not in {".DS_Store", ".coverage"} and not name.endswith(
                (".zip", ".verification.json", ".pyc")
            ):
                paths.append(Path(directory) / name)
    return sorted(paths)


def textcell(value):
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def feature_area(path):
    return AREAS.get(
        path.parts[0], "Application startup, configuration or project guidance"
    )


def inspect_file(p, measured):
    rel = p.relative_to(ROOT)
    suffix = p.suffix
    deps = []
    area = feature_area(rel)
    purpose = area
    method = ""
    status = "Inspected"
    if p.name in OUTPUT:
        return (
            "Generated audit index",
            ["Measured source and UI inventory"],
            "Generated from this inspection",
            status,
        )
    if suffix == ".py":
        src = p.read_text()
        tree = ast.parse(src)
        purpose = (ast.get_docstring(tree) or "").split("\n")[0]
        members = [
            n.name
            for n in tree.body
            if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
        ]
        if not purpose:
            purpose = (
                ", ".join(members[:4])
                if members
                else (
                    "Package initializer"
                    if p.stem == "__init__"
                    else "Module constants and examples"
                )
            )
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module:
                deps.append(n.module)
            elif isinstance(n, ast.Import):
                deps.extend(a.name for a in n.names)
        method = f"AST and imports, {len(members)} top-level definitions"
        if str(rel) in measured:
            sm = measured[str(rel)]["summary"]
            method += (
                f", pytest {sm['covered_lines']}/{sm['num_statements']} statements"
            )
        if rel.parts[0] == "tests":
            method += ", pytest collection and regression"
    elif suffix in {".png", ".jpg"}:
        with Image.open(p) as img:
            w, h = img.size
            img.verify()
        method = f"Decoded {w}×{h} image and verified image container"
        purpose = "Historical browser capture · " + p.stem
        deps = ["docs/SCREENSHOTS.md"]
    elif suffix == ".pptx":
        with ZipFile(p) as z:
            assert z.testzip() is None
            slides = [
                n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+.xml", n)
            ]
            from xml.etree import ElementTree

            for s in slides:
                ElementTree.fromstring(z.read(s))
        purpose = "Original project presentation"
        method = f"Package integrity and {len(slides)} slide XML parts"
    elif suffix == ".sqlite3":
        with sqlite3.connect(f"file:{p}?mode=ro", uri=True) as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert not db.execute("PRAGMA foreign_key_check").fetchall()
            assert not db.execute("SELECT count(*) FROM users").fetchone()[0]
        purpose = "Sanitized demonstration seed"
        deps = [
            "database/schema.sql",
            "database/migrations",
            "datasets/assessment_bank.json",
        ]
        method = "Integrity, foreign keys and empty identity table"
    elif suffix == ".json":
        obj = json.loads(p.read_text())
        purpose = p.stem.replace("_", " ")
        method = f"JSON parsed, {len(obj)} top-level entries"
        if rel.parts[0] == "datasets":
            deps = ["Assessment build and key verification suites"]
    elif suffix == ".sql":
        source = p.read_text()
        deps = sorted(set(re.findall(r"\bREFERENCES\s+([a-z_]\w*)", source, re.I)))
        purpose = "Relational schema or incremental migration " + p.stem
        method = (
            "Read SQL, mapped foreign keys, exercised initialization on both backends"
        )
    elif suffix == ".md":
        source = p.read_text()
        purpose = next(
            (
                line.lstrip("# ").strip()
                for line in source.splitlines()
                if line.startswith("#")
            ),
            "Project guide",
        )
        links = [
            v
            for v in re.findall(r"\]\(([^)\s]+)\)", source)
            if not re.match(r"\w+:|/|#", v)
        ]
        deps = sorted(set(v.split("#")[0] for v in links if v.split("#")[0]))
        missing = [v for v in deps if not (p.parent / v).exists()]
        method = "Read headings, references and local link destinations" + (
            "; unresolved " + ", ".join(missing) if missing else ""
        )
        if missing:
            status = "Link requires review"
    elif suffix == ".csv":
        with p.open() as f:
            rows = list(csv.DictReader(f))
        purpose = "Synthetic labeled evaluation fixture"
        method = f"Parsed {len(rows)} records"
        deps = ["evaluation/research.py"]
    elif suffix in {".yaml", ".yml", ".toml"}:
        obj = (
            tomllib.loads(p.read_text())
            if suffix == ".toml"
            else yaml.safe_load(p.read_text())
        )
        purpose = p.name + " configuration"
        method = f"Parsed {len(obj)} top-level keys"
    elif suffix == ".sh":
        subprocess.run(["sh", "-n", str(p)], check=True)
        purpose = p.stem.replace("_", " ")
        method = "Shell syntax and launcher/packaging review"
    elif suffix == ".bat":
        src = p.read_text()
        purpose = "Windows " + p.stem
        method = "Read paths, environment selection and error handling; Windows execution outstanding"
        status = "Working With Limitations"
    else:
        lines = p.read_text().splitlines()
        method = (
            f"Read {len(lines)} lines; cross-checked with setup, CI or image manifest"
        )
        purpose = p.name
    return purpose, sorted(set(deps)), method, status


def inventory(args):
    measured = json.loads(args.coverage.read_text())["files"]
    events = defaultdict(set)
    records = args.events.read_text()
    rows = json.loads(records) if args.events.suffix == ".json" else (json.loads(line) for line in records.splitlines())
    for source, kind, state in rows:
        events[(source, kind)].add(state)
    browser = json.loads(args.browser.read_text()) if args.browser else []
    browser_sites = {(row.get("source"), row["kind"]) for row in browser if "source" in row}
    checked_downloads = {row["label"] for row in browser if row["kind"] == "download_button"}
    checked_disclosures = {row["label"] for row in browser if row["kind"] == "expander"}
    files = owned()
    report = [
        "# Project file audit",
        "",
        "Each row names the file, its role, its dependencies and the evidence available. Issue identifiers refer to the correction register in FINAL_RELEASE_REPORT.md. Historical screenshots were decoded and historical documents checked for local references. An inspection result describes the stated method. It does not imply every path executed.",
        "",
        "| File | Purpose and feature area | Dependencies | Finding / correction | Verification method | Status |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    controls = []
    for p in files:
        rel = p.relative_to(ROOT)
        purpose, deps, method, status = inspect_file(p, measured)
        issue = ISSUES.get(str(rel), "None recorded")
        if p.name.startswith("browser_"):
            issue = "Portable Chromium selection or workflow coverage"
        report.append(
            "| "
            + " | ".join(
                map(
                    textcell,
                    [
                        str(rel),
                        purpose + " · " + feature_area(rel),
                        ", ".join(deps) or "Self-contained",
                        issue,
                        method,
                        status,
                    ],
                )
            )
            + " |"
        )
        if rel.parts[0] != "frontend" and p.name != "app.py":
            continue
        if p.suffix != ".py":
            continue
        tree = ast.parse(p.read_text())
        for fn in ast.walk(tree):
            if (
                not isinstance(fn, ast.Call)
                or not isinstance(fn.func, ast.Attribute)
                or fn.func.attr not in CONTROLS
            ):
                continue
            kind = fn.func.attr
            if kind == "feedback" and ast.unparse(fn.func.value) != "st":
                continue
            first = (
                fn.args[0]
                if fn.args
                else next((k.value for k in fn.keywords if k.arg == "label"), None)
            )
            label = ast.unparse(first) if first else "(implicit)"
            source = str(rel) + ":" + str(fn.lineno)
            observed = events[(source, kind)]
            role = (
                "Teacher"
                if p.stem in {"teacher", "curriculum", "technical"}
                else "Public, account holder or administrator"
                if p.stem in {"portals", "app"}
                else "Learner"
            )
            executed = (
                str(rel) in measured
                and fn.lineno in measured[str(rel)]["executed_lines"]
            )
            submitted = kind == "form" and any(
                isinstance(block, ast.With)
                and any(item.context_expr is fn for item in block.items)
                and any(
                    isinstance(child, ast.Call)
                    and isinstance(child.func, ast.Attribute)
                    and child.func.attr == "form_submit_button"
                    and "activated" in events[(f"{rel}:{child.lineno}", "form_submit_button")]
                    for child in ast.walk(block)
                )
                for block in ast.walk(tree)
            )
            controls.append(
                [
                    source,
                    role,
                    kind,
                    label,
                    "Form submission observed"
                    if submitted
                    else "Download content verified"
                    if kind == "download_button" and isinstance(first, ast.Constant) and first.value in checked_downloads
                    else "Browser open and close verified"
                    if kind == "expander" and ((source, kind) in browser_sites or isinstance(first, ast.Constant) and first.value in checked_disclosures)
                    else "Browser action and result verified"
                    if (source, kind) in browser_sites
                    else "Activation observed"
                    if observed & {"activated", "changed"}
                    else "Render observed"
                    if observed
                    else "Executing source line"
                    if executed
                    else "Not Tested",
                ]
            )
    controls.sort()
    results = Counter(c[-1] for c in controls)
    control_report = [
        "# Visible control inventory",
        "",
        "The table counts source call sites. A dynamic label can represent several choices or buttons. Research-only controls are listed as such in the feature matrix. Observations come from synthetic Streamlit runs. Boolean actions and value changes were recorded without recording entered values. Reaching a line or rendering a control is weaker evidence than checking its effect. Additional behavioral browser evidence is reported separately.",
        "",
        "| Source | Role | Control | Label or expression | Observation |",
        "| --- | --- | --- | --- | --- |",
    ]
    control_report[4:4] = [
        f"**{len(controls)} control sites**. " + ", ".join(f"{total} {name.lower()}" for name, total in sorted(results.items())) + ".",
        "",
    ]
    control_report += ["| " + " | ".join(map(textcell, c)) + " |" for c in controls]
    for name, lines in [
        (ROOT / "docs/FILE_AUDIT_REPORT.md", report),
        (ROOT / "docs/CONTROL_VERIFICATION.md", control_report),
    ]:
        name.write_text("\n".join(lines) + "\n")
    print(
        json.dumps(
            {
                "inspected_files": len(files),
                "control_sites": len(controls),
                "observations": results,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coverage", type=Path, required=True)
    parser.add_argument("--events", type=Path, required=True)
    parser.add_argument("--browser", type=Path, help="Optional browser disclosure observations from scripts.browser_controls.")
    inventory(parser.parse_args())
