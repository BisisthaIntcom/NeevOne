"""Ten analytics dashboards, the non-SAP version of the SAC page."""
import altair as alt
import pandas as pd
import streamlit as st

from core import metrics as M
from core import ui


def budget():
    t = ui.page("Budget and actuals", "Are revenue, costs and profit on plan?", "finance")
    f = ui.finance_period(t["finance"], "bud")
    g = f.groupby("type")[["budget", "actual"]].sum().reindex(["Revenue", "Cost"]).fillna(0); p = g.loc["Revenue"] - g.loc["Cost"]
    d = lambda r: M.pct(M.ratio(r.actual, r.budget) - 1, True) + " vs budget"
    ui.kpis(("Revenue", M.money(g.actual.Revenue), d(g.loc["Revenue"])), ("Costs", M.money(g.actual.Cost), d(g.loc["Cost"]), "inverse"),
            ("Operating profit", M.money(p.actual), M.money(p.actual - p.budget, True) + " vs budget"), ("Profit margin", M.pct(M.ratio(p.actual, g.actual.Revenue)), f"Budget {M.pct(M.ratio(p.budget, g.budget.Revenue))}", "off"))
    a, b = st.columns(2)
    for col, k in ((a, "Revenue"), (b, "Cost")):
        with col:
            st.subheader("Revenue by month" if k == "Revenue" else "Costs by month")
            m = f[f.type == k].groupby("month", as_index=False)[["budget", "actual"]].sum()
            ui.lines(m, {"actual": "Actual", "budget": "Budget"}, dashed=["Budget"], colors=[ui.COLORS[0], ui.GREY])
    st.subheader("Difference from budget by cost centre")
    c = f[f.type == "Cost"].groupby("cost_centre", as_index=False)[["budget", "actual", "variance"]].sum()
    if len(c):
        c["good"] = c.variance <= 0; ui.variance(c.sort_values("variance", ascending=False), "cost_centre", "variance", "good")
    x = f.groupby(["cost_centre", "account", "type"], as_index=False)[["budget", "actual", "variance"]].sum(); x["p"] = x.variance / x.budget.where(x.budget != 0)
    ui.table(x, dict(cost_centre="Cost centre", account="Account", type="Type", budget="Budget", actual="Actual", variance="Difference", p="Difference %"), money=["budget", "actual", "variance"], pct=["p"])


def costs():
    t = ui.page("Cost planning", "Which costs are growing, and where you are over budget", "finance")
    f = ui.finance_period(t["finance"], "cost"); f = f[f.type == "Cost"]
    if f.empty:
        st.info("No cost rows for this choice."); return
    g = f.groupby("account", as_index=False)[["budget", "actual", "variance"]].sum(); n = f.month.nunique()
    left = t["finance"]; yr = M.fy_start(f.month.min()); ent = st.session_state.get("coste", "All")
    left = left[(left.type == "Cost") & (left.month > f.month.max()) & (left.month < yr + pd.DateOffset(months=12))]
    if ent != "All": left = left[left.entity == ent]
    ui.kpis(("Total cost", M.money(f.actual.sum()), M.money(f.variance.sum(), True) + " vs budget", "inverse"), ("Average each month", M.money(f.actual.sum() / n)), ("Accounts over budget", f"{(g.variance > 0).sum()} of {len(g)}"),
            ("Likely full-year cost", M.money(f.actual.sum() + left.budget.sum())))
    st.caption("Likely full-year cost is the actual cost so far plus the budget for the months left.")
    a, b = st.columns(2)
    with a:
        st.subheader("Cost by account"); ui.bars(g, "account", "actual")
    with b:
        st.subheader("Over or under budget"); g["good"] = g.variance <= 0; ui.variance(g.sort_values("variance", ascending=False), "account", "variance", "good")
    st.subheader("One account by month")
    pick = st.selectbox("Account", g.sort_values("actual", ascending=False).account)
    ui.lines(f[f.account == pick].groupby("month", as_index=False)[["budget", "actual"]].sum(), {"actual": "Actual", "budget": "Budget"}, dashed=["Budget"], colors=[ui.COLORS[0], ui.GREY])


def _sales(t, key):
    lo, hi = ui.period(key); s = t["sales"]; now = s[s.sale_date.between(lo, hi)]
    if now.empty:
        st.info("No sales in this period."); st.stop()
    return now, lo, hi


def sales():
    t = ui.page("Sales", "Revenue by customer, product and region. All amounts are before GST.", "sales")
    s, lo, hi = _sales(t, "sal"); full = t["sales"]
    old = full[full.sale_date.between(lo - pd.DateOffset(years=1), hi - pd.DateOffset(years=1))]
    has = full.sale_date.min() <= lo - pd.DateOffset(years=1) + pd.Timedelta(days=5)
    rev = s.revenue.sum(); c = s.groupby("customer").revenue.sum().sort_values(ascending=False)
    ui.kpis(("Revenue", M.money(rev), M.pct(rev / old.revenue.sum() - 1, True) + " vs last year" if has and old.revenue.sum() > 0 else None), ("Invoices", f"{s.sale_no.nunique():,}"),
            ("Average invoice", M.money(rev / s.sale_no.nunique())), ("Customers", f"{len(c)}"), ("Biggest customer", M.pct(c.iloc[0] / rev)))
    m = s.groupby(M.month(s.sale_date)).revenue.sum().rename_axis("month").reset_index(); m = ui.whole_months(m, lo, "month")
    if len(m) > 1:
        st.subheader("Revenue each month"); ui.columns(m, "month", "revenue")
        if m.month.max() > M.last_full_month(ui.as_of()): st.caption("The last month is not finished yet.")
    a, b = st.columns(2)
    with a:
        st.subheader("Top customers"); ui.bars(c.reset_index(), "customer", "revenue")
    with b:
        st.subheader("Products"); ui.bars(s.groupby("product", as_index=False).revenue.sum(), "product", "revenue")
        for col, lab in (("region", "Regions"), ("segment", "Customer segments")):
            if s[col].notna().any():
                st.subheader(lab); ui.bars(s.groupby(col, as_index=False).revenue.sum(), col, "revenue")


def profit():
    t = ui.page("Profitability", "Which products and customers really make money", "sales")
    s, _, _ = _sales(t, "prof"); s = s[s.cost.notna()]
    if s.empty:
        st.info("Add a cost column to your sales data to see margins."); return
    lab = {"product": "Product", "customer": "Customer", "segment": "Customer segment", "region": "Region"}; lab = {k: v for k, v in lab.items() if s[k].notna().any()}
    by = st.segmented_control("Group by", list(lab), format_func=lab.get, default="product") or "product"
    g = s.groupby(by, as_index=False)[["revenue", "cost"]].sum(); g["profit"] = g.revenue - g.cost; g["margin"] = g.profit / g.revenue.where(g.revenue != 0)
    if g.margin.isna().all():
        st.info("Revenue is zero in this period, so there is no margin to show."); return
    tot = g.profit.sum(); best, low = g.loc[g.margin.idxmax()], g.loc[g.margin.idxmin()]
    ui.kpis(("Gross profit", M.money(tot)), ("Gross margin", M.pct(M.ratio(tot, g.revenue.sum()))), (f"Best margin: {best[by]}", M.pct(best.margin)), (f"Lowest margin: {low[by]}", M.pct(low.margin)))
    a, b = st.columns(2)
    with a:
        st.subheader("Gross profit"); ui.bars(g, by, "profit")
    with b:
        st.subheader("Gross margin"); ui.bars(g, by, "margin", "pct")
    st.subheader("What if you change the price?")
    st.caption("A simple estimate. It assumes your costs per unit stay the same.")
    x, y = st.columns(2)
    dp = x.slider("Price change", -20, 20, 0, 1, format="%d%%"); dq = y.slider("Quantity sold change", -30, 30, 0, 1, format="%d%%")
    r = g.revenue.sum() * (1 + dp / 100) * (1 + dq / 100); c = g.cost.sum() * (1 + dq / 100)
    ui.kpis(("New revenue", M.money(r)), ("New gross profit", M.money(r - c), M.money(r - c - tot, True) if dp or dq else None), ("New margin", M.pct(M.ratio(r - c, r))))
    ui.table(g.sort_values("profit", ascending=False), {by: lab[by], "revenue": "Revenue", "cost": "Cost", "profit": "Gross profit", "margin": "Margin"}, money=["revenue", "cost", "profit"], pct=["margin"])


def supplier_performance():
    t = ui.page("Supplier performance", "Delivery and invoice quality for each supplier", "orders", "receipts")
    lo, hi = ui.period("perf"); d = M.deliveries(t, hi); d = d[d.po_date >= lo]
    r = d[d.days_late.notna()]
    if r.empty:
        st.info("No deliveries in this period."); return
    full = r.received >= r.qty * (1 - M.TOL)
    ui.kpis(("On-time delivery", M.pct((r.days_late <= 0).mean())), ("Full quantity delivered", M.pct(full.mean())), ("Average delay when late", f"{r[r.days_late > 0].days_late.mean():.0f} days" if (r.days_late > 0).any() else "–"), ("Orders past due date", f"{int(d.overdue.sum())}"))
    g = r.assign(on=r.days_late <= 0, full=full).groupby("supplier", as_index=False).agg(orders=("po_no", "nunique"), on=("on", "mean"), full=("full", "mean"), value=("value", "sum"))
    if "invoices" in t:
        i = M.match_invoices(t); i = i[i.invoice_date.between(lo, hi)].merge(d[["supplier_id", "supplier"]].drop_duplicates(), on="supplier_id")
        g = g.merge(i.assign(ok=i.result == "Matched").groupby("supplier", as_index=False).agg(match=("ok", "mean")), on="supplier", how="left")
    else:
        g["match"] = None
    a, b = st.columns(2)
    with a:
        st.subheader("On-time delivery by supplier"); ui.bars(g, "supplier", "on", "pct", limit=15)
    with b:
        st.subheader("On-time delivery by month")
        m = r.assign(on=(r.days_late <= 0).astype(float)).groupby(M.month(r.po_date)).on.mean().rename_axis("month").reset_index(); m = ui.whole_months(m, lo, "month")
        ui.lines(m, {"on": "On time"}, "pct")
        st.caption("By the month the order was placed.")
    ui.table(g.sort_values("on"), dict(supplier="Supplier", orders="Orders", value="Value", on="On time", full="Full quantity", match="Invoices that match"), money=["value"], pct=["on", "full"] + (["match"] if g["match"].notna().any() else []))


def stock():
    t = ui.page("Stock and demand", "How long stock will last, and how good the demand forecast is", "stock")
    s = M.stock_view(t); raw = t["stock"]; last = raw.month.max()
    ui.kpis((f"Stock value, {last:%b %Y}", M.money(s.stock_value.sum())), ("Demand supplied", M.pct(M.ratio(raw[raw.month > last - pd.DateOffset(months=12)].fulfilled.sum(), raw[raw.month > last - pd.DateOffset(months=12)].demand.sum())) if raw.fulfilled.notna().any() else "–"),
            ("Forecast accuracy", M.pct(s.accuracy.mean())), ("Running low", f"{(s.months_cover < .5).sum()}"), ("Too much stock", f"{(s.months_cover > 2.5).sum()}"))
    a, b = st.columns(2)
    with a:
        st.subheader("Months of stock left")
        d = s.dropna(subset=["months_cover"]).sort_values("months_cover").copy(); d["Status"] = pd.cut(d.months_cover, [-1e9, .5, 2.5, 1e9], labels=["Running low", "Healthy", "Too much"]).astype(str); d["_t"] = d.months_cover.map("{:.1f}".format)
        x = alt.X("months_cover:Q", axis=None, scale=alt.Scale(domain=[0, max(1, d.months_cover.max()) * 1.15])); y = alt.Y("item:N", sort=None, title=None, axis=alt.Axis(ticks=False, domain=False))
        ui.show(alt.Chart(d).mark_bar(size=18, cornerRadiusEnd=4).encode(x=x, y=y, color=alt.Color("Status:N", scale=alt.Scale(domain=["Running low", "Healthy", "Too much"], range=[ui.BAD, ui.COLORS[0], "#fbb315"])), tooltip=["item", "_t", "Status"])
                + alt.Chart(d).mark_text(align="left", dx=6, color="#191919").encode(x=x, y=y, text="_t:N"), 32 * len(d) + 50)
    with b:
        pick = st.selectbox("Item", sorted(raw.item.unique()))
        ui.lines(raw[raw.item == pick], {"demand": "Actual demand", "forecast": "Forecast"} if raw.forecast.notna().any() else {"demand": "Actual demand"}, "num", dashed=["Forecast"], colors=[ui.COLORS[0], ui.GREY] if raw.forecast.notna().any() else None)
    ui.table(s.sort_values("months_cover"), dict(item="Item", closing_qty="Closing stock", months_cover="Months left", stock_value="Stock value", fill="Demand supplied", accuracy="Forecast accuracy"), money=["stock_value"], pct=["fill", "accuracy"], num=["closing_qty"], one=["months_cover"])


def group():
    t = ui.page("Group results", "Results for each company or branch, with sales between them removed", "finance")
    f = ui.finance_period(t["finance"], "grp")
    e = f.assign(entity=f.entity.fillna("Not set")).pivot_table(index="entity", columns="type", values="actual", aggfunc="sum", fill_value=0).reindex(columns=["Revenue", "Cost"], fill_value=0)
    e["profit"] = e.Revenue - e.Cost
    ic = t.get("intercompany"); x = ic[ic.month.between(f.month.min(), f.month.max())].copy() if ic is not None else pd.DataFrame(columns=["seller_amount", "buyer_amount", "seller", "buyer", "month"])
    pick = st.session_state.get("grpe", "All")
    if pick != "All": x = x.iloc[0:0]
    x["gap"] = (x.seller_amount - x.buyer_amount).astype(float); rem = x.seller_amount.sum()
    ui.kpis(("Revenue of all companies", M.money(e.Revenue.sum())), ("Sales between companies", M.money(rem)), ("Group profit", M.money(e.profit.sum())), ("Entries that do not agree", f"{(x.gap.abs() > 1).sum()}"))
    own = st.toggle("My revenue figures already include sales between group companies", value=False, help="Turn this on if each company's revenue in your upload includes what it sold to sister companies.")
    st.markdown(f"**Group revenue: {M.money(e.Revenue.sum() - (rem if own else 0))}**")
    if own:
        st.caption("Sales between companies are taken out of both revenue and costs, so profit does not change. Profit still held in unsold stock between companies is not removed.")
    a, b = st.columns(2)
    with a:
        st.subheader("Revenue"); ui.bars(e.reset_index(), "entity", "Revenue")
    with b:
        st.subheader("Operating profit"); ui.bars(e.reset_index(), "entity", "profit")
    if len(x):
        st.subheader("Sales between companies")
        ui.table(x.groupby(["seller", "buyer"], as_index=False)[["seller_amount", "buyer_amount", "gap"]].sum(), dict(seller="Seller", buyer="Buyer", seller_amount="Seller's books", buyer_amount="Buyer's books", gap="Difference"), money=["seller_amount", "buyer_amount", "gap"])
        bad = x[x.gap.abs() > 1]
        if len(bad):
            st.subheader("Entries to reconcile")
            ui.table(bad.sort_values("month"), dict(month="Month", seller="Seller", buyer="Buyer", seller_amount="Seller's books", buyer_amount="Buyer's books", gap="Difference"), money=["seller_amount", "buyer_amount", "gap"])


def workforce():
    t = ui.page("Workforce", "Headcount, payroll and people leaving", "people")
    p = t["people"]; last = p.month.max(); q = p[p.month == last]; y = p[p.month > last - pd.DateOffset(months=12)]
    avg = y.groupby("month").headcount.sum().mean(); n = y.month.nunique()
    left = M.ratio(y.leavers.sum() * 12 / n, avg) if y.leavers.notna().any() else None
    ui.kpis((f"Headcount, {last:%b %Y}", f"{q.headcount.sum():,.0f}"), ("Open positions", f"{(q.planned - q.headcount).clip(lower=0).sum():,.0f}"), ("Payroll this month", M.money(q.payroll.sum())), ("Cost per person", M.money(M.ratio(q.payroll.sum(), q.headcount.sum()))), ("Yearly leaving rate", M.pct(left)))
    a, b = st.columns(2)
    with a:
        st.subheader("Headcount"); ui.lines(p.groupby("month", as_index=False)[["headcount", "planned"]].sum(), {"headcount": "Actual", "planned": "Planned"}, "num", dashed=["Planned"], colors=[ui.COLORS[0], ui.GREY])
        st.caption("The scale starts at zero, so small changes look flat.")
    with b:
        st.subheader("Payroll each month"); ui.lines(p.groupby("month", as_index=False)[["payroll"]].sum(), {"payroll": "Payroll"})
    g = q.merge(y.groupby("department", as_index=False).leavers.sum(min_count=1).rename(columns={"leavers": "gone"}), on="department"); g["open"] = (g.planned - g.headcount).clip(lower=0); g["each"] = g.payroll / g.headcount.where(g.headcount != 0)
    ui.table(g.sort_values("headcount", ascending=False), dict(department="Department", headcount="Headcount", planned="Planned", open="Open positions", payroll="Payroll", each="Cost per person", gone="Left in 12 months"), money=["payroll", "each"], num=["headcount", "planned", "open", "gone"])


def alerts():
    t = ui.page("KPIs and alerts", "The main numbers and what needs action today")
    if not any(len(d) for d in t.values()):
        ui.page("", "", "orders")
    day = ui.as_of(); end = M.last_full_month(day); prev = end - pd.DateOffset(months=1); k = []
    ch = lambda a, b: M.pct(a / b - 1, True) + f" vs {prev:%b}" if b else None
    if "sales" in t:
        s = t["sales"].groupby(M.month(t["sales"].sale_date))[["revenue", "cost"]].sum(min_count=1); a, b = s.revenue.get(end, 0), s.revenue.get(prev, 0)
        k.append((f"Revenue, {end:%b %Y}", M.money(a), ch(a, b)))
        if end in s.index and pd.notna(s.cost[end]): k.append((f"Gross margin, {end:%b %Y}", M.pct(M.ratio(a - s.cost[end], a))))
    if "orders" in t:
        o = M.order_values(t); o = o.groupby(M.month(o.po_date)).value.sum(); k.append((f"Spend, {end:%b %Y}", M.money(o.get(end, 0)), ch(o.get(end, 0), o.get(prev, 0)), "off"))
    if {"invoices", "orders"} <= set(t):
        i = M.match_invoices(t); k.append(("Unpaid to suppliers", M.money(i[i.paid_date.isna()].amount.sum())))
    if {"items", "moves"} <= set(t): k.append(("Items to reorder", f"{(M.inventory(t, day).state != 'Enough').sum()}"))
    if k: ui.kpis(*k[:5])
    a = M.alerts(t, day); st.subheader(f"{len(a)} things to look at")
    if a.empty:
        st.success("Nothing needs attention in the data you loaded."); return
    icon = {"High": "🔴 High", "Medium": "🟠 Medium", "Low": "🟡 Low"}
    pick = st.multiselect("Area", sorted(a.Area.unique()))
    a = a[a.Area.isin(pick)] if pick else a
    st.dataframe(a.assign(Level=a.Level.map(icon)).rename(columns={"Next": "Next step"}), width="stretch", hide_index=True)


def predict():
    t = ui.page("Forecast", "Likely revenue for the coming months, from your past sales", "sales")
    h = st.slider("Months ahead", 3, 12, 6); y = M.monthly_sales(t, ui.as_of()); r = M.forecast(y, h)
    if r is None:
        st.info("A forecast needs at least 6 complete months of sales."); return
    p, err = r; same = y.reindex(p.index - pd.DateOffset(years=1)).sum() if len(y) >= 12 and h <= 12 else None
    ui.kpis((f"Next {h} months", M.money(p.forecast.sum()), M.pct(p.forecast.sum() / same - 1, True) + " vs last year" if same else None), ("Average each month", M.money(p.forecast.mean())), ("Average error in a test", M.pct(err)))
    st.caption("The test hides the last 3 months, forecasts them, and compares with what really happened.")
    hist = y.rename_axis("month").reset_index(name="v").assign(s="Actual"); f = p.rename_axis("month").reset_index()
    fut = pd.concat([hist.tail(1), f.rename(columns={"forecast": "v"})[["month", "v"]]]).assign(s="Forecast"); d = pd.concat([hist, fut]); d["_t"] = d.v.map(M.money)
    x = alt.X("month:T", title=None, axis=alt.Axis(format="%b %y", grid=False)); ax = alt.Y("v:Q", axis=ui._axis("money"))
    band = alt.Chart(f).mark_area(opacity=.18, color=ui.COLORS[1]).encode(x=x, y=alt.Y("low:Q", axis=ui._axis("money")), y2="high:Q")
    col = alt.Color("s:N", scale=alt.Scale(domain=["Actual", "Forecast"], range=ui.COLORS[:2]))
    ln = alt.Chart(d).mark_line(strokeWidth=2.2).encode(x=x, y=ax, color=col)
    ui.show(band + ln + alt.Chart(d).mark_point(size=90, opacity=0, filled=True).encode(x=x, y=ax, tooltip=[alt.Tooltip("month:T", format="%b %Y"), alt.Tooltip("_t:N", title="Revenue"), alt.Tooltip("s:N", title=" ")]), 340)
    st.caption("The shaded area is the likely range, about 8 times in 10 if things carry on as before." + (" With less than 24 months of sales, yearly ups and downs are not included." if len(y) < 24 else ""))
    ui.table(f, dict(month="Month", forecast="Forecast", low="Low", high="High"), money=["forecast", "low", "high"])
