import pandas as pd
import streamlit as st

from core import look, rag, sample, store, tiles, ui
from core import metrics as M
from core.schema import TABLES


def load_sample():
    store.save(sample.make(), sample.COMPANY, True)
    ui.refresh()


def home():
    t = ui.tables()
    if not t:
        look.header(ui.NAME, "Buying, stock, money, people and projects in one place, with the data you already have", big=True)
        st.write("Upload Excel or CSV files from any software, or look around with a made-up company first.")
        a, b, _ = st.columns([1, 1, 2])
        if a.button("Try the sample company", type="primary", width="stretch"):
            load_sample(); st.rerun()
        if b.button("Add my own data", width="stretch"): st.switch_page(st.session_state.data_page)
        n, al = {}, None
    else:
        key = (st.session_state.get("version", 0), ui.as_of())
        if st.session_state.get("tiles_key") != key:
            st.session_state.tiles, st.session_state.tiles_key = (tiles.numbers(t, ui.as_of()), M.alerts(t, ui.as_of())), key
        n, al = st.session_state.tiles
        pick = [("sales", "Revenue, 12 months"), ("budget", "Operating profit this year"), ("warehouse", "Stock on hand"), ("invoices", "To pay suppliers")]
        look.header(st.session_state.info.get("company") or "My company", f"{ui.as_of():%A, %d %B %Y}", [(lab, n[k][0]) for k, lab in pick if k in n], big=True)
        hi = al[al.Level == "High"]
        if len(hi):
            look.group("Do these first"); look.todo(hi.head(5).itertuples())
            if len(al) > 5: st.page_link(next(p for g in st.session_state.nav.values() for p in g if p.url_path == "alerts"), label=f"See all {len(al)} alerts", icon=":material/arrow_forward:")
    for g, (title, pages) in enumerate(st.session_state.nav.items()):
        if title == "Start": continue
        look.group(title)
        for i in range(0, len(pages), 4):
            for col, p in zip(st.columns(4), pages[i:i + 4]):
                with col: look.tile(g, p, *n.get(p.url_path, ("", "Add data to see this", "")))


def data():
    look.header("Your data", "Files are read and stored on the computer that runs this app")
    if msg := st.session_state.pop("note", None): st.success(msg, icon=":material/check_circle:")
    t = ui.tables(); info = st.session_state.info
    if ui.DEMO:
        st.info("This is the online demo, so uploading is switched off. Install NeevOne on your own computer to use your own data.")
        st.dataframe(pd.DataFrame([{"Table": TABLES[k].label, "Rows": len(d)} for k, d in t.items()]), width="stretch", hide_index=True)
        if st.button("Put the sample data back"): load_sample(); st.rerun()
        return
    if info.get("sample"): st.info("You are looking at the sample company. Uploading your own file clears all the sample tables first. Documents you added are kept.")
    a, b, c = st.tabs(["Upload a table", "What is loaded", "Add documents"])
    with a:
        key = st.selectbox("What are you uploading?", list(TABLES), format_func=lambda k: f"{TABLES[k].label}: {TABLES[k].about.lower()}"); tb = TABLES[key]
        st.download_button("Download a template", store.template(key), f"{key}_template.xlsx", icon=":material/download:", on_click="ignore")
        f = st.file_uploader("Excel or CSV file", type=["xlsx", "xlsm", "csv"], key=f"up_{key}_{st.session_state.get('version', 0)}")
        if f:
            raw = f.getvalue(); sh = None
            try:
                if f.name.lower().endswith((".xlsx", ".xlsm")):
                    names = store.sheets(raw); sh = st.selectbox("Sheet", names) if len(names) > 1 else names[0]
                df = store.read_file(f.name, raw, sh)
            except Exception as e:
                st.error(f"This file could not be read: {e}"); return
            df = df.dropna(how="all"); df.columns = [str(x).strip() for x in df.columns]
            if df.empty or df.columns.duplicated().any():
                st.error("The file is empty, or two columns have the same heading."); return
            st.markdown(f"**Match your columns** ({len(df):,} rows found). Fields with * are needed.")
            g = store.guess_mapping(key, df.columns); opts = [None] + list(df.columns); cols = st.columns(3); mp = {}
            for n, col in enumerate(tb.cols):
                mp[col.name] = cols[n % 3].selectbox(col.label + (" *" if col.required else ""), opts, index=opts.index(g[col.name]), format_func=lambda x: "Not in my file" if x is None else x, key=f"m_{key}_{col.name}_{f.file_id}")
            try:
                good, bad = store.clean(key, df, mp)
            except ValueError as e:
                st.warning(str(e)); return
            st.markdown(f"**{len(good):,} rows are ready.**" + (f" {bad['Row in file'].nunique():,} rows have problems and will be left out." if len(bad) else ""))
            if len(bad): st.dataframe(bad, width="stretch", hide_index=True, height=200)
            st.dataframe(good.head(5).rename(columns={x.name: x.label for x in tb.cols}), width="stretch", hide_index=True)
            name = st.text_input("Company name", "" if info.get("sample") else info.get("company", ""))
            old = key in t and not info.get("sample") and len(t[key])
            if old: st.warning(f"This replaces the {len(t[key]):,} rows of {tb.label.lower()} already loaded, including changes made in the apps.")
            if st.button("Save this table", type="primary", disabled=good.empty):
                if info.get("sample"): store.reset(documents=False)
                store.save({key: good}, name or "My company", False); ui.refresh(); st.session_state.note = f"{tb.label}: {len(good):,} rows saved."; st.rerun()
    with b:
        if t:
            st.dataframe(pd.DataFrame([{"Table": TABLES[k].label, "Rows": len(d)} for k, d in t.items()]), width="stretch", hide_index=True)
            with st.popover("Delete all data"):
                st.write("This deletes every table and document in the app. It cannot be undone.")
                if st.button("Yes, delete everything", type="primary"): store.reset(); ui.refresh(); st.rerun()
        else: st.info("Nothing is loaded yet.")
        if not t and st.button("Load the sample company"): load_sample(); st.rerun()
    with c:
        st.write("Add contracts, policies or price lists. The assistant can then answer questions about them.")
        up = st.file_uploader("PDF, Word or text", type=["pdf", "docx", "txt", "md"], accept_multiple_files=True, key=f"doc{st.session_state.get('version', 0)}")
        if up and st.button("Add to the assistant", type="primary"):
            ok, no = [], []
            for f in up:
                try: rag.add_document(f.name, f.getvalue()); ok.append(f.name)
                except Exception as e: no.append(f"{f.name}: {e}")
            for x in no: st.error(x)
            if ok:
                ui.refresh(); st.session_state.note = f"Added {', '.join(ok)}."
                if not no: st.rerun()
        for d in rag.documents():
            x, y = st.columns([5, 1]); x.write(d.stem)
            if y.button("Remove", key=f"rm_{d.name}"): d.unlink(); ui.refresh(); st.rerun()
