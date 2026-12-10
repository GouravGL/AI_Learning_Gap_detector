"""Check provider provenance, submitted numeric values and teaching in a local test preview."""

import argparse
import asyncio
import json
from pathlib import Path
from secrets import token_urlsafe

from playwright.async_api import async_playwright, expect
from database.store import Store
from datasets.reasoning import reasoning_family
from scripts.browser_acceptance import (
    button,
    heading,
    nav,
    register,
    principal,
    settled,
)
from scripts.browser_concept_learning import choose, continue_with, submit_item
from scripts.browser_smoke import default_chromium


async def run(args):
    if (
        not args.db.parent.name.startswith("skill-diversity-")
        or args.db.parent.resolve().parent != Path("/tmp").resolve()
        or args.db.name.startswith("learning")
    ):
        raise ValueError("Use the isolated verification database")
    results = []
    async with async_playwright() as api:
        browser = await api.chromium.launch(executable_path=default_chromium())
        expect.set_options(timeout=60000)
        try:
            for level in ("Easy", "Medium", "Hard"):
                page = await browser.new_page()
                await page.goto(args.url)
                email = token_urlsafe(10).lower() + "@test.invalid"
                await register(
                    page, email, token_urlsafe(18), "Synthetic authoring learner"
                )
                store = Store(args.db)
                student = principal(store, email)
                await nav(page, "Learn & Practice")
                await choose(page, "Subject", "Python Programming")
                await choose(page, "Topic", "Integer arithmetic")
                await choose(page, "Learning mode", "Guided Practice")
                await page.get_by_role("radio", name=level, exact=True).press("Space")
                await choose(page, "Number of questions", "Custom")
                count = page.get_by_role("spinbutton", name="Custom question count")
                await count.fill("1")
                await count.press("Enter")
                await settled(page)
                await button(page, "Start Learning").click()
                families = set()
                for stage in ("Start", "More Questions"):
                    if stage == "More Questions":
                        await continue_with(page, "More Questions at This Level", 1)
                    await expect(button(page, "Submit answer")).to_be_visible(
                        timeout=80000
                    )
                    with store.connect() as db:
                        row = db.execute(
                            """SELECT s.next_question,c.method,q.family,q.difficulty,q.concept FROM practice_sessions s
                            JOIN questions q ON q.id=s.next_question LEFT JOIN session_compositions c
                            ON c.session=s.id AND c.question=s.next_question WHERE s.student=? AND completed_at IS NULL""",
                            (student,),
                        ).fetchone()
                    source = row["method"]
                    family = reasoning_family(row["family"])
                    assert (
                        family not in families
                        and row["concept"] == "py-arithmetic"
                        and row["difficulty"]
                        == ("Easy", "Medium", "Hard").index(level) + 1
                    )
                    families.add(family)
                    if source:
                        await expect(
                            page.get_by_text(source, exact=True)
                        ).to_be_visible()
                    await submit_item(page, store, student, right=False)
                    await expect(heading(page, "Assessment results")).to_be_visible()
                    with store.connect() as db:
                        q = db.execute(
                            """SELECT q.prompt,r.correct,t.response,n.entered FROM responses r JOIN questions q ON q.id=r.question
                            JOIN knowledge_trace t ON t.response=r.id LEFT JOIN numeric_responses n ON n.response=r.id WHERE r.student=? AND r.question=?""",
                            (student, row["next_question"]),
                        ).fetchone()
                    assert q["correct"] == 0 and (
                        source is None or q["entered"] is not None
                    )
                    results.append(
                        dict(
                            level=level,
                            stage=stage,
                            family=family,
                            source=source or "Offline fallback",
                            question=row["next_question"],
                            prompt=q["prompt"],
                            graded=True,
                        )
                    )
                    args.out.write_text(json.dumps(results, indent=2))
                    print(level, stage, source or "Offline fallback", flush=True)
                await page.close()
        finally:
            await browser.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--url", default="http://127.0.0.1:18649")
    asyncio.run(run(p.parse_args()))
