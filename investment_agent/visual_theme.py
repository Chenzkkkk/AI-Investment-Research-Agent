"""Presentation-only design system; never changes Agent configuration or research state."""
import base64
from html import escape
import json
from pathlib import Path
import streamlit as st

ASSETS = Path(__file__).parent / 'assets'
APPEARANCE = Path(__file__).resolve().parents[1] / '.streamlit' / 'appearance.json'
ICONS = {
    'radar':'<circle cx="12" cy="12" r="8"/><path d="M12 4v8l6-6M4 12h3m5 5v3"/><circle cx="12" cy="12" r="3"/>',
    'chart':'<path d="M4 4v16h16M7 14l4-4 4 3 5-7"/>',
    'layers':'<path d="m3 7 9-4 9 4-9 4-9-4Zm0 5 9 4 9-4M3 17l9 4 9-4"/>',
    'check':'<path d="m6 12 4 4 8-9"/><circle cx="12" cy="12" r="9"/>',
    'focus':'<path d="M8 3H3v5M16 3h5v5M21 16v5h-5M8 21H3v-5"/><circle cx="12" cy="12" r="4"/>',
    'pulse':'<path d="M2 12h5l3-7 4 14 3-7h5"/>',
    'arrow':'<path d="M5 12h14m-6-6 6 6-6 6"/>',
    'book':'<path d="M4 4h7v16H4zM11 5h9v15h-9M7 8h1M14 9h3m-3 4h3"/>',
    'spark':'<path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3Z"/>',
}


def icon(name):
    svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#526f60" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">'+ICONS.get(name,ICONS['chart'])+'</svg>'
    return '<img class="zh-icon" alt="" aria-hidden="true" src="data:image/svg+xml;base64,'+base64.b64encode(svg.encode()).decode()+'">'


def mark():
    svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36" fill="none"><path d="M5 8h23L8 28h23M18 4v28" stroke="#28634f" stroke-width="2.2"/><circle cx="29" cy="8" r="3" fill="#28634f"/></svg>'
    return '<img class="zh-mark" alt="" src="data:image/svg+xml;base64,'+base64.b64encode(svg.encode()).decode()+'">'


def init_appearance():
    if 'appearance' not in st.session_state:
        try:
            saved=json.loads(APPEARANCE.read_text(encoding='utf-8')).get('theme')
        except (OSError,ValueError,TypeError,AttributeError):
            saved='浅色'
        st.session_state.appearance=saved if saved in ('浅色','深色') else '浅色'


def save_appearance():
    try:
        APPEARANCE.parent.mkdir(parents=True,exist_ok=True)
        temporary=APPEARANCE.with_suffix('.tmp')
        temporary.write_text(json.dumps({'theme':st.session_state.appearance},ensure_ascii=False),encoding='utf-8')
        temporary.replace(APPEARANCE)
    except OSError:
        st.toast('外观已切换；本次未能保存到本机。')


def render_appearance():
    st.segmented_control('界面外观',['浅色','深色'],key='appearance',selection_mode='single',required=True,
                         on_change=save_appearance,width='stretch')


def dark_mode():
    return st.session_state.get('appearance','浅色')=='深色'


@st.cache_data
def _assets(signature):
    css=(ASSETS/'workspace.css').read_text(encoding='utf-8')
    font=ASSETS/'vendor'/'ibm-plex-sans-latin.woff2'
    if font.exists():
        encoded=base64.b64encode(font.read_bytes()).decode('ascii')
        css="@font-face{font-family:'IBM Plex Sans';font-style:normal;font-weight:100 700;font-display:swap;src:url(data:font/woff2;base64,"+encoded+") format('woff2')}\n"+css
    return css,(ASSETS/'vendor'/'gsap.min.js').read_text(encoding='utf-8'),(ASSETS/'workspace.js').read_text(encoding='utf-8')


def apply_theme():
    init_appearance()
    css,gsap,motion=_assets(tuple((ASSETS/name).stat().st_mtime_ns for name in ['workspace.css','workspace.js']))
    # A session's theme is a DOM attribute, never Streamlit's process-global config.
    theme='dark' if dark_mode() else 'light'
    st.html('<style>'+css+'</style>')
    # A trusted bootstrap installs in the host window so reruns do not leave iframe-bound tickers.
    script='window.__zhRequestedTheme='+json.dumps(theme)+';\n'+motion
    library=json.dumps(gsap).replace('</','<\\/')
    client=json.dumps(script).replace('</','<\\/')
    st.iframe('<script>const host=window.parent;const doc=host.document;'
        'if(!host.gsap){const lib=doc.createElement("script");lib.textContent='+library+';doc.head.appendChild(lib);lib.remove();}'
        'const run=doc.createElement("script");run.textContent='+client+';doc.head.appendChild(run);run.remove();'
        'window.frameElement.title="zh-motion-bootstrap";'
        'window.frameElement.style.height="0px";window.frameElement.style.minHeight="0px";'
        '</script>',height=1,alt='知衡交互引导')


def hero(title,subtitle,badge='研究工作台'):
    st.html(f'<header class="zh-page-heading"><div class="zh-context">知衡研究台 / {escape(badge)}</div><h1>{escape(title)}</h1><p>{escape(subtitle)}</p></header>')


def section(title,tag='',symbol='chart'):
    st.html(f'<div class="zh-section">{icon(symbol)}<span>{escape(title)}</span><small>{escape(tag)}</small></div>')


def kpis(items):
    cells=[f'<div class="zh-kpi"><div class="zh-kpi-head">{escape(label)}</div><div class="zh-kpi-value">{escape(str(value))}</div><div class="zh-kpi-note">{escape(note)}</div></div>' for label,value,note,_ in items]
    st.html('<div class="zh-grid" style="--kpi-count:'+str(len(cells))+'">'+''.join(cells)+'</div>')
