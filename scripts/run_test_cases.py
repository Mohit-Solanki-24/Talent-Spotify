"""Ask the running backend 10 questions and write the real replies to TEST_CASES.md.

Start the backend first, then from the project root: python scripts/run_test_cases.py
"""
import os
import re
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
IDK = "I don't know."
LEAVE, BENEFITS, FAQ = "Leave_Policy.pdf", "Benefits.pdf", "Office_FAQ.txt"


def case(question, expected, pattern=None, source=None, follow_up=False):
    """pattern and source (filename, page or section) are None for unanswerable questions."""
    return {"question": question, "expected": expected, "pattern": pattern,
            "source": source, "follow_up": follow_up}


# A follow-up is sent with the history of the questions just before it.
CASES = [
    case("How many days of paid annual leave do employees get?",
         "20 days per year", r"\b20\b", (LEAVE, 3)),
    case("Can I carry them over?",
         "Yes, up to 5 unused days", r"\b(5|five)\b", (LEAVE, 4), follow_up=True),
    case("By when do they have to be used?",
         "By 31 March", r"31(st)? march|march 31", (LEAVE, 4), follow_up=True),
    case("When is a medical certificate needed for sick leave?",
         "For absences longer than 2 days", r"\b(2|two) days", (LEAVE, 5)),
    case("What is the annual health insurance coverage limit per family?",
         "INR 500,000", r"500000|5 lakh", (BENEFITS, 1)),
    case("What is the yearly learning budget for each employee?",
         "INR 25,000", r"\b25000\b", (BENEFITS, 2)),
    case("How many days per week can employees work from home?",
         "Up to 2 days, with manager approval", r"\b(2|two)\b", (FAQ, "Remote Work")),
    case("What is the CEO's favorite book?", IDK),
    case("How many weeks of maternity leave are offered?", IDK),
    case("Does the company reimburse gym memberships?", IDK),
]


def call(method, path, **kwargs):
    """Retry on the Groq free-tier rate limit; stop on any other error."""
    for attempt in range(4):
        response = requests.request(method, API_URL + path, timeout=300, **kwargs)
        if response.status_code != 429 or attempt == 3:
            break
        print("Rate limit reached, waiting 60 seconds...")
        time.sleep(60)
    if not response.ok:
        sys.exit(f"{method} {path} failed ({response.status_code}): {response.text}\n"
                 "TEST_CASES.md was not written.")
    return response.json()


def clean(text):
    text = unicodedata.normalize("NFKC", text).lower().replace("\u2019", "'")
    return " ".join(re.sub(r"(?<=\d),(?=\d)", "", text).split())


def passed(item, reply):
    if item["pattern"] is None:
        return reply["answer"] == IDK and not reply["sources"]
    filename, where = item["source"]
    cited = any(s["filename"] == filename and where in (s["page"], s["section"])
                for s in reply["sources"])
    return cited and bool(re.search(item["pattern"], clean(reply["answer"])))


def describe(source):
    where = f"Page {source['page']}" if source["page"] else source["section"]
    return f"{source['filename']}, {where}: \"{source['snippet']}\""


def cell(text):
    return text.replace("|", "\\|").replace("\n", " ")


def main():
    try:
        health = call("GET", "/health")
    except requests.ConnectionError:
        sys.exit(f"Cannot reach {API_URL}. Start the backend first.")
    if not health["llm_configured"]:
        sys.exit("GROQ_API_KEY is missing. Add it to .env and restart the backend.")

    files = [("files", (p.name, p.read_bytes())) for p in sorted((ROOT / "sample_docs").iterdir())
             if p.suffix.lower() in (".pdf", ".txt")]
    for result in call("POST", "/documents", files=files)["results"]:
        print(f"{result['filename']}: {result['status']}")
        if result["status"] == "error":
            sys.exit(result["message"])

    # Other uploaded files could answer the "unanswerable" questions.
    extra = {d["filename"] for d in call("GET", "/documents")["documents"]} - {LEAVE, BENEFITS, FAQ}
    if extra:
        sys.exit(f"Extra documents in the database: {', '.join(sorted(extra))}.\n"
                 "Stop the backend, delete the chroma_data folder, start it again and rerun.")

    history, rows, details, total = [], [], [], 0
    for number, item in enumerate(CASES, start=1):
        if not item["follow_up"]:
            history = []
        reply = call("POST", "/chat", json={"question": item["question"], "history": history})
        history += [{"role": "user", "content": item["question"]},
                    {"role": "assistant", "content": reply["answer"]}]
        ok = passed(item, reply)
        total += ok
        kind = "Unanswerable" if item["pattern"] is None else (
            "Follow-up" if item["follow_up"] else "Direct")
        expected = item["expected"]
        if item["source"]:
            filename, where = item["source"]
            expected += f" ({filename}, {f'Page {where}' if isinstance(where, int) else where})"
        sources = "; ".join(describe(s) for s in reply["sources"]) or "None"
        rows.append(f"| {number} | {kind} | {cell(item['question'])} | {cell(expected)} | "
                    f"{cell(reply['answer'])} | {cell(sources)} | {'PASS' if ok else 'FAIL'} |")
        if item["follow_up"]:
            details.append(f"- Q{number} was rewritten as: {reply['standalone_question']}")
        print(f"Q{number} {'PASS' if ok else 'FAIL'}: {reply['answer']}")
        time.sleep(3)

    report = [
        "# Test Cases", "",
        f"Generated by `scripts/run_test_cases.py` on {datetime.now():%d %b %Y, %H:%M} "
        f"with model `{health['model']}`.", "",
        f"**Result: {total}/{len(CASES)} passed the automatic check** (keyword and source match; "
        "unanswerable questions must give exactly \"I don't know.\" with no source).", "",
        "| # | Type | Question | Expected answer | Actual response | Actual sources | Check |",
        "|---|---|---|---|---|---|---|", *rows, "", "## Follow-up rewrites", "", *details, "",
    ]
    (ROOT / "TEST_CASES.md").write_text("\n".join(report), encoding="utf-8")
    print(f"\n{total}/{len(CASES)} passed. Saved TEST_CASES.md")


if __name__ == "__main__":
    main()
