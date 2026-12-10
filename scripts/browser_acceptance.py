"""Production-mode Chromium acceptance and concurrent learner journeys.

Use a new, empty database on an isolated local PostgreSQL test server.
"""
import re
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from time import monotonic

from playwright.async_api import expect

from scripts.browser_smoke import ROOT, ready

TITLE = "AI Skill-Gap Detector"


def text(page, value):
    return page.get_by_text(value, exact=True)


def button(page, value):
    return page.get_by_role("button", name=value, exact=True)


def heading(page, value):
    return page.get_by_role("heading", name=value, exact=True)


def field(page, value):
    return page.get_by_label(value, exact=True)


async def sidebar(page):
    open_button = page.get_by_test_id("stExpandSidebarButton")
    if await open_button.is_visible():
        await open_button.click()
    return page.get_by_test_id("stSidebar")


async def settled(page):
    await expect(page.get_by_test_id("stApp")).to_have_attribute("data-test-script-state","notRunning", timeout=30_000)


async def nav(page, value):
    side = await sidebar(page)
    target = side.get_by_role("radio", name=value, exact=True)
    await target.press("Space")
    await expect(heading(page,value)).to_be_visible()
    await settled(page)
    if page.viewport_size and page.viewport_size["width"] < 768:
        close = page.get_by_test_id("stSidebarCollapseButton")
        if await close.is_visible():
            await close.click()


async def section(page, label):
    disclosure = page.locator("summary").filter(has_text=label)
    if await disclosure.locator("..").get_attribute("open") is None:
        await disclosure.click()


async def choose(page, label, option):
    combo = page.get_by_role("combobox", name=label, exact=True)
    selectbox = page.get_by_test_id("stSelectbox").filter(has=combo)
    if await combo.input_value() == option or await selectbox.get_by_text(option,exact=True).is_visible():
        return
    await combo.click()
    item = page.get_by_role("option").filter(has_text=re.compile(r"^" + re.escape(option) + r"$"))
    if not await item.is_visible():
        await combo.fill(option)
    await item.click()


async def sign_in(page, email, password, destination="Dashboard"):
    panel = page.get_by_role("tabpanel", name="Sign in")
    await field(panel, "Email").fill(email)
    await field(panel, "Password").fill(password)
    await button(panel, "Sign in").click()
    await expect(heading(page, destination)).to_be_visible()


async def register(page, email, password, name, guest=False):
    if guest:
        await section(page,"Save guest progress")
        scope = page.get_by_test_id("stSidebar")
    else:
        tab = page.get_by_role("tab", name="Create account")
        await tab.click()
        scope = page.get_by_role("tabpanel", name="Create account")
    await field(scope, "Name").fill(name)
    await field(scope, "Email").fill(email)
    await field(scope, "Password").fill(password)
    await button(scope, "Create account").click()
    await expect(heading(page, "Dashboard")).to_be_visible()
    await expect(text(page, f"Welcome back, {name}")).to_be_visible()


def principal(store, email):
    with store.connect() as db:
        return db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()[0]


def current_answer(store, student_id):
    with store.connect() as db:
        return db.execute("""
            SELECT s.id,s.mode,q.answer FROM practice_sessions s JOIN questions q ON q.id=s.next_question
            WHERE s.student=? AND s.completed_at IS NULL
            """, (student_id,)).fetchone()


async def play(page, store, student_id, mode, count, correct=True, *, refresh_guest=False):
    for i in range(count):
        await expect(text(page,f"Question {i+1} of {count}")).to_be_visible()
        row = current_answer(store, student_id)
        assert row is not None and row["mode"] == mode, f"Expected a {mode} session"
        form = page.get_by_test_id("stForm").filter(has=button(page, "Submit answer"))
        choice = row["answer"] if correct else (row["answer"] + 1) % 4
        await form.get_by_role("radio").nth(choice).press("Space")
        await expect(form.get_by_role("radio").nth(choice)).to_be_checked()
        await button(page, "Submit answer").click()
        if i == count-1:
            await expect(heading(page, "Assessment results")).to_be_visible()
            await expect(heading(page, "Personalized revision plan")).to_be_visible()
        elif mode == "adaptive":
            await button(page,"Continue to next question").press("Enter")
        else:
            following = text(page, f"Question {i+2} of {count}")
            await expect(following).to_be_visible()
            if refresh_guest and i == 0:
                await page.reload()
                await expect(following).to_be_visible()
            await expect(text(page, "Answer recorded.")).to_have_count(0)
            await expect(button(page, "Continue to next question")).to_have_count(0)
            await expect(text(page, "Correct answer")).to_have_count(0)


async def assert_no_exception(page):
    assert await page.get_by_test_id("stException").count() == 0


async def tutor(page, topic=None):
    await nav(page,"AI Tutor")
    if topic:
        await choose(page,"Conversation topic",topic)
    prompt = page.get_by_placeholder("Ask a learning question")
    await prompt.fill("Explain this concept")
    await prompt.press("Enter")
    await expect(page.get_by_text("Sources ·", exact=False).last).to_be_visible()


async def download_report(page):
    await section(page, "Download your report")
    download = button(page, "Download PDF report")
    await expect(download).to_be_enabled()
    async with page.expect_download() as transfer:
        await download.press("Enter")
    assert Path(await (await transfer.value).path()).read_bytes().startswith(b"%PDF")


@contextmanager
def server(directory, url, env, suffix):
    path = Path(directory) / f"server-{suffix}.log"
    with path.open("w+") as log:
        process = subprocess.Popen(["sh", "deployment/start.sh"], cwd=ROOT, env=env, stdout=log,
                                   stderr=subprocess.STDOUT)
        try:
            started = monotonic()
            ready(url, process)
            yield round((monotonic()-started)*1000, 2), process.pid
        except BaseException:
            log.seek(0)
            print(log.read()[-3000:], file=sys.stderr)
            raise
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=12)




async def verify_individual(url, store, executable, *, registered=None):
    from secrets import token_urlsafe
    from playwright.async_api import async_playwright

    async with async_playwright() as api:
        browser = await api.chromium.launch(executable_path=executable)
        try:
            page = await browser.new_page(viewport={"width":390,"height":844}, color_scheme="dark", has_touch=True)
            await page.goto(url)
            await expect(heading(page,TITLE)).to_be_visible()
            assert await page.get_by_role("button",name=re.compile("Teacher|Administrator")).count() == 0
            if registered:
                email, password = registered
                await sign_in(page,email,password)
                await nav(page,"My Progress")
                await expect(heading(page,"Assessment history")).to_be_visible()
                student = principal(store,email)
                with store.connect() as db:
                    count = db.execute("SELECT count(*) FROM responses WHERE student=?", (student,)).fetchone()[0]
                assert count == 6
                return {"recovered_responses":count}
            await button(page,"Continue as guest").click()
            await expect(heading(page,"Dashboard")).to_be_visible()
            with store.connect() as db:
                student = db.execute("SELECT MAX(id) FROM users WHERE role='guest'").fetchone()[0]
            email, password = token_urlsafe(9).lower()+"@test.invalid", token_urlsafe(18)
            await button(page,"Start assessment").click()
            await play(page,store,student,"diagnostic",6,correct=False,refresh_guest=True)
            await page.reload()
            await expect(heading(page, "Assessment results")).to_be_visible()
            await nav(page,"My Progress")
            await section(page,"Concepts to review")
            await expect(page.get_by_text("Significant learning gap",exact=False).first).to_be_visible()
            await sidebar(page)
            await register(page,email,password,"Synthetic learner",guest=True)
            assert principal(store,email) == student
            for target in ("Dashboard","Learn & Practice","Skill-Gap Assessment","AI Tutor","My Progress"):
                await nav(page,target)
                await assert_no_exception(page)
                assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            await download_report(page)
            return {"guest_promoted":True, "pages":5, "registered":(email,password)}
        finally:
            await browser.close()


async def main():
    import argparse
    import json
    import os
    from secrets import token_urlsafe
    from tempfile import TemporaryDirectory

    from psycopg2.extensions import parse_dsn

    from database.store import Store
    from scripts.browser_smoke import default_chromium

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18504)
    parser.add_argument("--chromium", default=default_chromium())
    args = parser.parse_args()
    dsn = os.environ["LEARNING_GAP_BROWSER_POSTGRES"]
    settings = parse_dsn(dsn)
    assert settings.get("host","").startswith(("/tmp/gap-acceptance-pg.","/private/tmp/gap-acceptance-pg."))
    store = Store(dsn, production=True)
    with store.connect() as db:
        assert db.execute("SELECT to_regclass('users')").fetchone()[0] is None
    url = f"http://127.0.0.1:{args.port}"
    env = os.environ | {"DATABASE_URL":dsn,"STREAMLIT_SERVER_COOKIE_SECRET":token_urlsafe(32),
                        "LEARNING_GAP_BIND_ADDRESS":"127.0.0.1","PORT":str(args.port),"LEARNING_GAP_AI_PROVIDER":"offline"}
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
    with TemporaryDirectory() as directory:
        with server(directory,url,env,"first") as (startup,pid):
            results = await verify_individual(url,store,args.chromium)
            registered = results.pop("registered")
        with server(directory,url,env,"restored") as (restart,new_pid):
            assert new_pid != pid
            results.update(await verify_individual(url,store,args.chromium,registered=registered))
    print(json.dumps(results | {"startup_ms":startup, "restart_ms":restart},indent=2))


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
