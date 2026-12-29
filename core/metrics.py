"""All the numbers on the dashboards. Plain functions on tables, so they can be tested without the app."""
import re

import numpy as np
import pandas as pd

TOL = 0.02  # price or quantity may differ by 2% before it counts as a mismatch
GSTIN = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][A-Z0-9]Z[A-Z0-9]$")


def money(x, sign=False) -> str:
    """Rupees with Indian grouping: 12,34,567, then lakh (L) and crore (Cr)."""
    if x is None or pd.isna(x):
        return "–"
    s, a = ("-" if x < 0 else "+" if sign and x > 0 else ""), abs(float(x))
    if a >= 1e7:
        return f"{s}₹{a/1e7:,.2f} Cr"
    if a >= 1e5:
        return f"{s}₹{a/1e5:,.2f} L"
    t = f"{a:.0f}"
    if len(t) > 3:
        t = re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", t[:-3]) + "," + t[-3:]
    return f"{s}₹{t}"


def pct(x, sign=False, digits=1) -> str:
    return "–" if x is None or pd.isna(x) else f"{x*100:{'+' if sign else ''}.{digits}f}%"


def ratio(a, b):
    return float(a) / float(b) if b and not pd.isna(b) else np.nan


def month(s: pd.Series) -> pd.Series:
    return s.dt.to_period("M").dt.to_timestamp()


def fy_start(day) -> pd.Timestamp:
    day = pd.Timestamp(day)
    return pd.Timestamp(year=day.year - (day.month < 4), month=4, day=1)


def fy_label(day) -> str:
    y = fy_start(day).year
    return f"{y}-{(y+1) % 100:02d}"


# ── Purchasing ─────────────────────────────────────────────────────────
def order_values(t, lo=None, hi=None):
    o = t["orders"].copy()
    o["value"] = o.qty * o.unit_price
    s = t.get("suppliers")
    if s is not None:
        o = o.merge(s[["supplier_id", "name", "category"]].rename(columns={"category": "sup_cat"}), on="supplier_id", how="left")
    else:
        o["name"], o["sup_cat"] = o.supplier_id, None
    o["supplier"] = o["name"].fillna(o.supplier_id)
    o["category"] = o.category.fillna(o.sup_cat).fillna("Not set")
    if lo is not None:
        o = o[o.po_date >= pd.Timestamp(lo)]
    if hi is not None:
        o = o[o.po_date <= pd.Timestamp(hi)]
    return o.drop(columns=["name", "sup_cat"])


def match_invoices(t, tol=TOL) -> pd.DataFrame:
    """Compare every invoice line with its order (price) and receipts (quantity)."""
    i = t["invoices"].copy().reset_index(drop=True)
    i["row"] = i.index  # position in the invoices table, used when marking lines as paid
    o = t["orders"].groupby(["po_no", "item"], as_index=False).agg(po_price=("unit_price", "last"), po_qty=("qty", "sum"))
    i = i.merge(o, on=["po_no", "item"], how="left")
    if "receipts" in t:
        g = t["receipts"].groupby(["po_no", "item"], as_index=False).agg(received=("qty_received", "sum"))
        i = i.merge(g, on=["po_no", "item"], how="left")
    else:
        i["received"] = np.nan
    i["amount"] = i.qty_billed * i.unit_price
    i = i.sort_values(["invoice_date", "invoice_no"], kind="stable").reset_index(drop=True)
    dup = i.duplicated(["supplier_id", "invoice_no", "item", "qty_billed", "unit_price"], keep="first")
    # part deliveries: an order can be billed in several invoices, so compare the running total
    run = i.qty_billed.where(~dup, 0).groupby([i.po_no.fillna("-"), i.item]).cumsum()
    extra = (run - i.received.fillna(0)).clip(lower=0)
    extra = pd.concat([extra, i.qty_billed], axis=1).min(axis=1)
    over_qty = i.received.notna() & (run > i.received * (1 + tol))
    over_price = i.po_price.notna() & (i.unit_price > i.po_price * (1 + tol))
    i["result"] = np.select(
        [dup, i.po_price.isna(), i.received.isna(), over_price & over_qty, over_price, over_qty],
        ["Possible duplicate", "No matching order", "Nothing received", "Price and quantity differ", "Price too high", "Billed more than received"],
        "Matched")
    price_gap = ((i.unit_price - i.po_price) * i.qty_billed).where(over_price, 0)
    qty_gap = (extra * i.po_price).where(over_qty, 0)
    i["at_risk"] = np.select([i.result == "Matched", i.result.isin(["Possible duplicate", "No matching order", "Nothing received"])],
                             [0.0, i.amount], (price_gap + qty_gap).fillna(0))
    return i


def deliveries(t, as_of) -> pd.DataFrame:
    """One row per order line with its first full or part delivery and days late."""
    o = order_values(t, hi=as_of)
    if "receipts" in t:
        g = t["receipts"]
        g = g[g.receipt_date <= pd.Timestamp(as_of)].groupby(["po_no", "item"], as_index=False).agg(
            received_on=("receipt_date", "max"), received=("qty_received", "sum"))
        o = o.merge(g, on=["po_no", "item"], how="left")
    else:
        o["received_on"], o["received"] = pd.NaT, np.nan
    o["days_late"] = (o.received_on - o.due_date).dt.days
    o["overdue"] = o.received_on.isna() & (o.due_date < pd.Timestamp(as_of))
    return o


RISK_RULES = [("Late deliveries", "up to 35 points, full marks at 50% late"),
              ("Invoice mismatches", "up to 20 points, full marks at 25% of invoices"),
              ("GSTIN missing or not valid", "15 points"), ("Not approved", "15 points"),
              ("More than 40% of its category's spend", "15 points")]


def supplier_scores(t, as_of) -> pd.DataFrame:
    """Score 0 to 100, higher is riskier. The rules are shown on the page."""
    s = t["suppliers"].copy()
    lo = pd.Timestamp(as_of) - pd.DateOffset(months=12)
    if "orders" in t:
        dv = deliveries(t, as_of); dv = dv[dv.po_date >= lo]
        seen = dv[dv.received_on.notna() | dv.overdue]
        a = seen.assign(late=(seen.days_late > 0) | seen.overdue).groupby("supplier_id").agg(late=("late", "mean"))
        b = dv.groupby("supplier_id").agg(spend=("value", "sum"), orders=("po_no", "nunique"))
        cat = dv.groupby("category").value.sum()
        shares = (dv.groupby(["supplier_id", "category"]).value.sum() / cat).groupby("supplier_id").max().rename("share")
        s = s.merge(a, on="supplier_id", how="left").merge(b, on="supplier_id", how="left").merge(shares, on="supplier_id", how="left")
    else:
        s[["late", "spend", "orders", "share"]] = np.nan
    if {"orders", "invoices"} <= set(t):
        m = match_invoices(t); m = m[m.invoice_date >= lo]
        s = s.merge(m.assign(bad=m.result != "Matched").groupby("supplier_id").bad.mean().rename("mismatch"), on="supplier_id", how="left")
    else:
        s["mismatch"] = np.nan
    s["gst_ok"] = s.gstin.fillna("").astype(str).str.upper().str.strip().map(lambda x: bool(GSTIN.match(x)))
    ok = s.status.fillna("Approved").str.lower().isin(["approved", "active"])
    s["score"] = ((s.late.fillna(0) / .5).clip(upper=1) * 35 + (s.mismatch.fillna(0) / .25).clip(upper=1) * 20
                  + (~s.gst_ok) * 15 + (~ok) * 15 + (s.share.fillna(0) > .4) * 15).round()
    s["risk"] = np.select([s.score >= 50, s.score >= 25], ["High", "Medium"], "Low")

    def why(r):
        w = []
        if r.late > .2: w.append(f"{r.late:.0%} of deliveries late")
        if r.mismatch > .1: w.append(f"{r.mismatch:.0%} of invoices do not match")
        if not r.gst_ok: w.append("GSTIN missing or not valid")
        if str(r.status or "Approved").lower() not in ("approved", "active"): w.append(str(r.status))
        if r.share > .4: w.append(f"{r.share:.0%} of category spend")
        return ", ".join(w) or "No concerns"
    s["reason"] = s.apply(why, axis=1)
    s[["spend", "orders"]] = s[["spend", "orders"]].fillna(0)
    return s.sort_values(["score", "spend"], ascending=False).reset_index(drop=True)


def contracts(t, as_of) -> pd.DataFrame:
    k, day = t["contracts"].copy(), pd.Timestamp(as_of)
    k["days_left"] = (k.end_date - day).dt.days
    k["state"] = np.select([k.start_date > day, k.days_left < 0, k.days_left <= 30, k.days_left <= 90],
                           ["Not started", "Expired", "Ends in 30 days", "Ends in 90 days"], "Active")
    if "orders" in t:
        o = order_values(t, hi=as_of)
        k["used"] = [o[(o.supplier_id == r.supplier_id) & o.po_date.between(r.start_date, r.end_date)].value.sum() for r in k.itertuples()]
    else:
        k["used"] = np.nan
    if "suppliers" in t:
        k = k.merge(t["suppliers"][["supplier_id", "name"]], on="supplier_id", how="left")
    k["supplier"] = k["name"].fillna(k.supplier_id) if "name" in k else k.supplier_id
    k["used_pct"] = k.used / k.value.replace(0, np.nan)
    return k.sort_values("days_left").reset_index(drop=True)


def contract_cover(t, lo, hi) -> pd.DataFrame:
    """Order lines marked by whether the supplier had a live contract on the order date."""
    o = order_values(t, lo, hi)
    if "contracts" not in t:
        return o.assign(covered=False)
    by = {k: list(zip(g.start_date, g.end_date)) for k, g in t["contracts"].groupby("supplier_id")}
    o["covered"] = pd.Series([any(a <= d <= b for a, b in by.get(s, [])) for s, d in zip(o.supplier_id, o.po_date)], index=o.index, dtype=bool)
    return o


def price_gaps(o: pd.DataFrame) -> pd.DataFrame:
    """Items bought from two or more suppliers: what was paid above the cheapest supplier's average price."""
    a = o.groupby(["item", "supplier"], as_index=False).agg(qty=("qty", "sum"), value=("value", "sum"))
    a["avg"] = a.value / a.qty
    rows = []
    for item, g in a[a.qty > 0].groupby("item"):
        if len(g) < 2:
            continue
        lo = g.loc[g.avg.idxmin()]
        rows.append(dict(item=item, suppliers=len(g), cheapest=lo.supplier, lowest=lo.avg, highest=g.avg.max(),
                         spend=g.value.sum(), saving=(g.value - g.qty * lo.avg).sum()))
    return pd.DataFrame(rows, columns=["item", "suppliers", "cheapest", "lowest", "highest", "spend", "saving"]).sort_values("saving", ascending=False)


# ── Finance and operations ─────────────────────────────────────────────
def budget_view(f: pd.DataFrame, lo, hi) -> pd.DataFrame:
    """Only months that have actuals, so budget and actual cover the same period."""
    f = f[(f.month >= pd.Timestamp(lo)) & (f.month <= pd.Timestamp(hi)) & f.actual.notna()].copy()
    f["variance"] = f.actual - f.budget
    f["good"] = np.where(f.type == "Revenue", f.variance >= 0, f.variance <= 0)
    return f


def last_full_month(as_of) -> pd.Timestamp:
    return pd.Timestamp(as_of).to_period("M").to_timestamp() - pd.DateOffset(months=1)


def monthly_sales(t, as_of) -> pd.Series:
    """Complete months only, with gaps filled as zero."""
    s = t["sales"]; end = last_full_month(as_of)
    m = s.groupby(month(s.sale_date)).revenue.sum()
    m = m[m.index <= end]
    return m.reindex(pd.date_range(m.index.min(), end, freq="MS"), fill_value=0.0) if len(m) else m


def _fit(y: pd.Series, h: int):
    x = np.arange(len(y)); b, a = np.polyfit(x, y.values, 1)
    trend = a + b * x; season = pd.Series(1.0, index=range(1, 13))
    if len(y) >= 24 and (trend > 0).all():
        season = pd.Series(y.values / trend).groupby(y.index.month.values).mean()
        season = season / season.mean()
    fut = pd.date_range(y.index[-1] + pd.DateOffset(months=1), periods=h, freq="MS")
    fx = np.arange(len(y), len(y) + h)
    fitted = trend * season.reindex(y.index.month).values
    return pd.Series(np.maximum(0, (a + b * fx) * season.reindex(fut.month).values), index=fut), y.values - fitted


def forecast(y: pd.Series, h=6):
    """Straight-line trend, with a yearly pattern once there are 24 months. Checked on the last 3 known months."""
    if len(y) < 6:
        return None
    p, res = _fit(y, h)
    sd = float(np.std(res, ddof=2)) if len(y) > 3 else 0.0
    w = 1.28 * sd * np.sqrt(1 + np.arange(1, h + 1) / len(y))
    err = np.nan
    if len(y) >= 9:
        back, _ = _fit(y.iloc[:-3], 3); real = y.iloc[-3:]
        if (real > 0).all():
            err = float((np.abs(back.values - real.values) / real.values).mean())
    return pd.DataFrame({"forecast": p, "low": np.maximum(0, p - w), "high": p + w}), err


def alerts(t, as_of) -> pd.DataFrame:
    """Things that need someone to act, worked out from whichever tables are loaded."""
    t = {k: d for k, d in t.items() if len(d)}
    out, day = [], pd.Timestamp(as_of)
    add = lambda lvl, area, msg, act: out.append(dict(Level=lvl, Area=area, What=msg, Next=act))
    n_ = lambda n, one: f"{n} {one}" if n == 1 else f"{n} {one}s"
    if "contracts" in t:
        k = contracts(t, as_of)
        for r in k[k.state == "Ends in 30 days"].itertuples():
            add("High" if r.auto_renew != "Yes" else "Medium", "Contracts", f"{r.contract_id} with {r.supplier} ends in {r.days_left} days",
                "Renew or replace it" if r.auto_renew != "Yes" else "It renews by itself; stop it now if you don't want that")
        for r in k[(k.used_pct > 1) & (k.days_left >= 0)].itertuples():
            add("High", "Contracts", f"{r.contract_id} with {r.supplier} is at {r.used_pct:.0%} of its value", "Raise the limit or pause orders")
    if {"invoices", "orders"} <= set(t):
        m = match_invoices(t); u = m[m.paid_date.isna()]
        for res, act in [("Possible duplicate", "Check before paying"), ("Price too high", "Ask for a credit note"), ("Billed more than received", "Pay only for what arrived")]:
            x = u[u.result == res]
            if len(x):
                add("High" if res == "Possible duplicate" else "Medium", "Invoices", f"{n_(len(x), 'unpaid invoice line')}: {res.lower()}, {money(x.at_risk.sum())}", act)
        if "suppliers" in t:
            x = u.merge(t["suppliers"][["supplier_id", "msme"]], on="supplier_id", how="left")
            x = x[(x.msme == "Yes") & (x.due_date < day)]
            if len(x):
                add("High", "Invoices", f"{n_(len(x), 'overdue invoice line')} to micro or small suppliers, {money(x.amount.sum())}", "Pay first; late payment can affect your tax deduction")
    if "orders" in t and "receipts" in t:
        d = deliveries(t, as_of); d = d[d.overdue]
        if len(d):
            add("Medium", "Deliveries", f"Past the due date: {n_(len(d), 'order line')}, {money(d.value.sum())}", "Chase the suppliers")
    if {"items", "moves"} <= set(t):
        for r in inventory(t, as_of).itertuples():
            if r.state != "Enough":
                add("High", "Inventory", f"{r.item}: {'below its reorder level' if r.state == 'Reorder' else r.state.lower()}, {r.qty:,.0f} left", f"Order about {r.reorder_qty:,.0f}" if r.reorder_qty > 0 else "Check and order")
    elif "stock" in t and len(t["stock"]):
        s = stock_view(t)
        for r in s[s.months_cover < .5].itertuples():
            add("High", "Stock", f"{r.item} has {r.months_cover:.1f} months of stock left", "Reorder now")
        for r in s[s.months_cover > 2.5].itertuples():
            add("Low", "Stock", f"{r.item} has {r.months_cover:.1f} months of stock, {money(r.stock_value)}", "Slow down buying")
    if "finance" in t:
        f = budget_view(t["finance"], fy_start(last_full_month(as_of)), last_full_month(as_of)); f = f[f.type == "Cost"]
        g = f.groupby("account")[["budget", "actual"]].sum()
        for a, r in g[(g.actual > g.budget * 1.05)].iterrows():
            add("Medium", "Costs", f"{a} is {pct(r.actual/r.budget-1)} over budget this year, {money(r.actual-r.budget)}", "Review with the cost owner")
    if "intercompany" in t:
        x = t["intercompany"]; x = x[(x.seller_amount - x.buyer_amount).abs() > 1]
        if len(x):
            add("Medium", "Group", f"Group sales that do not agree in both books: {len(x)}, {money((x.seller_amount-x.buyer_amount).abs().sum())}", "Reconcile before closing the books")
    from core import energy
    out += energy.alerts(t, day)
    d = pd.DataFrame(out, columns=["Level", "Area", "What", "Next"])
    return d.sort_values("Level", key=lambda s: s.map({"High": 0, "Medium": 1, "Low": 2}), kind="stable").reset_index(drop=True)


def stock_view(t) -> pd.DataFrame:
    s = t["stock"].sort_values("month"); last = s.groupby("item").tail(1).set_index("item")
    r3 = s.groupby("item").tail(3).groupby("item").demand.mean()
    r12 = s.groupby("item").tail(12)
    g = r12.groupby("item").agg(demand=("demand", "sum"), ful=("fulfilled", lambda x: x.sum(min_count=1)))
    has = r12[r12.forecast.notna() & (r12.demand > 0)]
    acc = 1 - has.assign(e=(has.forecast - has.demand).abs()).groupby("item").e.sum() / has.groupby("item").demand.sum()
    return pd.DataFrame({"closing_qty": last.closing_qty, "stock_value": last.closing_qty * last.unit_cost,
                         "months_cover": last.closing_qty / r3.replace(0, np.nan), "fill": g.ful / g.demand.replace(0, np.nan),
                         "accuracy": acc}).reset_index()


# ── Inventory ──────────────────────────────────────────────────────────
def on_hand(t, by=("item",)) -> pd.DataFrame:
    """Stock now, from every movement ever recorded."""
    m = t["moves"].copy(); m["bin"] = m["bin"].fillna("-")
    return m.groupby(list(by), as_index=False).qty.sum().round(6)


def inventory(t, as_of) -> pd.DataFrame:
    i = t["items"].merge(on_hand(t), on="item", how="outer")
    m = t["moves"]; lo = pd.Timestamp(as_of) - pd.Timedelta(days=60)
    used = -m[(m.kind.fillna("") == "Issue") & (m.move_date > lo)].groupby("item").qty.sum() / 60
    i["qty"] = i.qty.fillna(0); i["daily_use"] = i["item"].map(used)
    i["days_left"] = (i.qty / i.daily_use.replace(0, np.nan)).round()
    i["value"] = i.qty * i.unit_cost
    i["state"] = np.select([i.qty < 0, i.qty == 0, i.reorder_level.notna() & (i.qty < i.reorder_level)], ["Check records", "Out of stock", "Reorder"], "Enough")
    return i.sort_values("days_left").reset_index(drop=True)
