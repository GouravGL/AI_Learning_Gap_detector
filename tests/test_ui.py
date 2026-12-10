import csv
from io import StringIO
from pathlib import Path

from streamlit.testing.v1 import AppTest

from conftest import PASSWORD
from frontend.common import csv_report


def button(app, label):
    return next(widget for widget in app.button if widget.label == label)


def radio(app, label):
    return next(widget for widget in app.radio if widget.label == label)


def text_input(app, label):
    return next(widget for widget in app.text_input if widget.label == label)


def new_app(monkeypatch, store):
    monkeypatch.setenv("LEARNING_GAP_DB", str(store.path))
    return AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py", default_timeout=20).run()


def test_ui_student_flow(monkeypatch, store):
    app = new_app(monkeypatch, store)
    assert app.title[0].value == "AI Skill-Gap Detector"
    text_input(app, "Name").set_value("Demo Student")
    app.text_input(key="register_email").set_value("demo.student@example.org")
    app.text_input(key="register_password").set_value(PASSWORD)
    button(app, "Create account").click().run()
    assert not app.exception and app.title[0].value == "Dashboard" and any("Demo Student" in c.value for c in app.caption)
    radio(app, "Workspace").set_value("Learn & Practice").run()
    button(app, "Begin guided practice").click().run()
    button(app, "Submit answer").click().run()
    assert app.error[0].value == "Select an answer first."
    radio(app, "Your answer").set_value(1)
    button(app, "Submit answer").click().run()
    assert not app.exception
    button(app, "Continue to next question").click().run()
    radio(app, "Workspace").set_value("Dashboard").run()
    assert not app.exception
    assert app.metric[0].value == "1"
    assert len(app.get("plotly_chart")) == 1
    radio(app, "Workspace").set_value("My Progress").run()
    assert not app.exception
    app.selectbox(key="revision-topic").set_value("structures").run()
    assert len(app.get("plotly_chart")) == 2
    radio(app, "Workspace").set_value("My Progress").run()
    assert not app.exception and len(app.get("download_button")) == 3
    button(app, "Sign out").click().run()
    assert app.title[0].value == "AI Skill-Gap Detector"






def test_report_csv():
    result = csv_report([{"student": "=1+1", "topic": "Pointers", "items": 4}])
    data = list(csv.DictReader(StringIO(result.decode("utf-8-sig"))))
    assert data == [{"student": "'=1+1", "topic": "Pointers", "items": "4"}]


def test_independent_form_advances_once_to_results(monkeypatch, store, student, learning):
    app = new_app(monkeypatch, store)
    app.text_input(key="login_email").set_value("student@example.org")
    app.text_input(key="login_password").set_value(PASSWORD)
    button(app, "Sign in").click().run()
    button(app, "Start assessment").click().run()
    count = learning.policy.diagnostic_items
    for index in range(count):
        progress = app.get("progress")[0].proto
        assert (progress.text, progress.value) == (f"Question {index+1} of {count}", int(index/count*100))
        assert "Continue to next question" not in [b.label for b in app.button]
        assert not app.success
        answer = radio(app, "Your answer")
        confidence = next(s for s in app.selectbox if s.label == "Confidence (optional)")
        assert answer.value is None and confidence.value is None
        answer.set_value(0)
        if index == 0:
            confidence.set_value(5)
        button(app, "Submit answer").click().run()
        assert not app.exception
    assert "Assessment results" in [h.value for h in app.header]
    assert "Personalized revision plan" in [h.value for h in app.subheader]
    button(app, "Choose another assessment").click().run()
    assert button(app, "Start assessment")
    with store.connect() as db:
        assert tuple(db.execute("SELECT count(*),count(DISTINCT question),count(confidence) FROM responses WHERE student=?",
                                (student.id,)).fetchone()) == (count, count, 1)
        assert db.execute("SELECT count(*) FROM knowledge_trace WHERE student=?", (student.id,)).fetchone()[0] == count


def test_student_pages_filters_preferences_and_pdf(monkeypatch, store, student):
    from frontend.student import STUDENT_PAGES
    from agents.workflow import memory
    from frontend.pdf import learning_pdf
    app = new_app(monkeypatch, store)
    app.text_input(key="login_email").set_value("student@example.org")
    app.text_input(key="login_password").set_value(PASSWORD)
    button(app,"Sign in").click().run()
    assert "Research Evaluation" not in radio(app,"Workspace").options
    for page in STUDENT_PAGES:
        radio(app,"Workspace").set_value(page).run()
        assert not app.exception, page
        if page=="My Progress":
            next(w for w in app.selectbox if w.label=="Evidence sufficiency").set_value("Sufficient").run()
            assert any("No concepts match" in info.value for info in app.info)
        if page=="AI Tutor":
            next(w for w in app.selectbox if w.label=="Explanation detail").set_value("simple").run()
            assert memory(store,student.id)[2]=="simple"
    pdf=learning_pdf("Anonymous learner",[],[])
    assert pdf.startswith(b"%PDF") and pdf.rstrip().endswith(b"%%EOF")








def test_simplified_gap_to_practice_and_resume(monkeypatch, store, student, learning):
    app = new_app(monkeypatch, store)
    app.text_input(key="login_email").set_value("student@example.org")
    app.text_input(key="login_password").set_value(PASSWORD)
    button(app, "Sign in").click().run()
    nav = radio(app, "Workspace")
    assert nav.options == ["Dashboard", "Learn & Practice", "Skill-Gap Assessment", "AI Tutor", "My Progress"]
    nav.set_value("My Progress").run()
    app.button(key="gap-practice-loops").click().run()
    assert app.title[0].value == "Learn & Practice"
    session, item = learning.active_session(student.id)
    assert session["mode"] == "adaptive" and item["concept"] == "loops"
    radio(app, "Workspace").set_value("Dashboard").run()
    button(app, "Resume session").click().run()
    assert app.title[0].value == "Learn & Practice"
    assert learning.active_session(student.id)[0]["id"] == session["id"]
