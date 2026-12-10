from conftest import PASSWORD






def test_login_window_reports_remaining_time_and_clears_on_success(store, student, monkeypatch):
    import pytest

    from database.accounts import Accounts
    from database.store import DomainError, LoginRestricted

    other = store.register_student("Another", "another@example.org", PASSWORD)
    now = 1000
    monkeypatch.setattr("database.store.time.time", lambda: now)
    accounts = Accounts(store)
    with pytest.raises(DomainError, match="Enter your email"):
        accounts.sign_in("", "", "local")
    for _ in range(5):
        with pytest.raises(DomainError, match="incorrect"):
            accounts.sign_in(" STUDENT@example.org ", "wrong", "local")
    now += 19
    with pytest.raises(LoginRestricted, match="11 seconds"):
        accounts.sign_in("student@example.org", PASSWORD, "local")
    assert accounts.sign_in("another@example.org", PASSWORD, "local") == other
    now += 11
    assert accounts.sign_in("student@example.org", PASSWORD, "local") == student
    with store.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM login_windows").fetchone()[0] == 0


def test_existing_staff_become_learners_without_discarding_records(tmp_path, monkeypatch):
    from database.accounts import Accounts
    from database.store import Store, require_role, DomainError
    from test_ui import button, new_app, radio
    import pytest

    store = Store(tmp_path / "existing.sqlite3")
    store.initialize()
    old_teacher = store.register_student("Former instructor", "existing@example.org", PASSWORD)
    old_admin = store.register_student("Former operator", "operator@example.org", PASSWORD)
    learner = store.register_student("Original learner", "third@example.org", PASSWORD)
    with store.connect(write=True) as db:
        db.execute("DELETE FROM schema_migrations WHERE version='011_individual_accounts.sql'")
        db.execute("UPDATE users SET role='teacher' WHERE id=?", (old_teacher.id,))
        db.execute("UPDATE users SET role='admin' WHERE id=?", (old_admin.id,))
        db.execute("INSERT INTO classes(teacher,name) VALUES (?,?)", (old_teacher.id, "Preserved class"))
        db.execute("INSERT INTO teacher_requests VALUES (?, '2025-01-01')", (learner.id,))
        saved = db.execute("SELECT email,password FROM users WHERE id=?", (old_teacher.id,)).fetchone()
    assert Accounts(store).current(old_teacher.id) is None
    assert store.authenticate("existing@example.org", PASSWORD) is None
    store.initialize()
    store.initialize()
    with store.connect() as db:
        assert tuple(db.execute("SELECT email,password FROM users WHERE id=?", (old_teacher.id,)).fetchone()) == tuple(saved)
        assert db.execute("SELECT COUNT(*) FROM retired_privileges").fetchone()[0] == 2
        assert db.execute("SELECT name FROM classes").fetchone()[0] == "Preserved class"
        assert db.execute("SELECT COUNT(*) FROM teacher_requests").fetchone()[0] == 1
        with pytest.raises(DomainError):
            require_role(db, old_teacher.id, "teacher")

    app = new_app(monkeypatch, store)
    for email, previous in (("existing@example.org", old_teacher), ("operator@example.org", old_admin)):
        assert not any("Teacher" in w.label or "Administrator" in w.label for w in app.button)
        app.text_input(key="login_email").set_value(email)
        app.text_input(key="login_password").set_value(PASSWORD)
        button(app, "Sign in").click().run()
        assert app.session_state["user"].id == previous.id
        assert app.session_state["user"].role == "student"
        assert radio(app, "Workspace").options == [
            "Dashboard", "Learn & Practice", "Skill-Gap Assessment", "AI Tutor", "My Progress"
        ]
        button(app, "Sign out").click().run()
    Accounts(store).delete(old_teacher.id, PASSWORD)
    with store.connect() as db:
        email, secret, role = db.execute("SELECT email,password,role FROM users WHERE id=?", (old_teacher.id,)).fetchone()
        assert email.endswith("@deleted.invalid") and not secret and role == "retired"
        assert db.execute("SELECT teacher FROM classes").fetchone()[0] == old_teacher.id


def test_reviewed_import_is_atomic_and_rejects_key_mismatch(store):
    import pytest
    from database.content_import import import_reviewed_bank
    from database.store import DomainError
    from datasets.bank import Question
    from datasets.concept_generation import signature

    raw = {
        "id": "operator-quiz-arrays-offset",
        "subject": "C", "concept": "arrays", "subtopic": "Zero-based positions",
        "difficulty": 1, "family": "operator-arrays-review", "pool": "practice",
        "kind": "conceptual", "prompt": "A register holds six slots. Which index labels its penultimate slot?",
        "options": [{"text":"4"},{"text":"5","misconception":"Reads the last slot"},
                    {"text":"3","misconception":"Skips an extra slot"},{"text":"6","misconception":"Uses an out-of-bounds index"}],
        "answer": 0, "explanation": "The last index is five. The position immediately before it is four.",
        "prerequisites": ["loops"], "resources": ["arrays"]
    }
    item = Question.model_validate(raw)
    refs = {item.id: {"fingerprint": signature(item), "answer": "5"}}
    with pytest.raises(DomainError, match="matching reviewed key"):
        import_reviewed_bank(store, [raw], refs)
    refs[item.id]["answer"] = "4"
    assert import_reviewed_bank(store, [raw], refs) == 1
    with pytest.raises(DomainError):
        import_reviewed_bank(store, [raw], refs)


def test_reviewed_catalog_rejects_cycles_without_partial_publication(store):
    import pytest
    from database.content_import import import_catalog
    from database.store import catalog

    subjects = [{"id": "statistics", "title": "Statistics"}]
    topics = [
        {"id": "counting", "subject": "statistics", "title": "Counting",
         "notes": "Count distinct outcomes before forming a probability.",
         "practice": "List the outcomes.", "prerequisites": ["sampling"]},
        {"id": "sampling", "subject": "statistics", "title": "Sampling",
         "notes": "A sample is a subset of a population.",
         "practice": "Explain your selection.", "prerequisites": ["counting"]},
    ]
    with pytest.raises(ValueError, match="Circular"):
        import_catalog(store, {"subjects": subjects, "concepts": topics})
    with store.connect() as db:
        assert not db.execute("SELECT 1 FROM subjects WHERE id='statistics'").fetchone()
    topics[0]["prerequisites"] = []
    assert import_catalog(store, {"subjects": subjects, "concepts": topics}) == 2
    with store.connect() as db:
        assert {"counting", "sampling"} <= {row["id"] for row in catalog(db)}
