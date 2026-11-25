"""The look of the Streamlit front end: Duotone UI Redesign (Ink Rail & Warm Paper Ground).

Palette:
  - Sidebar: pitch-dark ink rail (#0e1115) with crisp white text and muted metadata.
  - Body: warm editorial paper ground (#f5f4ed) with clean white cards and hairline borders (#e3e1d5).
  - Accent: vibrant electric chartreuse / neon lime (#d2fc38) for primary CTA buttons, active pills, confidence arcs, and badges.
"""
from __future__ import annotations

import hashlib
from html import escape

TYPE_COLOR = {"invoice": "#111315", "receipt": "#111315", "cheque": "#111315", "contract": "#111315"}
TYPE_ICON = {"invoice": "🧾", "receipt": "🛒", "cheque": "🏦", "contract": "📑"}
TYPE_LABEL = {"invoice": "Invoice", "receipt": "Receipt", "cheque": "Cheque", "contract": "Contract"}

CSS = """
<style>
:root{
  --bg:#f5f4ed;
  --surface:#ffffff;
  --surface2:#faf9f5;
  --line:#e3e1d5;
  --line-dash:#dedccf;
  --text:#111315;
  --muted:#6b707b;
  --sub:#8c929d;

  --ink-rail:#0e1115;
  --ink-surface:#181c22;
  --ink-border:#222730;
  --ink-text:#ffffff;
  --ink-muted:#858d9b;
  --ink-sub:#555c68;

  --a1:#d2fc38;
  --a2:#c4ee2c;
  --a3:#b5df21;
  --ok:#d2fc38;
  --warn:#f59e0b;
  --bad:#ef4444;
  --soft-lime:#f1f9d4;
  --radius:12px;
  --grad:linear-gradient(135deg,#d2fc38 0%,#c4ee2c 100%);
  --font-mono:"JetBrains Mono","SFMono-Regular",Consolas,"Liberation Mono",Menlo,Courier,monospace;
}
@property --n{syntax:'<integer>';inherits:false;initial-value:0}
@property --p{syntax:'<number>';inherits:false;initial-value:0}

/* ---------- page ---------- */
.stApp{
  background:var(--bg)!important;
  color:var(--text)!important;
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
}
header[data-testid="stHeader"]{background:transparent}
#MainMenu,footer{visibility:hidden}
.block-container{padding-top:1.8rem;padding-bottom:4rem;max-width:1260px}
h1,h2,h3,h4{letter-spacing:-.025em;color:var(--text)}
a{color:var(--text);font-weight:600;text-decoration:underline}
a:hover{color:#000000}
hr{border-color:var(--line);opacity:.6}

/* ---------- animations ---------- */
@keyframes dm-up{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
@keyframes dm-in{from{opacity:0}to{opacity:1}}
@keyframes dm-float{0%,100%{transform:translateY(0)}50%{transform:translateY(-8px)}}
@keyframes dm-pulse{0%,100%{box-shadow:0 0 0 0 rgba(210,252,56,.45)}60%{box-shadow:0 0 0 10px rgba(210,252,56,0)}}
@keyframes dm-scan{0%{top:6%}50%{top:90%}100%{top:6%}}
@keyframes dm-shimmer{0%{background-position:-400px 0}100%{background-position:400px 0}}
@keyframes dm-spin{to{transform:rotate(360deg)}}
@keyframes dm-pop{0%{transform:scale(.7);opacity:0}70%{transform:scale(1.05)}100%{transform:scale(1);opacity:1}}
@keyframes dm-draw{to{stroke-dashoffset:0}}
@keyframes dm-count{from{--n:0}to{--n:var(--to)}}
@keyframes dm-ring{from{--p:0}to{--p:var(--to)}}
@keyframes dm-box{0%,12%{opacity:0;transform:scale(.9)}22%,88%{opacity:1;transform:none}100%{opacity:0}}
@keyframes dm-dots{0%{content:''}25%{content:'.'}50%{content:'..'}75%{content:'...'}}
@keyframes dm-cyc{0%,24%{color:#0d0f11;background:var(--a1);border-color:transparent}30%,100%{color:var(--muted);background:transparent;border-color:var(--line)}}
@keyframes dm-bar{0%{transform:translateX(-100%)}100%{transform:translateX(250%)}}

.dm-up{animation:dm-up .5s cubic-bezier(.2,.7,.2,1) both}
.dm-d1{animation-delay:.06s}.dm-d2{animation-delay:.12s}.dm-d3{animation-delay:.18s}.dm-d4{animation-delay:.24s}
[data-testid="stVerticalBlock"]>[data-testid="stElementContainer"]{animation:dm-in .25s ease both}

/* ---------- topbar & headers ---------- */
.dm-topbar{display:flex;justify-content:space-between;align-items:center;padding-bottom:1.2rem;margin-bottom:1.6rem;border-bottom:1px solid var(--line)}
.dm-breadcrumb{font-size:.76rem;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--sub)}
.dm-breadcrumb span{color:var(--line);margin:0 .35rem}
.dm-top-controls{display:flex;gap:.55rem;align-items:center}
.dm-toggle-chip{display:inline-flex;align-items:center;gap:.35rem;padding:.25rem .65rem;border-radius:9999px;font-size:.76rem;font-weight:600;background:#ffffff;border:1px solid var(--line);color:var(--muted)}
.dm-toggle-chip.on{color:var(--text);border-color:#d5d3c6}
.dm-toggle-chip .dot{width:7px;height:7px;border-radius:50%;background:#cbca1f;display:inline-block}
.dm-toggle-chip.on .dot{background:var(--a1);box-shadow:0 0 6px rgba(210,252,56,.8)}
.dm-user-pill{display:inline-flex;align-items:center;gap:.4rem;padding:.2rem .65rem .2rem .25rem;border-radius:9999px;font-size:.76rem;font-weight:700;background:#ffffff;border:1px solid var(--line);color:var(--text)}
.dm-user-pill .avatar{width:22px;height:22px;border-radius:50%;background:#0d0f11;color:#ffffff;display:grid;place-items:center;font-size:.65rem}

.dm-step-badge{display:inline-flex;align-items:center;gap:.6rem;margin-bottom:.5rem}
.dm-step-badge .badge-num{background:#0d0f11;color:#ffffff;font-size:.72rem;font-weight:800;font-family:var(--font-mono);padding:.15rem .45rem;border-radius:4px}
.dm-step-badge .badge-text{font-size:.72rem;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:var(--sub)}
.dm-page-title{font-size:2.8rem;font-weight:900;letter-spacing:-.035em;margin:0 0 .5rem;color:var(--text);line-height:1.08}
.dm-page-subtitle{color:var(--muted);font-size:1.02rem;max-width:44rem;line-height:1.45;margin:0 0 1.5rem}

/* ---------- notice banner ---------- */
.dm-notice-banner{display:flex;justify-content:space-between;align-items:center;background:var(--soft-lime);border-left:3px solid var(--a1);border-radius:6px;padding:.85rem 1.1rem;margin:1rem 0 1.8rem;color:#2c3800}
.dm-notice-content{display:flex;gap:.6rem;align-items:center;font-size:.9rem}
.dm-notice-icon{font-size:1rem;color:#5a6e00}
.dm-notice-link{color:#1a2300;font-weight:700;text-decoration:underline}
.dm-notice-tag{font-size:.68rem;font-weight:800;letter-spacing:.1em;text-transform:uppercase;color:#708415}

/* ---------- cards & layout ---------- */
.dm-card{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:1.2rem 1.4rem;box-shadow:0 1px 3px rgba(0,0,0,.02);color:var(--text)}
.dm-title{font-size:1.85rem;font-weight:900;letter-spacing:-.03em;margin:0;color:var(--text)}
.dm-sub{color:var(--muted);margin:.25rem 0 1.1rem}
.dm-muted{color:var(--muted)}
.dm-row{display:flex;gap:.75rem;flex-wrap:wrap}
.dm-grid{display:grid;gap:.9rem;grid-template-columns:repeat(auto-fit,minmax(200px,1fr))}

/* ---------- stat cards, ring, badges ---------- */
.dm-stat{display:flex;gap:.9rem;align-items:center}
.dm-stat .ico{font-size:1.4rem;width:44px;height:44px;border-radius:8px;display:grid;place-items:center;background:var(--surface2);border:1px solid var(--line);color:var(--text)}
.dm-stat .lab{font-size:.74rem;text-transform:uppercase;letter-spacing:.08em;color:var(--sub);font-weight:800}
.dm-stat .val{font-size:1.6rem;font-weight:900;line-height:1.1;color:var(--text);font-family:var(--font-mono)}
.dm-count{animation:dm-count 1.2s ease-out both;counter-reset:dmn var(--n)}
.dm-count::before{content:counter(dmn)}
.dm-count>i{display:none}

.dm-ring{--c:var(--ok);width:82px;height:82px;border-radius:50%;display:grid;place-items:center;animation:dm-ring 1.1s ease-out both;
  background:conic-gradient(var(--c) calc(var(--p)*1%),#eae8dd 0)}
.dm-ring::after{content:attr(data-label);width:66px;height:66px;border-radius:50%;background:#ffffff;display:grid;place-items:center;font-weight:900;font-size:1.15rem;color:var(--text);font-family:var(--font-mono)}
.dm-conf-center{text-align:center;line-height:1}
.dm-conf-center .num{font-size:1.4rem;font-weight:900;font-family:var(--font-mono);display:block;color:var(--text)}
.dm-conf-center .lab{font-size:.62rem;letter-spacing:.1em;color:var(--sub);font-weight:800;display:block}

.dm-badge{display:inline-flex;align-items:center;gap:.4rem;padding:.2rem .65rem;border-radius:9999px;font-size:.74rem;font-weight:800;letter-spacing:.04em;text-transform:uppercase;color:#283500;background:var(--soft-lime);border:1px solid #d4eda0}
.dm-chip{display:inline-flex;align-items:center;gap:.35rem;padding:.2rem .65rem;border-radius:9999px;font-size:.76rem;border:1px solid var(--line);background:#ffffff;color:var(--text);font-weight:600}
.dm-chip.ok{color:#283500;border-color:#d4eda0;background:var(--soft-lime)}
.dm-chip.warn{color:#8a4b00;border-color:#fae1b2;background:#fef7e8}
.dm-chip.bad{color:#9e1717;border-color:#f8c8c8;background:#fdf2f2}
.dm-avatar{border-radius:50%;display:grid;place-items:center;font-weight:800;color:#ffffff;flex:none}
.dm-brand{display:flex;align-items:center;gap:.75rem;margin-bottom:1.1rem;padding:0 .2rem}
.dm-brand-title{font-size:1.35rem;letter-spacing:-.025em;color:#ffffff;font-weight:900;display:block}
.dm-brand-sub{display:block;color:var(--ink-muted);font-size:.68rem;letter-spacing:.12em;font-weight:800;text-transform:uppercase;margin-top:-.15rem}
.dm-hub{background:var(--a1);color:#0d0f11!important;border-radius:4px;padding:1px 6px;margin-left:4px;font-weight:900;display:inline-block}

/* ---------- sidebar (the ink rail) ---------- */
section[data-testid="stSidebar"]{background:var(--ink-rail)!important;border-right:1px solid var(--ink-border)!important}
section[data-testid="stSidebar"] *{color:var(--ink-text)}
section[data-testid="stSidebar"] hr{border-color:var(--ink-border)!important}
section[data-testid="stSidebar"] .dm-muted{color:var(--ink-muted)!important}
section[data-testid="stSidebar"] .stButton>button{
  width:100%;justify-content:flex-start;border:1px solid transparent;background:transparent;color:var(--ink-muted);
  border-radius:8px;padding:.58rem .85rem;font-weight:700;font-size:.9rem;transition:all .18s;
}
section[data-testid="stSidebar"] .stButton>button:hover{background:var(--ink-surface);color:#ffffff;transform:translateX(3px)}
section[data-testid="stSidebar"] .stButton>button[kind="primary"],
section[data-testid="stSidebar"] .stButton>button[data-testid="stBaseButton-primary"]{
  background:var(--ink-surface)!important;color:#ffffff!important;font-weight:800!important;border:1px solid var(--ink-border)!important;
  box-shadow:none!important;
}
.dm-user{display:flex;gap:.75rem;align-items:center;padding:.75rem;border-radius:10px;background:var(--ink-surface);border:1px solid var(--ink-border);margin:.6rem 0 1rem}
.dm-user b{display:block;font-size:.9rem;color:#ffffff;font-weight:700}.dm-user small{color:var(--ink-muted);font-size:.72rem}

/* ---------- widgets & buttons ---------- */
.stButton>button,.stDownloadButton>button,[data-testid="stFormSubmitButton"]>button{
  border-radius:8px;font-weight:700;border:1px solid var(--line);background:#ffffff;color:var(--text);
  padding:.55rem 1.1rem;transition:all .18s;
}
.stButton>button:hover,.stDownloadButton>button:hover,[data-testid="stFormSubmitButton"]>button:hover{
  border-color:#cbca1f;background:#fbfbf8;color:#000000;transform:translateY(-1px);box-shadow:0 3px 10px rgba(0,0,0,.04);
}
.stButton>button[kind="primary"],[data-testid="stBaseButton-primary"],[data-testid="stBaseButton-primaryFormSubmit"],.stFormSubmitButton>button[kind="primaryFormSubmit"]{
  background:var(--a1)!important;color:#0d0f11!important;font-weight:800!important;border:0!important;
  border-radius:10px!important;box-shadow:0 4px 14px -3px rgba(210,252,56,.5)!important;
}
.stButton>button[kind="primary"]:hover,[data-testid="stBaseButton-primary"]:hover{
  background:var(--a2)!important;color:#0d0f11!important;transform:translateY(-1px);filter:none!important;
}
.stTextInput input,.stTextArea textarea,.stNumberInput input,.stDateInput input,[data-baseweb="select"]>div{
  background:#ffffff!important;border-radius:8px!important;border:1px solid var(--line)!important;color:var(--text)!important;
}
.stTextInput input:focus,.stTextArea textarea:focus{border-color:#b8db3a!important;box-shadow:0 0 0 2px rgba(210,252,56,.35)!important}

[data-testid="stFileUploaderDropzone"]{
  border:1px dashed var(--line-dash)!important;border-radius:16px!important;background:#ffffff!important;padding:2rem!important;
}
[data-testid="stFileUploaderDropzone"]:hover{border-color:var(--a1)!important;background:#fdfdfc!important}

.stTabs [data-baseweb="tab-list"]{gap:.8rem;border-bottom:1px solid var(--line)}
.stTabs [data-baseweb="tab"]{
  border-radius:0;padding:.6rem .9rem;font-weight:700;font-size:.8rem;letter-spacing:.08em;text-transform:uppercase;
  color:var(--sub);border-bottom:2px solid transparent;
}
.stTabs [data-baseweb="tab"]:hover{color:var(--text);background:transparent}
.stTabs [aria-selected="true"]{color:var(--text)!important;border-bottom:2px solid var(--text)!important}

[data-testid="stMetric"]{background:#ffffff;border:1px solid var(--line);border-radius:10px;padding:.8rem 1.1rem}
[data-testid="stAlert"]{border-radius:8px;animation:dm-up .3s both}
[data-testid="stExpander"]{border:1px solid var(--line);border-radius:10px;background:#ffffff}
[data-testid="stDataFrame"]{border-radius:10px;overflow:hidden;border:1px solid var(--line);background:#ffffff}
.stProgress>div>div>div>div{background:var(--a1)}

/* ---------- reading animation ---------- */
.dm-read{display:flex;gap:1.1rem;align-items:center;padding:1.1rem 1.3rem}
.dm-spinner{width:40px;height:40px;border-radius:50%;border:3px solid #e3e1d5;border-top-color:var(--a1);animation:dm-spin .8s linear infinite;flex:none}
.dm-steps{display:flex;gap:.5rem;flex-wrap:wrap;margin-top:.5rem}
.dm-step{font-size:.76rem;padding:.15rem .55rem;border-radius:9999px;border:1px solid var(--line);color:var(--muted);font-weight:600}
.dm-step.cyc{animation:dm-cyc 4.8s infinite}
.dm-step.on{color:#0d0f11;border-color:transparent;background:var(--a1);font-weight:800;animation:dm-pulse 1.5s infinite}
.dm-step.done{color:#283500;background:var(--soft-lime);border-color:#d4eda0}
.dm-progress{height:5px;border-radius:4px;background:#e5e3d8;overflow:hidden;margin-top:.7rem;width:100%}
.dm-progress>i{display:block;height:100%;width:40%;border-radius:4px;background:var(--a1);animation:dm-bar 1.3s ease-in-out infinite}
.dm-skel{height:14px;border-radius:4px;margin:.5rem 0;background:linear-gradient(90deg,#eceae0 25%,#f5f4ed 50%,#eceae0 75%);background-size:800px 100%;animation:dm-shimmer 1.4s infinite}
.dm-check{width:44px;height:44px;flex:none}
.dm-check circle{fill:var(--soft-lime);stroke:var(--a1);stroke-width:2}
.dm-check path{fill:none;stroke:#2c3800;stroke-width:3;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:40;stroke-dashoffset:40;animation:dm-draw .6s .15s ease forwards}

/* ---------- hero (sign-in) ---------- */
.dm-hero h1{font-size:2.8rem;line-height:1.06;font-weight:900;letter-spacing:-.04em;margin:.6rem 0 .9rem;color:var(--text)}
.dm-hero h1 .g{color:#2e3800;background:var(--soft-lime);padding:2px 8px;border-radius:6px}
.dm-hero p{color:var(--muted);font-size:1.02rem;max-width:34rem;line-height:1.5}
.dm-doc{position:relative;width:min(340px,100%);aspect-ratio:3/4;margin:1.4rem 0 .4rem;border-radius:10px;padding:20px;overflow:hidden;
  background:#ffffff;box-shadow:0 20px 50px -20px rgba(0,0,0,.15),0 0 0 1px var(--line);animation:dm-float 6s ease-in-out infinite}
.dm-doc .ln{height:9px;border-radius:4px;background:#eeece2;margin:11px 0}
.dm-doc .ln.s{width:55%}.dm-doc .ln.m{width:78%}.dm-doc .ln.t{height:16px;width:62%;background:#dcdad0}
.dm-doc .bx{position:absolute;border:2px solid;border-radius:4px;font-size:10px;font-weight:800;color:#0d0f11;padding:0 5px;animation:dm-box 6s infinite}
.dm-doc .scan{position:absolute;left:0;right:0;height:42px;top:6%;background:linear-gradient(180deg,rgba(210,252,56,0),rgba(210,252,56,.35),rgba(210,252,56,0));
  border-bottom:2px solid var(--a1);animation:dm-scan 3.4s ease-in-out infinite}
.dm-feat{display:flex;gap:.55rem;flex-wrap:wrap;margin-top:1rem}

/* ---------- charts and motion ---------- */
@keyframes dm-draw1{to{stroke-dashoffset:0}}
@keyframes dm-sweep{from{stroke-dasharray:0 var(--c)}to{stroke-dasharray:var(--len) var(--c)}}
@keyframes dm-grow{from{width:0}to{width:calc(var(--w)*1%)}}
@keyframes dm-rise{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes dm-cell{from{opacity:0;transform:scale(.3)}to{opacity:1;transform:none}}
@keyframes dm-slide{from{opacity:0;transform:translateX(-20px)}to{opacity:1;transform:none}}
@keyframes dm-drift{0%,100%{transform:translate(0,0) scale(1)}33%{transform:translate(30px,-20px) scale(1.05)}66%{transform:translate(-20px,20px) scale(.95)}}
@keyframes dm-rot{0%,18%{transform:translateY(0)}25%,43%{transform:translateY(-20%)}50%,68%{transform:translateY(-40%)}75%,93%{transform:translateY(-60%)}100%{transform:translateY(-80%)}}
@keyframes dm-confetti{0%{opacity:1;transform:translate(0,0) rotate(0)}100%{opacity:0;transform:translate(var(--x),var(--y)) rotate(540deg)}}
@keyframes dm-sheen{0%{left:-60%}60%,100%{left:130%}}

.dm-chart h4{margin:0 0 .15rem;font-size:1.02rem;color:var(--text)}.dm-chart .body{margin-top:.8rem}
.dm-spark{overflow:visible;flex:none}
.dm-spark .line{stroke-dasharray:1;stroke-dashoffset:1;animation:dm-draw1 1.4s ease forwards}
.dm-spark .area{animation:dm-in 1.2s .4s both}
.dm-spark .dot{transform-box:fill-box;transform-origin:center;animation:dm-pop .4s 1.3s both}
.dm-kpi .top{display:flex;gap:.6rem;align-items:center}
.dm-kpi .ico{width:38px;height:38px;border-radius:8px;display:grid;place-items:center;background:var(--soft-lime);color:#283500;font-size:1.15rem}
.dm-kpi .lab{font-size:.74rem;text-transform:uppercase;letter-spacing:.08em;color:var(--sub);font-weight:800}
.dm-kpi .val{font-size:2.05rem;font-weight:900;line-height:1.1;margin:.35rem 0 .15rem;color:var(--text);font-family:var(--font-mono)}
.dm-kpi .foot,.foot{display:flex;justify-content:space-between;align-items:flex-end;margin-top:.4rem}
.dm-delta{display:inline-block;font-size:.72rem;font-weight:800;padding:.1rem .45rem;border-radius:9999px;margin-right:.4rem;background:#eae8dd;color:var(--muted)}
.dm-delta.up{background:var(--soft-lime);color:#283500}.dm-delta.down{background:#fdf2f2;color:var(--bad)}

.dm-donut{display:flex;gap:1.2rem;align-items:center;flex-wrap:wrap}
.dm-donut .ring{position:relative;flex:none}
.dm-donut .seg{animation:dm-sweep 1.1s cubic-bezier(.3,.7,.2,1) both}
.dm-donut .mid{position:absolute;inset:0;display:grid;place-content:center;text-align:center}
.dm-donut .mid b{font-size:1.6rem;font-weight:900;line-height:1;color:var(--text);font-family:var(--font-mono)}.dm-donut .mid small{color:var(--sub)}
.dm-legend{display:flex;flex-direction:column;gap:.35rem;font-size:.85rem}
.dm-legend .row,.row{display:flex;align-items:center;gap:.5rem}

.dm-hbars{display:flex;flex-direction:column;gap:.3rem}
.dm-hbar{display:grid;grid-template-columns:minmax(90px,40%) 1fr auto;gap:.65rem;align-items:center;margin:.4rem 0}
.dm-hbar .l{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:.84rem;color:var(--muted)}
.dm-hbar .t{height:8px;border-radius:4px;background:#e8e6dc;overflow:hidden}
.dm-hbar .t i{display:block;height:100%;width:calc(var(--w)*1%);border-radius:4px;background:var(--a1);animation:dm-grow 1s cubic-bezier(.3,.7,.2,1) both}
.dm-hbar b{font-size:.84rem;min-width:2.4rem;text-align:right;color:var(--text);font-family:var(--font-mono)}

.dm-hist{display:flex;gap:5px}
.dm-hist .col{flex:1;min-width:0;display:flex;flex-direction:column;align-items:center;gap:4px}
.dm-hist .col small{height:1rem;color:var(--sub);font-size:.7rem}
.dm-hist .bar{flex:1;width:100%;display:flex;align-items:flex-end}
.dm-hist .bar i{display:block;width:100%;min-height:3px;border-radius:3px 3px 1px 1px;transform-origin:bottom;background:var(--a1);animation:dm-rise .9s cubic-bezier(.3,.7,.2,1) both}
.dm-hist .col span{font-size:.68rem;color:var(--sub);font-family:var(--font-mono)}

.dm-heat{display:grid;grid-template-columns:36px repeat(24,minmax(0,1fr));gap:3px;align-items:center}
.dm-heat .c{aspect-ratio:1;border-radius:2px;background:rgba(210,252,56,var(--a));animation:dm-cell .5s both}
.dm-heat .c:hover{outline:2px solid var(--a1)}
.dm-heat .d,.dm-heat .h{font-size:.66rem;color:var(--sub)}.dm-heat .h{text-align:center}

.dm-feed .item{display:flex;gap:.8rem;align-items:center;padding:.5rem .2rem;border-bottom:1px solid var(--line);animation:dm-slide .5s both}
.dm-feed .item:last-child{border-bottom:0}
.dm-feed .nm{flex:1;min-width:0}.dm-feed .nm b{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text)}.dm-feed .nm small{color:var(--sub)}
.dm-feed .cf{font-weight:900;color:var(--text);font-family:var(--font-mono)}

.dm-orb{position:fixed;border-radius:50%;filter:blur(90px);opacity:.12;pointer-events:none;z-index:-1;animation:dm-drift 24s ease-in-out infinite}
.dm-orb.o1{width:360px;height:360px;left:-80px;top:-60px;background:#d2fc38}
.dm-orb.o2{width:400px;height:400px;right:-100px;bottom:-100px;background:#c4ee2c;animation-delay:-8s}
.dm-orb.o3{width:280px;height:280px;left:40%;top:35%;background:#b5df21;animation-delay:-16s;opacity:.06}

.rot{display:inline-block;height:1.1em;overflow:hidden;vertical-align:bottom}
.rot .rin{display:block;animation:dm-rot 10s cubic-bezier(.7,0,.3,1) infinite}
.rot b{display:block;height:1.1em;line-height:1.1em;font-weight:inherit;color:#283500;background:var(--soft-lime);border-radius:4px;padding:0 6px}

.dm-confetti{position:relative}
.dm-confetti .cf{position:absolute;left:34px;top:50%;width:7px;height:11px;border-radius:2px;background:var(--c);animation:dm-confetti 1.3s ease-out both;animation-delay:var(--d);pointer-events:none}
.dm-live{display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--a1);margin-right:.45rem;animation:dm-pulse 1.8s infinite}

@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}.dm-count>i{display:inline}.dm-count::before{content:none}}
@media (max-width:760px){.dm-hero h1{font-size:2.1rem}.dm-doc{display:none}}
</style>
"""

AUTH_CSS = """<style>section[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"],[data-testid="collapsedControl"]{display:none}</style>"""

LOGO_SVG = """<svg width="26" height="26" viewBox="0 0 24 24" fill="none" aria-hidden="true">
<rect x="3" y="2" width="18" height="20" rx="3" stroke="#ffffff" stroke-width="1.8" fill="none"/>
<path d="M7 7h10M7 11h10M7 15h6" stroke="#ffffff" stroke-width="1.8" stroke-linecap="round"/>
<circle cx="17.5" cy="15.5" r="2" fill="#d2fc38"/>
</svg>"""


def brand_html(tagline: str = "READ · CHECK · EXPORT") -> str:
    return (f'<div class="dm-brand">{LOGO_SVG}<div><span class="dm-brand-title">DocuMind</span>'
            f'<small class="dm-brand-sub">{escape(tagline)}</small></div></div>')


def initials(name: str) -> str:
    parts = [p for p in (name or "?").replace("@", " ").split() if p]
    return ((parts[0][0] + (parts[1][0] if len(parts) > 1 else "")) if parts else "?").upper()


def avatar_html(name: str, size: int = 40) -> str:
    h = int(hashlib.md5((name or "?").encode()).hexdigest()[:6], 16) % 360
    return (f'<div class="dm-avatar" style="width:{size}px;height:{size}px;font-size:{size * 0.4:.0f}px;'
            f'background:linear-gradient(135deg,hsl({h} 45% 45%),hsl({(h + 40) % 360} 50% 35%))">{escape(initials(name))}</div>')


def user_chip_html(name: str, email: str) -> str:
    return (f'<div class="dm-user">{avatar_html(name, 36)}<div><b>{escape(name)}</b>'
            f'<small>{escape(email)}</small></div></div>')


def page_header_html(title: str, subtitle: str = "", icon: str = "") -> str:
    return (f'<div class="dm-up">'
            f'<div class="dm-step-badge"><span class="badge-num">01</span><span class="badge-text">STEP ONE — DROP A DOCUMENT</span></div>'
            f'<h1 class="dm-page-title">{escape(title)}</h1>'
            f'<p class="dm-page-subtitle">{escape(subtitle)}</p></div>')


def topbar_html(breadcrumb: str = "INTAKE / READ DOCUMENTS") -> str:
    crumbs = [escape(p.strip()) for p in breadcrumb.split("/")]
    crumb_html = " <span>/</span> ".join(crumbs)
    return (f'<div class="dm-topbar"><div class="dm-breadcrumb">{crumb_html}</div>'
            f'<div class="dm-top-controls">'
            f'<span class="dm-toggle-chip"><i class="dot"></i> Paper</span>'
            f'<span class="dm-toggle-chip on"><i class="dot on"></i> File change</span>'
            f'<span class="dm-toggle-chip on"><i class="dot on"></i> Always rerun</span>'
            f'<span class="dm-user-pill"><span class="avatar">B</span> Bertun</span>'
            f'</div></div>')


def notice_banner_html(message: str = "Guest mode — nothing is saved yet.", link_text: str = "Create an account", tag: str = "EPHEMERAL") -> str:
    return (f'<div class="dm-notice-banner"><div class="dm-notice-content">'
            f'<span class="dm-notice-icon">ⓘ</span>'
            f'<span><b>{escape(message)}</b> <a href="#" class="dm-notice-link">{escape(link_text)}</a></span>'
            f'</div><span class="dm-notice-tag">{escape(tag)}</span></div>')


def type_badge_html(doc_type: str) -> str:
    icon = TYPE_ICON.get(doc_type, "📄")
    return f'<span class="dm-badge">{icon} {escape(TYPE_LABEL.get(doc_type, doc_type))}</span>'


def chip_html(text: str, kind: str = "") -> str:
    return f'<span class="dm-chip {kind}">{escape(text)}</span>'


def count_html(value: int) -> str:
    v = int(value)
    return f'<span class="dm-count" style="--to:{v}"><i>{v}</i></span>'


def stat_card_html(icon: str, label: str, value: str | int, sub: str = "", delay: int = 0) -> str:
    val = count_html(value) if isinstance(value, int) else escape(str(value))
    return (f'<div class="dm-card dm-up{f" dm-d{min(delay, 4)}" if delay > 0 else ""}"><div class="dm-stat"><div class="ico">{escape(icon)}</div><div><div class="lab">{escape(label)}</div>'
            f'<div class="val">{val}</div>{f"<small class=dm-muted>{escape(sub)}</small>" if sub else ""}</div></div></div>')


def stat_grid_html(cards: list[tuple]) -> str:
    return '<div class="dm-grid">' + "".join(stat_card_html(*c, delay=i + 1) for i, c in enumerate(cards)) + "</div>"


def ring_html(percent: float, label: str | None = None) -> str:
    p = max(0.0, min(100.0, float(percent)))
    color = "var(--ok)" if p >= 85 else "var(--warn)" if p >= 60 else "var(--bad)"
    lbl = escape(label if label is not None else f"{p:.0f}%")
    return f'<div class="dm-ring" style="--to:{p:.0f};--c:{color}" data-label="{lbl}"></div>'


ORBS_HTML = '<div class="dm-orb o1"></div><div class="dm-orb o2"></div><div class="dm-orb o3"></div>'


def live_html(text: str) -> str:
    return f'<span class="dm-live"></span><small class="dm-muted">{escape(text)}</small>'


def hero_html() -> str:
    boxes = [("12%", "9%", "58%", "7%", "#d2fc38", "TITLE", "0s"), ("12%", "27%", "40%", "5%", "#d2fc38", "DATE", "1.1s"),
             ("12%", "44%", "64%", "5%", "#d2fc38", "AMOUNT", "2.2s"), ("12%", "61%", "50%", "5%", "#d2fc38", "IBAN", "3.3s"), ("12%", "78%", "36%", "5%", "#d2fc38", "SIGNATURE", "4.4s")]
    bx = "".join(f'<div class="bx" style="left:{l};top:{t};width:{w};height:{h};border-color:{c};background:{c}44;animation-delay:{d}"><span style="background:{c};position:absolute;top:-15px;left:-2px;padding:0 5px;border-radius:4px;color:#0d0f11">{n}</span></div>'
                 for l, t, w, h, c, n, d in boxes)
    lines = '<div class="ln t"></div><div class="ln m"></div><div class="ln s"></div>' * 1 + '<div class="ln m"></div><div class="ln"></div><div class="ln s"></div>' * 3
    return (f'<div class="dm-hero dm-up">{brand_html()}<h1>Read any <span class="rot"><span class="rin"><b>invoice</b><b>receipt</b><b>cheque</b><b>contract</b><b>invoice</b></span></span>.<br><span class="g">Check it. Export it.</span></h1>'
            '<p>Invoices, receipts, cheques and loan contracts: DocuMind finds every field, checks the numbers against each other and gives you a clean sheet.</p>'
            f'<div class="dm-doc">{lines}{bx}<div class="scan"></div></div>'
            '<div class="dm-feat">' + "".join(chip_html(t) for t in ("🧾 Invoices", "🛒 Receipts", "🏦 Cheques", "📑 Contracts", "✅ Automatic checks", "📊 One CSV per type")) + '</div></div>')


def reading_html(filename: str, total: int = 1, index: int = 1) -> str:
    stages = ["Finding the type", "Locating the fields", "Reading the text", "Checking the values"]
    steps = "".join(f'<span class="dm-step cyc" style="animation-delay:{i * 1.2:.1f}s">{escape(s)}</span>' for i, s in enumerate(stages))
    return (f'<div class="dm-card dm-read dm-up"><div class="dm-spinner"></div><div style="flex:1"><b>Reading {escape(filename)}</b> '
            f'<span class="dm-muted">({index}/{total})</span><div class="dm-steps">{steps}</div><div class="dm-progress"><i></i></div></div></div>')


def done_html(message: str, confetti: bool = True) -> str:
    colors = ("#d2fc38", "#c4ee2c", "#b5df21", "#e3e1d5", "#111315", "#ffffff")
    bits = "".join(f'<i class="cf" style="--x:{(18 + (i * 37) % 120) * (1 if i % 2 else 0.6):.0f}px;--y:{-30 - (i * 53) % 70}px;--c:{colors[i % 6]};--d:{i * 0.04:.2f}s"></i>' for i in range(14)) if confetti else ""
    return (f'<div class="dm-card dm-read dm-up dm-confetti"><svg class="dm-check" viewBox="0 0 48 48"><circle cx="24" cy="24" r="22"/><path d="M14 25l7 7 13-15"/></svg>'
            f'<div><b>{escape(message)}</b></div>{bits}</div>')


def skeleton_html(rows: int = 4) -> str:
    return "".join(f'<div class="dm-skel" style="width:{w}%"></div>' for w in (92, 78, 85, 60, 70, 88)[:rows])


def empty_html(icon: str, title: str, text: str) -> str:
    return (f'<div class="dm-card dm-up" style="text-align:center;padding:2.4rem"><div style="font-size:2.4rem;animation:dm-float 4s ease-in-out infinite">{escape(icon)}</div>'
            f'<h3 style="margin:.4rem 0">{escape(title)}</h3><p class="dm-muted">{escape(text)}</p></div>')
