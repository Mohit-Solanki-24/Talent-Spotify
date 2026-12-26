**Deployed Project Link**
https://talent-spotify.onrender.com
Passwords : Mohit@24

**Github Repositories Link**
https://github.com/Mohit-Solanki-24/Talent-Spotify

# DoxMind AI

Ask questions across PDF and TXT files, then expand a citation to check the exact passage behind an answer. DoxMind AI combines local document search with a Groq-hosted language model in a Streamlit chat interface.

[Quick start](#quick-start) · [Sample conversation](#sample-conversation) · [Architecture](#architecture) · [API](#api) · [Testing](#testing) · [Troubleshooting](#troubleshooting)

## Quick start

Use **Python 3.12**, a [Groq API key](https://console.groq.com/keys) and two terminals. Start in the project folder containing `requirements.txt`. The first installation includes PyTorch, and the first embedding request downloads the MiniLM model.

### 1. Install dependencies

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

**macOS or Linux**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
test -f .env || cp .env.example .env
```

Open `.env` and set `GROQ_API_KEY` to your key. Keep this file private. The other defaults are listed under [Configuration](#configuration).

### 2. Start the app

Run each command in a separate terminal from the project root. On macOS or Linux, replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.

**Terminal 1 — FastAPI**

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

**Terminal 2 — Streamlit**

```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py
```

Open [DoxMind AI](http://localhost:8501). The backend also provides [interactive API docs](http://127.0.0.1:8000/docs) and a [health check](http://127.0.0.1:8000/health).

### 3. Process documents

Select the three files in [sample_docs](sample_docs/) and click **Process documents**. Wait for the sidebar to show that all three are ready. Ask the questions below in order.

## Sample conversation

These are expected answers for the bundled sample documents. Generated wording may vary.

| Question | Expected answer | Source |
|---|---|---|
| How many days of paid annual leave do employees get? | 20 days per year. | [Leave_Policy.pdf](sample_docs/Leave_Policy.pdf), page 3 |
| Can I carry them over? | Yes, up to 5 unused days. | Leave_Policy.pdf, page 4 |
| By when do they have to be used? | By 31 March. | Leave_Policy.pdf, page 4 |
| What is the annual health insurance limit per family? | INR 500,000. | [Benefits.pdf](sample_docs/Benefits.pdf), page 1 |
| How often can employees work from home? | Up to 2 days per week with manager approval. | [Office_FAQ.txt](sample_docs/Office_FAQ.txt), Remote Work |
| What is the CEO's favorite book? | I don't know. | No citation |

**New chat** clears the current conversation and keeps the document index. Clicking **×** beside a filename removes its stored chunks from future searches. Uploading identical content skips it, while uploading changed content under the same filename replaces the previous version.

## Architecture

The Streamlit client talks to FastAPI over HTTP. The backend indexes each upload once and searches the saved passages for each question. This pattern is called retrieval-augmented generation (RAG).

```mermaid
flowchart TD
    UI[Streamlit chat and sidebar] <-->|HTTP| API[FastAPI]
    API -->|Upload| Parse[Extract text by page or section]
    Parse --> Split[Split into overlapping passages]
    Split --> Embed[Local MiniLM embeddings]
    Embed --> DB[(ChromaDB on disk)]
    API -->|Question and history| Q[Resolve follow-up]
    Q --> Search[Combine vector and keyword search]
    DB --> Search
    Search -->|Selected passages| LLM[Groq language model]
    LLM --> Verify[Check quotes and attach source locations]
    Verify -->|Answer and sources| API
```

### From upload to searchable text

1. **Validate and identify.** FastAPI accepts multiple PDF or TXT files, up to 10 MB each. A SHA-256 content hash detects duplicate uploads.
2. **Preserve locations.** `pypdf` extracts PDF text page by page. The TXT parser uses section headings when available. Each chunk stays within its original page or section.
3. **Split and embed.** The splitter targets 800 characters with 150 characters of overlap, adjusting cuts at word boundaries. Overlap helps preserve context around a cut. Sentence Transformers converts each passage into a normalized vector.
4. **Persist.** ChromaDB stores text, embeddings and source metadata in `chroma_data/` by default. The backend does not archive the original PDF or TXT files.

### From question to cited answer

1. **Resolve context.** For a follow-up such as “Can I carry them over?”, the backend can use the last six chat messages to produce a standalone question. The client supplies the history on each request.
2. **Search by meaning and wording.** MiniLM embeds the question for cosine similarity search. A separate keyword pass scores term overlap, exact phrases and headings. It also recognizes equivalent labels such as *XII* and *12th*.
3. **Merge the results.** With the default settings, up to three keyword hits come first. Vector hits fill the remaining positions after deduplication, for a maximum of six passages.
4. **Generate and verify.** Groq receives numbered passages and returns a JSON answer with passage IDs and quotes. The backend checks each quote against its passage and reads the filename and location from stored metadata.
5. **Handle missing evidence.** If the generated answer cannot be verified, a matching definition or lifecycle heading may supply a direct excerpt. Otherwise the app returns **“I don't know.”** with no sources. API failures are reported separately.

A direct lookup handles some grade questions before general retrieval. For example, a unique, explicitly labelled `Class XII` percentage can answer a supported `12th percentage` query without generating a response.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Check service status, configured model and whether a key is present. |
| POST | `/documents` | Upload files using repeated multipart `files` fields. Check the status for each file. |
| GET | `/documents` | List indexed filenames, file types and chunk counts. |
| DELETE | `/documents?filename=Office_FAQ.txt` | Remove a file by exact name. A missing file returns HTTP 404. |
| POST | `/chat` | Submit a nonblank question of up to 2,000 characters and optional chat history. |

**Example request** for `POST /chat` after indexing the samples

```json
{
  "question": "Can I carry them over?",
  "history": [
    {"role": "user", "content": "How many days of paid annual leave do I get?"},
    {"role": "assistant", "content": "20 days per year."}
  ]
}
```

**Illustrative response**

```json
{
  "answer": "Yes, you can carry over up to 5 unused annual leave days.",
  "sources": [
    {
      "filename": "Leave_Policy.pdf",
      "page": 4,
      "section": null,
      "snippet": "carry over up to 5 unused annual leave days"
    }
  ],
  "standalone_question": "Can I carry over unused annual leave days?"
}
```

## Configuration

The backend reads [`.env.example`](.env.example) settings from `.env` at startup. Restart it after changing the file.

| Variable | Default | Used for |
|---|---|---|
| `GROQ_API_KEY` | Empty | Required for hosted generation and follow-up rewriting. |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Groq chat model. |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Local sentence embedding model. Use a fresh index when changing models. |
| `CHROMA_DIR` | `chroma_data` | Persistent index directory, relative to the project root unless absolute. |
| `API_URL` | `http://127.0.0.1:8000` | Backend address for Streamlit and the live test script. Set it in their shell environment. |

## Testing

### Automated tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The suite uses temporary databases and simulated model responses. It covers file validation, replacement, deletion, retrieval, follow-ups, citation matching and missing evidence. Some tests use real local embeddings, so the first run may download the model. No Groq key is needed for this suite.

### Live evaluation

The [evaluation script](scripts/run_test_cases.py) uploads the three sample files and checks **10 questions** including two follow-ups and three unanswerable questions. It needs a working Groq key. Use a separate index so personal documents cannot influence the answers.

Start a dedicated backend in one PowerShell terminal.

```powershell
$env:CHROMA_DIR = Join-Path $env:TEMP ("doxmind-eval-" + [guid]::NewGuid())
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --port 8001
```

In another PowerShell terminal, run the evaluation.

```powershell
$env:API_URL = "http://127.0.0.1:8001"
.\.venv\Scripts\python.exe scripts/run_test_cases.py
```

The script writes `TEST_CASES.md` in the project root, replacing any previous report. Review the expected answers, actual replies, sources and follow-up rewrites. The automatic check compares keywords and citations. Read the supporting passages to assess whether the full answer is justified.

## Code guide

| File | Responsibility |
|---|---|
| [frontend/app.py](frontend/app.py) and [style.css](frontend/style.css) | Streamlit layout, session history and citation display |
| [frontend/api.py](frontend/api.py) | HTTP requests, timeouts and error messages |
| [backend/main.py](backend/main.py) and [schemas.py](backend/schemas.py) | FastAPI routes and Pydantic request and response models |
| [backend/ingest.py](backend/ingest.py) | File validation, text extraction and chunking |
| [backend/store.py](backend/store.py) | Local embeddings, persistence, hybrid search and document removal |
| [backend/rag.py](backend/rag.py) | Follow-ups, answer generation, direct lookups and quote checks |
| [backend/llm.py](backend/llm.py) and [config.py](backend/config.py) | Groq client, model settings and error handling |
| [tests](tests/) | Automated API and regression tests |

## Troubleshooting

| Symptom | What to check |
|---|---|
| FastAPI disconnected | Open `/health` and confirm that `API_URL` points to the running backend. |
| Missing key or authentication error | Check `GROQ_API_KEY` in the root `.env` and restart FastAPI. The health check only detects key presence. |
| First upload takes longer than expected | Allow time for the embedding model to download and load. Check the backend terminal for errors. |
| PDF has no readable text | Run OCR on scanned pages before upload. Tables and multi-column layouts can also affect extraction. |
| Live evaluation reports extra documents | Check that the evaluation backend uses a fresh `CHROMA_DIR` and that the script targets port 8001. |

## Privacy and limitations

- **Use a trusted local environment.** The app has no sign-in or per-user document isolation. Everyone connected to the same backend shares the index and can remove documents.
- **Embeddings run locally.** Questions and selected passages go to Groq for generation. Follow-up rewriting can also send recent chat messages. Use documents you are permitted to share with that service.
- **Check the evidence.** A matching quote confirms that text exists in the document. It does not establish that every claim in the answer follows from it.
- **Keep local data private.** Leave `.env`, `.venv/` and `chroma_data/` out of version control. Keep your original documents separately if you may need to rebuild the index.

---

**Mohit Solanki** · [Talent-Spotify repository](https://github.com/Mohit-Solanki-24/Talent-Spotify)
