"""Verify the learning journey in two real app processes using a fresh synthetic SQLite DB."""

import argparse
import asyncio
from contextlib import contextmanager
from functools import partial
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import subprocess
import sys
from time import perf_counter

from playwright.async_api import Error, async_playwright, expect

from database.store import Store
from scripts.browser_acceptance import (
    button,
    field,
    heading,
    nav,
    principal,
    register,
    settled,
    sign_in,
    text,
)
from scripts.browser_smoke import default_chromium, ready

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def server(args, url, phase):
    env = os.environ | {
        "LEARNING_GAP_DB": str(args.db),
        "LEARNING_GAP_AI_PROVIDER": "offline",
        "LEARNING_GAP_PYTHON": sys.executable,
    }
    for key in ("DATABASE_URL", "LEARNING_GAP_ENV", "LEARNING_GAP_AI_KEY"):
        env.pop(key, None)
    with (args.db.parent / f"concept-{phase}.log").open("w") as log:
        process = subprocess.Popen(
            [
                "sh",
                "start_macos.sh",
                "--server.port",
                str(args.port),
                "--server.address",
                "127.0.0.1",
                "--server.headless",
                "true",
                "--server.fileWatcherType",
                "none",
            ],
            cwd=ROOT,
            env=env,
            stdout=log,
            stderr=log,
        )
        try:
            ready(url, process)
            yield process.pid
        finally:
            process.terminate()
            process.wait(timeout=15)


async def choose(page, label, value):
    """Streamlit replaces the option list when a preceding preference reruns the page."""
    if label == "Learning mode":
        from scripts.browser_acceptance import section
        await section(page,"Learning settings")
    combo = page.get_by_role("combobox", name=label, exact=True)
    selected = (
        page.get_by_test_id("stSelectbox")
        .filter(has=combo)
        .get_by_text(value, exact=True)
    )
    for attempt in range(4):
        await settled(page)
        if await combo.input_value() == value or await selected.is_visible():
            return
        try:
            await combo.press("Escape")
            await combo.click(timeout=3000)
            option = page.get_by_role("option", name=value, exact=True)
            if not await option.is_visible():
                await combo.fill(value[:-1] or value)
            await expect(option).to_be_visible(timeout=3000)
            await option.scroll_into_view_if_needed(timeout=3000)
            await option.click(timeout=4000)
            await expect(combo).to_have_attribute(
                "aria-expanded", "false", timeout=3000
            )
            if not await selected.is_visible():
                await expect(combo).to_have_value(value, timeout=2500)
            await settled(page)
            return
        except (Error, AssertionError):
            if attempt == 3:
                raise


async def submit_item(page, store, student, right=True):
    await expect(button(page, "Submit answer")).to_be_visible()
    await settled(page)
    with store.connect() as db:
        q = db.execute(
            "SELECT q.id,q.answer,q.difficulty,q.family,d.item_type FROM practice_sessions s JOIN questions q ON q.id=s.next_question LEFT JOIN item_design d ON d.question=q.id WHERE s.student=? AND s.completed_at IS NULL",
            (student,),
        ).fetchone()
    form = page.get_by_test_id("stForm").filter(has=button(page, "Submit answer"))
    index = q["answer"] if right else (q["answer"] + 1) % 4
    if q["item_type"] == "Numerical answer":
        with store.connect() as db:
            value = int(db.execute("SELECT text FROM answer_options WHERE question=? AND position=?", (q["id"],q["answer"])).fetchone()[0])
        await form.get_by_role("textbox",name="Numerical answer").fill(str(value if right else value+1))
    elif q["item_type"] == "True or False":
        for offset, bit in enumerate((1, 2)):
            await (
                form.get_by_role("radio")
                .nth(2 * offset + int(not (index & bit)))
                .press("Space")
            )
    elif q["item_type"] == "Multiple answer":
        chosen = [f"Statement {bit} is true" for bit in (1, 2) if index & bit] or [
            "Neither statement is true"
        ]
        for label in chosen:
            control = form.get_by_role("checkbox", name=label, exact=True)
            await control.press("Space")
            await expect(control).to_be_checked()
    else:
        choice = form.get_by_role("radio").nth(index)
        await choice.press("Space")
        await expect(choice).to_be_checked()
    await button(page, "Submit answer").click()
    return dict(q)


async def continue_with(page, action, count):
    await expect(heading(page, "Assessment results")).to_be_visible()
    box = page.get_by_role("spinbutton", name="Additional questions")
    await settled(page)
    target = page.get_by_role("radio", name=action, exact=True)
    await target.press("Space")
    await expect(target).to_be_checked()
    await box.fill(str(count))
    await box.press("Tab")
    await settled(page)
    await button(page, "Continue learning").click()


async def main(args):
    if args.db.exists():
        raise ValueError("Choose a new synthetic database.")
    url = f"http://127.0.0.1:{args.port}"
    email = f"{token_urlsafe(8).lower()}@student.invalid"
    password = token_urlsafe(18)
    store = Store(args.db)
    report = {"synthetic": True, "provider": "offline", "viewports": []}
    async with async_playwright() as api:
        expect.set_options(timeout=20000)
        browser = await api.chromium.launch(executable_path=args.chromium)
        try:
            with server(args, url, "first") as pid:
                ctx = await browser.new_context(viewport={"width": 1280, "height": 900})
                page = await ctx.new_page()
                await page.goto(url)
                await register(page, email, password, "Concept learner")
                student = principal(store, email)
                await nav(page, "Learn & Practice")
                await choose(page, "Subject", "C Programming")
                await choose(page, "Topic", "Arrays")
                await choose(page, "Learning mode", "Learn Concepts First")
                await page.get_by_role("radio", name="Easy", exact=True).press("Space")
                await choose(page, "Number of questions", "15")
                await expect(
                    text(
                        page,
                        "C Programming · Easy · 15 questions available for this session",
                    )
                ).to_be_visible()
                for width in (390, 768, 1280):
                    await page.set_viewport_size({"width": width, "height": 850})
                    await expect(button(page, "Start Learning")).to_be_visible()
                    assert (
                        await page.evaluate(
                            "document.documentElement.scrollWidth-innerWidth"
                        )
                        <= 1
                    )
                    report["viewports"].append(width)
                await button(page, "Start Learning").click()
                await expect(text(page, "Solved example")).to_be_visible()
                await button(page, "Start questions").click()
                attempts = []

                submit = partial(submit_item, page, store, student)
                more = partial(continue_with, page)

                start = perf_counter()
                for i in range(15):
                    attempts.append(await submit(i != 0))
                    if i == 0:
                        await expect(
                            heading(page, "Discuss this answer")
                        ).to_be_visible()
                        await (
                            page.locator("summary")
                            .filter(has_text="Step-by-step solution")
                            .click()
                        )
                        await expect(text(page, "Review this answer")).to_be_visible()
                        await choose(page, "Quick learning action", "Explain Simply")
                        await button(page, "Ask tutor").click()
                        await expect(
                            page.get_by_test_id("stChatMessage").last
                        ).to_contain_text("Verified teaching materials")
                        await field(page, "Ask a doubt about this answer").fill(
                            "Explain step 2"
                        )
                        await button(page, "Send doubt").click()
                        await expect(
                            page.get_by_test_id("stChatMessage").last
                        ).to_contain_text("Step 2 of")
                        await button(page, "Practice Similar Question").click()
                        await expect(
                            heading(page, "Independent practice question")
                        ).to_be_visible()
                        with store.connect() as db:
                            cq = db.execute(
                                "SELECT q.answer,q.difficulty FROM questions q JOIN teaching_checks c ON c.question=q.id WHERE c.student=? AND c.outcome IS NULL",
                                (student,),
                            ).fetchone()
                            assert cq["difficulty"] == 1
                        cf = page.get_by_test_id("stForm").filter(
                            has=button(page, "Check my answer")
                        )
                        await cf.get_by_role("radio").nth(cq["answer"]).press("Space")
                        await button(page, "Check my answer").click()
                        await expect(
                            text(
                                page,
                                "Correct. Your learning profile now includes this independent practice response.",
                            )
                        ).to_be_visible()
                    if i < 14:
                        await button(page, "Continue to next question").click()
                assert {q["difficulty"] for q in attempts} == {1} and len(
                    {q["id"] for q in attempts}
                ) == 15
                report["fixed_easy"] = {
                    "count": 15,
                    "distinct_families": len({q["family"] for q in attempts}),
                    "seconds": round(perf_counter() - start, 2),
                    "followups": 1,
                }
                print(
                    "Fixed Easy, fifteen questions, contextual teaching and independent follow-up passed.",
                    flush=True,
                )
                await more("More Questions at This Level", 2)
                more_ids = []
                for i in range(2):
                    q = await submit()
                    more_ids.append(q["id"])
                    assert q["difficulty"] == 1
                    if not i:
                        await button(page, "Continue to next question").click()
                assert set(more_ids).isdisjoint(q["id"] for q in attempts)
                report["fresh_additional_questions"] = 2
                await more("Try Medium Questions", 1)
                await expect(text(page, "Compare a second case")).to_be_visible()
                await button(page, "Start questions").click()
                assert (await submit())["difficulty"] == 2
                await button(page, "Finish").click()
                await choose(page, "Learning mode", "Adaptive Learning")
                await page.get_by_role("radio", name="Medium", exact=True).press(
                    "Space"
                )
                await choose(page, "Number of questions", "5")
                await button(page, "Start Learning").click()
                levels = []
                for i in range(5):
                    q = await submit()
                    levels.append(q["difficulty"])
                    if i < 4:
                        await button(page, "Continue to next question").click()
                        if i == 2:
                            await expect(
                                page.get_by_text(
                                    "Difficulty changed to Hard.", exact=False
                                )
                            ).to_be_visible()
                assert levels == [2, 2, 2, 3, 3], levels
                report["adaptive_levels"] = levels
                await more("Start Mastery Verification", 3)
                await expect(heading(page, "Independent mastery")).to_be_visible()
                for i in range(3):
                    await expect(heading(page, "Discuss this answer")).to_have_count(0)
                    await submit()
                    if i < 2:
                        await expect(text(page, f"Question {i+2} of 3")).to_be_visible()
                await expect(text(page, "Independent check passed.")).to_be_visible()
                await ctx.close()
            with server(args, url, "restart") as other:
                assert pid != other
                ctx = await browser.new_context(viewport={"width": 390, "height": 844})
                page = await ctx.new_page()
                await page.goto(url)
                await sign_in(page, email, password)
                await nav(page, "My Progress")
                await expect(heading(page, "Assessment history")).to_be_visible()
                with store.connect() as db:
                    count = db.execute(
                        "SELECT COUNT(*) FROM responses WHERE student=?", (student,)
                    ).fetchone()[0]
                    assert count == 27, count
                    check = db.execute(
                        "SELECT status FROM retention_checks WHERE student=?",
                        (student,),
                    ).fetchone()[0]
                    assert check == "pending"
                report["fresh_process"] = {"responses": count, "retention": check}
                formats = []
                for subject, topic, level, objective in [
                    (
                        "C Programming",
                        "Arrays",
                        "Medium",
                        "Check array bounds and partial initialization",
                    ),
                    (
                        "Python Programming",
                        "Python ranges and loops",
                        "Medium",
                        "Check independent properties of a Python range",
                    ),
                ]:
                    await nav(page, "Learn & Practice")
                    await choose(page, "Subject", subject)
                    await settled(page)
                    if subject == "Python Programming":
                        with store.connect() as db:
                            topic = db.execute(
                                "SELECT title FROM concepts WHERE id='py-ranges'"
                            ).fetchone()[0]
                    await choose(page, "Topic", topic)
                    await settled(page)
                    await choose(page, "Learning mode", "Guided Practice")
                    await settled(page)
                    await page.get_by_role("radio", name=level, exact=True).press(
                        "Space"
                    )
                    await choose(page, "Number of questions", "Custom")
                    await settled(page)
                    custom = page.get_by_role(
                        "spinbutton", name="Custom question count"
                    )
                    await custom.fill("1")
                    await custom.press("Enter")
                    from scripts.browser_acceptance import section

                    await section(page, "Focus on a concept or question type")
                    await settled(page)
                    await choose(page, "Subtopic or learning objective", objective)
                    await expect(text(page, f"Learning objective · {objective}")).to_be_visible()
                    await button(page, "Start Learning").click()
                    current = await submit_item(page, store, student)
                    formats.append(current["item_type"])
                    await expect(heading(page, "Assessment results")).to_be_visible()
                    with store.connect() as db:
                        grade = db.execute(
                            "SELECT correct FROM responses WHERE student=? AND question=? ORDER BY id DESC LIMIT 1",
                            (student, current["id"]),
                        ).fetchone()
                        assert grade and grade[0] == 1, current["id"]
                    await button(page, "Finish").click()
                assert formats == ["True or False", "Multiple answer"], formats
                report["graded_formats"] = formats
                await nav(page, "Learn & Practice")
                await choose(page, "Subject", "C Programming")
                await choose(page, "Topic", "Arrays")
                await choose(page, "Learning mode", "Learn Concepts First")
                await page.get_by_role("radio", name="Hard", exact=True).press("Space")
                await button(page, "Start Learning").click()
                await expect(text(page, "Worked challenge")).to_be_visible()
                await expect(
                    page.get_by_text("Copy index 1 into index 2", exact=False)
                ).to_be_visible()
                report["hard_worked_lesson"] = "C Programming · Arrays"
                await ctx.close()
                print(
                    "Fresh practice, Medium lesson, adaptive Hard, mastery and restart passed.",
                    flush=True,
                )
        finally:
            await browser.close()
    print(json.dumps(report, indent=2))
    args.out.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--port", type=int, default=18527)
    p.add_argument(
        "--chromium",
        default=default_chromium(),
    )
    asyncio.run(main(p.parse_args()))
