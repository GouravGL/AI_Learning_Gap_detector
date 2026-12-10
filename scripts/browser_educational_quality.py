"""Complete fifteen learning journeys using isolated browser profiles and a fresh local database."""

import argparse
import asyncio
import json
from pathlib import Path
from copy import copy
from secrets import token_urlsafe
from time import perf_counter

from scripts.browser_smoke import default_chromium
from playwright.async_api import Error, async_playwright, expect
from database.store import Store
from datasets.concept_generation import verified
from datasets.teachback import PROBES
from engine.concept_sessions import LEVELS
from evaluation.lesson_review import REFERENCES
from scripts.browser_acceptance import (
    button,
    field,
    heading,
    nav,
    principal,
    register,
    section,
    text,
)
from scripts.browser_concept_learning import choose, continue_with, server, submit_item


async def journey(browser, store, url, case):
    started = perf_counter()
    width = (390, 768, 1280)[case.level - 1]
    ctx = await browser.new_context(
        viewport={"width": width, "height": 900}, has_touch=width < 1280
    )
    try:
        page = await ctx.new_page()
        for attempt in range(3):
            try:
                await page.goto(url)
                break
            except Error as error:
                if "ERR_NETWORK_IO_SUSPENDED" not in str(error) or attempt == 2:
                    raise
                await asyncio.sleep(1)
        email = token_urlsafe(9).lower() + "@quality.invalid"
        await register(page, email, token_urlsafe(18), "Synthetic learning reviewer")
        student = principal(store, email)
        target = verified(case.item)
        with store.connect() as db:
            subject, topic = db.execute(
                "SELECT s.title,c.title FROM concepts c JOIN subjects s ON s.id=c.subject WHERE c.id=?",
                (case.topic,),
            ).fetchone()
        await nav(page, "Learn & Practice")
        await choose(page, "Subject", subject)
        await choose(page, "Topic", topic)
        await choose(page, "Learning mode", "Learn Concepts First")
        control = page.get_by_role("radio", name=LEVELS[case.level - 1], exact=True)
        await control.press("Space")
        await expect(control).to_be_checked()
        await choose(page, "Number of questions", "Custom")
        counter = page.get_by_role("spinbutton", name="Custom question count")
        await counter.fill("1")
        await counter.press("Enter")
        await expect(
            text(
                page,
                f"{subject} · {LEVELS[case.level - 1]} · 1 question available for this session",
            )
        ).to_be_visible()
        await section(page, "Focus on a concept or question type")
        await choose(page, "Subtopic or learning objective", target.subtopic)
        await expect(
            text(page, f"Learning objective · {target.subtopic}")
        ).to_be_visible()
        await expect(button(page, "Start Learning")).to_be_enabled()
        assert await page.evaluate(
            "document.documentElement.scrollWidth <= innerWidth + 1"
        )
        await button(page, "Start Learning").click()
        await expect(text(page, "Solved example")).to_be_visible()
        if case.level == 3:
            await expect(text(page, "Worked challenge")).to_be_visible()
        await button(page, "Start questions").click()
        q = await submit_item(page, store, student, False)
        assert q["id"] == case.item and q["difficulty"] == case.level, (
            case.item,
            dict(q),
        )
        await expect(heading(page, "Assessment results")).to_be_visible()
        await section(page, "Review the last submitted item")
        await expect(heading(page, "Discuss this answer")).to_be_visible()
        await choose(page, "Quick learning action", "Explain another way")
        await button(page, "Ask tutor").click()
        latest = page.get_by_test_id("stChatMessage").last
        probe = PROBES[case.topic]
        await expect(latest).to_contain_text(probe.question)

        async def ask(msg, expected):
            await field(page, "Ask a doubt about this answer").fill(msg)
            await button(page, "Send doubt").click()
            await expect(latest).to_contain_text(expected)

        await ask("I'm still lost", "Return to the prediction")
        await ask("AB"[probe.answer], probe.reason)
        await ask("Explain step 2", "Step 2 of")
        await button(page, "Practice Similar Question").click()
        await expect(heading(page, "Independent practice question")).to_be_visible()
        with store.connect() as db:
            follow = db.execute(
                "SELECT q.id,q.answer,q.family,q.difficulty FROM teaching_checks t JOIN questions q ON q.id=t.question WHERE t.student=? AND t.outcome IS NULL",
                (student,),
            ).fetchone()
        assert follow["family"] != q["family"] and follow["difficulty"] == case.level
        form = page.get_by_test_id("stForm").filter(has=button(page, "Check my answer"))
        await form.get_by_role("radio").nth(follow["answer"]).press("Space")
        await button(page, "Check my answer").click()
        await expect(
            text(
                page,
                "Correct. Your learning profile now includes this independent practice response.",
            )
        ).to_be_visible()
        await continue_with(page, "More Questions at This Level", 1)
        fresh = await submit_item(page, store, student)
        assert fresh["difficulty"] == case.level and fresh["id"] not in (
            q["id"],
            follow["id"],
        )
        await expect(heading(page, "Assessment results")).to_be_visible()
        await button(page, "Finish").click()
        await nav(page, "My Progress")
        await expect(heading(page, "Assessment history")).to_be_visible()
        assert await page.get_by_test_id("stException").count() == 0
        with store.connect() as db:
            assert (
                db.execute(
                    "SELECT COUNT(*) FROM responses WHERE student=?", (student,)
                ).fetchone()[0]
                == 3
            )
            assert (
                db.execute(
                    "SELECT COUNT(*) FROM teaching_turns WHERE student=?", (student,)
                ).fetchone()[0]
                == 4
            )
        return {
            "subject": subject,
            "concept": topic,
            "level": LEVELS[case.level - 1],
            "viewport": width,
            "root_item": q["id"],
            "independent_item": follow["id"],
            "continuation_item": fresh["id"],
            "seconds": round(perf_counter() - started, 2),
        }
    finally:
        await ctx.close()


async def main(args):
    databases = [args.db.with_stem(f"{args.db.stem}-{i}") for i in range(5)]
    if any(db.exists() for db in databases):
        raise ValueError("Choose a new synthetic database prefix.")
    url = f"http://127.0.0.1:{args.port}"
    async with async_playwright() as driver:
        browser = await driver.chromium.launch(
            executable_path=args.chromium,
            args=[
                "--disable-background-timer-throttling",
                "--disable-renderer-backgrounding",
            ],
        )
        expect.set_options(timeout=25000)
        results = []
        try:
            for cohort, db in enumerate(databases):
                i = cohort * 3
                options = copy(args)
                options.db = db
                store = Store(db)
                with server(options, url, f"quality-{cohort}"):
                    batch = await asyncio.gather(
                        *(
                            journey(browser, store, url, c)
                            for c in REFERENCES[i : i + 3]
                        )
                    )
                    results.extend(batch)
                    print(
                        f"{len(results)} subject/difficulty journeys completed.",
                        flush=True,
                    )
        finally:
            await browser.close()
    args.out.write_text(
        json.dumps(
            {
                "synthetic": True,
                "provider": "offline",
                "isolated_cohorts": 5,
                "parallel_profiles": 3,
                "completed": len(results),
                "journeys": results,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--port", type=int, default=18535)
    parser.add_argument(
        "--chromium",
        default=default_chromium(),
    )
    asyncio.run(main(parser.parse_args()))
