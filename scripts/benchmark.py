"""Measure concurrent local PostgreSQL grading with isolated synthetic learners."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from statistics import median
from threading import Barrier
from time import perf_counter
from uuid import uuid4

from database.store import Store, question_detail
from database.accounts import Accounts
from engine.learning import Answer, Learning


def run(count, store):
    accounts = Accounts(store)
    guests = [accounts.guest(uuid4().hex) for _ in range(count)]
    learning = Learning(store)
    barrier = Barrier(count, timeout=15)

    def grade(guest):
        barrier.wait()
        start = perf_counter()
        session = learning.start(guest.id, "loops", "diagnostic")
        _, item = learning.active_session(guest.id)
        with store.connect() as db:
            choice = question_detail(db, item["id"])["answer"]
        learning.submit(guest.id, session, Answer(question=item["id"], choice=choice, confidence=4))
        with store.connect() as db:
            assert db.execute("SELECT COUNT(*) FROM responses WHERE student=? AND session=?",
                              (guest.id, session)).fetchone()[0] == 1
        return (perf_counter() - start)*1000

    with ThreadPoolExecutor(count) as pool:
        timing = list(pool.map(grade, guests))
    with store.connect(write=True) as db:
        for guest in guests:
            accounts._delete_student(db, guest.id)
    return {"users": count, "successful_grades": len(timing), "median_ms": round(median(timing), 2),
            "p95_ms": round(sorted(timing)[(95*len(timing)+99)//100-1], 2)}


def main():
    store = Store(os.environ["LEARNING_GAP_TEST_POSTGRES"], production=True)
    store.initialize()
    print(json.dumps([run(count,store) for count in (5,10,25,50)], indent=2))


if __name__ == "__main__":
    main()
