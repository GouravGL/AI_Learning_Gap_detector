"""Create a portable release from an allowlist and verify the extracted bytes."""
import argparse
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
NAME = "AI_Skill_Gap_Detector"
FILES = ["frontend/learning-logo.png", "app.py", "README.md", "AGENTS.md",
         "constraints-release.txt", "requirements.txt", "requirements-dev.txt", "requirements-installer.txt", "pyproject.toml", "config.toml", ".streamlit/config.toml", "pytest.ini",
         ".env.example", ".gitignore", ".dockerignore", "Dockerfile", "render.yaml", "deployment/start.sh",
         ".github/workflows/verify.yml",
         "setup_macos.sh", "start_macos.sh", "setup_windows.bat", "start_windows.bat"]
MODULES = ("agents", "ai", "database", "datasets", "engine", "evaluation", "frontend", "scripts", "tests")


def package(destination=None):
    files = {ROOT / name for name in FILES}
    for module in MODULES:
        files.update((ROOT / module).glob("*.py"))
    files.update(ROOT / p for p in ("database/schema.sql", "datasets/c_programming.json", "datasets/assessment_bank.json", "datasets/teaching_references.json",
                 "datasets/concept_oracles.json", "datasets/demo.sqlite3", "evaluation/synthetic_reviews.csv", "evaluation/synthetic_responses.csv"))
    files.update(ROOT / "docs" / name for name in (
        "SKILL_GAP_RELEASE.md", "DEPLOYMENT.md", "CONTENT_MAINTENANCE.md",
        "WORKED_SOLUTION_RELEASE.md", "CONCEPT_BANK_COVERAGE.md", "QUESTION_DIVERSITY_RELEASE.md",
        "ARCHITECTURE.md", "EVALUATION.md", "concept_bank_coverage.json",
    ))
    files.update(ROOT / "docs" / "screenshots" / name for name in ("welcome.png", "guided-practice.png"))
    for folder in ("educational-verification", "skill-gap-verification", "evaluation"):
        files.update((ROOT / "docs" / folder).glob("*.json"))
    files.update((ROOT / "database" / "migrations").glob("*.sql"))
    destination = Path(destination) if destination else ROOT / (NAME + "_Optimized_Final.zip")
    with TemporaryDirectory(dir=destination.parent) as directory:
        stage = Path(directory) / "candidate.zip"
        with ZipFile(stage, "w", ZIP_DEFLATED) as archive:
            for file in sorted(files):
                archive.write(file, Path(NAME) / file.relative_to(ROOT))
        with ZipFile(stage) as archive:
            assert archive.testzip() is None
            archive.extractall(directory)
        extracted = Path(directory) / NAME
        for file in files:
            assert file.read_bytes() == (extracted / file.relative_to(ROOT)).read_bytes()
        with sqlite3.connect(extracted / "datasets/demo.sqlite3") as db:
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert not db.execute("PRAGMA foreign_key_check").fetchall()
            for table in ("users", "responses", "agent_runs", "login_windows", "question_drafts", "guest_accounts", "audit_events", "curriculum_uploads"):
                assert db.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)
            assert db.execute("SELECT count(*) FROM questions WHERE active=0").fetchone() == (680,)
            assert db.execute("SELECT count(*) FROM questions WHERE active=1").fetchone() == (len(json.loads((extracted / "datasets/assessment_bank.json").read_text())),)
        stage.replace(destination)
    print(f"{destination} ({len(files)} verified files)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Optional archive path for a verified candidate.")
    package(parser.parse_args().output)
