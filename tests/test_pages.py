"""Opens every page with difficult data and fails if any page shows an error."""
import sys
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core import rag, sample, store
from core.schema import TABLES

PAGES = {"start": ["home", "data"], "assistant": ["chat"], "apps": ["vendors", "invoices", "inventory", "warehouse", "catalogue"], "procurement": ["suppliers", "purchase_to_pay", "contracts", "spend"],
         "analytics": ["budget", "costs", "sales", "profit", "supplier_performance", "stock", "group", "workforce", "alerts", "predict"],
         "energy": ["progress", "material", "subcontractors", "land", "client", "tender", "safety", "machines", "factory", "guarantees"]}
SCRIPT = """
import importlib, streamlit as st
from core import look, ui
data = st.Page(importlib.import_module("views.start").data, title="d", url_path="data")
one = st.Page(getattr(importlib.import_module("views.{m}"), "{f}"), title="x", url_path="x", default=True)
al = st.Page(importlib.import_module("views.analytics").alerts, title="a", url_path="alerts")
st.session_state.nav, st.session_state.data_page = {{"Start": [data], "Apps": [one, al]}}, data
ui.tables(); look.styles(); st.navigation([one, data, al], position="hidden").run()
"""


def blanks(t):
    """Every optional column empty."""
    out = {}
    for k, d in t.items():
        d = d.copy()
        for c in TABLES[k].cols:
            if not c.required:
                d[c.name] = pd.Series(pd.NaT if c.kind == "date" else None, index=d.index, dtype="datetime64[ns]" if c.kind == "date" else "float64" if c.kind == "number" else "object")
        out[k] = d
    return out


def case(name):
    t = sample.make()
    return {"none": {}, "sample": t, "blanks": blanks(t), "old": sample.make(pd.Timestamp.today() - pd.DateOffset(years=4)), "future": sample.make(pd.Timestamp.today() + pd.DateOffset(years=2)),
            "one row": {k: d.head(1) for k, d in t.items()}, "no rows": {k: d.head(0) for k, d in t.items()}, "zeros": {k: d.assign(**{c.name: 0.0 for c in TABLES[k].cols if c.kind == "number"}) for k, d in t.items()}} \
        .get(name) if not name.startswith("only") else {k: t[k] for k in name[5:].split("+")}


CASES = ["none", "sample", "blanks", "old", "future", "one row", "no rows", "zeros", "only sales", "only orders", "only orders+invoices", "only orders+suppliers", "only finance", "only items", "only items+moves", "only towers", "only suppliers", "only contracts"]


@pytest.mark.parametrize("name", CASES)
def test_all_pages(name, tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT); monkeypatch.setattr(store, "DATA", tmp_path); monkeypatch.setattr(store, "DB", tmp_path / "x.db"); monkeypatch.setattr(store, "DOC_DIR", tmp_path / "docs")
    monkeypatch.setattr(rag, "DOC_DIR", tmp_path / "docs"); monkeypatch.setattr(rag, "CHROMA", tmp_path / "chroma"); monkeypatch.setattr(rag, "_embedder", rag.WordVectors())
    for k in ("AI_PROVIDER", "GROK_API_KEY", "OPENAI_API_KEY"): monkeypatch.delenv(k, raising=False)
    t = case(name)
    if t: store.save(t, "Test", name == "sample")
    bad = []
    for m, fs in PAGES.items():
        for f in fs:
            at = AppTest.from_string(SCRIPT.format(m=m, f=f), default_timeout=60).run()
            text = " ".join(str(x.value) for x in at.metric)
            if at.exception: bad.append(f"{m}.{f}: {at.exception[0].message[:160]}")
            elif "nan" in text.lower() or "inf" in text.lower().split(): bad.append(f"{m}.{f} shows {text}")
    assert not bad, "\n" + "\n".join(bad)
