"""The number on each launchpad tile: {page: (value, note, colour)}. A page with no data gets no number."""
import pandas as pd

from core import energy as X
from core import metrics as M


def numbers(t: dict, day) -> dict:
    t = {k: d for k, d in t.items() if len(d)}
    out, m, p = {}, M.money, M.pct; day = pd.Timestamp(day); end = M.last_full_month(day); lo = day - pd.DateOffset(months=12) + pd.Timedelta(days=1)
    has = lambda *k: all(x in t and len(t[x]) for x in k); red = lambda n: "r" if n else "g"
    if has("suppliers"):
        s = M.supplier_scores(t, day); w = int((~s.status.fillna("Approved").str.lower().isin(["approved", "active"])).sum()); h = int((s.risk == "High").sum())
        out["vendors"] = (len(s), f"vendors, {w} waiting for approval", ""); out["suppliers"] = (h, "high-risk suppliers", red(h))
    if has("orders"):
        o = M.order_values(t, lo, day); out["spend"] = (m(o.value.sum()), "in the last 12 months", "")
        if has("receipts"):
            d = M.deliveries(t, day); d = d[(d.po_date >= lo) & d.days_late.notna()]
            if len(d): out["supplier-performance"] = (p((d.days_late <= 0).mean()), "delivered on time", "")
        if has("invoices"):
            i = M.match_invoices(t); u = i[i.paid_date.isna()]; out["invoices"] = (m(u.amount.sum()), f"to pay, {len(u)} lines", "")
            i = i[i.invoice_date >= lo]
            if len(i): out["purchase-to-pay"] = (p((i.result == "Matched").mean()), "of invoice lines match", "")
    if has("items", "moves"):
        v = M.inventory(t, day); n = int((v.state != "Enough").sum()); out["inventory"] = (n, "to reorder", red(n)); out["warehouse"] = (m(v.value.sum()), "of stock on hand", "")
    if has("contracts"):
        n = int(M.contracts(t, day).days_left.between(0, 90).sum()); out["contracts"] = (n, "end within 90 days", "r" if n else "g")
    if has("finance"):
        f = M.budget_view(t["finance"], M.fy_start(end), end); g = f.groupby("type")[["budget", "actual"]].sum()
        if {"Revenue", "Cost"} <= set(g.index):
            out["budget"] = (m(g.actual.Revenue - g.actual.Cost), "operating profit this year", ""); r = g.actual.Revenue / g.budget.Revenue - 1
            out["group"] = (m(g.actual.Revenue), f"revenue, {p(r, True)} vs budget", "")
        if "Cost" in g.index:
            c = f[f.type == "Cost"].groupby("account")[["budget", "actual"]].sum(); n = int((c.actual > c.budget).sum()); out["costs"] = (n, f"of {len(c)} accounts over budget", red(n))
    if has("sales"):
        s = t["sales"]; s = s[s.sale_date.between(lo, day)]
        if len(s): out["sales"] = (m(s.revenue.sum()), "in the last 12 months", "")
        c = s[s.cost.notna()]
        if len(c): out["profitability"] = (p(1 - c.cost.sum() / c.revenue.sum()), "gross margin", "")
        f = M.forecast(M.monthly_sales(t, day))
        if f: out["forecast"] = (m(f[0].forecast.sum()), "likely in the next 6 months", "")
    if has("stock"):
        n = int((M.stock_view(t).months_cover < .5).sum()); out["stock"] = (n, "items running low", red(n))
    if has("people"):
        q = t["people"]; q = q[q.month == q.month.max()]; out["workforce"] = (f"{q.headcount.sum():,.0f}", f"people, {(q.planned - q.headcount).clip(lower=0).sum():.0f} open positions", "")
    if t:
        a = M.alerts(t, day); n = int((a.Level == "High").sum()); out["alerts"] = (n, f"urgent, {len(a) - n} other", red(n))
    if has("towers"):
        w = X.towers(t, day); out["site-progress"] = (f"{w.strung.notna().sum()} of {len(w)}", f"towers finished, {w.late.sum()} late", "")
    if has("site_material"): c = X.material(t).cost.sum(); out["site-material"] = (m(c), "lost above the limit", red(c > 0))
    if has("sub_bills"): b = X.bills(t); out["subcontractor-bills"] = (m(b[b.status.isin(["Checked", "Approved"])].pay.sum()), "ready to pay", "")
    if has("land"): n = int((t["land"].status != "Cleared").sum()); out["right-of-way"] = (n, "locations not cleared", red(n))
    if has("claims"): c = t["claims"]; out["client-bills"] = (m(c[c.approved.isna()].amount.sum()), "waiting for approval", "")
    if has("safety"): s = t["safety"]; o = s[s.status != "Closed"]; n = int((o.due < day).sum()); out["safety"] = (len(o), f"open actions, {n} overdue", "r" if n else "")
    if has("machines"): x = X.machines(t); n = int((x.to_service < 0).sum()); out["machines"] = (p(x.worked.sum() / max(1, x.worked.sum() + x.idle.sum()), digits=0), f"hours used, {n} service overdue", "")
    if has("factory"): f = t["factory"]; out["tower-factory"] = (p(f.dispatched.sum() / max(1, f.ordered.sum()), digits=0), f"of {f.ordered.sum():,.0f} tonnes sent", "")
    if has("guarantees"): g = X.guarantees(t, day); n = int(g.state.isin(["Expired", "Ends in 30 days"]).sum()); out["bank-guarantees"] = (n, "expired or ending in 30 days", red(n))
    out["tender-assistant"] = ("Read", "a tender in seconds", ""); return out
