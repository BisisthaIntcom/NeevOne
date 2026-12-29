"""Ten apps for companies that build power lines and substations."""
import altair as alt
import pandas as pd
import streamlit as st

from core import energy as X
from core import llm, look, rag, ui
from core.metrics import money, pct


def two(): return st.tabs(["Overview", "Add or change"])


def progress():
    t = ui.page("Site progress", "Foundation, erection and stringing for each tower", "towers"); day = ui.as_of(); x = X.towers(t, day); n = len(x)
    ui.kpis(("Towers", f"{n}"), *[(lab, f"{x[c].notna().sum()} of {n}") for c, lab in X.STAGES], ("Past planned finish", f"{x.late.sum()}"))
    a, b, c = st.tabs(["Overview", "Update a tower", "Add or change"])
    with a:
        st.subheader("Along the line")
        d = x.dropna(subset=["lat", "lon"]).copy(); order = ["Not started", "Foundation", "Tower erected", "Wire strung"]
        d["Land"] = d.held.map({True: "Held up by land", False: "Clear"})
        if len(d):
            enc = dict(x=alt.X("lon:Q", scale=alt.Scale(zero=False), axis=alt.Axis(title="East", labels=False, ticks=False, grid=False)), y=alt.Y("lat:Q", scale=alt.Scale(zero=False), axis=alt.Axis(title="North", labels=False, ticks=False, grid=False)), tooltip=["tower_no", "stage", "Land"])
            pts = alt.Chart(d).mark_point(size=110, filled=True, opacity=1).encode(**enc, color=alt.Color("stage:N", sort=order, scale=alt.Scale(domain=order, range=["#c2c2c2", "#9dc8f7", "#257de0", "#0e3d7e"])))
            ring = alt.Chart(d[d.held]).mark_point(size=330, filled=False, strokeWidth=2.5, color=ui.BAD).encode(**enc)
            ui.show(pts + ring, 360); st.caption("Each dot is a tower. A red ring means the land is not cleared.")
        l, r = st.columns(2)
        with l:
            st.subheader("Finished by section"); g = x.assign(section=x.section.fillna("Not set"), done=x.strung.notna()).groupby("section", as_index=False).done.mean(); ui.bars(g, "section", "done", "pct")
        with r:
            st.subheader("Work done each month"); m = pd.concat([x[c].dropna().dt.to_period("M").dt.to_timestamp().value_counts().rename(c) for c, _ in X.STAGES], axis=1, sort=True).fillna(0).sort_index().rename_axis("month").reset_index()
            if len(m): ui.lines(m, dict(X.STAGES), "num")
        st.subheader("Late towers"); ui.table(x[x.late].sort_values("planned"), dict(tower_no="Tower", section="Section", stage="Reached", planned="Planned finish", held="Held up by land"))
    with b:
        left = x[x.strung.isna()]
        if left.empty: st.success("Every tower is finished.")
        else:
            i = st.selectbox("Tower", list(left.index), format_func=lambda i: f"{left.tower_no[i]}, {left.section[i]}, {left.stage[i].lower()}"); r = left.loc[i]; col, lab = next(s for s in X.STAGES if pd.isna(r[s[0]]))
            if r.held: st.warning("The land for this tower is not cleared yet. See Right of way.")
            with st.form(f"tw{i}"):
                dt = st.date_input(f"{lab} on", day, max_value=day, format="DD/MM/YYYY")
                if st.form_submit_button("Save", type="primary"):
                    prev = [r[c] for c, _ in X.STAGES if pd.notna(r[c])]
                    if prev and pd.Timestamp(dt) < max(prev): st.error("This is before the earlier stage was finished.")
                    else:
                        def fn(df):
                            df.loc[(df.tower_no == r.tower_no) & (df.project == r.project), col] = pd.Timestamp(dt); return df
                        ui.commit({"towers": fn}, f"{r.tower_no}: {lab.lower()} saved.")
    with c: ui.editor("towers")


def material():
    t = ui.page("Site material", "What was sent, used and left at each site, and what is missing", "site_material"); x = X.material(t); a, b = two()
    with a:
        ui.kpis(("Lost above the limit", money(x.cost.sum())), ("Lines above the limit", f"{(x.over > 0).sum()} of {len(x)}"), ("Value still at site", money((x.counted * x.rate).sum())))
        st.caption("Missing = sent minus used minus counted. Only the part above the allowed wastage is counted as lost.")
        l = x[x.cost > 0].assign(n=lambda d: d.material + ", " + d.site)
        if len(l): st.subheader("Cost of extra loss"); ui.bars(l, "n", "cost", color=ui.BAD)
        d = x.assign(ok=x.allowed / 100)
        for c in ("sent", "used", "counted", "missing"): d[c] = d[c].map(lambda v: f"{v:,.1f}")
        ui.table(d, dict(site="Site", material="Material", unit="Unit", sent="Sent", used="Used", counted="Counted", missing="Missing", loss="Loss", ok="Allowed", cost="Cost above limit"), money=["cost"], pct=["loss", "ok"])
    with b: ui.editor("site_material")


def subcontractors():
    t = ui.page("Subcontractor bills", "Pay for work that was measured, after retention and advances", "sub_bills"); x = X.bills(t); o = x[x.status != "Paid"]; a, b = two()
    with a:
        ui.kpis(("To pay now", money(o[o.status.isin(["Checked", "Approved"])].pay.sum())), ("Cut after measuring", money(x.cut.clip(lower=0).sum())), ("Retention held", money(x.held.sum())), ("Waiting to be measured", f"{x.measured_qty.isna().sum()}"))
        ui.table(x.sort_values("bill_date", ascending=False), dict(bill_no="Bill", subcontractor="Subcontractor", work="Work", status="Status", billed="Billed", checked="Measured value", cut="Cut", held="Retention", advance="Advance", pay="To pay"), money=["billed", "checked", "cut", "held", "advance", "pay"])
        st.caption("To pay = measured value minus retention minus advance. TDS and GST are not included.")
        st.subheader("Billed by subcontractor"); ui.bars(x.groupby("subcontractor", as_index=False).billed.sum(), "subcontractor", "billed")
    with b: ui.editor("sub_bills", dict(status=["To be measured", "Checked", "Approved", "Paid", "Disputed"]))


def land():
    t = ui.page("Right of way", "Land permission and compensation for each location", "land"); x = t["land"].copy(); x["days"] = (ui.as_of() - x.since).dt.days; o = x[x.status != "Cleared"]; a, b = two()
    with a:
        ui.kpis(("Not cleared", f"{len(o)}"), ("Blocked", f"{(x.status == 'Blocked').sum()}"), ("Longest wait", f"{o.days.max():.0f} days" if len(o) else "–"), ("Compensation still to pay", money((x.agreed.fillna(0) - x.paid.fillna(0)).clip(lower=0).sum())))
        l, r = st.columns(2)
        with l: st.subheader("Days waiting"); ui.bars(o, "location", "days", "num") if len(o) else st.success("Every location is cleared.")
        with r: st.subheader("Why"); ui.bars(o.assign(issue=o.issue.fillna("Not set")).groupby("issue", as_index=False).agg(n=("location", "size")), "issue", "n", "num") if len(o) else None
        ui.table(x.sort_values("days", ascending=False), dict(location="Location", village="Village", issue="Issue", status="Status", days="Days open", agreed="Agreed", paid="Paid"), money=["agreed", "paid"], num=["days"])
    with b: ui.editor("land", dict(status=["Talks going on", "Waiting for approval", "Blocked", "Cleared"], issue=["Compensation", "Crop damage", "Forest permission", "Court case", "Road or rail crossing"]))


def client():
    t = ui.page("Client bills and claims", "Milestone bills, extra work, delays and price variation", "claims"); x = t["claims"].copy(); x["due"] = (x.approved.fillna(0) - x.received.fillna(0)).clip(lower=0); x["days"] = (ui.as_of() - x.sent_on).dt.days; w = x[x.approved.isna()]; a, b = two()
    with a:
        ui.kpis(("Claimed", money(x.amount.sum())), ("Received", money(x.received.sum())), ("Approved, not received", money(x.due.sum())), ("Waiting for approval", money(w.amount.sum())), ("Cut by client", money((x.amount - x.approved).clip(lower=0).sum())))
        st.subheader("Waiting for approval, days"); ui.bars(w.assign(n=w.ref + ", " + w.about.fillna(w.kind)), "n", "days", "num") if len(w) else st.success("Nothing is waiting.")
        ui.table(x.sort_values("sent_on", ascending=False), dict(ref="Reference", kind="Kind", about="About", status="Status", amount="Claimed", approved="Approved", received="Received", days="Days since sent"), money=["amount", "approved", "received"], num=["days"])
    with b: ui.editor("claims", dict(kind=["Milestone bill", "Price variation", "Extra work", "Delay claim"], status=["Draft", "Sent", "Part approved", "Approved", "Received", "Rejected"]))


def tender():
    look.header("Tender assistant", "Upload a tender. It finds the key clauses and answers your questions."); box = st.session_state.setdefault("tender", {"Sample tender (made up)": X.TENDER})
    if ui.DEMO: st.caption("Try it with public tenders only. Files stay in your visit and are not saved.")
    up = st.file_uploader("Tender files", type=["pdf", "docx", "txt"], accept_multiple_files=True)
    for f in up or []:
        if f.name not in box:
            try: box[f.name] = rag.read_document(f.name, f.getvalue())
            except Exception as e: st.error(f"{f.name}: {e}")
    name = st.selectbox("Tender", list(box), index=len(box) - 1)
    if st.session_state.get("tender_on") != name:
        with st.spinner("Reading the tender…"):
            st.session_state.tender_ix = rag.Index([dict(title=f"Part {n}", page=name, text=c, kind="file") for n, c in enumerate(X.clauses(box[name]), 1)], "tender", memory=True); st.session_state.tender_on = name; st.session_state.tender_ans = None
    ix = st.session_state.tender_ix
    with st.form("ask_tender", border=False):
        x, y = st.columns([5, 1], vertical_alignment="bottom"); q = x.text_input("Ask about this tender", placeholder="What is the penalty for delay?"); go = y.form_submit_button("Ask", type="primary", width="stretch")
    if go and q.strip():
        with st.spinner("Looking…"): st.session_state.tender_ans = (q, rag.answer(ix, q))
    if ans := st.session_state.get("tender_ans"):
        with st.container(border=True):
            st.markdown(f"**{ans[0]}**"); r = ans[1]
            if r["error"]: st.warning(r["error"] + " Here is the best matching part instead.")
            st.text(r["text"]) if not r["ai"] else st.markdown(r["text"].replace("$", "\\$"))
            if r["hits"]:
                with st.expander("Where this came from"):
                    for h in r["hits"][:4]: st.markdown(f"**{h['title']}**"); st.text(h["text"])
    rev = X.review(ix); miss = [n for n, x, _ in rev if not x]
    st.subheader("Key points"); st.caption("Copied from the tender, not rewritten. Always read the full document before you bid.")
    if miss: st.warning("Not found, so check by hand: " + ", ".join(miss) + ".")
    for n, x, w in rev:
        if x:
            a, b = st.columns([1, 3]); a.markdown(f"**{n}**"); a.caption(w); b.text(x)
    s = llm.settings()
    if s and not s[4]: st.caption(f"Your question and the matching parts of the tender are sent to {s[0]}.")


def safety():
    t = ui.page("Safety", "Permits, incidents, inspections and training", "safety"); day = ui.as_of(); x = t["safety"]; o = x[x.status != "Closed"]; late = o[o.due < day]; inc = x[x.kind == "Incident"]; a, b = two()
    with a:
        ui.kpis(("Open actions", f"{len(o)}"), ("Overdue", f"{len(late)}"), ("Open permits", f"{(o.kind == 'Permit').sum()}"), ("Days since last incident", f"{(day - inc.day.max()).days}" if len(inc) else "–"), ("Near misses, 90 days", f"{((x.kind == 'Near miss') & (x.day > day - pd.Timedelta(days=90))).sum()}"))
        for r in late.itertuples(): st.error(f"**{r.ref}, {r.site}:** {r.about}. Due {r.due:%d %b %Y}.", icon=":material/warning:")
        st.subheader("Open now"); ui.table(o.sort_values("due"), dict(ref="Reference", site="Site", kind="Kind", severity="Severity", about="What", due="Action due"))
        st.subheader("All records"); ui.table(x.sort_values("day", ascending=False), dict(ref="Reference", day="Date", site="Site", kind="Kind", severity="Severity", about="What", status="Status"))
    with b: ui.editor("safety", dict(kind=["Permit", "Incident", "Near miss", "Inspection", "Training"], severity=["Low", "Medium", "High"], status=["Open", "Closed"]))


def machines():
    t = ui.page("Machines and vehicles", "Use, fuel and service", "machines"); x = X.machines(t); a, b = two()
    with a:
        ui.kpis(("Machines", f"{len(x)}"), ("Hours used", pct(x.worked.sum() / max(1, x.worked.sum() + x.idle.sum()))), ("Service overdue", f"{(x.to_service < 0).sum()}"), ("Fuel 15% above usual", f"{(x.extra > .15).sum()}"))
        l, r = st.columns(2)
        with l: st.subheader("Share of hours used"); ui.bars(x, "machine", "use", "pct")
        with r: st.subheader("Fuel, litres per hour"); ui.bars(x, "machine", "per_hour", "num")
        ui.table(x.sort_values("to_service"), dict(machine="Machine", site="Site", worked="Hours worked", idle="Hours idle", extra="Fuel against usual", to_service="Hours to service"), pct=["extra"], num=["worked", "idle", "to_service"]); st.caption("A minus number of hours to service means the service is overdue.")
    with b: ui.editor("machines")


def factory():
    t = ui.page("Tower factory", "Steel through fabrication, galvanising, testing and dispatch", "factory"); x = t["factory"].fillna({k: 0 for k in ("fabricated", "galvanised", "tested", "dispatched")}); day = ui.as_of(); a, b = two()
    with a:
        tot = x.ordered.sum(); left = x[x.dispatched < x.ordered]
        ui.kpis(("Ordered", f"{tot:,.0f} t"), ("Dispatched", f"{x.dispatched.sum():,.0f} t"), ("Ready to send", f"{(x.tested - x.dispatched).clip(lower=0).sum():,.0f} t"), ("Lots needed in 30 days", f"{(left.needed_by <= day + pd.Timedelta(days=30)).sum()}"))
        st.subheader("Tonnes that reached each step"); s = pd.DataFrame({"Step": ["Ordered", "Fabricated", "Galvanised", "Passed testing", "Dispatched"], "t": [x[c].sum() for c in ("ordered", "fabricated", "galvanised", "tested", "dispatched")]}); ui.bars(s, "Step", "t", "num")
        ui.table(x.assign(done=x.dispatched / x.ordered.where(x.ordered > 0)).sort_values("needed_by"), dict(lot="Lot", tower_type="Tower type", ordered="Ordered", fabricated="Fabricated", galvanised="Galvanised", tested="Tested", dispatched="Dispatched", done="Sent", needed_by="Needed by"), pct=["done"], num=["ordered", "fabricated", "galvanised", "tested", "dispatched"])
    with b: ui.editor("factory")


def guarantees():
    t = ui.page("Bank guarantees", "Amounts, expiry dates and renewals", "guarantees"); x = X.guarantees(t, ui.as_of()); v = x[(x.days >= 0) & (x.state != "Returned")]; a, b = two()
    with a:
        ui.kpis(("Live guarantees", f"{len(v)}"), ("Live amount", money(v.amount.sum())), ("End in 30 days", f"{(x.state == 'Ends in 30 days').sum()}"), ("Expired, not returned", f"{(x.state == 'Expired').sum()}"))
        ui.table(x, dict(bg_no="Guarantee", kind="Kind", bank="Bank", state="Status", expiry="Expires on", days="Days left", amount="Amount"), money=["amount"], num=["days"])
        if len(v): st.subheader("Live amount by bank"); ui.bars(v.assign(bank=v.bank.fillna("Not set")).groupby("bank", as_index=False).amount.sum(), "bank", "amount")
    with b: ui.editor("guarantees", dict(kind=["Performance", "Advance payment", "Retention", "Bid security"], status=["Live", "Extended", "Returned"]))
