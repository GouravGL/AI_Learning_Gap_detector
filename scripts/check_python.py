"""Check whether an interpreter can run the application."""
import sys


def main():
    if sys.version_info < (3, 12):
        return 1
    if "--preferred" in sys.argv and sys.version_info[:2] != (3, 12):
        return 1
    for dependency in (
        "streamlit", "pandas", "numpy", "scipy", "sklearn", "plotly",
        "pydantic", "networkx", "matplotlib", "psycopg2",
    ):
        guards = (ImportError, OSError, ValueError, RuntimeError, AttributeError)
        try:
            __import__(dependency)
        except guards as error:
            print(f"{sys.executable} cannot import {dependency}: {type(error).__name__}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
