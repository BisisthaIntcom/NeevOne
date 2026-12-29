"""Calculations and sample data for companies that build power lines and substations."""
import re

import numpy as np
import pandas as pd

PROJECT = "Kesar Valley 220 kV line (sample)"
STAGES = [("foundation", "Foundation"), ("erected", "Tower erected"), ("strung", "Wire strung")]
KM = 0.35  # usual span between towers, in km


def sample(today=None) -> dict:
    day = pd.Timestamp(today or pd.Timestamp.today()).normalize(); r = np.random.default_rng(11); d = lambda n: pd.Timedelta(days=int(n))
    tw, held = [], {18, 19, 41, 42, 57}
    for n in range(1, 73):
        start = day - d(250) + d(n * 3.1); f = start + d(r.integers(0, 9)); e = f + d(r.integers(28, 42)); w = e + d(r.integers(25, 40)); ok = n not in held
        tw.append(dict(tower_no=f"T-{n:03d}", project=PROJECT, section=f"Section {'ABC'[(n-1)//24]}", lat=round(19.42 + n * .0021 + .012 * np.sin(n / 9), 5), lon=round(74.61 + n * .0029 + .006 * np.cos(n / 7), 5), planned=start + d(74),
                       foundation=f if ok and f <= day else pd.NaT, erected=e if ok and e <= day else pd.NaT, strung=w if ok and w <= day else pd.NaT))
    tw = pd.DataFrame(tw)
    mat = [dict(site=s, material=m, unit=u, sent=float(a), used=float(b), counted=float(c), allowed=float(p), rate=float(x)) for s, m, u, a, b, c, p, x in [
        ("Section A store", "Tower steel", "tonne", 262, 251, 9.6, 1, 92000), ("Section A store", "Conductor", "km", 62, 55.2, 6.2, 1.5, 385000), ("Section A store", "Cement", "bag", 7400, 6900, 330, 2, 395),
        ("Section B store", "Tower steel", "tonne", 240, 176, 61.8, 1, 92000), ("Section B store", "Conductor", "km", 58, 14.1, 43.6, 1.5, 385000), ("Section B store", "Cement", "bag", 6900, 6120, 420, 2, 395),
        ("Section C store", "Tower steel", "tonne", 150, 38, 111.7, 1, 92000), ("Section C store", "Insulator", "piece", 4200, 610, 3522, 1, 640), ("Section C store", "Cement", "bag", 4100, 3010, 1052, 2, 395)]]
    sb = [dict(bill_no=f"RA-{i+1:03d}", subcontractor=s, work=w, billed_qty=float(b), measured_qty=np.nan if q is None else float(q), rate=float(x), retention=5., advance=float(a), bill_date=day - d(g), status=z) for i, (s, w, b, q, x, a, g, z) in enumerate([
        ("Suvarna Foundations", "Foundation, per tower", 14, 14, 182000, 150000, 74, "Paid"), ("Suvarna Foundations", "Foundation, per tower", 11, 9, 182000, 150000, 33, "Checked"), ("Triveni Erectors", "Tower erection, per tonne", 118, 118, 11800, 90000, 61, "Paid"),
        ("Triveni Erectors", "Tower erection, per tonne", 96, 91, 11800, 90000, 19, "Checked"), ("Akash Line Works", "Stringing, per km", 8.4, 8.1, 215000, 120000, 27, "Approved"), ("Akash Line Works", "Stringing, per km", 6.2, None, 215000, 120000, 6, "To be measured"),
        ("Bhumi Access Roads", "Access road, per km", 5.5, 4.2, 94000, 0, 41, "Disputed")])]
    ld = [dict(location=l, village=v, issue=i, status=s, since=day - d(g), agreed=np.nan if a is None else float(a), paid=np.nan if p is None else float(p)) for l, v, i, s, g, a, p in [
        ("T-018", "Navegaon", "Compensation", "Blocked", 96, 420000, 0), ("T-019", "Navegaon", "Compensation", "Blocked", 96, 385000, 0), ("T-041", "Wadi Khurd", "Forest permission", "Waiting for approval", 142, None, None), ("T-042", "Wadi Khurd", "Forest permission", "Waiting for approval", 142, None, None),
        ("T-057", "Pimpri", "Court case", "Blocked", 61, None, None), ("T-033", "Shirur", "Crop damage", "Cleared", 80, 95000, 95000), ("T-026", "Alegaon", "Compensation", "Cleared", 118, 260000, 260000), ("T-064", "Pimpri", "Crop damage", "Talks going on", 22, 110000, 30000)]]
    cl = [dict(ref=f"CB-{i+1:03d}", project=PROJECT, kind=k, about=b, amount=float(a), approved=np.nan if p is None else float(p), received=float(x), sent_on=day - d(g), status=s) for i, (k, b, a, p, x, g, s) in enumerate([
        ("Milestone bill", "Supply of tower steel, Section A", 31200000, 31200000, 31200000, 168, "Received"), ("Milestone bill", "Foundations, 40 towers", 18400000, 17600000, 17600000, 96, "Received"), ("Milestone bill", "Erection, 30 towers", 12900000, 12100000, 0, 52, "Approved"),
        ("Milestone bill", "Conductor supply", 22300000, None, 0, 21, "Sent"), ("Price variation", "Steel index, July to September", 4100000, 2600000, 0, 64, "Part approved"), ("Extra work", "Two added angle towers", 3650000, None, 0, 88, "Sent"), ("Delay claim", "Late land handover, Section B", 7200000, None, 0, 47, "Sent")])]
    sf = [dict(ref=f"SF-{i+1:03d}", day=day - d(g), site=s, kind=k, severity=v, about=a, due=pd.NaT if u is None else day + d(u), status=z) for i, (g, s, k, v, a, u, z) in enumerate([
        (40, "Section A", "Incident", "Medium", "Hand injury while tightening bolts", -26, "Closed"), (18, "Section B", "Near miss", "High", "Tool dropped from height, area not fenced", -4, "Open"), (11, "Section B", "Inspection", "Medium", "Two harness hooks worn", 2, "Open"), (6, "Section C", "Inspection", "Low", "First aid box not full", 5, "Open"),
        (2, "Section B", "Permit", "High", "Work at height, T-037 to T-040", 1, "Open"), (1, "Section A", "Permit", "High", "Stringing near a live 33 kV line", 0, "Open"), (24, "Section A", "Training", "Low", "Work at height, 34 people", None, "Closed"), (9, "Section C", "Training", "Low", "Lifting and rigging, 21 people", None, "Closed")])]
    mc = [dict(machine=m, kind=k, site=s, worked=float(w), idle=float(i), fuel=float(f), usual_fuel=float(u), meter=float(h), service_at=float(n)) for m, k, s, w, i, f, u, h, n in [
        ("Crane 01, 50 t", "Crane", "Section B", 148, 31, 1980, 12, 6420, 6500), ("Crane 02, 25 t", "Crane", "Section C", 62, 118, 640, 9.5, 4115, 4250), ("Tensioner 01", "Stringing set", "Section A", 121, 42, 1015, 8, 2990, 2950), ("Puller 01", "Stringing set", "Section A", 117, 46, 930, 7.8, 2874, 3000),
        ("Excavator 01", "Excavator", "Section C", 171, 20, 3190, 14.5, 8130, 8250), ("Truck 11", "Truck", "Section B", 156, 24, 1090, 6.8, 9120, 9500), ("Generator 03", "Generator", "Section C", 88, 80, 610, 6.5, 1920, 2000)]]
    fa = [dict(lot=l, project=PROJECT, tower_type=t, ordered=float(o), fabricated=float(a), galvanised=float(b), tested=float(c), dispatched=float(e), needed_by=day + d(n)) for l, t, o, a, b, c, e, n in [
        ("LOT-01", "Suspension", 262, 262, 262, 262, 262, -120), ("LOT-02", "Suspension", 240, 240, 240, 240, 240, -45), ("LOT-03", "Tension", 210, 198, 176, 160, 150, 9), ("LOT-04", "Angle", 124, 71, 40, 22, 0, 24), ("LOT-05", "Suspension", 180, 28, 0, 0, 0, 70)]]
    bg = [dict(bg_no=f"BG-{i+1:03d}", bank=b, kind=k, project=PROJECT, amount=float(a), expiry=day + d(n), status="Live") for i, (b, k, a, n) in enumerate([
        ("Bank A", "Performance", 28500000, 19), ("Bank A", "Advance payment", 19000000, 74), ("Bank B", "Retention", 9400000, 210), ("Bank B", "Bid security", 2500000, -6), ("Bank C", "Performance", 14200000, 340)])]
    return dict(towers=tw, site_material=pd.DataFrame(mat), sub_bills=pd.DataFrame(sb), land=pd.DataFrame(ld), claims=pd.DataFrame(cl), safety=pd.DataFrame(sf), machines=pd.DataFrame(mc), factory=pd.DataFrame(fa), guarantees=pd.DataFrame(bg))


def towers(t, day):
    x = t["towers"].copy()
    x["stage"] = np.select([x.strung.notna(), x.erected.notna(), x.foundation.notna()], ["Wire strung", "Tower erected", "Foundation"], "Not started")
    x["late"] = x.strung.isna() & (x.planned < pd.Timestamp(day)); open_ = set()
    if "land" in t:
        open_ = set(t["land"][t["land"].status != "Cleared"].location)
    x["held"] = x.tower_no.isin(open_) & x.strung.isna()
    return x


def material(t):
    x = t["site_material"].copy(); x["missing"] = x.sent - x.used - x.counted; x["loss"] = x.missing / x.sent.where(x.sent > 0)
    x["over"] = (x.missing - x.sent * x.allowed.fillna(0) / 100).clip(lower=0); x["cost"] = x.over * x.rate.fillna(0)
    return x.sort_values("cost", ascending=False)


def bills(t):
    """Pay for what was measured, never more than what was billed."""
    x = t["sub_bills"].copy(); q = x[["billed_qty", "measured_qty"]].min(axis=1).where(x.measured_qty.notna())
    x["billed"] = x.billed_qty * x.rate; x["checked"] = q * x.rate; x["cut"] = x.billed - x.checked; x["held"] = x.checked * x.retention.fillna(0) / 100
    x["pay"] = (x.checked - x.held - x.advance.fillna(0)).clip(lower=0)
    return x


def machines(t):
    x = t["machines"].copy(); x["use"] = x.worked / (x.worked + x.idle.fillna(0)).replace(0, np.nan); x["per_hour"] = x.fuel / x.worked.replace(0, np.nan)
    x["extra"] = x.per_hour / x.usual_fuel.replace(0, np.nan) - 1; x["to_service"] = x.service_at - x.meter
    return x


def guarantees(t, day):
    x = t["guarantees"].copy(); x["days"] = (x.expiry - pd.Timestamp(day)).dt.days; gone = x.status.fillna("").isin(["Returned", "Closed"])
    x["state"] = np.select([gone, x.days < 0, x.days <= 30, x.days <= 90], ["Returned", "Expired", "Ends in 30 days", "Ends in 90 days"], "Live")
    return x.sort_values("expiry")


def alerts(t, day) -> list:
    from core.metrics import money as m
    out = []; add = lambda lv, a, w, n: out.append(dict(Level=lv, Area=a, What=w, Next=n))
    if "guarantees" in t:
        for r in guarantees(t, day).itertuples():
            if r.state in ("Expired", "Ends in 30 days"):
                add("High", "Bank guarantees", f"{r.bg_no}, {r.kind}, {m(r.amount)}: " + (f"expired {-r.days} days ago" if r.days < 0 else f"ends in {r.days} days"), "Extend it or get it returned")
    if "towers" in t:
        x = towers(t, day); n = int(x.late.sum())
        if n: add("High", "Site progress", f"{n} towers are past their planned finish, {int((x.late & x.held).sum())} of them held up by land", "Review the recovery plan")
    if "safety" in t:
        s = t["safety"]; s = s[(s.status != "Closed") & (s.due < pd.Timestamp(day))]
        for r in s.itertuples(): add("High", "Safety", f"{r.ref} at {r.site} is overdue: {r.about}", "Close it today")
    if "site_material" in t:
        for r in material(t).query("cost > 0").head(3).itertuples(): add("Medium", "Site material", f"{r.site}: {r.over:,.1f} {r.unit or 'units'} of {r.material} lost above the allowed limit, {m(r.cost)}", "Recount and check issues")
    if "machines" in t:
        for r in machines(t).itertuples():
            if r.to_service < 0: add("Medium", "Machines", f"{r.machine} is {-r.to_service:,.0f} hours past its service", "Book the service")
    return out


def facts(t, day) -> list:
    from core.metrics import money as m, pct
    out = []; add = lambda a, p, x: out.append(dict(title=a, page=p, text=x, kind="data"))
    if "towers" in t:
        x = towers(t, day); add("Tower progress", "Site progress", f"Power line tower progress for {len(x)} towers: {x.foundation.notna().sum()} foundations done, {x.erected.notna().sum()} towers erected, {x.strung.notna().sum()} strung with wire. {x.late.sum()} are past their planned finish. Held up by land: {', '.join(x[x.held].tower_no) or 'none'}.")
    if "site_material" in t: add("Site material losses", "Site material", "Material missing at project sites (sent minus used minus counted), costliest first: " + "; ".join(f"{r.site}, {r.material}: {r.missing:,.1f} {r.unit or ''} missing, {pct(r.loss)} against {r.allowed:g}% allowed" for r in material(t).itertuples()) + ".")
    if "sub_bills" in t: add("Subcontractor bills", "Subcontractor bills", "Subcontractor bills not yet paid: " + "; ".join(f"{r.bill_no} {r.subcontractor}, {r.status}, " + ("not measured yet" if pd.isna(r.pay) else f"to pay {m(r.pay)}, cut {m(r.cut)}") for r in bills(t).itertuples() if r.status != "Paid") + ".")
    if "land" in t: add("Right of way problems", "Right of way", "Land and right of way locations not cleared: " + "; ".join(f"{r.location} at {r.village or 'unknown'}, {r.issue}, {r.status}, open {(pd.Timestamp(day)-r.since).days} days" for r in t["land"].itertuples() if r.status != "Cleared") + ".")
    if "claims" in t: add("Client bills and claims", "Client bills", "Client bills and claims waiting for money: " + "; ".join(f"{r.ref} {r.kind}, {r.about}: claimed {m(r.amount)}, approved {'not yet' if pd.isna(r.approved) else m(r.approved)}" for r in t["claims"].itertuples() if r.status != "Received") + ".")
    if "safety" in t: add("Open safety actions", "Safety", "Open safety permits and actions: " + "; ".join(f"{r.ref} {r.site}, {r.kind}, {r.about}" for r in t["safety"].itertuples() if r.status != "Closed") + ".")
    if "machines" in t: add("Machine use and fuel", "Machines", "Machines and vehicles, use and fuel: " + "; ".join(f"{r.machine}: used {pct(r.use, digits=0)}, fuel {pct(r.extra, True, 0)} against usual, service " + (f"overdue by {-r.to_service:,.0f} hours" if r.to_service < 0 else f"in {r.to_service:,.0f} hours") for r in machines(t).itertuples()) + ".")
    if "factory" in t: add("Tower factory", "Tower factory", "Tower factory lots not fully dispatched: " + "; ".join(f"{r.lot} {r.tower_type}: ordered {r.ordered:g} tonnes, dispatched {r.dispatched:g}, needed by {r.needed_by:%d %b %Y}" for r in t["factory"].itertuples() if r.dispatched < r.ordered) + ".")
    if "guarantees" in t: add("Bank guarantees", "Bank guarantees", "Bank guarantees by expiry: " + "; ".join(f"{r.bg_no} {r.kind} {m(r.amount)}, {r.state}, {r.expiry:%d %b %Y}" for r in guarantees(t, day).itertuples()) + ".")
    return out


# ── Tender files ───────────────────────────────────────────────────────
CHECKS = [("Last date to submit", "last date submission bid due deadline closing", r"last date|submi\w+ (?:by|before|on)|deadline|closing"), ("Bid security (EMD)", "earnest money deposit bid security emd", r"earnest money|bid security|\bEMD\b"),
          ("Who can bid", "qualification eligibility experience turnover bidder", r"eligib|qualif|turnover|experience"), ("Performance guarantee", "performance bank guarantee security", r"performance (?:bank )?(?:guarantee|security)"),
          ("Payment terms", "payment terms advance milestone days invoice", r"payment|advance"), ("Penalty for delay", "liquidated damages penalty delay per week", r"liquidated damages|penalt"),
          ("Price variation", "price variation escalation fixed index", r"price (?:variation|adjust)|escalation|fixed price|firm price|prices?\b[^.]{0,60}\b(?:vary|fixed|firm)"), ("Completion time", "completion period months time schedule", r"complet\w+ (?:period|within|time)|months from"),
          ("Defect liability", "defect liability warranty period", r"defect|warranty"), ("Land and permissions", "right of way land clearance forest responsibility", r"right.of.way|\bROW\b|forest|land acqui"), ("Disputes", "arbitration dispute jurisdiction", r"arbitrat|dispute")]

TENDER = """SAMPLE TENDER, MADE UP FOR THE DEMO. Construction of a 220 kV double circuit line, 48 km.

1. Submission. The last date to submit the bid is 3:00 pm on the 28th day after publication. Late bids will not be opened.

2. Bid security. The bidder shall furnish earnest money (EMD) of Rs 25 lakh as a bank guarantee valid for 180 days.

3. Who can bid. To be eligible, the bidder must have completed at least 100 km of lines of 132 kV or above in the last seven years, with average yearly turnover of Rs 150 crore over the last three years.

4. Performance guarantee. The successful bidder shall give a performance bank guarantee of 10% of the contract value within 28 days of the award, valid until 90 days after the defect liability period.

5. Payment. An advance of 10% is paid against an equal bank guarantee. 70% is paid on measured progress within 45 days of the approved bill. 20% is paid on completion and testing.

6. Delay. Liquidated damages are 0.5% of the contract value per week of delay, up to a maximum of 10%.

7. Price. Prices for steel and conductor vary with the published index. All other prices are fixed.

8. Time. The work shall be completed within 24 months from the date of award.

9. Defects. The defect liability period is 12 months from taking over.

10. Right of way. The contractor shall arrange right of way and pay crop compensation. The employer will reimburse compensation at approved rates. Forest clearance is the employer's responsibility.
"""


def clauses(text: str) -> list:
    """One piece for each clause, so an answer shows the right one. Short headings stay with what follows."""
    from core.rag import split
    out, head = [], ""
    for p in re.split(r"\n\s*\n|\n(?=\s*\d+(?:\.\d+)*[.)]?\s+[A-Z])", text):
        p = f"{head}\n{p.strip()}".strip()
        if len(p) < 60 and not p.endswith("."):
            head = p
            continue
        head = ""; out += split(p, 900, 120)
    return out + ([head] if head else [])


def review(ix) -> list:
    """For each key point: the paragraph that really mentions it and fits best, or None."""
    out = []
    for name, q, pat in CHECKS:
        found, terms = [], set(q.split())
        for rank, h in enumerate(ix.search(q, 12)):
            for p in re.split(r"\n\s*\n", h["text"]):
                if re.search(pat, p, re.I):
                    start = re.match(r"[\s\d.()]*([\w ]{3,40})\.", p)  # a heading that names the point counts most
                    found.append((3 * bool(start and re.search(pat, start[1], re.I)) + sum(w in p.lower() for w in terms) - rank * .3, p.strip(), h["title"]))
        best = max(found, key=lambda f: f[0]) if found else (0, None, None)
        out.append((name, best[1], best[2]))
    return out
