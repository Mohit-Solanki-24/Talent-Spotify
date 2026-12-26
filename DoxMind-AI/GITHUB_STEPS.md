# GitHub par push karna

Pehle app chala kar check karo (README). `.env` kabhi commit nahi hona chahiye.

1. github.com par **New repository** banao, naam `doxmind-ai`, README/.gitignore add MAT karo.
2. Project root (`doxmind-ai/`) mein terminal kholo. Ye commands Windows aur Mac dono par same hain.

```bash
git init
git branch -M main

# Commit 1: ingestion aur storage
git add .gitignore requirements.txt .env.example pytest.ini sample_docs backend/__init__.py backend/config.py backend/ingest.py backend/store.py
git commit -m "Add document parsing, chunking and vector storage"

# Commit 2: RAG aur API
git add backend/llm.py backend/rag.py backend/schemas.py backend/main.py tests
git commit -m "Add grounded question answering API with source verification"

# Commit 3: UI
git add frontend .streamlit
git commit -m "Add Streamlit chat interface"

# Commit 4: docs aur test script
git add README.md scripts
git commit -m "Add README and end-to-end test case script"
```

3. Test cases chalao (backend running ho), `TEST_CASES.md` khud padho, phir:

```bash
# Commit 5: real results
git add TEST_CASES.md
git commit -m "Add test case results from a real run"
git status
git log --oneline
git remote add origin https://github.com/YOUR_USERNAME/doxmind-ai.git
git push -u origin main
```

Check:
- `git status` clean ho.
- GitHub par `.env`, `chroma_data/`, `.venv/` na dikhein.
- `PLAN.md`, `WALKTHROUGH.md`, `GITHUB_STEPS.md` `.gitignore` mein hain (tumhare personal notes).

Agar `git commit` naam/email maange:
```bash
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```
