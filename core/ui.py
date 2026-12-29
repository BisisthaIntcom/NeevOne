"""Shared pieces of the screens."""
import os
import threading

import altair as alt
import pandas as pd
import streamlit as st

from core import metrics as M
from core import look, store
from core.schema import TABLES

NAME = "NeevOne"
DEMO = os.getenv("NEEVONE_DEMO") == "1"
COLORS = ["#0a6ed1", "#f47230", "#00a888", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
GREY, GOOD, BAD = "#9a9a9a", "#0aac23", "#dc3c3d"
RUPEE = ("abs(datum.value)>=1e7 ? '₹'+format(datum.value/1e7,'.1f')+' Cr' : abs(datum.value)>=1e5 ? '₹'+format(datum.value/1e5,'.0f')+' L'"
         " : '₹'+format(datum.value,',.0f')")
_lock = threading.Lock()


def tables() -> dict:
    if "t" not in st.session_state:
        st.session_state.t, st.session_state.info = store.load()
        if DEMO and not st.session_state.t:
            from core import sample
            with _lock:
                if not store.load()[0]:
                    store.save(sample.make(), sample.COMPANY, True)
            st.session_state.t, st.session_state.info = store.load()
    return st.session_state.t


def as_of() -> pd.Timestamp:
    return pd.Timestamp(st.session_state.get("as_of") or pd.Timestamp.today()).normalize()


def refresh():
    for k in ("t", "info", "index", "index_key"):
        st.session_state.pop(k, None)
    st.session_state.version = st.session_state.get("version", 0) + 1


def commit(changes: dict, message: str):
    """Apply changes to the newest saved data, then show it. changes = {table: function(df) -> df}"""
    with _lock:
        now, _ = store.load()
        out = {}
        for k, fn in changes.items():
            df = now.get(k, pd.DataFrame(columns=[c.name for c in TABLES[k].cols]))
            out[k] = fn(df)
        store.save(out)
    refresh()
    st.session_state.note = message
    st.rerun()


def add_rows(*rows):
    def fn(df):
        new = pd.DataFrame(list(rows))
        return new if df.empty else pd.concat([df, new], ignore_index=True)
    return fn


def page(title: str, about: str, *need) -> dict:
    """Heading, saved message, and a stop with a clear next step when data is missing."""
    look.header(title, about)
    if msg := st.session_state.pop("note", None):
        st.success(msg, icon=":material/check_circle:")
    t = tables()
    gone = [TABLES[n].label for n in need if n not in t or t[n].empty]
    if gone:
        from core.schema import ENERGY
        if st.session_state.info.get("sample") and set(need) <= set(ENERGY) and st.button("Load the energy and power sample", type="primary"):
            from core import energy
            store.save(energy.sample(pd.Timestamp.today()))
            refresh(); st.rerun()
        st.info(f"This page needs: {', '.join(gone)}. Upload it on the Your data page, or load the sample company to look around.", icon=":material/upload_file:")
        if st.session_state.get("data_page"):
            st.page_link(st.session_state.data_page, label="Go to Your data", icon=":material/arrow_forward:")
        st.stop()
    return t


def kpis(*items):
    """(label, value) or (label, value, change, 'normal' | 'inverse' | 'off')"""
    for col, it in zip(st.columns(len(items)), items):
        extra = {"delta": it[2], "delta_color": it[3] if len(it) > 3 else "normal"} if len(it) > 2 and it[2] else {}
        col.metric(it[0], it[1], border=True, height="stretch", **extra)


def table(df: pd.DataFrame, names: dict, money=(), pct=(), num=(), one=(), height=None, key=None, **kw):
    """Shows only the columns in `names`, with Indian money formats. Sorting still uses the real numbers."""
    d = df[list(names)].rename(columns=names)
    f = {names[c]: M.money for c in money} | {names[c]: M.pct for c in pct} | {names[c]: (lambda v: "–" if pd.isna(v) else f"{v:,.0f}") for c in num} | {names[c]: (lambda v: "–" if pd.isna(v) else f"{v:,.1f}") for c in one}
    for c in d.columns:
        if str(d[c].dtype).startswith("datetime"):
            f[c] = (lambda v: "–" if pd.isna(v) else f"{v:%b %Y}") if c == "Month" else (lambda v: "–" if pd.isna(v) else f"{v:%d %b %Y}")
    for c in d.columns:
        if d[c].dtype == object:
            d[c] = d[c].where(d[c].notna(), "–")
    if height:
        kw["height"] = height
    return st.dataframe(d.style.format(f), width="stretch", hide_index=True, key=key, placeholder="–", **kw)


def period(key: str):
    """Date filter used by the buying and sales pages. Returns (from, to)."""
    day = as_of()
    pick = st.segmented_control("Period", ["This month", "Last 3 months", "This financial year", "Last 12 months", "All"],
                                default="Last 12 months", key=key) or "Last 12 months"
    lo = {"This month": day.replace(day=1), "Last 3 months": day - pd.DateOffset(months=3) + pd.Timedelta(days=1), "This financial year": M.fy_start(day),
          "Last 12 months": day - pd.DateOffset(months=12) + pd.Timedelta(days=1), "All": pd.Timestamp("1990-01-01")}[pick]
    return lo, day


def finance_period(f: pd.DataFrame, key: str):
    """Pick a financial year and company. Returns (rows with actuals, label)."""
    end = M.last_full_month(as_of())
    f = f[f.month <= end]
    years = sorted({M.fy_label(m) for m in f.month}, reverse=True)
    if not years:
        st.info("There are no complete months to show yet."); st.stop()
    a, b = st.columns(2)
    y = a.selectbox("Financial year", years, key=key + "y")
    ents = sorted(f.entity.dropna().unique())
    e = b.selectbox("Company or branch", ["All"] + ents, key=key + "e") if ents else "All"
    lo = pd.Timestamp(year=int(y[:4]), month=4, day=1)
    v = M.budget_view(f if e == "All" else f[f.entity == e], lo, lo + pd.DateOffset(months=11))
    if v.empty:
        st.info("No actual figures for this choice."); st.stop()
    st.caption(f"{v.month.min():%b %Y} to {v.month.max():%b %Y}, complete months only.")
    return v


def whole_months(m, lo, col=None):
    """Drop a first month that the period only partly covers; it would look like a sudden rise from nothing."""
    first = pd.Timestamp(lo)
    if first.day == 1:
        return m
    keep = (m[col] if col else m.index) >= first.to_period("M").to_timestamp() + pd.DateOffset(months=1)
    return m[keep] if keep.any() else m


# ── Charts ─────────────────────────────────────────────────────────────
def _axis(kind):
    return alt.Axis(labelExpr=RUPEE, title=None, grid=True, tickCount=5) if kind == "money" else \
        alt.Axis(format=".0%", title=None, tickCount=5) if kind == "pct" else alt.Axis(format=",.0f", title=None, tickCount=5)


def _tip(df, col, kind):
    return df[col].map(M.money if kind == "money" else M.pct if kind == "pct" else (lambda v: "–" if pd.isna(v) else f"{v:,.0f}"))


def show(ch, height=280):
    ch = ch.properties(height=height, padding={"left": 16, "right": 20, "top": 14, "bottom": 12}, background="#ffffff", autosize=alt.AutoSizeParams(type="fit", contains="padding")).configure_view(strokeWidth=0).configure_axis(
        labelColor="#666666", titleColor="#666666", gridColor="#e7e7e7", domainColor="#c2c2c2", tickColor="#c2c2c2", labelFontSize=12, labelLimit=220
    ).configure_legend(orient="top", title=None, labelColor="#666666", labelFontSize=12, symbolStrokeWidth=3, columns=3)
    st.altair_chart(ch, width="stretch", theme=None)


def bars(df, name, value, kind="money", color=COLORS[0], limit=10):
    """Ranked bars, largest first, with the value at the end of each bar."""
    d = df[[name, value]].sort_values(value, ascending=False).head(limit).copy()
    d["_t"] = _tip(d, value, kind)
    y = alt.Y(f"{name}:N", sort=None, title=None, axis=alt.Axis(ticks=False, domain=False))
    top = max(float(d[value].max()), 0)
    x = alt.X(f"{value}:Q", axis=None, scale=alt.Scale(domain=[min(0, float(d[value].min())), (top or 1) * 1.22]))
    tip = [alt.Tooltip(f"{name}:N", title=" "), alt.Tooltip("_t:N", title="Value")]
    b = alt.Chart(d).mark_bar(color=color, cornerRadiusEnd=4, size=18).encode(x=x, y=y, tooltip=tip)
    show(b + alt.Chart(d).mark_text(align="left", dx=6, color="#191919", fontSize=12).encode(x=x, y=y, text="_t:N", tooltip=tip), max(120, 32 * len(d) + 16))


def lines(df, series: dict, kind="money", dashed=(), height=280, colors=None):
    """df has a 'month' column. series = {column: label}, in a fixed colour order."""
    d = df.melt("month", list(series), "s", "v").dropna(subset=["v"]); d["s"] = d.s.map(series); d["_t"] = _tip(d, "v", kind)
    names = list(series.values()); cols = colors or COLORS[:len(names)]
    x = alt.X("month:T", title=None, axis=alt.Axis(format="%b %y", grid=False, tickCount=8, labelOverlap=True))
    col = alt.Color("s:N", scale=alt.Scale(domain=names, range=cols), sort=names, legend=alt.Legend(symbolType="stroke", symbolDash=[1, 0]) if len(names) > 1 else None)
    tip = [alt.Tooltip("month:T", format="%b %Y", title="Month"), alt.Tooltip("s:N", title=" "), alt.Tooltip("_t:N", title="Value")]
    y = alt.Y("v:Q", axis=_axis(kind))
    ln = alt.Chart(d).mark_line(strokeWidth=2.2).encode(x=x, y=y, color=col, strokeDash=alt.StrokeDash(
        "s:N", scale=alt.Scale(domain=names, range=[[5, 4] if n in dashed else [1, 0] for n in names]), legend=None))
    show(ln + alt.Chart(d).mark_point(size=90, filled=True, opacity=0).encode(x=x, y=y, color=col, tooltip=tip), height)


def columns(df, x, value, kind="money", color=COLORS[0], height=260):
    """One bar for each month."""
    d = df[[x, value]].copy(); d["_t"] = _tip(d, value, kind); d["_x"] = pd.to_datetime(d[x]).dt.strftime("%b %y")
    show(alt.Chart(d).mark_bar(color=color, cornerRadiusEnd=4).encode(
        x=alt.X("_x:N", sort=None, title=None, axis=alt.Axis(labelAngle=0, labelOverlap=True, ticks=False), scale=alt.Scale(paddingInner=.35)),
        y=alt.Y(f"{value}:Q", axis=_axis(kind)), tooltip=[alt.Tooltip("_x:N", title="Month"), alt.Tooltip("_t:N", title="Value")]), height)


def variance(df, name, value, good):
    """Over or under budget. Blue is good for the business, red is not; the label carries the sign."""
    d = df[[name, value, good]].copy(); d["_t"] = d[value].map(lambda v: M.money(v, True)); d["Effect"] = d[good].map({True: "Better than budget", False: "Worse than budget"})
    y = alt.Y(f"{name}:N", sort=None, title=None, axis=alt.Axis(ticks=False, domain=False)); m = float(d[value].abs().max() or 1) * 1.75
    x = alt.X(f"{value}:Q", axis=None, scale=alt.Scale(domain=[-m, m]))
    b = alt.Chart(d).mark_bar(cornerRadiusEnd=4, size=18).encode(x=x, y=y, color=alt.Color("Effect:N", scale=alt.Scale(domain=["Better than budget", "Worse than budget"], range=[COLORS[0], BAD])),
                                                               tooltip=[alt.Tooltip(f"{name}:N", title=" "), alt.Tooltip("_t:N", title="Difference"), "Effect:N"])
    lab = lambda q, al, dx: alt.Chart(d[d[value] >= 0] if q else d[d[value] < 0]).mark_text(align=al, dx=dx, color="#191919", fontSize=12).encode(x=x, y=y, text="_t:N")
    show(b + lab(True, "left", 6) + lab(False, "right", -6), max(140, 32 * len(d) + 46))


def editor(key: str, options=None):
    """Add, change or delete rows of one table, with the same checks as an upload."""
    t = TABLES[key]; now = tables()[key].reset_index(drop=True); options = options or {}; cfg = {}
    for c in t.cols:
        lab = c.label + (" *" if c.required else "")
        cfg[c.name] = (st.column_config.SelectboxColumn(lab, options=list(dict.fromkeys(options[c.name] + now[c.name].dropna().tolist())), required=c.required) if c.name in options
                       else st.column_config.DateColumn(lab, format="DD/MM/YYYY", required=c.required) if c.kind == "date" else st.column_config.NumberColumn(lab, required=c.required) if c.kind == "number"
                       else st.column_config.TextColumn(lab, required=c.required))
    st.caption("Click a cell to change it. Use the empty last row to add one. Tick a row to delete it. Then press Save.")
    new = st.data_editor(now, column_config=cfg, num_rows="dynamic", width="stretch", hide_index=True, key=f"ed_{key}_{st.session_state.get('version', 0)}")
    if st.button("Save changes", type="primary", key=f"sv_{key}", disabled=new.equals(now)):
        raw = new.reset_index(drop=True); good, bad = store.clean(key, raw, {c.name: c.name for c in t.cols})
        neg = [c.label for c in t.cols if c.kind == "number" and c.name not in ("lat", "lon") and (good[c.name] < 0).any()]
        if len(bad):
            st.error("Not saved. " + "; ".join(f"row {r['Row in file'] - 1}: {r.Problem}" for _, r in bad.head(5).iterrows()))
        elif neg:
            st.error("Not saved. These can't be below zero: " + ", ".join(neg))
        else:
            commit({key: lambda _: good}, f"{t.label} saved.")
