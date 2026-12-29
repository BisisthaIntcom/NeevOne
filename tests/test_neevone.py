import io
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import metrics as M
from core import rag, sample, store
from core.schema import TABLES

D = pd.Timestamp


@pytest.fixture(autouse=True)
def own_folder(tmp_path, monkeypatch):
    """Tests never touch real data."""
    monkeypatch.setattr(store, "DATA", tmp_path); monkeypatch.setattr(store, "DB", tmp_path / "x.db"); monkeypatch.setattr(store, "DOC_DIR", tmp_path / "docs")
    monkeypatch.setattr(rag, "DOC_DIR", tmp_path / "docs"); monkeypatch.setattr(rag, "CHROMA", tmp_path / "chroma"); monkeypatch.setattr(rag, "_embedder", rag.WordVectors())
    for k in ("AI_PROVIDER", "GROK_API_KEY", "OPENAI_API_KEY"): monkeypatch.delenv(k, raising=False)


def small():
    o = pd.DataFrame([("P1", D("2026-01-05"), "S1", "Bolt", 100., 10.), ("P2", D("2026-01-06"), "S2", "Bolt", 50., 12.)], columns=["po_no", "po_date", "supplier_id", "item", "qty", "unit_price"]).assign(category="Parts", due_date=D("2026-01-20"))
    r = pd.DataFrame([("G1", "P1", "Bolt", D("2026-01-18"), 60.), ("G2", "P1", "Bolt", D("2026-01-25"), 40.)], columns=["receipt_no", "po_no", "item", "receipt_date", "qty_received"])
    i = pd.DataFrame([("A", "S1", "P1", 60., 10.), ("B", "S1", "P1", 40., 11.), ("B", "S1", "P1", 40., 11.), ("C", "S1", "P1", 10., 10.), ("D", "S2", "P2", 50., 12.), ("E", "S2", None, 5., 12.)],
                     columns=["invoice_no", "supplier_id", "po_no", "qty_billed", "unit_price"]).assign(item="Bolt", invoice_date=pd.date_range("2026-02-01", periods=6), due_date=D("2026-03-01"), paid_date=pd.NaT)
    return dict(orders=o, receipts=r, invoices=i)


def test_invoice_matching():
    m = M.match_invoices(small()).set_index("row")
    assert m.result.tolist() == ["Matched", "Price too high", "Possible duplicate", "Billed more than received", "Nothing received", "No matching order"]
    assert m.at_risk.tolist() == [0, 40, 440, 100, 600, 60]


def test_price_gap_and_delivery():
    g = M.price_gaps(M.order_values(small())); assert g.saving.iloc[0] == pytest.approx(100) and g.cheapest.iloc[0] == "S1"
    d = M.deliveries(small(), "2026-02-10").set_index("po_no"); assert d.days_late["P1"] == 5 and d.overdue["P2"]


def test_contract_cover_uses_dates():
    t = small(); t["contracts"] = pd.DataFrame([dict(contract_id="C1", supplier_id="S1", title="x", category=None, start_date=D("2025-01-01"), end_date=D("2026-01-05"), value=500., auto_renew="No")])
    assert M.contract_cover(t, None, None).covered.tolist() == [True, False]
    assert M.contracts(t, "2025-12-20").iloc[0][["state", "used"]].tolist() == ["Ends in 30 days", 0]


@pytest.mark.parametrize("n,s", [(0, "₹0"), (999, "₹999"), (12345, "₹12,345"), (99999, "₹99,999"), (150000, "₹1.50 L"), (-25000000, "-₹2.50 Cr"), (None, "–")])
def test_money(n, s): assert M.money(n) == s


def test_financial_year(): assert M.fy_label("2026-03-31") == "2025-26" and M.fy_label("2026-04-01") == "2026-27"


def test_messy_upload():
    raw = "Vendor Code,Party Name,GST No,Registration Date\n001,Asha Traders,27ABCDE1234F1Z5,05/04/2026\n001,Copy,,\n003,,x,\n004,Bala & Co,,2026-04-09\n005,Bad date,,99/99/2026\n"
    df = store.read_file("a.csv", raw.encode()); mp = store.guess_mapping("suppliers", df.columns); good, bad = store.clean("suppliers", df, mp)
    assert good.supplier_id.tolist() == ["001", "004"] and good.applied_on.tolist() == [D("2026-04-05"), D("2026-04-09")] and sorted(bad["Row in file"]) == [3, 4, 6]


def test_numbers(): assert store._number(pd.Series(["₹1,25,000.50", "(500)", "Rs. 40", "1200 Cr", "abc"])).tolist()[:4] == [125000.5, -500, 40, -1200]


def test_templates_load_back():
    for k in TABLES:
        df = store.read_file("t.xlsx", store.template(k)); good, bad = store.clean(k, df, store.guess_mapping(k, df.columns)); assert len(good) == 3 and bad.empty, k


def test_save_and_load():
    t = sample.make("2026-12-29"); store.save(t, "A", True); u, info = store.load()
    assert info == {"company": "A", "sample": True} and M.alerts(u, "2026-12-29").equals(M.alerts(t, "2026-12-29"))
    store.reset(); assert store.load() == ({}, {})


def test_stock_never_negative_and_totals_agree():
    t = sample.make("2026-12-29"); assert (M.on_hand(t, ("warehouse", "bin", "item")).qty >= 0).all()
    assert M.on_hand(t).qty.sum() == M.on_hand(t, ("warehouse", "bin")).qty.sum()


def test_forecast_straight_line():
    y = pd.Series(range(100, 220, 10), index=pd.date_range("2025-01-01", periods=12, freq="MS"), dtype=float); p, err = M.forecast(y, 3); assert p.forecast.round(3).tolist() == [220, 230, 240] and err < 1e-9


QS = {"Who are my biggest suppliers?": "Top suppliers by spend", "Which contracts expire soon?": "Contracts ending soon", "How can I save money?": "Savings from price gaps", "Tell me about Omkar Bearings": "Omkar Bearings", "are any items running out": "Inventory to reorder",
      "how does the risk score work": "How the supplier risk score works", "How much did we overspend on electricity?": "Costs over budget", "What will sales be next month?": "Sales forecast", "payment rules for small vendors": "Paying micro and small enterprises on time",
      "Which vendor is most risky?": "High-risk suppliers", "What is my profit this year?": "Budget against actual", "how many staff do we have": "Workforce"}


def test_search_and_documents():
    t = sample.make("2026-12-29"); rag.add_document("Travel policy.txt", b"Hotel stays are allowed up to 4500 rupees a night in metro cities. Keep the bill."); ix = rag.Index(rag.corpus(t, "2026-12-29"))
    miss = {q: [h["title"] for h in ix.search(q)][:2] for q, want in QS.items() if want not in [h["title"] for h in ix.search(q)][:2]}; assert not miss
    r = rag.answer(ix, "What is the hotel limit in metro cities?"); assert "4500" in r["text"] and not r["ai"]
    n = ix.col.count(); assert rag.Index(rag.corpus(t, "2026-12-29")).col.count() == n
    (store.DOC_DIR / "Travel policy.txt.txt").unlink(); assert rag.Index(rag.corpus(t, "2026-12-29")).col.count() == n - 1


def test_energy_numbers():
    from core import energy as X
    t = X.sample("2026-12-29"); b = X.bills(t).set_index("bill_no")
    assert b.pay["RA-002"] == 9 * 182000 * .95 - 150000 and b.cut["RA-002"] == 2 * 182000 and pd.isna(b.pay["RA-006"])
    m = X.material(t).set_index(["site", "material"]); assert m.missing[("Section B store", "Cement")] == 360 and m.cost[("Section B store", "Cement")] == pytest.approx((360 - 138) * 395)
    assert X.guarantees(t, "2026-12-29").state.tolist() == ["Expired", "Ends in 30 days", "Ends in 90 days", "Live", "Live"]
    x = X.towers(t, "2026-12-29"); assert x.held.sum() == 6 and (x.erected.dropna() >= x.foundation[x.erected.notna()]).all()


def test_tender_review():
    from core import energy as X
    ix = rag.Index([dict(title=f"Part {n}", page="t", text=c, kind="file") for n, c in enumerate(X.clauses(X.TENDER), 1)], "tender", memory=True); r = {a: b for a, b, _ in X.review(ix)}
    for k, w in {"Penalty for delay": "0.5%", "Bid security (EMD)": "25 lakh", "Completion time": "24 months", "Defect liability": "12 months", "Payment terms": "45 days", "Price variation": "index", "Who can bid": "100 km", "Last date to submit": "28th"}.items(): assert w in r[k], (k, r[k])
    assert r["Disputes"] is None
    for q, w in {"What is the penalty for delay?": "0.5%", "How much is the EMD?": "25 lakh", "Who pays for right of way?": "crop compensation", "What is the warranty period?": "12 months", "How long do we have to finish the work?": "24 months"}.items(): assert w in rag.answer(ix, q)["text"], q
    assert len(X.clauses("1. Scope of the work covers the whole line and its towers.\n1.1 Disputes go to arbitration in the city named in the contract form.")) == 2


def test_every_tile_has_a_number():
    from core import tiles
    t = sample.make("2026-12-29"); n = tiles.numbers(t, "2026-12-29"); assert len(n) == 28 and all(str(v[0]) not in ("", "–", "nan") for v in n.values())
    assert set(tiles.numbers({}, "2026-12-29")) == {"tender-assistant"}
