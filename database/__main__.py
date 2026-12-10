"""Developer-only database setup and reviewed content import."""
import argparse
import json
from pathlib import Path

from database.store import DomainError, Store
from database.content_import import import_catalog, import_reviewed_bank


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["init", "import-reviewed", "import-catalog"])
    parser.add_argument("--db")
    parser.add_argument("--catalog", type=Path)
    parser.add_argument("--bank", type=Path)
    parser.add_argument("--references", type=Path)
    args = parser.parse_args()
    store = Store(args.db)
    store.initialize()
    if args.action == "init":
        print("PostgreSQL ready" if store.postgres else f"SQLite ready at {store.path}")
        return
    if args.action == "import-catalog":
        if not args.catalog:
            parser.error("Supply a reviewed --catalog JSON file.")
        try:
            count = import_catalog(store, json.loads(args.catalog.read_text()))
        except (DomainError, ValueError, OSError) as exc:
            parser.error(str(exc))
        print(f"Imported {count} concepts.")
        return
    if not args.bank or not args.references:
        parser.error("Supply --bank and --references files from the reviewed release.")
    try:
        count = import_reviewed_bank(store, json.loads(args.bank.read_text()), json.loads(args.references.read_text()))
    except (DomainError, ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"Imported {count} reviewed practice questions.")


if __name__ == "__main__":
    main()
