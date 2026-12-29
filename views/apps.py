"""Working apps: vendors, invoices, inventory and warehouse. Each change is saved straight away."""
import pandas as pd
import streamlit as st

from core import metrics as M
from core import look, store, ui

STATUS = ["Documents pending", "In review", "Approved", "Blocked"]
clean = lambda s: (s or "").strip() or None


def _names(t):
    return t["suppliers"].set_index("supplier_id")["name"].to_dict() if "suppliers" in t else {}


def vendors():
    t = ui.page("Vendor management", "Add vendors, collect their details, approve or block them")
    s = t.get("suppliers"); empty = s is None or s.empty
    if not empty:
        ui.kpis(("Vendors", f"{len(s)}"), *[(x, f"{(s.status == x).sum()}") for x in STATUS])
    a, b, c = st.tabs(["Vendor list", "Add a vendor", "Update a vendor"])
    with a:
        if empty: st.info("No vendors yet. Add your first one in the next tab.")
        else: ui.table(s, dict(supplier_id="Code", name="Name", category="Category", city="City", gstin="GSTIN", msme="Micro or small", status="Status", applied_on="Applied on", approved_on="Approved on"))
    with b, st.form("new_vendor", clear_on_submit=False):
        x, y = st.columns(2)
        name = x.text_input("Name *"); cat = y.text_input("Category"); city = x.text_input("City"); gst = y.text_input("GSTIN", max_chars=15)
        ms = x.selectbox("Micro or small enterprise", ["No", "Yes"]); stt = y.selectbox("Status", STATUS)
        if st.form_submit_button("Add vendor", type="primary"):
            g = (gst or "").strip().upper()
            have = set() if empty else set(s["name"].fillna("").str.lower().str.strip())
            if not name.strip(): st.error("Enter the vendor's name.")
            elif name.strip().lower() in have: st.error("A vendor with this name already exists.")
            elif g and not M.GSTIN.match(g): st.error("This GSTIN does not look right. It has 15 characters, like 27ABCDE1234F1Z5.")
            elif stt == "Approved" and not g: st.error("Add the GSTIN before approving, or choose In review.")
            else:
                day = ui.as_of()
                def fn(df):
                    return ui.add_rows(dict(supplier_id=store.next_no(df.get("supplier_id", []), "S", 3), name=name.strip(), category=clean(cat), city=clean(city), gstin=g or None, msme=ms, status=stt,
                                            applied_on=day, approved_on=day if stt == "Approved" else pd.NaT))(df)
                ui.commit({"suppliers": fn}, f"{name.strip()} was added.")
    with c:
        if empty: st.info("No vendors yet."); return
        nm = _names(t); sid = st.selectbox("Vendor", list(nm), format_func=lambda i: f"{nm[i]} ({i})"); r = s[s.supplier_id == sid].iloc[0]
        v = lambda x: "" if pd.isna(x) else str(x)
        with st.form(f"edit_{sid}"):
            x, y = st.columns(2)
            cat = x.text_input("Category", v(r.category)); city = y.text_input("City", v(r.city)); gst = x.text_input("GSTIN", v(r.gstin), max_chars=15)
            ms = y.selectbox("Micro or small enterprise", ["No", "Yes"], index=int(r.msme == "Yes")); opts = STATUS if r.status in STATUS or not v(r.status) else STATUS + [r.status]
            stt = x.selectbox("Status", opts, index=opts.index(r.status) if r.status in opts else 0)
            if st.form_submit_button("Save changes", type="primary"):
                g = gst.strip().upper()
                if g and not M.GSTIN.match(g): st.error("This GSTIN does not look right. It has 15 characters, like 27ABCDE1234F1Z5.")
                elif stt == "Approved" and r.status != "Approved" and not g: st.error("Add the GSTIN before approving this vendor.")
                else:
                    day = ui.as_of()
                    def fn(df):
                        w = df.supplier_id == sid
                        for k, val in dict(category=clean(cat), city=clean(city), gstin=g or None, msme=ms, status=stt).items(): df.loc[w, k] = val
                        if stt == "Approved" and r.status != "Approved": df.loc[w, "approved_on"] = day
                        return df
                    ui.commit({"suppliers": fn}, f"{r['name']} was updated.")


def invoices():
    t = ui.page("Invoice management", "Enter supplier invoices, check them against the order and delivery, and mark them paid", "orders")
    day = ui.as_of(); nm = _names(t); has = "invoices" in t and len(t["invoices"])
    a, b, c = st.tabs(["To pay", "Enter an invoice", "All invoices"])
    if has:
        i = M.match_invoices(t); i["supplier"] = i.supplier_id.map(nm).fillna(i.supplier_id)
        i["state"] = "Not due"; i.loc[i.due_date < day, "state"] = "Overdue"; i.loc[i.paid_date.notna(), "state"] = "Paid"
    names = dict(invoice_no="Invoice", supplier="Supplier", item="Item", amount="Amount", result="Check", at_risk="At risk", state="Status", due_date="Due", po_no="Order", paid_date="Paid on")
    with a:
        if not has: st.info("No invoices yet.")
        else:
            u = i[i.paid_date.isna()].sort_values("due_date").reset_index(drop=True)
            ui.kpis(("Unpaid lines", f"{len(u)}"), ("Unpaid amount", M.money(u.amount.sum())), ("Overdue amount", M.money(u[u.state == "Overdue"].amount.sum())), ("Do not match", f"{(u.result != 'Matched').sum()}"))
            st.caption("Tick the lines you have paid, then press Mark as paid. This records the payment here; it does not move money.")
            ev = ui.table(u, {k: v for k, v in names.items() if k != "paid_date"}, money=["amount", "at_risk"], key=f"pay{st.session_state.get('version', 0)}", on_select="rerun", selection_mode="multi-row")
            pick = u.iloc[ev.selection.rows]; bad = pick[pick.result != "Matched"]
            sure = st.checkbox(f"I have checked the {len(bad)} selected lines that do not match") if len(bad) else True
            if st.button(f"Mark as paid ({M.money(pick.amount.sum())})" if len(pick) else "Mark as paid", type="primary", disabled=pick.empty or not sure):
                rows = list(pick.row)
                def fn(df):
                    df.loc[df.index.isin(rows) & df.paid_date.isna(), "paid_date"] = day
                    return df
                ui.commit({"invoices": fn}, f"{len(pick)} invoice line{'' if len(pick) == 1 else 's'} marked as paid.")
    with b:
        o = M.order_values(t).sort_values("po_date", ascending=False); q = st.selectbox("Purchase order", list(dict.fromkeys(o.po_no)), format_func=lambda p: f"{p}, {o[o.po_no == p].supplier.iloc[0]}")
        ln = o[o.po_no == q]; it = st.selectbox("Item", list(ln.item)); r = ln[ln.item == it].iloc[0]
        got = t["receipts"][(t["receipts"].po_no == q) & (t["receipts"].item == it)].qty_received.sum() if "receipts" in t else 0
        old = t["invoices"][(t["invoices"].po_no == q) & (t["invoices"].item == it)].qty_billed.sum() if has else 0
        ui.kpis(("Agreed price", M.money(r.unit_price) if r.unit_price >= 100 else f"₹{r.unit_price:,.2f}"), ("Ordered", f"{r.qty:,.0f}"), ("Received", f"{got:,.0f}"), ("Already billed", f"{old:,.0f}"))
        with st.form(f"inv_{q}_{it}"):
            x, y = st.columns(2)
            no = x.text_input("Invoice number *"); dt = y.date_input("Invoice date", day, format="DD/MM/YYYY")
            qty = x.number_input("Quantity billed", 0.0, value=float(max(0, got - old)), step=1.0); pr = y.number_input("Unit price before GST", 0.0, value=float(r.unit_price), step=1.0); due = x.date_input("Payment due", day + pd.Timedelta(days=45), format="DD/MM/YYYY")
            hold = y.checkbox("Save even if it does not match")
            if st.form_submit_button("Check and save", type="primary"):
                row = dict(invoice_no=no.strip(), supplier_id=r.supplier_id, po_no=q, item=it, invoice_date=pd.Timestamp(dt), qty_billed=qty, unit_price=pr, due_date=pd.Timestamp(due), paid_date=pd.NaT)
                same = has and ((t["invoices"].supplier_id == r.supplier_id) & (t["invoices"].invoice_no.str.lower() == no.strip().lower()) & (t["invoices"].item == it)).any()
                if not no.strip() or qty <= 0: st.error("Enter the invoice number and a quantity above zero.")
                elif same: st.error("This supplier's invoice number and item are already entered.")
                else:
                    why = [] if pr <= r.unit_price * (1 + M.TOL) else [f"The price is above the agreed ₹{r.unit_price:,.2f}."]
                    if old + qty > got * (1 + M.TOL): why.append(f"It bills more than you received ({got:,.0f} received, {old:,.0f} already billed).")
                    if why and not hold: st.warning(" ".join(why) + " Correct it, or tick the box to save it for checking.")
                    else: ui.commit({"invoices": ui.add_rows(row)}, f"Invoice {no.strip()} was saved." + (" It is marked for checking." if why else " It matches the order and delivery."))
    with c:
        if has:
            f = st.text_input("Find", placeholder="Invoice, supplier, order or item")
            v = i[i[["invoice_no", "supplier", "po_no", "item"]].fillna("").agg(" ".join, axis=1).str.contains(f, case=False, regex=False)] if f else i
            ui.table(v.sort_values("invoice_date", ascending=False), names, money=["amount", "at_risk"])


def inventory():
    t = ui.page("Inventory", "What you have, what to reorder, and your item list")
    has = {"items", "moves"} <= set(t) and len(t["items"]); day = ui.as_of()
    if has:
        v = M.inventory(t, day); low = v[v.state != "Enough"]
        ui.kpis(("Items", f"{len(v)}"), ("Stock value", M.money(v.value.sum())), ("To reorder", f"{(v.state == 'Reorder').sum()}"), ("Out of stock", f"{(v.state == 'Out of stock').sum()}"))
    a, b, c = st.tabs(["Stock now", "Reorder", "Add an item"])
    with a:
        if has:
            ui.table(v, dict(item="Item", category="Category", state="Status", qty="In stock", unit="Unit", reorder_level="Reorder when below", days_left="Days left", value="Value"), money=["value"], num=["qty", "reorder_level", "days_left"])
            st.caption("Days left uses what was issued in the last 60 days.")
        else: st.info("Add items here, then receive stock in the Warehouse app. Or load the sample company.")
    with b:
        if not has or "suppliers" not in t: st.info("Reordering needs items and at least one vendor.")
        else:
            st.markdown("**Below the reorder level:** " + (", ".join(low.item) or "nothing right now"))
            ok = t["suppliers"][t["suppliers"].status.fillna("Approved").str.lower().isin(["approved", "active"])]; nm = ok.set_index("supplier_id")["name"].to_dict()
            it = st.selectbox("Item", list(low.item) + [x for x in v.item if x not in set(low.item)]); r = v[v.item == it].iloc[0]
            past = M.order_values(t) if "orders" in t else pd.DataFrame(columns=["item"]); past = past[past.item == it]
            if len(past):
                g = past.sort_values("po_date").groupby("supplier", as_index=False).tail(1).sort_values("unit_price")
                st.caption("Last prices paid"); ui.table(g, dict(supplier="Supplier", unit_price="Price", po_date="Ordered on"), money=["unit_price"])
            if not nm: st.warning("No approved vendor yet. Approve one in Vendor management.")
            else:
                with st.form(f"po_{it}"):
                    x, y = st.columns(2)
                    sid = x.selectbox("Vendor (approved only)", list(nm), format_func=nm.get); qty = y.number_input("Quantity", 1.0, value=float(max(1, r.reorder_qty if pd.notna(r.reorder_qty) else 1)), step=1.0)
                    pr = x.number_input("Unit price before GST", 0.0, value=float(past.sort_values("po_date").unit_price.iloc[-1] if len(past) else r.unit_cost if pd.notna(r.unit_cost) else 0)); due = y.date_input("Deliver by", day + pd.Timedelta(days=10), format="DD/MM/YYYY")
                    if st.form_submit_button("Create purchase order", type="primary"):
                        if pr <= 0: st.error("Enter the price.")
                        else:
                            no = store.next_no(t["orders"].po_no if "orders" in t else [], "PO-")
                            cat = r.category if pd.notna(r.category) else None
                            ui.commit({"orders": lambda df: ui.add_rows(dict(po_no=store.next_no(df.get("po_no", []), "PO-"), po_date=day, supplier_id=sid, item=it, category=cat, qty=qty, unit_price=pr, due_date=pd.Timestamp(due)))(df)},
                                      f"{no} for {qty:,.0f} {it} was created. Receive it in the Warehouse app when it arrives.")
    with c, st.form("new_item"):
        x, y = st.columns(2)
        n = x.text_input("Item name *"); cat = y.text_input("Category"); un = x.text_input("Unit", "piece"); uc = y.number_input("Unit cost", 0.0); lv = x.number_input("Reorder when below", 0.0); rq = y.number_input("Usual order quantity", 0.0)
        if st.form_submit_button("Add item", type="primary"):
            if not n.strip(): st.error("Enter the item name.")
            elif "items" in t and n.strip().lower() in set(t["items"].item.str.lower()): st.error("This item is already in the list.")
            else:
                ch = {"items": ui.add_rows(dict(item=n.strip(), category=clean(cat), unit=clean(un), reorder_level=lv, reorder_qty=rq, unit_cost=uc))}
                if "moves" not in t: ch["moves"] = lambda df: df
                ui.commit(ch, f"{n.strip()} was added.")


def warehouse():
    t = ui.page("Warehouse", "Receive, issue and move stock, by warehouse and rack", "items")
    day = ui.as_of(); mv = t.get("moves", pd.DataFrame(columns=["item", "warehouse", "bin", "qty", "move_no"])); items = sorted(t["items"].item)
    full = len(mv) > 0; here = M.on_hand(t, ("warehouse", "bin", "item")) if full else pd.DataFrame(columns=["warehouse", "bin", "item", "qty"]); here = here[here.qty != 0]
    whs = sorted(mv.warehouse.dropna().unique()) or ["Main store"]
    def log(*rows):
        def fn(df):
            out = []
            for r in rows:
                n = store.next_no(list(df.get("move_no", [])) + [x["move_no"] for x in out], "MV-"); out.append(dict(move_no=n, move_date=day, **r))
            return ui.add_rows(*out)(df)
        return fn
    a, b, c, d, e = st.tabs(["Where it is", "Receive", "Issue", "Move", "History"])
    with a:
        w = st.selectbox("Warehouse", ["All"] + whs); v = here if w == "All" else here[here.warehouse == w]
        cost = t["items"].set_index("item").unit_cost; v = v.assign(value=v.qty * v.item.map(cost))
        ui.kpis(("Racks in use", f"{len(v[['warehouse', 'bin']].drop_duplicates())}"), ("Items", f"{v.item.nunique()}"), ("Value", M.money(v.value.sum())))
        ui.table(v, dict(warehouse="Warehouse", bin="Rack", item="Item", qty="Quantity", value="Value"), money=["value"], num=["qty"])
    with b:
        src = st.radio("What is arriving?", ["A purchase order", "Something else"], horizontal=True)
        if src == "A purchase order":
            o = M.order_values(t) if "orders" in t else pd.DataFrame(columns=["po_no", "item", "qty"])
            got = t["receipts"].groupby(["po_no", "item"]).qty_received.sum() if "receipts" in t else pd.Series(dtype=float)
            if len(o):
                o["open"] = o.qty - pd.Series([got.get((p, i), 0) for p, i in zip(o.po_no, o.item)], index=o.index); o = o[(o.open > 0) & o.item.isin(items) & (o.open > o.qty * M.TOL)].sort_values("po_date", ascending=False)
            if o.empty: st.info("No open orders for items in your item list.")
            else:
                k = st.selectbox("Order", list(o.index), format_func=lambda i: f"{o.po_no[i]}, {o.item[i]}, {o.open[i]:,.0f} to come from {o.supplier[i]}"); r = o.loc[k]
                with st.form(f"rec_{k}"):
                    x, y, z = st.columns(3); q = x.number_input("Quantity received", 0.0, float(r.open), float(r.open), step=1.0); wh = y.selectbox("Warehouse", whs, accept_new_options=True); bn = z.text_input("Rack", "A-01")
                    if st.form_submit_button("Receive", type="primary"):
                        if q <= 0: st.error("Enter a quantity above zero.")
                        else: ui.commit({"receipts": lambda df: ui.add_rows(dict(receipt_no=store.next_no(df.get("receipt_no", []), "GR-"), po_no=r.po_no, item=r["item"], receipt_date=day, qty_received=q))(df),
                                         "moves": log(dict(item=r["item"], warehouse=wh, bin=clean(bn), qty=q, kind="Receipt", reference=r.po_no))}, f"Received {q:,.0f} {r['item']} into {wh}, rack {bn}.")
        else:
            with st.form("rec_other"):
                x, y = st.columns(2); it = x.selectbox("Item", items); q = y.number_input("Quantity", 0.0, step=1.0); wh = x.selectbox("Warehouse", whs, accept_new_options=True); bn = y.text_input("Rack", "A-01"); ref = x.text_input("Reason", "Opening stock")
                if st.form_submit_button("Receive", type="primary"):
                    if q <= 0: st.error("Enter a quantity above zero.")
                    else: ui.commit({"moves": log(dict(item=it, warehouse=wh, bin=clean(bn), qty=q, kind="Receipt", reference=clean(ref)))}, f"Received {q:,.0f} {it} into {wh}.")
    fmt = lambda i: f"{here['item'][i]}, {here.warehouse[i]}, rack {here.bin[i]} ({here.qty[i]:,.0f} there)"; ok = list(here[here.qty > 0].index); rack = lambda b: None if b == "-" else b
    with c:
        if not ok: st.info("There is no stock to issue.")
        else:
            k = st.selectbox("Take from", ok, format_func=fmt, key="iss"); r = here.loc[k]
            with st.form(f"iss_{k}"):
                x, y = st.columns(2); q = x.number_input("Quantity", 0.0, float(r.qty), step=1.0); ref = y.text_input("For", "Production")
                if st.form_submit_button("Issue", type="primary"):
                    if q <= 0: st.error("Enter a quantity above zero.")
                    else: ui.commit({"moves": log(dict(item=r["item"], warehouse=r.warehouse, bin=rack(r.bin), qty=-q, kind="Issue", reference=clean(ref)))}, f"Issued {q:,.0f} {r['item']} from {r.warehouse}.")
    with d:
        if not ok: st.info("There is no stock to move.")
        else:
            k = st.selectbox("Move from", ok, format_func=fmt, key="mov"); r = here.loc[k]
            with st.form(f"mov_{k}"):
                x, y, z = st.columns(3); q = x.number_input("Quantity", 0.0, float(r.qty), step=1.0); wh = y.selectbox("To warehouse", whs, accept_new_options=True); bn = z.text_input("To rack")
                if st.form_submit_button("Move", type="primary"):
                    if q <= 0: st.error("Enter a quantity above zero.")
                    elif wh == r.warehouse and (clean(bn) or "-") == r.bin: st.error("Choose a different warehouse or rack.")
                    else: ui.commit({"moves": log(dict(item=r["item"], warehouse=r.warehouse, bin=rack(r.bin), qty=-q, kind="Move out", reference=f"To {wh}"), dict(item=r["item"], warehouse=wh, bin=clean(bn), qty=q, kind="Move in", reference=f"From {r.warehouse}"))}, f"Moved {q:,.0f} {r['item']} to {wh}.")
    with e:
        if full: ui.table(mv.sort_values(["move_date", "move_no"], ascending=False), dict(move_no="Number", move_date="Date", item="Item", warehouse="Warehouse", bin="Rack", kind="Kind", qty="Quantity", reference="Reference"), num=["qty"])


READY, DASH, LATER = "✅ Ready", "📊 Dashboard ready", "Planned"
CATALOGUE = {
    "Buying": [("Vendor management", READY, "Vendor details, documents and approval"), ("Purchase requests", LATER, "Staff ask, managers approve"), ("Quotes from vendors", LATER, "Ask several vendors and compare prices"), ("Purchase orders", READY, "Create orders from Inventory"),
               ("Goods receipt", READY, "Record deliveries in Warehouse"), ("Invoice management", READY, "Enter, check and mark as paid"), ("Contract management", DASH, "Dates, values and renewals")],
    "Selling": [("Customers and leads (CRM)", LATER, "Contacts, follow-ups and deals"), ("Quotations", LATER, "Send prices to customers"), ("Sales orders", LATER, "Confirm and track orders"), ("GST billing", LATER, "Tax invoices, e-invoice and e-way bill"), ("Customer payments", LATER, "Who owes you, and reminders"), ("Sales analysis", DASH, "Customers, products and margins")],
    "Stock and delivery": [("Inventory", READY, "Stock, reorder levels and items"), ("Warehouse", READY, "Racks, receive, issue and move"), ("Barcode scanning", LATER, "Scan with a phone"), ("Stock count", LATER, "Count and correct"), ("Dispatch and transport", LATER, "Shipments, vehicles and proof of delivery"), ("Returns", LATER, "From customers and to vendors")],
    "Money": [("Accounting", LATER, "Ledgers, journals and final accounts"), ("Bank matching", LATER, "Match payments with the bank statement"), ("Expense claims", LATER, "Staff bills and travel"), ("Budgets", DASH, "Plan against actual"), ("Fixed assets", LATER, "Machines, depreciation and location"), ("GST and TDS returns", LATER, "Data for filing")],
    "People": [("Employee records", LATER, "Details and documents"), ("Attendance and leave", LATER, "Shifts, holidays and leave"), ("Payroll", LATER, "Salary, PF, ESI and payslips"), ("Hiring", LATER, "Openings and candidates"), ("Workforce analysis", DASH, "Headcount and payroll cost")],
    "Work and service": [("Projects and tasks", LATER, "Plans, owners and dates"), ("Production", LATER, "Work orders and material needs"), ("Quality checks", LATER, "Inspections and rejections"), ("Maintenance", LATER, "Machine service and breakdowns"), ("Customer support", LATER, "Tickets and response times")],
    "Energy and power": [(a, READY, b) for a, b in [("Site progress", "Foundation, erection and stringing by tower"), ("Site material", "Sent, used, left and lost"), ("Subcontractor bills", "Measured work, retention and advances"), ("Right of way", "Land permission and compensation"), ("Client bills and claims", "Milestones, delays and extra work"),
                         ("Tender assistant", "Key clauses and questions, with ChromaDB"), ("Safety", "Permits, incidents and inspections"), ("Machines and vehicles", "Use, fuel and service"), ("Tower factory", "Fabrication to dispatch"), ("Bank guarantees", "Expiry and renewals")]],
    "Every department": [("AI assistant", READY, "Ask about your data and documents"), ("Alerts", READY, "What needs action today"), ("Documents", LATER, "Store, share and find files"), ("Approvals", LATER, "One place to approve everything"), ("Compliance calendar", LATER, "Licences, renewals and filing dates"), ("Users and access", LATER, "Logins and permissions")],
}


def catalogue():
    look.header("All apps", "The apps most businesses need, whatever the industry, and what is ready in NeevOne")
    flat = [x for v in CATALOGUE.values() for x in v]
    ui.kpis(("Apps in the list", f"{len(flat)}"), ("Ready to use", f"{sum(x[1] == READY for x in flat)}"), ("Dashboard ready", f"{sum(x[1] == DASH for x in flat)}"), ("Planned", f"{sum(x[1] == LATER for x in flat)}"))
    for g, v in CATALOGUE.items():
        st.subheader(g); st.dataframe(pd.DataFrame(v, columns=["App", "Status", "What it does"]), width="stretch", hide_index=True)
