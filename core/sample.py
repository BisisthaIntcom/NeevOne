"""A made-up company, so the app can be shown without anyone's real data. Same numbers every time for a given day."""
import numpy as np
import pandas as pd

COMPANY = "Sahyadri Components (sample)"
SUP = [("Kaveri Steel Traders", "Raw materials", "Pune"), ("Nilgiri Alloys", "Raw materials", "Chennai"),
       ("Deccan Polymers", "Raw materials", "Hyderabad"), ("Bright Fasteners", "Machine parts", "Ludhiana"),
       ("Omkar Bearings", "Machine parts", "Rajkot"), ("Shakti Tooling", "Machine parts", "Pune"),
       ("Vayu Logistics", "Transport", "Mumbai"), ("Godavari Roadlines", "Transport", "Nashik"),
       ("Pixel Office Systems", "IT and office", "Bengaluru"), ("Lotus Stationers", "IT and office", "Pune"),
       ("Sanjivani Facility Care", "Facilities", "Pune"), ("Urja Power Services", "Facilities", "Pune"),
       ("Meridian Packaging", "Packaging", "Ahmedabad"), ("Tulsi Cartons", "Packaging", "Surat")]
ITEMS = {"Raw materials": [("Steel sheet 2 mm", 68, 5200), ("Aluminium bar", 235, 900), ("Nylon granules", 182, 1100)],
         "Machine parts": [("Bearing 6204", 145, 700), ("Hex bolt M8", 6.5, 9000), ("Cutting insert", 320, 260)],
         "Transport": [("Truck trip, local", 6800, 9), ("Truck trip, outstation", 24500, 5)],
         "IT and office": [("Laptop", 58500, 3), ("Printer paper box", 1350, 25)],
         "Facilities": [("Cleaning, monthly", 62000, 1), ("Generator service", 18500, 2)],
         "Packaging": [("Carton box large", 34, 4200), ("Stretch film roll", 410, 160)]}
PROD = [("Brake bracket", 420, .62), ("Gear housing", 1850, .70), ("Pump cover", 760, .58),
        ("Mounting plate", 240, .81), ("Valve body", 1320, .66)]
CUST = [("Arohi Motors", "Vehicle makers", "West"), ("Zenith Pumps", "Industrial", "South"),
        ("Himgiri Tractors", "Vehicle makers", "North"), ("Coastal Agro Machines", "Industrial", "South"),
        ("Rudra Auto Spares", "Dealers", "West"), ("Eastern Equipments", "Dealers", "East"),
        ("Navkar Engineering", "Industrial", "West"), ("Trident Hydraulics", "Industrial", "North")]
ENT = ["Pune plant", "Chennai plant", "Trading arm"]


def make(today=None) -> dict:
    today = pd.Timestamp(today or pd.Timestamp.today()).normalize()
    r = np.random.default_rng(7)
    this = today.to_period("M").to_timestamp()
    months = pd.date_range(this - pd.DateOffset(months=24), this - pd.DateOffset(months=1), freq="MS")
    d = lambda n: pd.Timedelta(days=int(n))

    # suppliers
    status = ["Approved"] * 14
    status[7], status[9], status[13] = "In review", "Documents pending", "In review"
    sup = []
    for i, (n, cat, city) in enumerate(SUP):
        applied = months[0] - d(r.integers(40, 400)) if status[i] == "Approved" and i % 4 else today - d(r.integers(12, 95))
        sup.append(dict(supplier_id=f"S{i+1:03d}", name=n, category=cat, city=city,
                        gstin=None if i in (7, 9) else f"27AAB{'CDEFGHJKLMNPQR'[i]}S{1200+i}K1Z{i%9+1}",
                        msme="Yes" if i in (3, 5, 9, 13) else "No", status=status[i], applied_on=applied,
                        approved_on=applied + d(r.integers(4, 21)) if status[i] == "Approved" else pd.NaT))
    sup = pd.DataFrame(sup)
    late_rate = r.uniform(.05, .3, 14); late_rate[[4, 7]] = .48, .55

    # contracts
    con, k = [], 0
    for i, days, val, auto in [(0, 210, 5.2e7, "No"), (1, 24, 2.4e7, "No"), (2, 51, 2.6e7, "Yes"), (3, 330, 6e6, "No"),
                               (5, 82, 9e6, "No"), (6, 160, 8e6, "Yes"), (8, 12, 2.2e6, "Yes"), (10, 95, 2e6, "No"),
                               (12, 240, 1.4e7, "No"), (4, -35, 1.1e7, "No")]:
        k += 1; end = today + d(days)
        con.append(dict(contract_id=f"C-{k:03d}", supplier_id=f"S{i+1:03d}", title=f"{SUP[i][1]} supply", category=SUP[i][1],
                        start_date=end - d(730), end_date=end, value=float(val), auto_renew=auto))

    # orders, receipts, invoices
    po, gr, inv, n = [], [], [], 0
    for m in list(months) + [this]:
        for _ in range(int(r.integers(19, 28))):
            day = m + d(r.integers(0, 27))
            if day > today: continue
            i = int(r.choice(14, p=np.array([14, 10, 10, 9, 9, 8, 8, 4, 5, 4, 4, 4, 7, 4]) / 100))
            n += 1; sid, cat = f"S{i+1:03d}", SUP[i][1]
            it, price, q0 = ITEMS[cat][int(r.integers(len(ITEMS[cat])))]
            qty = max(1, round(q0 * r.uniform(.6, 1.4)))
            drift = 1 + .05 * ((m - months[0]).days / 730)
            price = round(price * drift * (1 + (i % 3) * .035) * r.uniform(.98, 1.03), 2)
            due = day + d(r.integers(7, 22)); no = f"PO-{n:05d}"
            po.append(dict(po_no=no, po_date=day, supplier_id=sid, item=it, category=cat, qty=float(qty), unit_price=price, due_date=due))
            got = due + d(r.integers(2, 14)) if r.random() < late_rate[i] else due - d(r.integers(0, 4))
            if got > today: continue
            rq = qty if r.random() > .06 else max(1, round(qty * .85))
            gr.append(dict(receipt_no=f"GR-{n:05d}", po_no=no, item=it, receipt_date=got, qty_received=float(rq)))
            bill = got + d(r.integers(0, 9))
            if bill > today: continue
            u, bq, x = price, rq, r.random()
            if x < .05: u = round(price * r.uniform(1.04, 1.12), 2)
            elif x < .09: bq = max(rq + 1, round(rq * 1.1))
            pdue = bill + d(45 if sup.msme[i] == "Yes" else 60)
            paid = pdue + d(r.integers(-12, 16))
            row = dict(invoice_no=f"{SUP[i][0][:2].upper()}/{n:05d}", supplier_id=sid, po_no=no if r.random() > .03 else None, item=it,
                       invoice_date=bill, qty_billed=float(bq), unit_price=u, due_date=pdue, paid_date=paid if paid <= today else pd.NaT)
            inv.append(row)
            if r.random() < .006: inv.append({**row, "invoice_date": bill + d(3)})

    # sales
    sal, n = [], 0
    for t, m in enumerate(list(months) + [this]):
        season = 1 + .14 * np.sin((m.month - 4) / 12 * 2 * np.pi)
        for _ in range(int(46 * season * (1 + .011 * t))):
            day = m + d(r.integers(0, 28))
            if day > today: continue
            n += 1; p = PROD[int(r.choice(5, p=[.3, .2, .2, .18, .12]))]; cu = CUST[int(r.choice(8, p=[.24, .15, .16, .1, .12, .06, .1, .07]))]
            rev = p[1] * r.integers(120, 620) * {"Dealers": .92, "Industrial": 1.04}.get(cu[1], 1)
            sal.append(dict(sale_date=day, sale_no=f"SI-{n:05d}", customer=cu[0], segment=cu[1], region=cu[2], product=p[0],
                            entity=ENT[int(r.choice(3, p=[.55, .3, .15]))], revenue=round(rev, 0),
                            cost=round(rev * p[2] * r.uniform(.95, 1.08) / {"Dealers": .92}.get(cu[1], 1), 0)))
    sal = pd.DataFrame(sal)

    # budget and actuals: revenue follows sales, costs follow their own pattern
    fy_end = pd.Timestamp(year=today.year + (today.month > 3), month=3, day=1)
    allm = pd.date_range(months[0], fy_end, freq="MS"); fin = []
    byme = sal.assign(month=sal.sale_date.dt.to_period("M").dt.to_timestamp()).groupby(["month", "entity"])[["revenue", "cost"]].sum()
    base = sal[sal.sale_date < this].groupby("entity").revenue.sum() / len(months)
    accts = [("Production", "Materials", None), ("Production", "Factory wages", .085), ("Production", "Power and fuel", .032),
             ("Sales", "Travel and selling", .014), ("Sales", "Freight outward", .024), ("Admin", "Salaries, office", .042),
             ("Admin", "Rent and facilities", .015), ("Admin", "Software and IT", .008)]
    for t, m in enumerate(allm):
        season = 1 + .14 * np.sin((m.month - 4) / 12 * 2 * np.pi)
        for e in ENT:
            rb = base[e] * season * (1 + .012 * (t - 11)) * 1.02; done = m < this
            ra = byme.revenue.get((m, e), 0.) if done else np.nan
            fin.append(dict(month=m, entity=e, cost_centre="Sales", account="Product sales", type="Revenue", budget=round(rb), actual=ra))
            for cc, a, sh in accts:
                b = rb * (.665 if sh is None else sh)
                act = byme.cost.get((m, e), 0.) if sh is None else b * r.uniform(.93, 1.07) * (1.14 if a == "Power and fuel" else 1) * (1.09 if a == "Freight outward" else 1)
                fin.append(dict(month=m, entity=e, cost_centre=cc, account=a, type="Cost", budget=round(b), actual=round(act) if done else np.nan))

    # stock
    stk = []
    for j, (it, q, uc) in enumerate([("Steel sheet 2 mm", 21000, 68), ("Aluminium bar", 3600, 235), ("Nylon granules", 4300, 182),
                                     ("Bearing 6204", 2700, 145), ("Hex bolt M8", 34000, 6.5), ("Carton box large", 16500, 34)]):
        for t, m in enumerate(months):
            f = q * (1 + .14 * np.sin((m.month - 4) / 12 * 2 * np.pi)) * (1 + .006 * t)
            dem = f * r.uniform(.86, 1.14); ful = dem * (r.uniform(.82, .93) if j == 3 and t > 18 else r.uniform(.95, 1))
            stk.append(dict(month=m, item=it, forecast=round(f), demand=round(dem), fulfilled=round(ful),
                            closing_qty=round(q * [1.1, 2.9, 1.2, .35, 1.5, .9][j] * r.uniform(.85, 1.15)), unit_cost=round(uc * (1 + .002 * t), 2)))

    # items and warehouse movements for the same six items, ending at the closing stock above
    items, mv = [], []
    for j, it in enumerate(dict.fromkeys(x["item"] for x in stk)):
        last = [x for x in stk if x["item"] == it][-3:]; use = sum(x["demand"] for x in last) / 3; close = last[-1]["closing_qty"]
        items.append(dict(item=it, category=["Raw materials", "Raw materials", "Raw materials", "Machine parts", "Machine parts", "Packaging"][j],
                          unit=["sheet", "kg", "kg", "piece", "piece", "piece"][j], reorder_level=float(round(use * .5, -1)),
                          reorder_qty=float(round(use, -1)), unit_cost=last[-1]["unit_cost"]))
        parts = [("Main store", "A-0%d" % (j + 1), .6), ("Main store", "B-0%d" % (j + 1), .25), ("Chennai store", "C-0%d" % (j + 1), .15)]
        for wh, bn, sh in parts:
            goal = round(close * sh); go = [round(use * sh * r.uniform(.18, .3)) for _ in range(8)]; come = [round(sum(go) * .3), round(sum(go) * .4)]
            seq = [(75, goal + sum(go) - sum(come), "Opening stock", "")] + [(70 - 9 * n, -g, "Issue", "Production") for n, g in enumerate(go)]
            seq += [(66, come[0], "Receipt", "Purchase"), (35, come[1], "Receipt", "Purchase")]
            if seq[0][1] < sum(go): seq[0] = (75, goal + sum(go), "Opening stock", ""); seq = seq[:9]
            mv += [dict(move_date=today - d(a), item=it, warehouse=wh, bin=bn, qty=float(q), kind=kd, reference=ref) for a, q, kd, ref in seq]
    mv = pd.DataFrame(mv).sort_values("move_date", kind="stable").reset_index(drop=True)
    mv.insert(0, "move_no", [f"MV-{n+1:05d}" for n in range(len(mv))])

    # people and group sales
    ppl = [dict(month=m, department=dep, planned=float(h + t // 6), headcount=float(max(1, h + t // 6 - r.integers(0, max(2, h // 14)))),
                payroll=float(round((h + t // 6) * pay * (1.004 ** t) * r.uniform(.94, 1.0))), leavers=float(r.binomial(h, .011)))
           for t, m in enumerate(months) for dep, h, pay in [("Production", 142, 27500), ("Quality", 24, 34000), ("Stores", 18, 24500),
                                                             ("Sales", 21, 52000), ("Finance", 9, 56000), ("HR and admin", 11, 39000)]]
    ic = []
    for t, m in enumerate(months):
        for a, b, v in [(ENT[0], ENT[2], 5.2e6), (ENT[1], ENT[2], 2.9e6), (ENT[0], ENT[1], 1.1e6)]:
            x = round(v * r.uniform(.85, 1.15)); ic.append(dict(month=m, seller=a, buyer=b, seller_amount=float(x),
                                                                buyer_amount=float(x if r.random() > .12 else round(x * .96))))
    from core import energy
    return dict(**energy.sample(today), suppliers=sup, orders=pd.DataFrame(po), receipts=pd.DataFrame(gr), invoices=pd.DataFrame(inv), contracts=pd.DataFrame(con),
                finance=pd.DataFrame(fin), sales=sal, stock=pd.DataFrame(stk), people=pd.DataFrame(ppl), intercompany=pd.DataFrame(ic),
                items=pd.DataFrame(items), moves=mv)
