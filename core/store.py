"""Reading files, matching columns, checking rows, and keeping the data on this computer."""
import io
import json
import re
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

from core.schema import TABLES

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DB = DATA / "neevone.db"
DOC_DIR = DATA / "documents"


def _key(s) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def read_file(name: str, raw: bytes, sheet=None) -> pd.DataFrame:
    """Everything is read as text first, so codes such as 00123 keep their zeros."""
    if name.lower().endswith((".xlsx", ".xlsm")):
        return pd.read_excel(io.BytesIO(raw), sheet_name=sheet or 0, dtype=object)
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return pd.read_csv(io.BytesIO(raw), dtype=str, encoding=enc, sep=None, engine="python")
        except UnicodeDecodeError:
            continue
    raise ValueError("Could not read this file. Save it as CSV (UTF-8) or Excel and try again.")


def sheets(raw: bytes) -> list:
    return pd.ExcelFile(io.BytesIO(raw)).sheet_names


def guess_mapping(table: str, headers) -> dict:
    """field -> column in the file, or None. Exact names win over other known names; a column is used once."""
    left, out = list(headers), {}
    cols = TABLES[table].cols
    for rank in range(2):
        for col in cols:
            if col.name in out:
                continue
            names = [col.name, col.label] if rank == 0 else list(col.aliases)
            for n in names:
                hit = next((h for h in left if _key(h) == _key(n)), None)
                if hit is not None:
                    out[col.name] = hit
                    left.remove(hit)
                    break
    return {col.name: out.get(col.name) for col in cols}


def _number(s: pd.Series) -> pd.Series:
    t = s.astype(str).str.strip()
    neg = t.str.match(r"^\(.*\)$") | t.str.contains(r"(?i)\bcr\.?$", na=False)
    t = t.str.replace(r"(?i)₹|rs\.?|inr|,|\s|\(|\)|dr\.?$|cr\.?$", "", regex=True)
    n = pd.to_numeric(t, errors="coerce")
    return n.where(~neg, -n)


def _date(s: pd.Series) -> pd.Series:
    """Indian day-first dates, ISO dates, month names and Excel dates."""
    def one(v):
        if v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() in ("", "nan", "NaT", "None"):
            return pd.NaT
        if hasattr(v, "year"):
            return pd.Timestamp(v)
        t = str(v).strip()
        iso = bool(re.match(r"^\d{4}-\d{1,2}", t))
        try:
            return pd.Timestamp(pd.to_datetime(t, dayfirst=not iso)).tz_localize(None)
        except (ValueError, TypeError, OverflowError):
            return pd.NaT
    return pd.to_datetime(s.map(one))


def clean(table: str, raw: pd.DataFrame, mapping: dict):
    """Returns (good rows, problems). Rows with problems are left out, and each one is explained."""
    t = TABLES[table]
    missing = [col.label for col in t.cols if col.required and not mapping.get(col.name)]
    if missing:
        raise ValueError("Match these columns first: " + ", ".join(missing))
    out, bad = pd.DataFrame(index=raw.index), []
    for col in t.cols:
        src = mapping.get(col.name)
        if not src:
            out[col.name] = pd.Series(pd.NaT if col.kind == "date" else None, index=raw.index,
                                      dtype="datetime64[ns]" if col.kind == "date" else
                                      "float64" if col.kind == "number" else "object")
            continue
        s = raw[src]
        blank = s.isna() | s.astype(str).str.strip().isin(["", "nan", "None", "NaT"])
        if col.kind == "number":
            v = _number(s).astype("float64")
        elif col.kind == "date":
            v = _date(s)
        elif col.kind == "flag":
            v = s.astype(str).str.strip().str.lower().map(
                lambda x: "Yes" if x in ("y", "yes", "true", "1", "1.0", "micro", "small") else "No")
        else:
            v = s.astype(str).str.strip().str.replace(r"\.0$", "", regex=True).where(~blank, None)
        if col.kind in ("number", "date"):
            for i in raw.index[v.isna() & ~blank]:
                bad.append((i, f"{col.label}: cannot read '{s[i]}'"))
        if col.required:
            for i in raw.index[blank]:
                bad.append((i, f"{col.label} is empty"))  # each problem is listed with its row
        out[col.name] = v
    if t.unique:
        keys = [k for k in t.unique if mapping.get(k)]
        for i in out.index[out.duplicated(keys, keep="first")]:
            bad.append((i, "Repeats an earlier row"))
    if table == "finance":
        kind = out["type"].astype(str).str.lower()
        out["type"] = kind.map(lambda x: "Revenue" if x.startswith(("rev", "inc", "sale")) else
                               "Cost" if x.startswith(("cost", "exp")) else None)
        for i in out.index[out["type"].isna()]:
            bad.append((i, "Revenue or Cost: use one of those two words"))
    if "month" in out:
        out["month"] = out["month"].dt.to_period("M").dt.to_timestamp()
    probs = pd.DataFrame([{"Row in file": int(raw.index.get_loc(i)) + 2, "Problem": p} for i, p in bad],
                         columns=["Row in file", "Problem"]).sort_values("Row in file")
    return out.drop(index=list({i for i, _ in bad})).reset_index(drop=True), probs


def template(table: str) -> bytes:
    """An Excel template with the right headings and three sample rows."""
    from core.sample import make
    t = TABLES[table]
    df = make()[table].head(3).rename(columns={col.name: col.label for col in t.cols})
    for col in df.columns:
        if str(df[col].dtype).startswith("datetime"):
            df[col] = df[col].dt.strftime("%d-%m-%Y")
    buf = io.BytesIO()
    df.to_excel(buf, index=False, sheet_name=t.label[:31])
    return buf.getvalue()


def _db():
    DATA.mkdir(parents=True, exist_ok=True)
    return closing(sqlite3.connect(DB, timeout=20))


def save(tables: dict, company=None, sample=None):
    """Write whole tables and the company details in one step, so a failure leaves the old data in place."""
    with _db() as con, con:
        for k, df in tables.items():
            cols = TABLES[k].cols
            d = df.reindex(columns=[c.name for c in cols]).copy()
            for c in cols:
                if c.kind == "date":
                    d[c.name] = pd.to_datetime(d[c.name]).dt.strftime("%Y-%m-%d")
            kinds = {c.name: "REAL" if c.kind == "number" else "TEXT" for c in cols}
            con.execute(f'DROP TABLE IF EXISTS "{k}"')
            con.execute(f'CREATE TABLE "{k}" (' + ", ".join(f'"{n}" {ty}' for n, ty in kinds.items()) + ")")
            rows = d.astype(object).where(d.notna(), None).values.tolist()
            con.executemany(f'INSERT INTO "{k}" VALUES ({", ".join("?" * len(cols))})', rows)
        con.execute("CREATE TABLE IF NOT EXISTS app_info (name TEXT PRIMARY KEY, value TEXT)")
        for n, v in (("company", company), ("sample", None if sample is None else json.dumps(sample))):
            if v is not None:
                con.execute("INSERT OR REPLACE INTO app_info VALUES (?, ?)", (n, v))


def load():
    """(tables, info)."""
    if not DB.exists():
        return {}, {}
    out = {}
    with _db() as con:
        have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        info = dict(con.execute("SELECT name, value FROM app_info")) if "app_info" in have else {}
        for k, t in TABLES.items():
            if k in have:
                df = pd.read_sql_query(f'SELECT * FROM "{k}"', con)
                for c in t.cols:
                    df[c.name] = (pd.to_datetime(df[c.name]) if c.kind == "date" else df[c.name].astype("float64")
                                  if c.kind == "number" else df[c.name].astype(object))
                out[k] = df
    return out, {"company": info.get("company", ""), "sample": json.loads(info.get("sample", "false"))}


def next_no(series, prefix: str, width=5) -> str:
    """The next free number, such as PO-00042."""
    n = pd.to_numeric(pd.Series(series, dtype=object).astype(str).str.extract(rf"^{re.escape(prefix)}(\d+)$")[0], errors="coerce").max()
    return f"{prefix}{int(0 if pd.isna(n) else n) + 1:0{width}d}"


def reset(documents=True):
    """Delete the tables, and the documents too unless told not to. Only ever touches this app's own data folder."""
    if DB.exists():
        DB.unlink()
    if documents and DOC_DIR.exists():
        shutil.rmtree(DOC_DIR)
