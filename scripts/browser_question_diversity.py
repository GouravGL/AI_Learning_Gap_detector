"""Exercise all 84 topic/difficulty combinations with real forms and isolated accounts."""

import argparse
import asyncio
import json
from pathlib import Path
from secrets import token_urlsafe

from playwright.async_api import async_playwright, expect
from database.store import Store
from scripts.browser_acceptance import button, heading, nav, sign_in, text, settled
from scripts.browser_concept_learning import choose, server, submit_item
from scripts.browser_smoke import default_chromium


async def run(args):
    if args.db.exists():
        raise ValueError("Choose an empty synthetic database")
    store = Store(args.db)
    store.initialize()
    with store.connect() as db:
        topics = [
            tuple(r)
            for r in db.execute(
                "SELECT c.id,c.title,s.title FROM concepts c JOIN subjects s ON s.id=c.subject ORDER BY s.id,c.id"
            )
        ]
    url = f"http://127.0.0.1:{args.port}"
    async with async_playwright() as api:
        browser = await api.chromium.launch(
            executable_path=default_chromium(),
            args=[
                "--disable-renderer-backgrounding",
                "--disable-background-timer-throttling",
            ],
        )
        expect.set_options(timeout=35000)
        sem = asyncio.Semaphore(3)

        async def journey(row):
            topic, title, subject = row
            async with sem:
                email = token_urlsafe(10).lower() + "@test.invalid"
                password = token_urlsafe(18)
                student = store.register_student("Curriculum check", email, password).id
                ctx = await browser.new_context(viewport={"width": 1000, "height": 900})
                page = await ctx.new_page()
                try:
                    await page.goto(url)
                    await sign_in(page, email, password)
                    await nav(page, "Learn & Practice")
                    await choose(page, "Subject", subject)
                    await choose(page, "Topic", title)
                    await choose(page, "Learning mode", "Guided Practice")
                    results = []
                    for level in ("Easy", "Medium", "Hard"):
                        await page.get_by_role("radio", name=level, exact=True).press(
                            "Space"
                        )
                        await expect(
                            text(
                                page,
                                f"{subject} · {level} · 5 questions available for this session",
                            )
                        ).to_be_visible()
                        await button(page, "Start Learning").click()
                        families = set()
                        kinds = set()
                        for i in range(5):
                            await expect(
                                text(page, f"Question {i + 1} of 5")
                            ).to_be_visible()
                            item = await submit_item(page, store, student, right=i != 0)
                            assert (
                                item["difficulty"]
                                == ("Easy", "Medium", "Hard").index(level) + 1
                            )
                            assert item["family"] not in families
                            families.add(item["family"])
                            kinds.add(item["item_type"])
                            if i < 4:
                                await expect(
                                    heading(page, "Discuss this answer")
                                ).to_be_visible()
                                if i == 0:
                                    await expect(
                                        text(page, "Review this answer")
                                    ).to_be_visible()
                                await button(page, "Continue to next question").click()
                        await expect(
                            heading(page, "Assessment results")
                        ).to_be_visible()
                        await expect(page.get_by_test_id("stException")).to_have_count(
                            0
                        )
                        results.append(
                            dict(
                                topic=topic,
                                subject=subject,
                                level=level,
                                questions=5,
                                families=len(families),
                                formats=sorted(kinds),
                            )
                        )
                        await button(page, "Finish").click()
                        if level != "Hard":
                            await expect(button(page, "Start Learning")).to_be_visible()
                        await settled(page)
                    print(topic, "15 answers", flush=True)
                    return results
                except Exception:
                    print(
                        topic,
                        "failure screen:",
                        (await page.locator("body").inner_text())[:4500],
                        flush=True,
                    )
                    raise
                finally:
                    await ctx.close()

        try:
            with server(args, url, "diversity"):
                results = await asyncio.gather(*(journey(row) for row in topics))
                args.out.write_text(
                    json.dumps([r for group in results for r in group], indent=2)
                )
        finally:
            await browser.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--port", type=int, default=18648)
    asyncio.run(run(p.parse_args()))
