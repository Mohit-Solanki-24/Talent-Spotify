# DoxMind AI

A Document Q&A (RAG) assistant. Upload PDF or TXT files and ask questions. Answers come only from
those files and show the source file and page or section. If the files do not contain the answer,
the app replies "I don't know."

## Features
- Upload several PDF/TXT files; identical files are skipped, changed files replace the old version
- Source filename, page (PDF) or section (TXT) and the supporting quote for every answer
- Follow-up questions using chat history
- FastAPI backend and Streamlit UI

## Architecture
```
Streamlit (frontend/) --HTTP--> FastAPI (backend/)

Upload:   file -> parse (pypdf / text) -> chunk -> embed (all-MiniLM-L6-v2) -> ChromaDB
Question: history + question -> standalone question (LLM) -> embed -> top 6 chunks
          -> LLM answers as JSON with quotes -> server checks each quote -> answer + sources
```

| File | Job |
|---|---|
| `backend/main.py` | Routes and HTTP errors |
| `backend/ingest.py` | PDF/TXT parsing and chunking |
| `backend/store.py` | Embeddings, Chroma, duplicate handling |
| `backend/rag.py` | Follow-up rewrite, answering, source verification |
| `backend/llm.py` | Groq wrapper with readable errors |
| `backend/config.py`, `schemas.py` | Settings and request/response models |
| `frontend/app.py`, `api.py` | UI and HTTP client |

## Dependencies
Python 3.12 is recommended. Main libraries: FastAPI, Uvicorn, ChromaDB, sentence-transformers
(installs PyTorch), pypdf, Groq SDK, python-dotenv, Streamlit, requests, pytest. See
`requirements.txt`. The LLM is `openai/gpt-oss-120b` on Groq; get a key at
https://console.groq.com/keys.

The first install is large, and the first upload downloads the embedding model, so internet is needed.
Recent PyTorch releases do not support Intel Macs; installation may fail there.

## Setup

### Windows (PowerShell)
```powershell
cd doxmind-ai
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
notepad .env        # paste your key after GROQ_API_KEY=
```
If activation is blocked, run `Set-ExecutionPolicy -Scope Process RemoteSigned` and activate again.

### macOS
```bash
cd doxmind-ai
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
open -e .env        # paste your key after GROQ_API_KEY=
```

## Run
Use two terminals, both in the project root with the virtual environment activated.

```bash
# Terminal 1: backend (API docs at http://127.0.0.1:8000/docs)
uvicorn backend.main:app --reload

# Terminal 2: UI (http://localhost:8501)
streamlit run frontend/app.py
```
Upload the three files in `sample_docs/`, click **Process documents**, then ask a question.

## Tests
```bash
pytest                              # automated tests; the LLM is faked, no key needed
python scripts/run_test_cases.py    # 10 real questions; needs the backend and a Groq key
```
The second command writes `TEST_CASES.md`.

To reset the database, stop the backend and delete the `chroma_data/` folder.

## Design decisions
- **Chunks** of 800 characters with 150 overlap fit the embedding model's input limit. A chunk never
  crosses a page or section, so each citation points to one place.
- **Source verification:** the LLM returns a passage number and a quote. The server accepts it only if
  the quote exists in that passage, and reads filename and page from stored metadata.
- **Stateless API:** the client sends the chat history; only the last 6 messages are used.

## Limitations
- Quote verification proves the quote exists, not that it supports the answer.
- A correct answer is rejected if the LLM misquotes the passage.
- No OCR, so scanned PDFs are not supported. Tables and multi-column layouts may extract poorly.
- 10 MB per file. No delete button, authentication or per-user separation (local use only).
- Groq's free tier has rate limits. Retrieved text and questions are sent to Groq.
