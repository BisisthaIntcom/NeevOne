"""Four purchasing dashboards, the non-SAP version of the Ariba page."""
import pandas as pd
import streamlit as st

from core import metrics as M
from core import ui


def suppliers():
    t = ui.page("Suppliers", "Who you buy from, who is waiting for approval, and who is risky", "suppliers")
    day = ui.as_of(); s = M.supplier_scores(t, day)
    ok = s.status.fillna("Approved").str.lower().isin(["approved", "active"])
    took = (s.approved_on - s.applied_on).dt.days
    ui.kpis(("Suppliers", f"{len(s)}"), ("Waiting for approval", f"{(~ok).sum()}"), ("Usual days to approve", "–" if took.isna().all() else f"{took.median():.0f}"),
            ("High risk", f"{(s.risk == 'High').sum()}"), ("GSTIN problems", f"{(~s.gst_ok).sum()}"))
    a, b = st.columns([3, 2])
    with a:
        st.subheader("Riskiest suppliers")
        ui.bars(s.head(8), "name", "score", "num")
    with b:
        st.subheader("How the score works")
        st.caption("0 to 100. Higher is riskier. Based on the last 12 months.")
        for n, d in M.RISK_RULES:
            st.markdown(f"**{n}**: {d}")
        st.caption("From 50 is High, from 25 is Medium.")
    st.subheader("All suppliers")
    x, y = st.columns([2, 1])
    q = x.text_input("Find a supplier", placeholder="Name, city or category")
    lv = y.multiselect("Risk", ["High", "Medium", "Low"])
    v = s[s.risk.isin(lv)] if lv else s
    if q:
        v = v[v[["name", "city", "category", "supplier_id"]].fillna("").agg(" ".join, axis=1).str.contains(q, case=False, regex=False)]
    ui.table(v, dict(name="Supplier", category="Category", status="Status", risk="Risk", score="Score", reason="Why", spend="Spend, 12 months", late="Late deliveries", mismatch="Invoice mismatches", city="City"),
             money=["spend"], pct=["late", "mismatch"], num=["score"])


def purchase_to_pay():
    t = ui.page("Purchase to pay", "Follow each order from delivery to invoice to payment", "orders", "invoices")
    lo, hi = ui.period("p2p"); day = hi
    o = M.deliveries(t, day); o = o[o.po_date >= lo]
    i = M.match_invoices(t); i = i[i.invoice_date.between(lo, hi)]
    if o.empty and i.empty:
        st.info("No orders or invoices in this period."); return
    un = i[i.paid_date.isna()]; late = un[un.due_date < day]
    pay = (i.paid_date - i.invoice_date).dt.days
    bad = i[i.result != "Matched"]
    ui.kpis(("Invoice lines that match", M.pct((i.result == "Matched").mean() if len(i) else None)), ("Money at risk", M.money(bad.at_risk.sum())),
            ("Overdue to suppliers", M.money(late.amount.sum())), ("Usual days to pay", "–" if pay.isna().all() else f"{pay.median():.0f}"),
            ("Orders past due date", f"{int(o.overdue.sum())}"))
    a, b = st.columns(2)
    with a:
        st.subheader("Ordered and billed each month")
        m = pd.DataFrame({"Ordered": o.groupby(M.month(o.po_date)).value.sum(), "Billed": i.groupby(M.month(i.invoice_date)).amount.sum()}).fillna(0).rename_axis("month").reset_index()
        m = ui.whole_months(m, lo, "month")
        ui.lines(m, {"Ordered": "Ordered", "Billed": "Billed"})
    with b:
        st.subheader("Why invoices don't match")
        if len(bad):
            ui.bars(bad.groupby("result", as_index=False).agg(n=("amount", "size")), "result", "n", "num")
        else:
            st.success("Every invoice matches.")
    st.subheader("Invoices to check")
    st.caption("A difference of up to 2% is allowed. 'At risk' is the extra amount billed, or the whole line when there is no order, no receipt or a possible duplicate.")
    names = t["suppliers"].set_index("supplier_id")["name"] if "suppliers" in t else pd.Series(dtype=object)
    bad = bad.assign(supplier=bad.supplier_id.map(names).fillna(bad.supplier_id), paid=bad.paid_date.notna().map({True: "Paid", False: "Not paid"}))
    pick = st.multiselect("Show only", sorted(bad.result.unique()))
    if pick:
        bad = bad[bad.result.isin(pick)]
    ui.table(bad.sort_values("at_risk", ascending=False), dict(invoice_no="Invoice", supplier="Supplier", item="Item", result="Problem", at_risk="At risk", paid="Paid?", po_no="Order", unit_price="Price billed",
             po_price="Price agreed", qty_billed="Qty billed", received="Qty received", invoice_date="Invoice date"), money=["at_risk", "unit_price", "po_price"], num=["qty_billed", "received"])
    od = o[o.overdue]
    if len(od):
        st.subheader("Orders past their due date")
        ui.table(od.assign(days=(day - od.due_date).dt.days).sort_values("days", ascending=False), dict(po_no="Order", supplier="Supplier", item="Item", due_date="Due", days="Days overdue", value="Value"), money=["value"])


def contracts():
    t = ui.page("Contracts", "What is ending, what is nearly used up, and what is bought without a contract", "contracts")
    day = ui.as_of(); k = M.contracts(t, day); live = k[k.state.isin(["Active", "Ends in 30 days", "Ends in 90 days"])]
    lo, hi = ui.period("con")
    cov = M.contract_cover(t, lo, hi) if "orders" in t else None
    out = cov[~cov.covered] if cov is not None else None
    ui.kpis(("Live contracts", f"{len(live)}"), ("Live contract value", M.money(live.value.sum())), ("End within 90 days", f"{k.days_left.between(0, 90).sum()}"),
            ("Bought outside contract", "–" if cov is None else M.pct(M.ratio(out.value.sum(), cov.value.sum()))), ("Amount outside", "–" if cov is None else M.money(out.value.sum())))
    st.subheader("All contracts")
    ui.table(k, dict(contract_id="Contract", supplier="Supplier", title="Title", state="Status", end_date="Ends", days_left="Days left", value="Value", used="Used", used_pct="Used %", auto_renew="Renews by itself"), money=["value", "used"], pct=["used_pct"])
    if cov is not None and len(out):
        st.subheader("Suppliers used without a live contract")
        ui.bars(out.groupby("supplier", as_index=False).value.sum(), "supplier", "value")


def spend():
    t = ui.page("Spend", "Where the money goes and where you could pay less. All amounts are before GST.", "orders")
    lo, hi = ui.period("spend")
    o = M.order_values(t, lo, hi)
    cats = st.multiselect("Category", sorted(o.category.unique()))
    if cats:
        o = o[o.category.isin(cats)]
    if o.empty:
        st.info("No orders in this period."); return
    g = M.price_gaps(o); sp = o.groupby("supplier", as_index=False).value.sum().sort_values("value", ascending=False); tot = o.value.sum()
    ui.kpis(("Total spend", M.money(tot)), ("Orders", f"{o.po_no.nunique():,}"), ("Suppliers used", f"{len(sp)}"), ("Top 3 suppliers", M.pct(sp.value.head(3).sum() / tot)), ("Possible saving, at most", M.money(g.saving.sum())))
    m = o.groupby(M.month(o.po_date)).value.sum().rename_axis("month").reset_index(); m = ui.whole_months(m, lo, "month")
    if len(m) > 1:
        st.subheader("Spend each month"); ui.columns(m, "month", "value")
    a, b = st.columns(2)
    with a:
        st.subheader("By category"); ui.bars(o.groupby("category", as_index=False).value.sum(), "category", "value")
    with b:
        st.subheader("Top suppliers"); ui.bars(sp, "supplier", "value")
    st.subheader("Same item, different prices")
    st.caption("What you would have saved if every unit was bought at the cheapest supplier's average price. Quality, transport and quantity may explain part of the gap.")
    if len(g):
        ui.table(g, dict(item="Item", suppliers="Suppliers", cheapest="Cheapest supplier", lowest="Lowest price", highest="Highest price", spend="Spend", saving="Possible saving"), money=["lowest", "highest", "spend", "saving"])
    else:
        st.info("No item was bought from more than one supplier in this period.")
