"""API tests with real embeddings and Chroma; only the Groq call is faked."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import config, llm, main, store

DOCS = Path(__file__).resolve().parent.parent / "sample_docs"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CHROMA_DIR", str(tmp_path))
    monkeypatch.setattr(config, "GROQ_API_KEY", "test-key")
    store.collection.cache_clear()
    yield TestClient(main.app)
    store.collection.cache_clear()


def upload(client, *files):
    return client.post("/documents", files=[("files", f) for f in files]).json()["results"]


def test_remove_document(client, monkeypatch):
    monkeypatch.setattr(store, "embed", lambda texts: [[1., 0.] for _ in texts])
    params = {"filename": "notes & ideas.txt"}
    upload(client, (params["filename"], b"ideas " * 400), ("keep.txt", b"keep me"))
    assert client.delete("/documents", params=params).status_code == 200
    assert client.delete("/documents", params=params).status_code == 404
    assert [p["filename"] for p in store.search("ideas")] == ["keep.txt"]
    assert client.get("/documents").json()["count"] == 1
    assert client.delete("/documents", params={"filename": "keep.txt"}).is_success
    assert store.search("ideas") == []


def upload_samples(client):
    return upload(client, *[(p.name, p.read_bytes()) for p in sorted(DOCS.iterdir())])


def fake_llm(monkeypatch, *replies):
    queue = list(replies)
    monkeypatch.setattr(llm, "complete", lambda *a, **k: queue.pop(0))


def reply_from_passages(monkeypatch, quote):
    """Cite whichever retrieved passage contains the quote."""
    def complete(system, user, json_mode=False):
        if not json_mode:
            return "Can I carry over unused annual leave days?"
        blocks = user.split("\n\nQuestion:")[0].split("\n\n")
        number = next((i for i, b in enumerate(blocks, 1) if quote in b), 1)
        return json.dumps({"found": True, "answer": "ok", "sources": [{"id": number, "quote": quote}]})
    monkeypatch.setattr(llm, "complete", complete)


def test_upload_list_and_duplicates(client):
    assert [r["status"] for r in upload_samples(client)] == ["added"] * 3
    before = client.get("/documents").json()
    assert [r["status"] for r in upload_samples(client)] == ["duplicate"] * 3
    assert client.get("/documents").json() == before and before["count"] == 3


def test_changed_file_replaces_old_chunks(client):
    upload(client, ("a.txt", b"Old text."))
    assert upload(client, ("a.txt", b"New text."))[0]["status"] == "replaced"
    assert client.get("/documents").json()["documents"][0]["chunks"] == 1


@pytest.mark.parametrize("name,data,expected", [
    ("a.docx", b"x", "Unsupported"),
    ("a.txt", b"", "empty"),
    ("a.pdf", b"not a pdf", "corrupted"),
])
def test_bad_files(client, name, data, expected):
    result = upload(client, (name, data))[0]
    assert result["status"] == "error" and expected in result["message"]


def test_scanned_pdf(client):
    from io import BytesIO
    from pypdf import PdfWriter
    writer, buf = PdfWriter(), BytesIO()
    writer.add_blank_page(200, 200)
    writer.write(buf)
    assert "scanned" in upload(client, ("scan.pdf", buf.getvalue()))[0]["message"]


def test_answer_follow_up_and_sources(client, monkeypatch):
    upload_samples(client)
    reply_from_passages(monkeypatch, "20 days of paid annual leave")
    body = client.post("/chat", json={"question": "How many days of annual leave do I get?"}).json()
    assert body["sources"] == [{"filename": "Leave_Policy.pdf", "page": 3, "section": None,
                                "snippet": "20 days of paid annual leave"}]
    reply_from_passages(monkeypatch, "carry over up to 5 unused annual leave days")
    history = [{"role": "user", "content": "How many days of annual leave do I get?"}]
    body = client.post("/chat", json={"question": "Can I carry them over?", "history": history}).json()
    assert body["sources"][0]["page"] == 4 and "carry over" in body["standalone_question"]


@pytest.mark.parametrize("reply", [
    {"found": False, "answer": "", "sources": []},
    {"found": True, "answer": "Dune", "sources": [{"id": 1, "quote": "The CEO loves Dune"}]},
    {"found": True, "answer": "Dune", "sources": []},
])
def test_unknown_or_unverified(client, monkeypatch, reply):
    upload_samples(client)
    fake_llm(monkeypatch, json.dumps(reply))
    body = client.post("/chat", json={"question": "CEO's favorite book?"}).json()
    assert body["answer"] == "I don't know." and body["sources"] == []


def test_errors(client, monkeypatch):
    upload_samples(client)
    fake_llm(monkeypatch, "not json")
    assert client.post("/chat", json={"question": "hi"}).status_code == 502
    assert client.post("/chat", json={"question": "  "}).status_code == 422
    monkeypatch.undo()
    monkeypatch.setattr(config, "GROQ_API_KEY", "")
    response = client.post("/chat", json={"question": "hi"})
    assert response.status_code == 503 and "GROQ_API_KEY" in response.json()["detail"]

def test_grade_queries(client, monkeypatch):
    monkeypatch.setattr(store, "embed", lambda texts: [[1., 0.] for _ in texts])
    upload(client, ("cv.txt", b"MOHIT SOLANKI Education Class XII (RBSE): 79.80% Class X (RBSE): 85.33%"))
    history = [{"role": "user", "content": "Explain storms"}]
    for question, value in [("what are the 12th percentage of mohit solanki", "79.80%"),
                            ("12th percentage", "79.80%"), ("10th percentage", "85.33%")]:
        body = client.post("/chat", json={"question": question, "history": history}).json()
        assert body["answer"] == value and value in body["sources"][0]["snippet"]
    from backend import rag
    assert rag.grade_result("12th percentage of Someone Else") is None
    upload(client, ("other.txt", b"Other Student Class XII: 90%"))
    assert rag.grade_result("12th percentage") is None


def test_heading_outside_dense_results(client, monkeypatch):
    monkeypatch.setattr(store, "embed", lambda texts: [
        [0., 1.] if "Definition" in t else [1., 0.] for t in texts])
    upload(client, *[(f"{i}.txt", f"Unrelated text {i}".encode()) for i in range(8)],
           ("notes.txt", b"Tropical Cyclones Definition A tropical cyclone is a rotating weather system."))
    fake_llm(monkeypatch, json.dumps({"found": False}))
    body = client.post("/chat", json={"question": "Tropical Cyclones"}).json()
    assert "rotating weather system" in body["answer"]
    assert body["sources"][0]["filename"] == "notes.txt"
