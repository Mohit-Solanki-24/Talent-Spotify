import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
CHROMA_DIR = str(ROOT / os.getenv("CHROMA_DIR", "chroma_data"))

CHUNK_SIZE = 800       # characters; fits inside MiniLM's 256-token limit
CHUNK_OVERLAP = 150
TOP_K = 6
HISTORY_LIMIT = 6      # recent messages used to rewrite follow-ups
MAX_FILE_MB = 10
