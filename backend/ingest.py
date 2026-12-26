"""Parse PDF/TXT bytes and split them into chunks that keep their page or section."""
import io
import re
from pathlib import Path

from pypdf import PdfReader

from . import config


class IngestError(Exception):
    """A file problem that is safe to show to the user."""


def chunk_text(text: str) -> list[str]:
    """Overlapping chunks, cut at word boundaries."""
    chunks, start = [], 0
    while start < len(text):
        end = start + config.CHUNK_SIZE
        if end < len(text):
            space = text.rfind(" ", start + config.CHUNK_SIZE // 2, end)
            end = space if space != -1 else end
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = end - config.CHUNK_OVERLAP
        space = text.find(" ", start, end)
        start = space + 1 if space != -1 else start
    return chunks


def pdf_parts(data: bytes) -> list[tuple[dict, str]]:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise IngestError("PDF is password protected.")
        parts = [({"page": n}, page.extract_text() or "")
                 for n, page in enumerate(reader.pages, start=1)]
    except IngestError:
        raise
    except Exception as exc:
        raise IngestError("Could not read PDF. The file may be corrupted.") from exc
    if not any(text.strip() for _, text in parts):
        raise IngestError("No text found. The PDF is empty or scanned (OCR is not supported).")
    return parts


def txt_parts(data: bytes) -> list[tuple[dict, str]]:
    """Sections come from '# Heading' or ALL-CAPS lines, else from blank-line blocks."""
    if b"\x00" in data:
        raise IngestError("This is not a plain text file.")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")
    if not text.strip():
        raise IngestError("File is empty.")

    def is_heading(line: str) -> bool:
        line = line.strip()
        return line.startswith("#") or (3 < len(line) <= 60 and line.isupper())

    lines = text.splitlines()
    if not any(is_heading(line) for line in lines):
        blocks = [b for b in re.split(r"\n\s*\n", text.replace("\r\n", "\n")) if b.strip()]
        return [({"section": f"Section {i}"}, b) for i, b in enumerate(blocks, start=1)]

    parts, heading, body, pending = [], None, [], []
    for line in lines + [None]:  # None marks the end of the file
        if line is not None and not is_heading(line):
            body.append(line)
            continue
        if any(x.strip() for x in body):
            title = heading or "Introduction"
            # keep the headings in the text so they help retrieval
            parts.append(({"section": title}, "\n".join(pending + [title + ":"] + body)))
            pending = []
        elif heading:
            pending.append(heading)  # heading with no body of its own: do not lose it
        if line is not None:
            heading, body = line.strip().lstrip("# "), []
    if not parts:
        raise IngestError("File has headings but no text.")
    if pending:
        parts.append(({"section": pending[-1]}, "\n".join(pending)))
    return parts


def parse(filename: str, data: bytes) -> list[tuple[dict, str]]:
    """Return [(location_metadata, chunk_text)]. Chunks never cross a page or section."""
    ext = Path(filename).suffix.lower()
    if ext not in (".pdf", ".txt"):
        raise IngestError("Unsupported file type. Upload PDF or TXT only.")
    if not data:
        raise IngestError("File is empty.")
    if len(data) > config.MAX_FILE_MB * 1024 * 1024:
        raise IngestError(f"File is larger than {config.MAX_FILE_MB} MB.")
    parts = pdf_parts(data) if ext == ".pdf" else txt_parts(data)
    return [(location, chunk)
            for location, text in parts
            for chunk in chunk_text(" ".join(text.split()))]
