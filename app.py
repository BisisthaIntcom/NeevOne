"""NeevOne: business apps and dashboards for companies that don't use SAP. Run with: streamlit run app.py"""
from pathlib import Path

import pandas as pd
import streamlit as st

from core import look, ui
from views import analytics as A
from views import apps as W
from views import assistant, start
from views import energy as E
from views import procurement as P

st.set_page_config(page_title=ui.NAME, page_icon=":material/foundation:", layout="wide")
pg = lambda f, title, icon, path, **k: st.Page(f, title=title, icon=f":material/{icon}:", url_path=path, **k)
data = pg(start.data, "Your data", "upload_file", "data")
nav = {
    "Start": [pg(start.home, "Home", "home", "home", default=True), data, pg(assistant.chat, "Assistant", "forum", "assistant"), pg(W.catalogue, "All apps", "apps", "all-apps")],
    "Apps": [pg(W.vendors, "Vendor management", "storefront", "vendors"), pg(W.invoices, "Invoice management", "receipt_long", "invoices"), pg(W.inventory, "Inventory", "inventory_2", "inventory"), pg(W.warehouse, "Warehouse", "warehouse", "warehouse")],
    "Buying dashboards": [pg(P.suppliers, "Suppliers", "verified_user", "suppliers"), pg(P.purchase_to_pay, "Purchase to pay", "sync_alt", "purchase-to-pay"), pg(P.contracts, "Contracts", "contract", "contracts"), pg(P.spend, "Spend", "payments", "spend")],
    "Business dashboards": [pg(A.budget, "Budget and actuals", "account_balance", "budget"), pg(A.costs, "Cost planning", "savings", "costs"), pg(A.sales, "Sales", "trending_up", "sales"), pg(A.profit, "Profitability", "percent", "profitability"),
                            pg(A.supplier_performance, "Supplier performance", "local_shipping", "supplier-performance"), pg(A.stock, "Stock and demand", "stacked_bar_chart", "stock"), pg(A.group, "Group results", "corporate_fare", "group"),
                            pg(A.workforce, "Workforce", "groups", "workforce"), pg(A.alerts, "KPIs and alerts", "notifications", "alerts"), pg(A.predict, "Forecast", "timeline", "forecast")],
    "Energy and power": [pg(E.progress, "Site progress", "cell_tower", "site-progress"), pg(E.material, "Site material", "construction", "site-material"), pg(E.subcontractors, "Subcontractor bills", "engineering", "subcontractor-bills"), pg(E.land, "Right of way", "landscape", "right-of-way"),
                         pg(E.client, "Client bills and claims", "request_quote", "client-bills"), pg(E.tender, "Tender assistant", "gavel", "tender-assistant"), pg(E.safety, "Safety", "health_and_safety", "safety"), pg(E.machines, "Machines and vehicles", "front_loader", "machines"),
                         pg(E.factory, "Tower factory", "factory", "tower-factory"), pg(E.guarantees, "Bank guarantees", "account_balance_wallet", "bank-guarantees")],
}
st.session_state.nav, st.session_state.data_page = nav, data
ui.tables()
look.styles()
st.logo(str(Path(__file__).with_name("assets") / "logo.svg"), size="large")
page = st.navigation(nav, position="top")
a, b = st.columns([5, 1], vertical_alignment="center")
a.caption(f"{st.session_state.info.get('company') or 'No company loaded'}" + (" · Online demo. Everyone with this link shares the same made-up data, so don't enter anything private." if ui.DEMO else ""))
b.date_input("Show figures as of", pd.Timestamp.today().date(), key="as_of", format="DD/MM/YYYY", label_visibility="collapsed", help="Show figures as of this date")
page.run()
