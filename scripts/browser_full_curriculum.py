"""Five complete subject journeys on five device sizes; each cohort uses a fresh database."""

import argparse
import asyncio
from copy import copy
import json
from pathlib import Path
from secrets import token_urlsafe
from time import perf_counter

from scripts.browser_smoke import default_chromium
from playwright.async_api import async_playwright, expect
from database.store import Store
from datasets.teachback import PROBES
from scripts.browser_acceptance import (
    button,
    field,
    heading,
    nav,
    principal,
    register,
    section,
    settled,
    sidebar,
    sign_in,
    text,
)
from scripts.browser_concept_learning import choose, continue_with, server, submit_item

CASES = [
    ("C Programming", "Arrays", "arrays", 360, 800),
    ("Python Programming", "List slicing", "py-slices", 390, 844),
    ("Database Management Systems", "SQL NULL and COUNT", "db-null", 768, 1024),
    ("Machine Learning", "Train and test splits", "ml-split", 1366, 768),
    ("Computer Networks", "TCP byte sequencing", "net-tcp", 1920, 1080),
]


async def journey(browser, args, case):
    subject, _, topic, width, height = case
    url = f"http://127.0.0.1:{args.port}"
    store = Store(args.db)
    email = token_urlsafe(10).lower() + "@curriculum.invalid"
    password = token_urlsafe(24)
    start = perf_counter()
    errors = []
    bad_network = []
    stages = {}

    def mark(stage):
        stages[stage] = round(perf_counter() - start, 3)

    async def profile():
        ctx = await browser.new_context(
            viewport={"width": width, "height": height}, has_touch=width < 1000
        )
        page = await ctx.new_page()
        page.on("pageerror", lambda exc: errors.append(str(exc)[:220]))
        page.on(
            "response",
            lambda res: (
                bad_network.append(res.status)
                if res.status >= 400 and res.url.startswith(url)
                else None
            ),
        )
        return ctx, page

    async def layout(page):
        await settled(page)
        assert await page.evaluate(
            "document.documentElement.scrollWidth <= innerWidth + 1"
        )
        assert await page.get_by_test_id("stException").count() == 0

    with server(args, url, "full-" + topic) as pid:
        ctx, page = await profile()
        try:
            await page.goto(url)
            await register(page, email, password, "Curriculum learner")
            student = principal(store, email)
            with store.connect() as db:
                title = db.execute(
                    "SELECT title FROM concepts WHERE id=?", (topic,)
                ).fetchone()[0]
            await nav(page, "Learn & Practice")
            await choose(page, "Subject", subject)
            await choose(page, "Topic", title)
            await choose(page, "Learning mode", "Learn Concepts First")
            await page.get_by_role("radio", name="Easy", exact=True).press("Space")
            await choose(page, "Number of questions", "15")
            await expect(
                text(
                    page, f"{subject} · Easy · 15 questions available for this session"
                )
            ).to_be_visible()
            await layout(page)
            await button(page, "Start Learning").click()
            await expect(text(page, "Solved example")).to_be_visible()
            await button(page, "Start questions").click()
            mark("registered_selected_studied")
            used = set()

            async def submit(level, correct=True):
                q = await submit_item(page, store, student, correct)
                assert q["id"] not in used and q["difficulty"] == level
                used.add(q["id"])

            await submit(1, False)
            await expect(heading(page, "Discuss this answer")).to_be_visible()
            await section(page, "Step-by-step solution")
            chat = page.get_by_test_id("stChatMessage").last
            for turn, (prompt, match) in enumerate(
                [
                    ("Explain step 2", "Step 2 of"),
                    ("Explain again", PROBES[topic].question),
                    ("I am still confused", "Return to the prediction"),
                    ("AB"[PROBES[topic].answer], PROBES[topic].reason),
                    ("Give me another example", "Verified teaching materials"),
                    ("Give me a shortcut", "Verified teaching materials"),
                    ("Show a diagram", "Verified teaching materials"),
                    ("Explain step 1", "Step 1 of"),
                ],
                1,
            ):
                await field(page, "Ask a doubt about this answer").fill(prompt)
                await button(page, "Send doubt").click()
                await expect(page.get_by_test_id("stChatMessage")).to_have_count(
                    2 * turn
                )
                await expect(chat).to_contain_text(match)
                await settled(page)
            await button(page, "Practice Similar Question").click()
            await expect(heading(page, "Independent practice question")).to_be_visible()
            form = page.get_by_test_id("stForm").filter(
                has=button(page, "Check my answer")
            )
            with store.connect() as db:
                f = db.execute(
                    "SELECT q.id,q.answer FROM teaching_checks t JOIN questions q ON q.id=t.question WHERE student=? AND outcome IS NULL",
                    (student,),
                ).fetchone()
            await form.get_by_role("radio").nth(f["answer"]).press("Space")
            await button(page, "Check my answer").click()
            await expect(
                text(
                    page,
                    "Correct. Your learning profile now includes this independent practice response.",
                )
            ).to_be_visible()
            used.add(f["id"])
            for _ in range(14):
                await button(page, "Continue to next question").click()
                await submit(1)
            await expect(heading(page, "Assessment results")).to_be_visible()
            mark("fifteen_easy_dialogue_and_followup")
            await nav(page, "My Progress")
            await layout(page)
            await nav(page, "Learn & Practice")
            await continue_with(page, "More Questions at This Level", 100)
            await expect(
                page.get_by_text("You requested 100 more questions.", exact=False)
            ).to_be_visible()
            await continue_with(page, "More Questions at This Level", 1)
            await submit(1)
            for action, level in [
                ("Try Medium Questions", 2),
                ("Try Hard Questions", 3),
            ]:
                await continue_with(page, action, 2)
                await expect(text(page, "Solved example")).to_be_visible()
                await button(page, "Start questions").click()
                await submit(level)
                await button(page, "Continue to next question").click()
                await submit(level)
            await continue_with(page, "Start Mastery Verification", 3)
            await expect(heading(page, "Independent mastery")).to_be_visible()
            for i in range(3):
                await expect(text(page, f"Question {i+1} of 3")).to_be_visible()
                await submit_item(page, store, student)
            await expect(text(page, "Independent check passed.")).to_be_visible()
            await nav(page, "My Progress")
            await layout(page)
            await button(await sidebar(page), "Sign out").click()
            await sign_in(page, email, password)
            await nav(page, "My Progress")
            mark("more_medium_hard_mastery_and_login")
            with store.connect() as db:
                n = db.execute(
                    "SELECT count(*) FROM responses WHERE student=?", (student,)
                ).fetchone()[0]
                assert n == 24
                assert (
                    db.execute(
                        "SELECT count(*) FROM teaching_turns WHERE student=?",
                        (student,),
                    ).fetchone()[0]
                    == 8
                )
                assert (
                    db.execute(
                        "SELECT status FROM retention_checks WHERE student=?",
                        (student,),
                    ).fetchone()[0]
                    == "pending"
                )
            for dest in ("Dashboard", "Learn & Practice", "Skill-Gap Assessment", "AI Tutor", "My Progress"):
                await nav(page, dest)
                await layout(page)
        except Exception:
            await page.screenshot(path=str(args.out.parent / (topic + "-failure.png")))
            print(topic, (await page.locator("body").inner_text())[-1200:], flush=True)
            raise
        finally:
            await ctx.close()
    with server(args, url, "return-" + topic) as fresh:
        assert fresh != pid
        ctx, page = await profile()
        try:
            await page.goto(url)
            await sign_in(page, email, password)
            await nav(page, "My Progress")
            await expect(heading(page, "Assessment history")).to_be_visible()
            with store.connect() as db:
                assert (
                    db.execute(
                        "SELECT count(*) FROM responses WHERE student=?", (student,)
                    ).fetchone()[0]
                    == n
                )
            await layout(page)
        finally:
            await ctx.close()
    assert not errors and not bad_network, (errors, bad_network)
    return {
        "subject": subject,
        "topic": topic,
        "viewport": [width, height],
        "responses": n,
        "conversation_turns": 8,
        "learner_pages": 5,
        "retention": "pending",
        "fresh_app_login": True,
        "page_errors": errors,
        "failed_http": bad_network,
        "milestones_seconds": stages,
        "elapsed_seconds": round(perf_counter() - start, 2),
    }


async def main(args):
    async with async_playwright() as driver:
        browser = await driver.chromium.launch(
            executable_path=args.chromium,
            args=[
                "--disable-renderer-backgrounding",
                "--disable-background-timer-throttling",
            ],
        )
        expect.set_options(timeout=25000)
        results = []
        try:
            for case in CASES:
                if args.topics and case[2] not in args.topics:
                    continue
                config = copy(args)
                config.db = args.db.with_stem(args.db.stem + "-" + case[2])
                if config.db.exists():
                    raise ValueError("Choose a new fixture prefix")
                results.append(await journey(browser, config, case))
                args.out.write_text(json.dumps(results, indent=2) + "\n")
                print(case[0], results[-1]["responses"], flush=True)
        finally:
            await browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("db", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--topics", nargs="+", choices=[case[2] for case in CASES])
    parser.add_argument("--port", type=int, default=18622)
    parser.add_argument(
        "--chromium",
        default=default_chromium(),
    )
    asyncio.run(main(parser.parse_args()))
