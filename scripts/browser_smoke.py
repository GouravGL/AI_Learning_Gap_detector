"""Run real-browser onboarding, assessment and progress smoke checks."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from time import monotonic, sleep
from urllib.request import urlopen



ROOT = Path(__file__).resolve().parents[1]


def default_chromium():
    installed = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    return str(installed) if sys.platform == "darwin" and installed.is_file() else None


def ready(url, process):
    deadline = monotonic() + 15
    while monotonic() < deadline and process.poll() is None:
        try:
            with urlopen(url + "/_stcore/health", timeout=1) as response:
                if response.read() == b"ok":
                    return
        except OSError:
            sleep(0.1)
    raise RuntimeError("The isolated browser test server did not reach health.")



def main():
    import argparse
    import asyncio
    from argparse import Namespace

    from scripts.browser_acceptance import verify_individual
    from scripts.browser_concept_learning import server

    parser = argparse.ArgumentParser(description="Test the individual learning browser workflow.")
    parser.add_argument("--port", type=int, default=18502)
    parser.add_argument("--chromium", default=default_chromium())
    args = parser.parse_args()
    with TemporaryDirectory(prefix="gap-skill-smoke.") as directory:
        db = Path(directory) / "smoke.sqlite3"
        from database.store import Store
        store = Store(db)
        url = f"http://127.0.0.1:{args.port}"
        with server(Namespace(db=db, port=args.port), url, "skill-smoke"):
            result = asyncio.run(verify_individual(url, store, args.chromium))
            result.pop("registered")
            print(result)


if __name__ == "__main__":
    main()
