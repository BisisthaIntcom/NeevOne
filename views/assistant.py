import re

import streamlit as st

from core import llm, look, rag, ui

ASK = ["What needs my attention first?", "Who are my biggest suppliers?", "Which contracts end soon?", "How can I save money on buying?", "Which items are running low?", "Are we over budget?"]


def chat():
    look.header("Assistant", "Ask about your numbers, your documents, or how to do something")
    t = ui.tables(); key = (st.session_state.get("version", 0), ui.as_of())
    if st.session_state.get("index_key") != key:
        with st.spinner("Reading your data…"): st.session_state.index = rag.Index(rag.corpus(t, ui.as_of())); st.session_state.index_key = key
    ix = st.session_state.index; s = llm.settings(); n = {k: sum(d["kind"] == k for d in ix.docs) for k in ("data", "guide", "file")}
    with st.expander("How this works"):
        st.markdown(f"- Searches **{n['data']} notes from your data**, {n['guide']} guide notes and {n['file']} document parts\n- Stored in **ChromaDB on this computer**. Search type: {ix.emb.label}, plus exact words\n- AI model: **{s[0] + ' (' + s[3] + ')' if s else 'none'}**")
        if s and not s[4]: st.warning(f"Your question and the matching notes are sent to {s[0]} to write the answer.")
        elif not s: st.write("Without an AI model you see the best matching notes as they are. To get written answers, set one up in the .env file. Ollama runs on your own computer.")
    if not t: st.info("No data is loaded, so only the built-in guide can answer.")
    log = st.session_state.setdefault("chat", []); q = None
    if not log:
        cols = st.columns(3)
        for i, x in enumerate(ASK):
            if cols[i % 3].button(x, width="stretch"): q = x
    for m in log: draw(m)
    q = st.chat_input("Ask a question") or q
    if q:
        u = {"role": "user", "content": q}; draw(u)
        with st.spinner("Looking…"): r = rag.answer(ix, q, log)
        log += [u, {"role": "assistant", "content": r["text"], "r": r}]; st.rerun()
    if log and st.button("Start again"): st.session_state.chat = []; st.rerun()


def as_list(text):
    """Notes with many parts read better as a list."""
    out = []
    for part in re.split(r"(?<=\.) (?=[A-Z][^:;]*: )", text):
        head, _, rest = part.partition(": ")
        items = rest.rstrip(".").split("; ")
        out.append(part if len(items) < 2 else f"{head}:\n\n" + "\n".join(f"- {p}" for p in items))
    return "\n\n".join(out)


def draw(m):
    with st.chat_message(m["role"]):
        r = m.get("r")
        if r and r["error"]: st.warning(r["error"] + " Here are the best matching notes instead.")
        body = as_list(m["content"]) if r and not r["ai"] and r["hits"] and r["hits"][0]["kind"] == "data" else m["content"]
        st.markdown(body.replace("$", "\\$").replace("~", "\\~"))
        if r and r["hits"]:
            h = r["hits"]
            if not r["ai"]: st.caption(f"From: {h[0]['page']}, {h[0]['title']}")
            with st.expander("Sources" if r["ai"] else "Other matching notes"):
                for i, x in enumerate(h, 1):
                    if r["ai"] or i > 1: st.markdown(f"**[{i}] {x['page']}: {x['title']}**"); st.text(x["text"])
