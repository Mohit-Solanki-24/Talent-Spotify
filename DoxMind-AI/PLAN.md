# DoxMind AI: Plan

Document Q&A (RAG) assistant. Read this file first in every new chat.
Phase 1 (backend) is done. Do not change the API contract without updating this file.

## Structure
```
doxmind-ai/
  backend/
    main.py      routes and HTTP errors
    config.py    env and settings
    ingest.py    PDF/TXT parsing, chunking
    store.py     embeddings, Chroma, dedup
    rag.py       follow-up rewrite, answering, source checks
    llm.py       Groq wrapper
    schemas.py   chat request/response models
  tests/test_api.py   real embeddings + Chroma, fake LLM
  sample_docs/        Leave_Policy.pdf, Benefits.pdf, Office_FAQ.txt
  requirements.txt  pytest.ini  .env.example  .gitignore
```
Run from the project root: `uvicorn backend.main:app --reload` (Swagger UI at /docs).

## API (base http://127.0.0.1:8000)

`GET /health`
```json
{"status": "ok", "llm_configured": true, "model": "openai/gpt-oss-120b"}
```

`POST /documents`: multipart, field `files` repeated. Always 200; check each result.
```json
{"results": [{"filename": "Benefits.pdf", "status": "added", "chunks": 2, "message": "Processed successfully."}]}
```
`status`: `added` | `replaced` | `duplicate` | `error` (`message` says why).

`GET /documents`
```json
{"documents": [{"filename": "Benefits.pdf", "type": "pdf", "chunks": 2}], "count": 1}
```

`POST /chat`: the server is stateless, so the client sends the history (earlier turns only).
```json
{"question": "Can I carry them over?",
 "history": [{"role": "user", "content": "How many days of annual leave do I get?"},
             {"role": "assistant", "content": "You get 20 days."}]}
```
```json
{"answer": "Yes, up to 5 unused days.",
 "sources": [{"filename": "Leave_Policy.pdf", "page": 4, "section": null,
              "snippet": "carry over up to 5 unused annual leave days"}],
 "standalone_question": "Can I carry over unused annual leave days?"}
```
No answer: `"answer": "I don't know."` and `"sources": []`.

Errors are `{"detail": "..."}`: 422 invalid input, 429 Groq rate limit, 502 Groq or bad LLM reply,
503 missing API key. (FastAPI's own validation errors send `detail` as a list.)

## Decisions
- LLM: Groq `openai/gpt-oss-120b` (production model on the free plan, checked 26 Dec 2026).
  Change `GROQ_MODEL` in `.env` if Groq retires it. Alternative: `openai/gpt-oss-20b`.
  Free limits are small (about 8K tokens/minute), and a follow-up uses two calls.
- Embeddings: all-MiniLM-L6-v2, cosine distance, persisted in `chroma_data/`.
- Chunks: 800 characters, 150 overlap, never across a page or section. Top 6 retrieved.
- TXT sections: `# Heading` or ALL-CAPS lines, otherwise `Section N` per paragraph block.
- Page numbers are physical PDF pages starting at 1.
- Sources: the LLM returns a passage number and a quote. The server keeps it only if the quote is
  really in that passage, and takes filename/page/section from Chroma metadata.
  No verified source means "I don't know.". This can reject a correct answer if the LLM misquotes.
- Verification proves the quote exists, not that it supports the answer. The prompt handles that part.
- Dedup: SHA-256 of file bytes. Same content is skipped (even if renamed);
  same name with new content replaces the old version.
- Limits: 10 MB per file, no OCR, no delete endpoint, no authentication (local use only).

## Phase 2 (done): Streamlit frontend (`frontend/app.py`, `api.py`, `style.css`)
Run from the project root: `streamlit run frontend/app.py`.
- Call the API over HTTP only. `API_URL` from env, default http://127.0.0.1:8000.
- Sidebar: "DoxMind AI" logo, "Upload documents" (PDF/TXT, multiple), "Process documents" button,
  per-file result messages, "Documents (N)" list with PDF/TXT badge and green tick,
  "N documents ready", "FastAPI connected" dot from /health (warn if `llm_configured` is false).
- Main: title "Document Q&A", subtitle "Answers come only from your uploaded files.",
  "New chat" button (clears history, keeps documents), chat bubbles, input
  "Ask a question about your documents...".
- Each source is an expander "filename · Page N" (or section) with the snippet. None for "I don't know.".
- Keep history in `st.session_state`; show API errors clearly and do not add them to history.
- Theme: indigo (#34209B), light grey sidebar, as in the UI mockup.
- Add `streamlit` and `requests` to requirements.txt.

## Phase 3: Submission
- README.md: setup, dependencies, architecture overview, run steps, decisions, limitations.
- 10 test questions (question, expected, actual response from a real run); at least 3 unanswerable.
- End-to-end run with a real Groq key; tune CHUNK_SIZE/TOP_K only if results need it.
- GitHub repo with at least 4 meaningful commits; rehearse the 30-minute walkthrough.
- Optional bonus: Dockerfile / docker-compose, cloud deployment.
