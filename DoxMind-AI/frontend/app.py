"""DoxMind AI: Streamlit frontend. Run from the project root: streamlit run frontend/app.py"""
import hmac
import os
import re
from html import escape
from pathlib import Path

import streamlit as st

import api

LOGO = ('<svg width="56" height="56" viewBox="0 0 24 24" fill="none" stroke="#34209B" stroke-width="2.4" '
        'stroke-linejoin="round"><path fill="#34209B" d="M12 3 3 8l9 5 9-5z"/>'
        '<path d="m3 12 9 5 9-5M3 16l9 5 9-5"/></svg>')
RULE = '<hr class="rule">'


def html(body: str) -> None:
    st.markdown(body, unsafe_allow_html=True)


def plain(text: str, css_class: str) -> None:
    """Show untrusted text exactly as it is: no HTML, Markdown or LaTeX."""
    st.html(f'<div class="{css_class}">{escape(text)}</div>')


def md_escape(text: str) -> str:
    return re.sub(r"([\\`*_\[\]<>~$:#])", r"\\\1", text)


def show_documents(docs: list[dict]) -> None:
    html(f'<div class="h2">Documents ({len(docs)})</div>')
    for doc in docs:
        kind = "txt" if doc["type"] == "txt" else "pdf"
        name = escape(doc["filename"])
        with st.container(key=f"docrow_{doc['filename']}"):
            info, remove = st.columns([6, 1], gap=None, vertical_alignment="center")
            info.html(f'<div class="doc"><span class="badge {kind}">{kind.upper()}</span>'
                      f'<span class="name" title="{name}">{name}</span></div>')
            if remove.button("\u00d7", key=f"remove_{doc['filename']}",
                             help=f"Remove {md_escape(doc['filename'])} from DoxMind AI"):
                api.remove_document(doc["filename"])
                st.rerun()
    if docs:
        noun = "document" if len(docs) == 1 else "documents"
        html(f'<div class="ready"><span class="tick">✓</span>{len(docs)} {noun} ready</div>')
    else:
        st.caption("No documents yet. Upload a file to start.")


def sidebar() -> None:
    html(f'<div class="brand">{LOGO}<span>DoxMind AI</span></div><div class="h2">Upload documents</div>')
    files = st.file_uploader("Upload documents", type=["pdf", "txt"], accept_multiple_files=True,
                             label_visibility="collapsed", key=f"upload_{st.session_state.get('batch', 0)}")
    if st.button("Process documents", type="primary", width="stretch"):
        if not files:
            st.warning("Choose at least one PDF or TXT file first.")
        else:
            try:
                with st.spinner("Processing documents..."):
                    results = api.upload(files)
            except api.APIError as exc:
                st.error(md_escape(str(exc)))
            else:
                if all(r["status"] != "error" for r in results):
                    st.session_state.batch = st.session_state.get("batch", 0) + 1
                for r in results:
                    show = {"error": st.error, "duplicate": st.info}.get(r["status"], st.success)
                    show(md_escape(f'{r["filename"]}: {r["message"]}'))

    html(RULE)
    try:
        health = api.health()
    except api.APIError as exc:
        st.error(md_escape(str(exc)))
        html(RULE + '<div class="status"><span class="dot off"></span>FastAPI disconnected</div>')
        return
    try:
        show_documents(api.documents())
    except api.APIError as exc:
        st.error(md_escape(str(exc)))
    html(RULE + '<div class="status"><span class="dot"></span>FastAPI connected</div>')
    if not health.get("llm_configured"):
        st.warning("GROQ_API_KEY is not set, so questions cannot be answered. Add it to .env and restart FastAPI.")


def source_label(source: dict) -> str:
    where = f'Page {source["page"]}' if source.get("page") else source.get("section") or ""
    return md_escape(" · ".join(filter(None, [source["filename"], where])))


def bot_message(index: int, message: dict) -> None:
    sources = message.get("sources") or []
    with st.container(key=f"bot_{index}"):
        with st.container(key=f"card_{'src' if sources else 'txt'}_{index}"):
            plain(message["content"], "answer")
            for source in sources:
                with st.expander(source_label(source), icon=":material/description:"):
                    plain(f'“{source["snippet"]}”', "snippet")


def clear_chat() -> None:
    st.session_state.messages = []


def main() -> None:
    st.set_page_config(page_title="DoxMind AI", page_icon="📚", layout="wide")
    st.html(f"<style>{(Path(__file__).parent / 'style.css').read_text(encoding='utf-8')}</style>")
    password = os.getenv("DOXMIND_PASSWORD")
    if password and not st.session_state.get("authenticated"):
        with st.form("login"):
            st.title("DoxMind AI")
            entered = st.text_input("Demo password", type="password")
            if st.form_submit_button("Sign in"):
                if hmac.compare_digest(entered.encode(), password.encode()):
                    st.session_state.authenticated = True
                    st.rerun()
                else:
                    st.error("Incorrect password.")
        st.stop()
    messages = st.session_state.setdefault("messages", [])

    with st.sidebar:
        sidebar()

    title, action = st.columns([5, 1], vertical_alignment="center")
    with title:
        html('<div class="title">Document Q&amp;A</div>'
             '<div class="sub">Answers come only from your uploaded files.</div>')
    action.button("New chat", icon=":material/add:", on_click=clear_chat, width="stretch")
    html(RULE)

    for i, message in enumerate(messages):
        if message["role"] == "user":
            plain(message["content"], "user")
        else:
            bot_message(i, message)

    question = st.chat_input("Ask a question about your documents...", max_chars=2000)
    if question and question.strip():
        plain(question, "user")
        try:
            with st.spinner("Searching your documents..."):
                reply = api.chat(question, messages)
        except api.APIError as exc:
            st.error(md_escape(f"{exc} Your question was not saved, so please ask it again."))
        else:
            messages += [{"role": "user", "content": question},
                         {"role": "assistant", "content": reply["answer"], "sources": reply["sources"]}]
            bot_message(len(messages) - 1, messages[-1])


main()
