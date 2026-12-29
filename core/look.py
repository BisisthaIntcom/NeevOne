"""The look of the app: dark top bar, blue headers, white cards and number tiles."""
from html import escape

import streamlit as st

GROUP = {"Start": "#0a6ed1", "Apps": "#0a6ed1", "Buying dashboards": "#107e3e", "Business dashboards": "#6a3fa0", "Energy and power": "#c35b00"}
CSS = """<style>
.stApp,[data-testid=stAppViewContainer],[data-testid=stBottomBlockContainer],[data-testid=stBottom]>div{background:#f0f2f5}
[data-testid=stChatMessage]{background:#fff;border:1px solid #dde3e9;border-radius:8px;padding:14px 18px}
[data-testid=stLogo],[data-testid=stHeaderLogo]{height:32px}
[data-baseweb=select]>div,[data-testid=stTextInputRootElement],[data-testid=stDateInput] [data-baseweb=input],[data-testid=stNumberInputContainer]{background:#fff}
[data-testid=stHeader]{background:#0d1b2a;height:56px;box-shadow:0 1px 6px rgba(13,27,42,.35)}
[data-testid=stHeader] *{color:#dce8f3}
[data-testid=stToolbar]{min-height:56px}
[data-testid=stTopNavSection],[data-testid=stTopNavLink]{border-radius:6px}
[data-testid=stHeader] [data-testid=stTopNavSection]:hover,[data-testid=stHeader] a:hover{background:#1d3650}
[data-testid=stMainBlockContainer]{max-width:1400px;padding:76px 32px 60px}
/* page heading */
.hd{background:linear-gradient(120deg,#0d1b2a 0%,#0b3a6b 55%,#0a6ed1 100%);border-radius:12px;padding:24px 30px;color:#fff;margin:0}
.hd h1{font-size:30px;font-weight:400;line-height:1.15;letter-spacing:-.4px;margin:0;padding:0;color:#fff}
.hd p{font-size:15px;color:#c3dcf5;margin:6px 0 0}
.hd.big{padding:32px 36px}.hd.big h1{font-size:38px;font-weight:300}
.hs{display:flex;flex-wrap:wrap;gap:12px;margin-top:20px}.hs div{background:rgba(255,255,255,.13);border:1px solid rgba(255,255,255,.22);border-radius:8px;padding:10px 20px;min-width:130px}
.hs b{display:block;font-size:24px;font-weight:600;line-height:1.25}.hs span{font-size:13px;color:#cfe3f7}
/* cards */
[data-testid=stMetric]{background:#fff;border:1px solid #dde3e9!important;border-top:3px solid #0a6ed1!important;border-radius:8px;padding:14px 18px;box-shadow:0 1px 4px rgba(13,27,42,.06);height:100%}
[data-testid=stMetricLabel],[data-testid=stMetricLabel] *{white-space:normal!important;overflow:visible!important;text-overflow:clip!important}[data-testid=stMetricLabel] p{font-size:14px;color:#556b82;line-height:1.3}[data-testid=stMetricDelta],[data-testid=stMetricDelta] *{white-space:normal!important;overflow:visible!important}
.stHorizontalBlock:has(>.stColumn [data-testid=stMetric]) :is(.stColumn,.stVerticalBlock,.stElementContainer,.stMetric){height:100%}
[data-testid=stMetricValue]{font-size:28px;font-weight:400;color:#0d1b2a}
[data-testid=stVegaLiteChart]{background:#fff;border-radius:8px;overflow:hidden;box-shadow:0 0 0 1px #dde3e9,0 1px 4px rgba(13,27,42,.06)}
[data-testid=stDataFrame]{background:#fff;border-radius:8px;box-shadow:0 1px 4px rgba(13,27,42,.06)}
[data-testid=stForm],[data-testid=stExpander] details{background:#fff;border-color:#dde3e9;border-radius:8px}
[data-testid=stMain] h3{font-size:18px;font-weight:600;color:#1d2d3e;padding:10px 0 2px}
[data-testid=stTabs] [role=tablist]{background:#fff;border-radius:8px;padding:0 14px;border:1px solid #dde3e9}[data-testid=stTabs] [role=tab]{padding:10px 8px}[data-testid=stTabs] [role=tab] p{font-size:15px}
.stButton button,.stFormSubmitButton button,.stDownloadButton button{border-radius:6px;font-weight:500}
/* launchpad */
.gt{display:flex;align-items:center;gap:10px;font-size:19px;font-weight:600;color:#1d2d3e;margin-top:14px}.gt i{width:5px;height:22px;border-radius:3px}
[class*=st-key-tile_]{position:relative;background:#fff;border:1px solid #dde3e9;border-radius:10px;padding:16px 18px 14px;min-height:148px;gap:2px!important;box-shadow:0 1px 4px rgba(13,27,42,.07);transition:box-shadow .15s,transform .15s,border-color .15s}
[class*=st-key-tile_]:hover{box-shadow:0 8px 22px rgba(10,110,209,.18);transform:translateY(-2px);border-color:#0a6ed1}
[class*=st-key-tile_] [data-testid=stPageLink],[class*=st-key-tile_] .stElementContainer{position:static}
[class*=st-key-tile_] [data-testid=stPageLink] a{padding:0;background:none!important;position:static;gap:8px}[class*=st-key-tile_] a::after{content:"";position:absolute;inset:0;border-radius:10px}
[class*=st-key-tile_] a p{font-size:15.5px;font-weight:600;color:#1d2d3e;white-space:normal}
.tl b{display:block;font-size:30px;font-weight:300;line-height:1.2;letter-spacing:-.5px;margin-top:10px;color:#0d1b2a}.tl span{font-size:13.5px;color:#556b82}.tl .r{color:#bb0000}.tl .g{color:#107e3e}
/* to do list */
.td{background:#fff;border:1px solid #dde3e9;border-radius:10px;box-shadow:0 1px 4px rgba(13,27,42,.06)}.td div{display:grid;grid-template-columns:72px 130px minmax(0,1fr) minmax(0,.8fr);gap:14px;padding:11px 18px;border-bottom:1px solid #edf0f3;font-size:14.5px;align-items:center}.td div:last-child{border:0}
.td em{font-style:normal;font-size:12.5px;font-weight:600;text-align:center;border-radius:10px;padding:2px 0;background:#ffe3e3;color:#a30000}.td b{font-weight:600}.td span{color:#556b82}
@media(max-width:700px){.stHorizontalBlock:has(>.stColumn [data-testid=stMetric]),.stHorizontalBlock:has(>.stColumn [class*=st-key-tile_]){display:grid;grid-template-columns:1fr 1fr;gap:10px}.stHorizontalBlock:has(>.stColumn [data-testid=stMetric])>.stColumn,.stHorizontalBlock:has(>.stColumn [class*=st-key-tile_])>.stColumn{min-width:0!important;width:auto!important}[data-testid=stMetric]{padding:10px 12px}[data-testid=stMetricValue]{font-size:22px}[class*=st-key-tile_]{padding:12px;min-height:140px;height:100%}.tl b{font-size:23px}.hd.big{padding:22px}.hd.big h1{font-size:28px}.hs{display:grid;grid-template-columns:1fr 1fr;gap:8px}.hs div{min-width:0;padding:8px 12px}.hs b{font-size:19px}[data-testid=stMainBlockContainer]{padding:70px 14px 40px}.td div{grid-template-columns:64px minmax(0,1fr)}.td span,.td p{grid-column:1/-1}}
[data-testid=stSidebar]{background:#0d1b2a}[data-testid=stSidebar] *{color:#dce8f3}[data-testid=stSidebarNavLink][aria-current=page],[data-testid=stSidebarNavLink]:hover{background:#1d3650}
</style>"""


def styles():
    st.html(CSS + "<style>" + "".join(f"[class*=st-key-tile_{n}_]{{border-top:3px solid {c}}}[class*=st-key-tile_{n}_] [data-testid=stIconMaterial]{{color:{c}!important;font-size:22px}}" for n, c in enumerate(GROUP.values())) + "</style>")


def header(title, about="", stats=(), big=False):
    s = "".join(f"<div><b>{escape(str(v))}</b><span>{escape(l)}</span></div>" for l, v in stats)
    st.html(f'<div class="hd{" big" if big else ""}"><h1>{escape(title)}</h1><p>{escape(about)}</p>{f"<div class=hs>{s}</div>" if s else ""}</div>')


def group(title):
    st.html(f'<div class="gt"><i style="background:{GROUP.get(title, "#0a6ed1")}"></i>{escape(title)}</div>')


def tile(n, page, value="", note="", tone=""):
    with st.container(key=f"tile_{n}_{page.url_path or 'home'}".replace("-", "_")):
        st.page_link(page)
        st.html(f'<div class="tl"><b class="{tone}">{escape(str(value)) or "&nbsp;"}</b><span>{escape(note)}</span></div>')


def todo(rows):
    st.html('<div class="td">' + "".join(f"<div><em>{escape(r.Level)}</em><b>{escape(r.Area)}</b><p style='margin:0'>{escape(r.What)}</p><span>{escape(r.Next)}</span></div>" for r in rows) + "</div>")
