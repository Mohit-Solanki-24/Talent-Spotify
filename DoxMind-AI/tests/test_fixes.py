"""Regression tests for quote matching, TXT headings and large uploads."""
from backend import config, ingest, rag, store


def test_quote_with_special_hyphen_and_full_stop_still_matches():
    chunk = "This policy explains the leave available to all full-time employees."
    quote = "\u201call full\u2011time employees.\u201d"
    assert rag.find_snippet(quote, chunk) == "all full-time employees"


def test_invented_quote_is_rejected():
    assert rag.find_snippet("The CEO loves Dune", "Employees get 20 days.") is None


def test_heading_without_body_is_kept():
    text = " ".join(chunk for _, chunk in ingest.parse(
        "a.txt", b"# Policy\n# Leave\nTen days.\nNO PETS ALLOWED\n"))
    assert "Policy" in text and "Ten days." in text and "NO PETS ALLOWED" in text


def test_large_document_is_saved_in_batches(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CHROMA_DIR", str(tmp_path))
    monkeypatch.setattr(store, "BATCH", 2)
    store.collection.cache_clear()
    data = "\n\n".join(f"Paragraph number {i}." for i in range(5)).encode()
    assert store.add_document("big.txt", data)["chunks"] == 5
    assert store.list_documents()[0]["chunks"] == 5
    store.collection.cache_clear()
