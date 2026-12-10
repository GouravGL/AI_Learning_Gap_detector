"""Chromium acceptance of the redesigned formats on a dedicated synthetic local preview."""

import argparse
import asyncio
import json
from pathlib import Path
from secrets import token_urlsafe
from time import monotonic

from scripts.browser_smoke import default_chromium
from playwright.async_api import async_playwright, expect
from database.store import Store
from engine.diagnostics import PROFILE_LENGTHS
from scripts.browser_acceptance import (
    button,
    choose,
    current_answer,
    heading,
    nav,
    principal,
    register,
    settled,
    sign_in,
    text,
)


async def run(args):
    database = Path(args.db).resolve()
    if not database.parent.name.startswith(
        "assessment-redesign-preview."
    ) or database.parent.parent != Path("/private/tmp"):
        raise ValueError("Select a dedicated temporary assessment preview database.")
    store = Store(database)
    specs = [
        ("C Programming", "Quick diagnostic", 8, 1440),
        ("Python Programming", "Standard assessment", 18, 820),
        ("Database Management Systems", "Comprehensive assessment", 30, 390),
        ("Computer Networks", "Adaptive assessment", 15, 1280),
        ("Machine Learning", "Topic-specific assessment", 6, 768),
    ]
    async with async_playwright() as api:
        browser = await api.chromium.launch(
            executable_path=args.chromium,
            args=[
                "--disable-background-timer-throttling",
                "--disable-renderer-backgrounding",
            ],
        )

        async def journey(subject, profile, count, width):
            ctx = await browser.new_context(
                viewport={"width": width, "height": 920}, device_scale_factor=1
            )
            try:
                page = await ctx.new_page()
                await page.goto(args.url)
                await expect(heading(page, "AI Skill-Gap Detector")).to_be_visible()
                email = f"{token_urlsafe(8).lower()}@ui.invalid"
                password = "Assessed-" + token_urlsafe(12)
                await register(page, email, password, "Assessment reviewer")
                student = principal(store, email)
                await nav(page, "Skill-Gap Assessment")
                await choose(page, "Assessment format", profile)
                if profile != "Topic-specific assessment":
                    await expect(
                        text(
                            page,
                            f"C Programming · Up to {PROFILE_LENGTHS[profile]} questions across the available topics.",
                        )
                    ).to_be_visible()
                if profile == "Topic-specific assessment":
                    committed = page.get_by_text(
                        subject + " · Confusion matrices ·", exact=False
                    )
                else:
                    committed = text(
                        page,
                        f"{subject} · Up to {PROFILE_LENGTHS[profile]} questions across the available topics.",
                    )
                for attempt in range(2):
                    await choose(page, "Subject", subject)
                    try:
                        await expect(committed).to_be_visible(timeout=5000)
                        break
                    except AssertionError:
                        if attempt:
                            raise
                        await settled(page)
                if profile == "Topic-specific assessment":
                    await expect(
                        page.get_by_text(
                            "Machine Learning · Confusion matrices · 6 questions",
                            exact=True,
                        )
                    ).to_be_visible()
                    await choose(page, "Topic", "Squared error")
                    await expect(
                        text(page, "Machine Learning · Squared error · 6 questions")
                    ).to_be_visible()
                else:
                    await expect(
                        page.get_by_text(subject + " · Up to", exact=False)
                    ).to_be_visible()
                await button(page, "Start assessment").click()
                await expect(text(page, f"Question 1 of {count}")).to_be_visible()
                if profile != "Adaptive assessment":
                    await button(page, "Mark for review").click()
                    await expect(button(page, "Remove review mark")).to_be_visible()
                    await button(page, "Next / skip").click()
                    await expect(text(page, f"Question 2 of {count}")).to_be_visible()
                    await button(page, "Previous").click()
                    await expect(button(page, "Remove review mark")).to_be_visible()
                else:
                    assert await button(page, "Next / skip").count() == 0
                elapsed = monotonic()
                saw_code = saw_table = False
                stale = None
                if profile == "Quick diagnostic":
                    stale = await ctx.new_page()
                    await stale.goto(page.url)
                    await sign_in(stale, email, password, destination="Skill-Gap Assessment")
                    await expect(text(stale, f"Question 1 of {count}")).to_be_visible()
                    await stale.get_by_role("radiogroup", name="Your answer").get_by_role("radio").first.press("Space")
                for i in range(count):
                    await expect(
                        text(page, f"Question {i + 1} of {count}")
                    ).to_be_visible()
                    await expect(page.get_by_role("progressbar")).to_have_attribute("aria-valuenow", str(int(i/count*100)))
                    form = page.get_by_test_id("stForm").filter(
                        has=button(page, "Submit answer")
                    )
                    await expect(form.locator("input:checked")).to_have_count(0)
                    await expect(form.get_by_role("combobox", name="Confidence (optional)")).to_have_value("Skip confidence rating")
                    await expect(text(page, "Correct answer")).to_have_count(0)
                    await expect(heading(page, "Discuss this answer")).to_have_count(0)
                    if i == 0 and profile == "Quick diagnostic":
                        await button(page, "Submit answer").click()
                        await expect(text(page, "Select an answer first.")).to_be_visible()
                    if i == 2 and profile == "Quick diagnostic":
                        await page.reload()
                        await sign_in(page, email, password, destination="Skill-Gap Assessment")
                        await expect(text(page, f"Question 3 of {count}")).to_be_visible()
                    saw_code |= bool(await form.locator("pre code").count())
                    saw_table |= bool(await form.locator("table").count())
                    assert await page.evaluate(
                        "document.documentElement.scrollWidth <= innerWidth"
                    ), (subject, width)
                    if i == 0 and profile in (
                        "Comprehensive assessment",
                        "Quick diagnostic",
                        "Standard assessment",
                    ):
                        await page.screenshot(
                            path=str(Path(args.output) / f"assessment-{width}.png")
                        )
                    if i == 1:
                        await choose(
                            page, "Confidence (optional)", "2 · Slightly confident"
                        )
                    answer = current_answer(store, student)["answer"]
                    await (
                        form.get_by_role("radio")
                        .nth((answer + 1) % 4 if i == 0 else answer)
                        .press("Space")
                    )
                    if i == 0 and profile == "Quick diagnostic":
                        await button(page, "Submit answer").dblclick()
                    else:
                        await button(page, "Submit answer").click()
                    if i < count - 1:
                        await expect(text(page, f"Question {i+2} of {count}")).to_be_visible()
                        await expect(text(page, "Answer recorded.")).to_have_count(0)
                        await expect(button(page, "Continue to next question")).to_have_count(0)
                        if stale:
                            await button(stale, "Submit answer").click()
                            await expect(text(stale, f"Question 2 of {count}")).to_be_visible()
                            await stale.close()
                            stale = None
                await expect(heading(page, "Assessment results")).to_be_visible()
                await expect(
                    button(page, "Start Learn & Practice")
                ).to_be_visible()
                await expect(text(page, "Review missed questions")).to_be_visible()
                with store.connect() as db:
                    result = db.execute(
                        "SELECT count(*),sum(correct),count(confidence) FROM responses WHERE student=?",
                        (student,),
                    ).fetchone()
                    assert tuple(result) == (count, count - 1, 1), (
                        subject,
                        tuple(result),
                    )
                    assert db.execute("SELECT count(*) FROM knowledge_trace WHERE student=?", (student,)).fetchone()[0] == count
                    assert db.execute("SELECT count(*) FROM agent_runs WHERE student=? AND response IS NOT NULL",
                                      (student,)).fetchone()[0] == count
                record = dict(
                    subject=subject,
                    format=profile,
                    questions=count,
                    viewport_width=width,
                    seconds=round(monotonic() - elapsed, 2),
                    code_rendered=saw_code,
                    table_rendered=saw_table,
                )
                if subject == "Machine Learning":
                    await button(page, "Start Learn & Practice").click()
                    await expect(heading(page, "Guided practice")).to_be_visible()
                    for _ in range(5):
                        form = page.get_by_test_id("stForm").filter(
                            has=button(page, "Submit answer")
                        )
                        await expect(form).to_be_visible()
                        if await form.locator(".katex").count():
                            record["math_rendered"] = True
                            await page.screenshot(
                                path=str(Path(args.output) / "assessment-math.png")
                            )
                            break
                        await (
                            form.get_by_role("radio")
                            .nth(current_answer(store, student)["answer"])
                            .press("Space")
                        )
                        await button(page, "Submit answer").click()
                        await button(page, "Continue to next question").click()
                    assert record.get("math_rendered")
                return record
            finally:
                await ctx.close()

        results = await asyncio.gather(*(journey(*spec) for spec in specs))
        await browser.close()
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--url", default="http://127.0.0.1:8510")
    parser.add_argument("--output", default="docs/screenshots")
    parser.add_argument(
        "--chromium",
        default=default_chromium(),
    )
    expect.set_options(timeout=30_000)
    print(json.dumps(asyncio.run(run(parser.parse_args())), indent=2))
