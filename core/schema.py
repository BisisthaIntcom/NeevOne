"""The tables the app understands. No system-specific names, so any export can be matched to them."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Col:
    name: str
    label: str
    kind: str = "text"        # text | number | date | flag
    required: bool = False
    aliases: tuple = ()


@dataclass(frozen=True)
class Table:
    key: str
    label: str
    about: str
    cols: tuple
    unique: tuple = ()


def c(name, label, kind="text", req=False, *aliases):
    return Col(name, label, kind, req, aliases)


TABLES = {t.key: t for t in [
    Table("suppliers", "Suppliers", "One row for each supplier", (
        c("supplier_id", "Supplier code", "text", True, "vendor code", "vendor id", "party code", "supplier no", "ledger code"),
        c("name", "Supplier name", "text", True, "vendor name", "party name", "vendor", "supplier", "ledger name"),
        c("category", "Category", "text", False, "group", "vendor group", "type"),
        c("city", "City", "text", False, "location", "place"),
        c("gstin", "GSTIN", "text", False, "gst no", "gst number", "gstin uin"),
        c("msme", "Micro or small enterprise", "flag", False, "msme", "udyam"),
        c("status", "Status", "text", False, "approval status", "vendor status"),
        c("applied_on", "Applied on", "date", False, "registration date", "created on", "created date"),
        c("approved_on", "Approved on", "date", False, "approval date"),
    ), ("supplier_id",)),
    Table("orders", "Purchase orders", "One row for each item on a purchase order", (
        c("po_no", "PO number", "text", True, "purchase order", "order no", "po", "purchase order number", "voucher no"),
        c("po_date", "PO date", "date", True, "order date", "date", "voucher date"),
        c("supplier_id", "Supplier code", "text", True, "vendor code", "vendor id", "party code"),
        c("item", "Item", "text", True, "item name", "product", "description", "stock item"),
        c("category", "Category", "text", False, "item group", "stock group", "group"),
        c("qty", "Quantity ordered", "number", True, "quantity", "qty", "ordered qty"),
        c("unit_price", "Unit price (before GST)", "number", True, "rate", "price", "unit rate"),
        c("due_date", "Delivery due date", "date", False, "expected date", "delivery date", "due on"),
    ), ("po_no", "item")),
    Table("receipts", "Goods receipts", "One row for each delivery of an item", (
        c("receipt_no", "Receipt number", "text", True, "grn", "grn no", "goods receipt", "receipt note no"),
        c("po_no", "PO number", "text", True, "purchase order", "order no", "po"),
        c("item", "Item", "text", True, "item name", "product", "description", "stock item"),
        c("receipt_date", "Receipt date", "date", True, "grn date", "received on", "voucher date", "date"),
        c("qty_received", "Quantity received", "number", True, "received qty", "quantity", "qty", "accepted qty"),
    ), ("receipt_no", "po_no", "item")),
    Table("invoices", "Supplier invoices", "One row for each item on a supplier invoice", (
        c("invoice_no", "Invoice number", "text", True, "bill no", "bill number", "supplier invoice no", "invoice"),
        c("supplier_id", "Supplier code", "text", True, "vendor code", "vendor id", "party code"),
        c("po_no", "PO number", "text", False, "purchase order", "order no", "po"),
        c("item", "Item", "text", True, "item name", "product", "description", "stock item"),
        c("invoice_date", "Invoice date", "date", True, "bill date", "voucher date", "date"),
        c("qty_billed", "Quantity billed", "number", True, "billed qty", "quantity", "qty"),
        c("unit_price", "Unit price (before GST)", "number", True, "rate", "price"),
        c("due_date", "Payment due date", "date", False, "due on", "due"),
        c("paid_date", "Paid on", "date", False, "payment date", "paid"),
    )),
    Table("contracts", "Contracts", "One row for each supplier contract", (
        c("contract_id", "Contract number", "text", True, "agreement no", "contract no", "contract id"),
        c("supplier_id", "Supplier code", "text", True, "vendor code", "vendor id", "party code"),
        c("title", "Title", "text", False, "description", "subject"),
        c("category", "Category", "text", False, "group"),
        c("start_date", "Start date", "date", True, "valid from", "from date"),
        c("end_date", "End date", "date", True, "valid to", "expiry date", "to date"),
        c("value", "Contract value", "number", True, "amount", "limit"),
        c("auto_renew", "Renews automatically", "flag", False, "auto renewal"),
    ), ("contract_id",)),
    Table("finance", "Budget and actuals", "One row for each month, entity, cost centre and account", (
        c("month", "Month", "date", True, "period", "date"),
        c("entity", "Company or branch", "text", False, "company", "branch", "business unit"),
        c("cost_centre", "Cost centre", "text", True, "cost center", "department"),
        c("account", "Account", "text", True, "ledger", "account name", "gl account"),
        c("type", "Revenue or Cost", "text", True, "account type", "nature"),
        c("budget", "Budget", "number", True, "plan", "budget amount"),
        c("actual", "Actual", "number", False, "actual amount", "amount", "closing balance"),
    ), ("month", "entity", "cost_centre", "account")),
    Table("sales", "Sales", "One row for each item sold", (
        c("sale_date", "Sale date", "date", True, "invoice date", "voucher date", "bill date", "date", "order date"),
        c("sale_no", "Sales invoice number", "text", True, "invoice no", "bill no", "order no", "voucher no"),
        c("customer", "Customer", "text", True, "customer name", "party name", "buyer"),
        c("segment", "Customer segment", "text", False, "customer group", "channel"),
        c("region", "Region", "text", False, "state", "zone"),
        c("product", "Product", "text", True, "item", "item name", "stock item"),
        c("entity", "Company or branch", "text", False, "company", "branch"),
        c("revenue", "Revenue (before GST)", "number", True, "taxable value", "net amount", "sales value", "amount"),
        c("cost", "Cost of goods", "number", False, "cogs", "cost value", "cost"),
    )),
    Table("stock", "Stock by month", "One row for each item and month", (
        c("month", "Month", "date", True, "period", "date"),
        c("item", "Item", "text", True, "item name", "stock item", "product"),
        c("forecast", "Forecast demand", "number", False, "planned demand"),
        c("demand", "Actual demand", "number", True, "issued", "consumption", "sales qty", "outward qty"),
        c("fulfilled", "Demand supplied", "number", False, "supplied qty", "delivered qty"),
        c("closing_qty", "Closing stock", "number", True, "closing quantity", "balance qty", "stock on hand"),
        c("unit_cost", "Unit cost", "number", True, "rate", "cost"),
    ), ("month", "item")),
    Table("people", "Workforce", "One row for each month and department", (
        c("month", "Month", "date", True, "period", "date"),
        c("department", "Department", "text", True, "cost centre", "dept"),
        c("planned", "Planned headcount", "number", True, "budgeted headcount", "sanctioned"),
        c("headcount", "Actual headcount", "number", True, "employees", "strength", "head count"),
        c("payroll", "Payroll cost", "number", True, "salary cost", "gross salary", "ctc"),
        c("leavers", "People who left", "number", False, "exits", "resignations"),
    ), ("month", "department")),
    Table("intercompany", "Sales between group companies", "One row for each month and pair of companies", (
        c("month", "Month", "date", True, "period", "date"),
        c("seller", "Selling company", "text", True, "from company", "from entity"),
        c("buyer", "Buying company", "text", True, "to company", "to entity"),
        c("seller_amount", "Amount in seller's books", "number", True, "from amount", "sale amount"),
        c("buyer_amount", "Amount in buyer's books", "number", True, "to amount", "purchase amount"),
    )),
    Table("items", "Item list", "One row for each item you keep in stock", (
        c("item", "Item", "text", True, "item name", "stock item", "product", "description"),
        c("category", "Category", "text", False, "item group", "stock group", "group"),
        c("unit", "Unit", "text", False, "uom", "units"),
        c("reorder_level", "Reorder when below", "number", False, "reorder level", "minimum stock", "min qty"),
        c("reorder_qty", "Usual order quantity", "number", False, "reorder qty", "order quantity"),
        c("unit_cost", "Unit cost", "number", False, "rate", "cost", "standard cost"),
    ), ("item",)),
    Table("moves", "Stock movements", "One row each time stock comes in, goes out or moves", (
        c("move_no", "Movement number", "text", True, "voucher no", "entry no", "document no"),
        c("move_date", "Date", "date", True, "movement date", "voucher date"),
        c("item", "Item", "text", True, "item name", "stock item", "product"),
        c("warehouse", "Warehouse", "text", True, "godown", "location", "store"),
        c("bin", "Rack or bin", "text", False, "rack", "shelf"),
        c("qty", "Quantity (minus means out)", "number", True, "quantity", "qty"),
        c("kind", "Kind", "text", False, "movement type", "type"),
        c("reference", "Reference", "text", False, "ref no", "po number", "remarks"),
    ), ("move_no",)),

    # Energy and power projects
    Table("towers", "Tower progress", "One row for each tower location on a line", (
        c("tower_no", "Tower number", "text", True, "location no", "tower"),
        c("project", "Project", "text", True, "line", "project name"),
        c("section", "Section", "text", False, "stretch", "package"),
        c("lat", "Latitude", "number", False, "lat"),
        c("lon", "Longitude", "number", False, "long", "lng"),
        c("planned", "Planned finish", "date", False, "target date", "planned date"),
        c("foundation", "Foundation done", "date", False, "foundation date"),
        c("erected", "Tower erected", "date", False, "erection date"),
        c("strung", "Wire strung", "date", False, "stringing date"),
    ), ("project", "tower_no")),
    Table("site_material", "Site material", "One row for each material at each site", (
        c("site", "Site", "text", True, "store", "location"),
        c("material", "Material", "text", True, "item", "item name"),
        c("unit", "Unit", "text", False, "uom"),
        c("sent", "Sent to site", "number", True, "issued", "received qty"),
        c("used", "Used in work", "number", True, "consumed", "consumption"),
        c("counted", "Counted at site", "number", True, "balance", "physical stock"),
        c("allowed", "Allowed wastage %", "number", False, "wastage allowed"),
        c("rate", "Rate", "number", False, "unit price", "unit cost"),
    ), ("site", "material")),
    Table("sub_bills", "Subcontractor bills", "One row for each running bill", (
        c("bill_no", "Bill number", "text", True, "ra bill no", "invoice no"),
        c("subcontractor", "Subcontractor", "text", True, "contractor", "party name"),
        c("work", "Work", "text", True, "description", "activity"),
        c("billed_qty", "Quantity billed", "number", True, "claimed qty"),
        c("measured_qty", "Quantity measured", "number", False, "certified qty", "checked qty"),
        c("rate", "Rate", "number", True, "unit rate"),
        c("retention", "Retention %", "number", False, "retention"),
        c("advance", "Advance to recover", "number", False, "advance recovery"),
        c("bill_date", "Bill date", "date", True, "date"),
        c("status", "Status", "text", False, "bill status"),
    ), ("bill_no",)),
    Table("land", "Right of way", "One row for each location that needs land permission", (
        c("location", "Tower or span", "text", True, "tower number", "location no"),
        c("village", "Village", "text", False, "area", "place"),
        c("issue", "Issue", "text", False, "reason", "type"),
        c("status", "Status", "text", True, "stage"),
        c("since", "Open since", "date", True, "date", "raised on"),
        c("agreed", "Compensation agreed", "number", False, "compensation"),
        c("paid", "Compensation paid", "number", False, "amount paid"),
    ), ("location",)),
    Table("claims", "Client bills and claims", "One row for each bill or claim to the client", (
        c("ref", "Reference", "text", True, "bill no", "claim no"),
        c("project", "Project", "text", True, "project name"),
        c("kind", "Kind", "text", True, "type"),
        c("about", "About", "text", False, "description"),
        c("amount", "Amount claimed", "number", True, "claimed", "bill amount"),
        c("approved", "Amount approved", "number", False, "certified", "certified amount"),
        c("received", "Amount received", "number", False, "paid"),
        c("sent_on", "Sent on", "date", True, "submitted on", "bill date", "date"),
        c("status", "Status", "text", False),
    ), ("ref",)),
    Table("safety", "Safety records", "One row for each permit, incident, inspection or training", (
        c("ref", "Reference", "text", True, "record no"),
        c("day", "Date", "date", True, "record date"),
        c("site", "Site", "text", True, "location"),
        c("kind", "Kind", "text", True, "type"),
        c("severity", "Severity", "text", False, "risk"),
        c("about", "What", "text", False, "description", "details"),
        c("due", "Action due", "date", False, "due date"),
        c("status", "Status", "text", True),
    ), ("ref",)),
    Table("machines", "Machines and vehicles", "One row for each machine", (
        c("machine", "Machine", "text", True, "asset", "vehicle no", "equipment"),
        c("kind", "Kind", "text", False, "type"),
        c("site", "Site", "text", False, "location"),
        c("worked", "Hours worked this month", "number", True, "running hours"),
        c("idle", "Hours idle this month", "number", False, "idle hours"),
        c("fuel", "Fuel this month, litres", "number", False, "diesel", "fuel"),
        c("usual_fuel", "Usual litres per hour", "number", False, "standard fuel"),
        c("meter", "Hour meter", "number", False, "hmr"),
        c("service_at", "Next service at", "number", False, "service due hours"),
    ), ("machine",)),
    Table("factory", "Tower factory", "One row for each production lot", (
        c("lot", "Lot", "text", True, "lot no", "work order"),
        c("project", "Project", "text", False),
        c("tower_type", "Tower type", "text", False, "type"),
        c("ordered", "Ordered, tonnes", "number", True, "order qty"),
        c("fabricated", "Fabricated, tonnes", "number", False),
        c("galvanised", "Galvanised, tonnes", "number", False),
        c("tested", "Passed testing, tonnes", "number", False, "inspected"),
        c("dispatched", "Dispatched, tonnes", "number", False),
        c("needed_by", "Needed by", "date", False, "due date"),
    ), ("lot",)),
    Table("guarantees", "Bank guarantees", "One row for each guarantee", (
        c("bg_no", "Guarantee number", "text", True, "bg number"),
        c("bank", "Bank", "text", False),
        c("kind", "Kind", "text", False, "type"),
        c("project", "Project", "text", False),
        c("amount", "Amount", "number", True, "bg amount"),
        c("expiry", "Expires on", "date", True, "expiry date", "valid to"),
        c("status", "Status", "text", False),
    ), ("bg_no",)),
]}
ENERGY = ("towers", "site_material", "sub_bills", "land", "claims", "safety", "machines", "factory", "guarantees")
