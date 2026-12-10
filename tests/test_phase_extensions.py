from io import BytesIO
from zipfile import ZipFile

import pytest

from datasets.documents import extract
from engine.tracing import BKT
from evaluation.dkt import DKT
from evaluation.tracing import comparisons, synthetic_sequences
from conftest import PASSWORD






def test_bounded_document_parsing():
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        archive.writestr(
            "word/document.xml",
            """<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
        <w:body><w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Routing</w:t></w:r></w:p>
        <w:p><w:r><w:t>Packet forwarding</w:t></w:r></w:p></w:body></w:document>""",
        )
    assert (
        extract("network.docx", data.getvalue()).sections[0].body == "Packet forwarding"
    )
    with pytest.raises(ValueError, match="corrupt"):
        extract("broken.docx", b"invalid")
    with pytest.raises(ValueError, match="2 MB"):
        extract("large.txt", b"x" * 2_000_001)




def test_bkt_exact_update_and_dkt_causality():
    model = BKT()
    assert model.predict(0.2) == pytest.approx(0.38)
    assert model.update(0.2, True) == pytest.approx(0.2 + 0.8 * 0.18 / 0.38)
    assert model.update(0.2, False) == pytest.approx(0.2 + 0.8 * 0.02 / 0.62)
    with pytest.raises(ValueError):
        BKT(slip=1)
    dkt = DKT(2)
    assert (
        list(dkt.predict([(0, 0), (1, 1), (0, 1)]))[:2]
        == list(dkt.predict([(0, 0), (1, 0), (1, 0)]))[:2]
    )


def test_comparison_reproducibility_and_student_split():
    learners = synthetic_sequences(students=12, interactions=16)
    result = comparisons(learners, epochs=3)
    assert result == comparisons(learners, epochs=3)
    assert sum(result["students"].values()) == 12
    assert result["test_scored"] == result["students"]["test"] * 15
    assert set(result["models"]) == {
        "Overall score",
        "Concept score",
        "BKT",
        "Experimental DKT",
    }
    assert all(0 <= metrics["brier"] <= 1 for metrics in result["models"].values())




def test_throttle_persists_across_sessions(store, student, monkeypatch):
    from database.store import Store
    instant = 1000
    monkeypatch.setattr("database.store.time.time", lambda: instant)
    for _ in range(5):
        assert store.authenticate("STUDENT@example.org", "wrong") is None
    reopened = Store(store.path)
    assert reopened.authenticate("student@example.org", PASSWORD) is None
    instant += 31
    assert reopened.authenticate("student@example.org", PASSWORD) == student


@pytest.mark.parametrize("extension,data", [
    ("csv", b'title,body\nRouting,"One, two"\n'),
    ("json", b'[{"title":"Routing","body":"One, two"}]'),
])
def test_structured_curriculum(extension, data):
    section, = extract("course." + extension, data).sections
    assert (section.title, section.body, section.number) == ("Routing", "One, two", 1)


@pytest.mark.parametrize("name,data", [
    ("course.json", b'{"title":"Routing"}'),
    ("course.json", b'[{"title":"A","body":null}]'),
    ("course.csv", b"title,body\nA,B,C"),
    ("course.pptx", b"corrupt"),
    ("course.pdf", b"invalid"),
])
def test_invalid_curriculum(name, data):
    with pytest.raises(ValueError):
        extract(name, data)


def test_pdf_curriculum():
    from frontend.pdf import learning_pdf
    doc = extract("notes.pdf", learning_pdf("Routing", [], []))
    assert "Routing" in doc.sections[0].body


def test_presentation_uses_presentation_order():
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        z.writestr("ppt/presentation.xml", '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><p:sldIdLst><p:sldId r:id="b"/><p:sldId r:id="a"/></p:sldIdLst></p:presentation>')
        z.writestr("ppt/_rels/presentation.xml.rels", '<Relationships><Relationship Id="a" Target="slides/slide1.xml"/><Relationship Id="b" Target="slides/slide2.xml"/></Relationships>')
        for i in [1, 2]:
            z.writestr(f"ppt/slides/slide{i}.xml", f'<slide xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:p><a:t>Topic {i}</a:t></a:p><a:p><a:t>Notes</a:t></a:p></slide>')
    assert [s.title for s in extract("slides.pptx", buf.getvalue()).sections] == ["Topic 2", "Topic 1"]




def test_graded_tool_key_remains_hidden_until_completion(store, student, learning, clock):
    from agents.models import Topic
    from agents.tools import StudentTools
    from test_workflow import submit_next
    learning.start(student.id, "loops", "diagnostic")
    first = submit_next(learning, store, student.id, clock, correct=False)
    def key():
        with store.connect() as db:
            return StudentTools(db, student.id, learning.policy).metadata(Topic(concept="loops"), first["id"])
    assert key() is None
    while learning.active_session(student.id)[0]:
        submit_next(learning, store, student.id, clock)
    assert key()["correct"]
