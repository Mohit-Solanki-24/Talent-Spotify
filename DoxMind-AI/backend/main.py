import logging
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse

from . import config, ingest, llm, rag, store
from .schemas import ChatRequest, ChatResponse

app = FastAPI(title="DoxMind AI", version="0.1.0")
log = logging.getLogger("doxmind")


@app.exception_handler(llm.LLMError)
def llm_error(_: Request, exc: llm.LLMError):
    return JSONResponse(status_code=exc.status, content={"detail": str(exc)})


@app.get("/health")
def health():
    return {"status": "ok", "llm_configured": bool(config.GROQ_API_KEY), "model": config.GROQ_MODEL}


@app.post("/documents")
def upload(files: list[UploadFile] = File(...)):
    results = []
    for file in files:
        name = Path((file.filename or "unnamed").replace("\\", "/")).name
        try:
            data = file.file.read(config.MAX_FILE_MB * 1024 * 1024 + 1)
            results.append(store.add_document(name, data))
        except ingest.IngestError as exc:
            results.append({"filename": name, "status": "error", "chunks": 0, "message": str(exc)})
        except Exception:
            log.exception("Failed to process %s", name)
            results.append({"filename": name, "status": "error", "chunks": 0,
                            "message": "Processing failed. See the server log."})
    return {"results": results}


@app.delete("/documents")
def remove_document(filename: str):
    if not store.remove_document(filename):
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"status": "removed", "filename": filename}


@app.get("/documents")
def documents():
    docs = store.list_documents()
    return {"documents": docs, "count": len(docs)}


@app.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest):
    question = body.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Question cannot be empty.")
    return rag.answer(question, [m.model_dump() for m in body.history])
