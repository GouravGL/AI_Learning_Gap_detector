from datetime import datetime, timedelta, timezone

from secrets import token_urlsafe

import pytest

from database.store import Store
from engine.learning import Learning

PASSWORD = token_urlsafe(24)


class Clock:
    def __init__(self):
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def __call__(self):
        return self.now

    def advance(self, **delta):
        self.now += timedelta(**delta)


@pytest.fixture
def store(tmp_path):
    store = Store(tmp_path / "testing.sqlite3")
    store.initialize()
    return store


@pytest.fixture
def student(store):
    return store.register_student("Test Student", "student@example.org", PASSWORD)




@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def learning(store, clock):
    return Learning(store, clock=clock)
