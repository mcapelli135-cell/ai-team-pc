import os, time
os.environ["TZ"] = "Europe/Rome"
try:
    time.tzset()
except Exception:
    pass

import io, re, json, base64, random, contextlib, traceback, html as htmllib
from datetime import datetime, timedelta
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor

import requests
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="AI Workspace", page_icon="✨", layout="wide",
                   initial_sidebar_state="expanded")

# =====================================================================
#  STATO INIZIALE
# =====================================================================
ENGINES = ["Auto", "Groq (gpt-oss-120b)", "Google Gemini", "🚀 Potente (modelli top)"]
NAV = [
    ("Chat", ["💬 Chat Assistente", "👥 Team Multi-Agente"]),
    ("Ricerca", ["🔎 Web Search & Dossier", "🎬 Video Intelligence", "📈 Mercati Live"]),
    ("Strumenti", ["🐍 Python Data Studio", "📊 Diagrammi & Mappe",
                   "📄 Analisi File & Report", "🎯 Competitor Radar & SWOT"]),
    ("Automazione", ["🌅 Daily Briefing", "⏰ Promemoria", "🧠 Memoria"]),
]
SETTINGS_PAGE = "⚙️ Impostazioni"
CHAT_PAGE = "💬 Chat Assistente"

for k, v in {"page": CHAT_PAGE, "chat": [], "engine": "Auto", "effort": "medium",
             "auth": False, "mem_cache": None}.items():
    if k not in st.session_state:
        st.session_state[k] = v

# =====================================================================
#  STILE (dark, stile Claude)
# =====================================================================
BASE_CSS = """
<style>
:root{--bg:#141413;--side:#1A1A18;--card:#1F1F1D;--card2:#262624;--border:#34342F;
--text:#ECEBE8;--muted:#A8A69F;--accent:#D97757;--accent2:#E58B6D;}
.stApp{background:var(--bg);color:var(--text);}
header[data-testid="stHeader"]{background:transparent;}
.block-container{padding-top:2rem;padding-bottom:6rem;max-width:MAXW !important;}
h1,h2,h3,h4,h5,h6{color:var(--text)!important;letter-spacing:-0.01em;}
.stMarkdown,.stMarkdown p,.stMarkdown li,.stCaption,label,
[data-testid="stWidgetLabel"] p{color:var(--text)!important;}
[data-testid="stCaptionContainer"],.stCaption{color:var(--muted)!important;}
a{color:var(--accent2)!important;}
hr{border-color:var(--border)!important;}

/* sidebar */
[data-testid="stSidebar"]{background:var(--side);border-right:1px solid var(--border);}
[data-testid="stSidebar"] *{color:var(--text);}
[data-testid="stSidebar"] .stButton>button{justify-content:flex-start;text-align:left;
  background:transparent;border:1px solid transparent;color:var(--text);
  padding:.45rem .7rem;border-radius:10px;font-weight:500;}
[data-testid="stSidebar"] .stButton>button:hover{background:var(--card2);border-color:var(--border);}
[data-testid="stSidebar"] [data-testid="stBaseButton-primary"],
[data-testid="stSidebar"] button[kind="primary"]{background:var(--card2)!important;
  border:1px solid var(--border)!important;border-left:3px solid var(--accent)!important;color:#fff!important;}
.brand{display:flex;gap:.7rem;align-items:center;padding:.3rem .2rem 1rem .2rem;}
.brand-mark{font-size:1.7rem;background:var(--accent);border-radius:12px;width:2.5rem;height:2.5rem;
  display:flex;align-items:center;justify-content:center;}
.brand-name{font-weight:700;font-size:1.05rem;color:var(--text);}
.brand-sub{font-size:.75rem;color:var(--muted);}
.navgroup{font-size:.72rem;letter-spacing:.09em;text-transform:uppercase;color:var(--muted);
  margin:1rem 0 .3rem .3rem;font-weight:600;}

/* input */
.stTextInput input,.stTextArea textarea,.stNumberInput input,.stDateInput input,.stTimeInput input{
  background:var(--card)!important;color:var(--text)!important;border:1px solid var(--border)!important;
  border-radius:10px!important;}
.stTextInput input:focus,.stTextArea textarea:focus{border-color:var(--accent)!important;}
div[data-baseweb="select"]>div{background:var(--card)!important;color:var(--text)!important;
  border:1px solid var(--border)!important;border-radius:10px!important;}
div[data-baseweb="select"] *{color:var(--text)!important;}
div[data-baseweb="popover"] ul,div[data-baseweb="popover"] li,div[data-baseweb="menu"]{
  background:var(--card2)!important;color:var(--text)!important;}
[data-testid="stFileUploader"] section{background:var(--card)!important;border:1px dashed var(--border)!important;
  border-radius:12px;}
[data-testid="stFileUploader"] *{color:var(--text)!important;}
[data-testid="stFileUploader"] button{background:var(--card2)!important;color:var(--text)!important;}

/* bottoni */
.stButton>button,.stDownloadButton>button,.stFormSubmitButton>button{background:var(--card2);
  color:var(--text);border:1px solid var(--border);border-radius:10px;font-weight:500;}
.stButton>button:hover,.stDownloadButton>button:hover{border-color:var(--accent);color:#fff;}
.block-container [data-testid="stBaseButton-primary"],.block-container button[kind="primary"],
.block-container [data-testid="stBaseButton-primaryFormSubmit"]{background:var(--accent)!important;
  border:1px solid var(--accent)!important;color:#fff!important;}
.block-container [data-testid="stBaseButton-primary"]:hover{background:var(--accent2)!important;}

/* chat */
[data-testid="stChatMessage"]{background:transparent;padding:.4rem 0;}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]){background:var(--card);
  border:1px solid var(--border);border-radius:14px;padding:.7rem 1rem;}
[data-testid="stChatInput"]{background:var(--card)!important;border:1px solid var(--border)!important;
  border-radius:16px!important;}
[data-testid="stChatInput"] textarea{background:transparent!important;color:var(--text)!important;}
[data-testid="stBottom"],[data-testid="stBottom"]>div{background:var(--bg)!important;}
.hero{text-align:center;margin:3rem 0 1.5rem 0;}
.hero h1{font-size:2.2rem;margin-bottom:.3rem;}
.hero p{color:var(--muted)!important;font-size:1.05rem;}

/* varie */
[data-testid="stExpander"]{background:var(--card);border:1px solid var(--border);border-radius:12px;}
[data-testid="stExpander"] summary,[data-testid="stExpander"] p{color:var(--text)!important;}
[data-testid="stMetric"]{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:.7rem 1rem;}
[data-testid="stMetricValue"],[data-testid="stMetricLabel"] p{color:var(--text)!important;}
[data-testid="stForm"]{background:var(--card);border:1px solid var(--border);border-radius:14px;}
[data-testid="stAlert"]{border-radius:12px;}
code,pre{background:#0F0F0E!important;color:#F0E6DC!important;}
.pagehead{margin-bottom:1rem;}
.pagehead h2{margin:0;font-size:1.6rem;}
.pagehead p{margin:.2rem 0 0 0;color:var(--muted)!important;}
.card{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:1rem 1.2rem;margin:.4rem 0;}
</style>
"""

def inject_css(wide=True):
    st.markdown(BASE_CSS.replace("MAXW", "1150px" if wide else "800px"), unsafe_allow_html=True)

def header(title, subtitle=""):
    st.markdown(f'<div class="pagehead"><h2>{title}</h2><p>{subtitle}</p></div>', unsafe_allow_html=True)

# =====================================================================
#  SEGRETI E CHIAVI
# =====================================================================
def get_secret_val(name, default=""):
    try:
        return st.secrets[name]
    except Exception:
        return os.environ.get(name, default)

def get_keys(name):
    v = get_secret_val(name, "")
    if isinstance(v, (list, tuple)):
        items = [str(x) for x in v]
    else:
        items = re.split(r"[,\n;]+", str(v))
    return [k.strip().strip("\"'[] ") for k in items if k.strip().strip("\"'[] ")]

# =====================================================================
#  MOTORI AI (Groq + Gemini con failover)
# =====================================================================
def call_groq(messages, effort="medium", temp=0.5, max_tokens=4096):
    from groq import Groq
    keys = get_keys("GROQ_API_KEYS")
    if not keys:
        raise RuntimeError("Nessuna chiave Groq configurata")
    model = str(get_secret_val("GROQ_MODEL", "openai/gpt-oss-120b"))
    last = None
    for key in random.sample(keys, len(keys)):
        try:
            client = Groq(api_key=key)
            resp = client.chat.completions.create(
                model=model, messages=messages, temperature=temp, top_p=1,
                max_completion_tokens=max_tokens, reasoning_effort=effort)
            msg = resp.choices[0].message
            return (msg.content or ""), (getattr(msg, "reasoning", None) or "")
        except Exception as e:
            last = e
    raise RuntimeError(f"Groq: {last}")
def call_gemini(messages, temp=0.5, images=None, max_tokens=8192, model=None):
    keys = get_keys("GEMINI_API_KEYS")
    if not keys:
        raise RuntimeError("Nessuna chiave Gemini configurata")
        model = str(model or get_secret_val("GEMINI_MODEL", "gemini-2.5-flash"))
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    contents = []
    for m in messages:
        if m["role"] == "system":
            continue
        role = "user" if m["role"] == "user" else "model"
        contents.append({"role": role, "parts": [{"text": m["content"]}]})
    if images and contents:
        for mime, data in images:
            contents[-1]["parts"].append(
                {"inline_data": {"mime_type": mime, "data": base64.b64encode(data).decode()}})
    payload = {"contents": contents,
               "generationConfig": {"temperature": temp, "maxOutputTokens": max_tokens}}
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    last = None
    for key in random.sample(keys, len(keys)):
        try:
            r = requests.post(url, headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                              json=payload, timeout=120)
            if r.status_code != 200:
                last = f"HTTP {r.status_code}: {r.text[:200]}"
                continue
            parts = r.json()["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts)
            if text.strip():
                return text
            last = "risposta vuota"
        except Exception as e:
            last = e
    raise RuntimeError(f"Gemini: {last}")
def call_openrouter(messages, temp=0.5, max_tokens=4096):
    keys = get_keys("OPENROUTER_API_KEYS")
    if not keys:
        raise RuntimeError("Nessuna chiave OpenRouter configurata")
    raw = str(get_secret_val("OPENROUTER_MODELS", "")).strip()
    models = [m.strip() for m in raw.split(",") if m.strip()] or [
        "deepseek/deepseek-r1-0528:free", "qwen/qwen3-235b-a22b:free",
        "meta-llama/llama-3.3-70b-instruct:free"]
    last = None
    for model in models:
        for key in random.sample(keys, len(keys)):
            try:
                r = requests.post("https://openrouter.ai/api/v1/chat/completions",
                                  headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                                  json={"model": model, "messages": messages,
                                        "temperature": temp, "max_tokens": max_tokens},
                                  timeout=120)
                if r.status_code != 200:
                    last = f"{model} HTTP {r.status_code}: {r.text[:150]}"
                    continue
                text = r.json()["choices"][0]["message"].get("content") or ""
                text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
                if text:
                    return text, model
                last = f"{model}: risposta vuota"
            except Exception as e:
                last = f"{model}: {e}"
    raise RuntimeError(f"OpenRouter: {last}")


def call_llm(messages, preferred_engine="Auto", reasoning_effort="medium", temp=0.5, images=None):
    pe = str(preferred_engine)
    top = pe.startswith("🚀")
    if images:
        order = ["gemini"]
    elif top:
        order = ["pro", "openrouter", "groq", "gemini"]
    elif pe.startswith("Google"):
        order = ["gemini", "groq"]
    else:
        order = ["groq", "gemini"]
    errors = []
    for eng in order:
        try:
            if eng == "pro":
                pm = str(get_secret_val("GEMINI_PRO_MODEL", "gemini-2.5-pro"))
                c = call_gemini(messages, temp, None, 16384, model=pm)
                return c, "", "Gemini Pro · " + pm
            if eng == "openrouter":
                c, mdl = call_openrouter(messages, temp)
                return c, "", "OpenRouter · " + mdl
            if eng == "groq":
                c, r = call_groq(messages, "high" if top else reasoning_effort, temp)
                return c, r, "Groq · " + str(get_secret_val("GROQ_MODEL", "openai/gpt-oss-120b"))
            c = call_gemini(messages, temp, images)
            return c, "", "Gemini · " + str(get_secret_val("GEMINI_MODEL", "gemini-2.5-flash"))
        except Exception as e:
            errors.append(str(e))
    raise RuntimeError(" | ".join(errors))


def call_llm_vecchia(messages, preferred_engine="Auto", reasoning_effort="medium", temp=0.5, images=None):
    if images:
        order = ["gemini"]
    elif str(preferred_engine).startswith("Google"):
        order = ["gemini", "groq"]
    else:
        order = ["groq", "gemini"]
    errors = []
    for eng in order:
        try:
            if eng == "groq":
                c, r = call_groq(messages, reasoning_effort, temp)
                return c, r, "Groq · " + str(get_secret_val("GROQ_MODEL", "openai/gpt-oss-120b"))
            c = call_gemini(messages, temp, images)
            return c, "", "Gemini · " + str(get_secret_val("GEMINI_MODEL", "gemini-2.5-flash"))
        except Exception as e:
            errors.append(str(e))
    raise RuntimeError(" | ".join(errors))

def ask(system, user, engine=None, effort=None, temp=0.5, images=None, show_engine=True):
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    try:
        c, _r, e = call_llm(msgs, engine or st.session_state.engine,
                            effort or st.session_state.effort, temp, images)
    except Exception as ex:
        st.error(f"Errore AI: {ex}")
        return None
    if show_engine:
        st.caption(f"Motore usato: {e}")
    return c

def clip(t, n=12000):
    t = t or ""
    return t if len(t) <= n else t[:n] + "\n[...testo troncato...]"

def strip_fences(t):
    m = re.search(r"```[a-zA-Z]*\n(.*?)```", t, re.S)
    return (m.group(1) if m else t).strip()

def plain(t):
    t = re.sub(r"[*`#]", "", t or "")
    return re.sub(r"\n{3,}", "\n\n", t).strip()

# =====================================================================
#  BACKEND PROMEMORIA / MEMORIA (Apps Script)
# =====================================================================
def api_call(action, payload=None):
    url = str(get_secret_val("REMINDER_URL", "")).strip()
    token = str(get_secret_val("REMINDER_TOKEN", "")).strip()
    if not url:
        return {"ok": False, "error": "REMINDER_URL non configurato nei Secrets"}
    body = {"token": token, "action": action}
    body.update(payload or {})
    try:
        r = requests.post(url, json=body, timeout=40)
        try:
            return r.json()
        except Exception:
            return {"ok": False, "error": "Risposta non JSON: controlla che l'URL finisca con /exec "
                                          "e che l'accesso sia 'Chiunque'"}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def get_memories(force=False):
    if force or st.session_state.mem_cache is None:
        r = api_call("get_memories")
        st.session_state.mem_cache = (r.get("memories") or r.get("items") or []) if r.get("ok") else []
    return st.session_state.mem_cache

def get_reminders():
    r = api_call("list")
    if not r.get("ok"):
        return None, r.get("error", "errore")
    return (r.get("reminders") or r.get("items") or []), ""

GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
REMINDER_HINT = re.compile(r"\b(ricord\w*|promemoria|avvis\w*|sveglia\w*|allarm\w*|notific\w*|rammenta\w*)\b", re.I)
MEMORY_RE = re.compile(r"^\s*(ricorda\s+che|ricordati\s+che|memorizza|tieni\s+a\s+mente|salva\s+in\s+memoria)\s*:?\s*(.+)$",
                       re.I | re.S)

def extract_and_schedule_reminder(text):
    """Ritorna None se non è un promemoria, altrimenti {'ok':bool,'text':str}."""
    if not REMINDER_HINT.search(text):
        return None
    now = datetime.now()
    system = (
        "Estrai un promemoria dal messaggio. Rispondi SOLO con JSON valido, senza altro testo: "
        '{"is_reminder": true/false, "due_at": "YYYY-MM-DD HH:MM", "message": "testo breve da ricordare"}. '
        f"Adesso è {now:%Y-%m-%d %H:%M} ({GIORNI[now.weekday()]}), fuso Europe/Rome. "
        "Calcola due_at in ora italiana partendo da adesso (es. 'tra 5 minuti' = adesso + 5 minuti; "
        "'domani alle 9' = domani 09:00; se manca l'ora usa 09:00). "
        "Se il messaggio NON chiede di impostare un promemoria, metti is_reminder=false.")
    data = None
    try:
        c, _r, _e = call_llm([{"role": "system", "content": system}, {"role": "user", "content": text}],
                             st.session_state.engine, "low", 0.1)
        m = re.search(r"\{.*\}", c, re.S)
        data = json.loads(m.group(0)) if m else None
    except Exception:
        data = None
    if data is None:  # piccolo piano B: "tra N minuti/ore/giorni"
        m = re.search(r"tra\s+(\d+)\s*(second|minut|or|giorn)", text.lower())
        if not m:
            return None
        n, u = int(m.group(1)), m.group(2)
        delta = {"second": timedelta(seconds=n), "minut": timedelta(minutes=n),
                 "or": timedelta(hours=n), "giorn": timedelta(days=n)}[u]
        data = {"is_reminder": True, "due_at": (now + delta).strftime("%Y-%m-%d %H:%M"), "message": text}
    if not data.get("is_reminder"):
        return None
    try:
        due = datetime.strptime(str(data.get("due_at", "")).strip()[:16], "%Y-%m-%d %H:%M")
    except Exception:
        return {"ok": False, "text": "Ho capito che vuoi un promemoria ma non l'orario. Riprova con es. «tra 10 minuti» o «domani alle 9»."}
    if due < now - timedelta(minutes=1):
        return {"ok": False, "text": f"L'orario {due:%d/%m/%Y %H:%M} è già passato. Riprova."}
    msg = str(data.get("message") or text).strip()
    r = api_call("create", {"due_at": due.strftime("%Y-%m-%d %H:%M"), "message": msg})
    if r.get("ok"):
        return {"ok": True, "text": f"✅ Promemoria impostato per **{due:%d/%m/%Y alle %H:%M}**: {msg}\n\nTi arriverà su Telegram."}
    return {"ok": False, "text": f"❌ Non sono riuscito a salvare il promemoria: {r.get('error')}"}

# =====================================================================
#  EXPORT PDF / WORD
# =====================================================================
def _latin(s):
    rep = {"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "•": "-", "…": "...",
           "€": "EUR", "→": "->", "✓": "v", "≥": ">=", "≤": "<=", "×": "x"}
    for k, v in rep.items():
        s = s.replace(k, v)
    return s.encode("latin-1", "ignore").decode("latin-1")

def create_pdf(title, text):
    from fpdf import FPDF
    pdf = FPDF()
    pdf.set_auto_page_break(True, 15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(0, 9, _latin(title) or "Report", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    for raw in (text or "").split("\n"):
        line = _latin(raw.replace("**", "").replace("`", "")).rstrip()
        line = re.sub(r"(\S{70})", r"\1 ", line)
        if not line.strip():
            pdf.ln(3)
            continue
        if line.startswith("#"):
            pdf.set_font("Helvetica", "B", 13)
            pdf.multi_cell(0, 8, line.lstrip("# ").strip() or " ", new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "", 11)
        else:
            pdf.set_font("Helvetica", "", 11)
            pdf.multi_cell(0, 6, line, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())

def create_docx(title, text):
    from docx import Document
    d = Document()
    d.add_heading(title or "Report", 0)

    def runs(p, s):
        for i, part in enumerate(s.split("**")):
            if part:
                p.add_run(part).bold = (i % 2 == 1)

    for raw in (text or "").split("\n"):
        s = raw.rstrip()
        if not s.strip() or re.match(r"^\s*\|?[\s\-:|]+\|?\s*$", s):
            continue
        if s.startswith("### "):
            d.add_heading(s[4:], 3)
        elif s.startswith("## "):
            d.add_heading(s[3:], 2)
        elif s.startswith("# "):
            d.add_heading(s[2:], 1)
        elif re.match(r"^\s*[-*•]\s+", s):
            runs(d.add_paragraph(style="List Bullet"), re.sub(r"^\s*[-*•]\s+", "", s))
        else:
            runs(d.add_paragraph(), s)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()

def export_buttons(title, text, key):
    if not text:
        return
    c1, c2, c3 = st.columns(3)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    try:
        c1.download_button("⬇️ PDF", create_pdf(title, text), f"report_{stamp}.pdf",
                           "application/pdf", key=f"pdf_{key}", use_container_width=True)
    except Exception as e:
        c1.caption(f"PDF non disponibile: {e}")
    try:
        c2.download_button("⬇️ Word", create_docx(title, text), f"report_{stamp}.docx",
                           "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                           key=f"docx_{key}", use_container_width=True)
    except Exception as e:
        c2.caption(f"Word non disponibile: {e}")
    c3.download_button("⬇️ Testo (.md)", text.encode("utf-8"), f"report_{stamp}.md",
                       "text/markdown", key=f"md_{key}", use_container_width=True)

# =====================================================================
#  WEB: ricerca e estrazione articoli
# =====================================================================
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}

def fetch_news_rss(topics, n=8):
    try:
        import feedparser
        q = quote(topics + " when:1d")
        feed = feedparser.parse(f"https://news.google.com/rss/search?q={q}&hl=it&gl=IT&ceid=IT:it")
        return [{"title": e.get("title", ""), "url": e.get("link", ""),
                 "snippet": re.sub(r"<[^>]+>", "", e.get("summary", ""))} for e in feed.entries[:n]]
    except Exception:
        return []

def web_search(query, n=6, news=False):
    results = []
    try:
        from duckduckgo_search import DDGS
        with DDGS() as d:
            it = d.news(query, region="it-it", max_results=n) if news else d.text(query, region="it-it", max_results=n)
            for r in it:
                results.append({"title": r.get("title", ""),
                                "url": r.get("url") or r.get("href") or r.get("link", ""),
                                "snippet": r.get("body") or r.get("excerpt", "")})
    except Exception:
        pass
    if not results:
        results = fetch_news_rss(query.replace(" when:1d", ""), n)
    return results[:n]

def fetch_article(url, max_chars=3000):
    try:
        from bs4 import BeautifulSoup
        r = requests.get(url, headers=UA, timeout=10)
        soup = BeautifulSoup(r.text, "html.parser")
        for t in soup(["script", "style", "nav", "footer", "header", "aside", "form"]):
            t.decompose()
        paras = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
        text = " ".join(p for p in paras if len(p) > 40)
        return text[:max_chars]
    except Exception:
        return ""

def gather_sources(query, n=6, news=False, full=True):
    res = web_search(query, n, news)
    if full and res:
        with ThreadPoolExecutor(max_workers=5) as ex:
            texts = list(ex.map(lambda r: fetch_article(r["url"]), res))
        for r, t in zip(res, texts):
            r["text"] = t if len(t) > 300 else r.get("snippet", "")
    else:
        for r in res:
            r["text"] = r.get("snippet", "")
    ctx = "\n\n".join(f"[{i+1}] {r['title']}\nURL: {r['url']}\n{r['text']}" for i, r in enumerate(res))
    return res, clip(ctx, 16000)

def show_sources(res):
    if res:
        with st.expander(f"🔗 Fonti ({len(res)})"):
            for i, r in enumerate(res, 1):
                st.markdown(f"{i}. [{r['title'] or r['url']}]({r['url']})")

# =====================================================================
#  DIAGRAMMI MERMAID
# =====================================================================
def render_mermaid(code, height=520):
    safe = htmllib.escape(code)
    page = f"""
<div style="background:#1A1A18;border:1px solid #34342F;border-radius:12px;padding:12px;overflow:auto;">
<pre class="mermaid" style="background:transparent;color:#ECEBE8;margin:0;">{safe}</pre></div>
<script type="module">
import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';
mermaid.initialize({{startOnLoad:true, theme:'dark', securityLevel:'loose'}});
</script>"""
    components.html(page, height=height, scrolling=True)

# =====================================================================
#  PYTHON STUDIO
# =====================================================================
def execute_python_code(code, df=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    import seaborn as sns
    import plotly.express as px
    import plotly.graph_objects as go
    plt.close("all")
    plt.style.use("dark_background")
    ns = {"pd": pd, "np": np, "plt": plt, "sns": sns, "px": px, "go": go, "df": df}
    out = io.StringIO()
    err = None
    try:
        with contextlib.redirect_stdout(out):
            exec(code, ns)
    except Exception:
        err = traceback.format_exc(limit=3)
    figs = [plt.figure(n) for n in plt.get_fignums()]
    pfigs = [v for v in ns.values() if isinstance(v, go.Figure)]
    tables = [ns[k] for k in ("risultato", "result") if isinstance(ns.get(k), pd.DataFrame)]
    return {"stdout": out.getvalue(), "figs": figs, "pfigs": pfigs, "tables": tables, "error": err}

# =====================================================================
#  LOGIN
# =====================================================================
def check_password():
    pw = str(get_secret_val("APP_PASSWORD", ""))
    if not pw or st.session_state.auth:
        return True
    inject_css(wide=False)
    st.markdown('<div class="hero"><h1>✨ AI Workspace</h1><p>Inserisci la password per entrare</p></div>',
                unsafe_allow_html=True)
    with st.form("login"):
        p = st.text_input("Password", type="password")
        ok = st.form_submit_button("Entra", type="primary")
    if ok:
        if p == pw:
            st.session_state.auth = True
            st.rerun()
        else:
            st.error("Password errata")
    st.stop()

# =====================================================================
#  PAGINE
# =====================================================================
SUGGESTIONS = [
    ("⏰ Imposta un promemoria", "Ricordami tra 10 minuti di fare una pausa"),
    ("🔎 Cerca notizie", "Dammi le ultime notizie sull'intelligenza artificiale"),
    ("✍️ Scrivi un testo", "Scrivi una email professionale per chiedere un appuntamento"),
    ("💡 Spiega un concetto", "Spiegami in modo semplice come funziona l'inflazione"),
]

def page_chat():
    prompt = st.session_state.pop("pending_prompt", None)
    typed = st.chat_input("Scrivi un messaggio…")
    prompt = typed or prompt

    if st.session_state.chat:
        top = st.columns([6, 1])
        if top[1].button("🗑️ Nuova", help="Nuova conversazione", use_container_width=True):
            st.session_state.chat = []
            st.rerun()

    for m in st.session_state.chat:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            if m.get("reasoning"):
                with st.expander("🧠 Ragionamento"):
                    st.markdown(m["reasoning"])
            if m.get("engine"):
                st.caption(m["engine"])

    if not st.session_state.chat and not prompt:
        st.markdown('<div class="hero"><h1>Ciao, come posso aiutarti?</h1>'
                    '<p>Chiedimi qualsiasi cosa, oppure parti da un suggerimento.</p></div>',
                    unsafe_allow_html=True)
        cols = st.columns(2)
        for i, (label, text) in enumerate(SUGGESTIONS):
            if cols[i % 2].button(label, key=f"sug{i}", use_container_width=True):
                st.session_state.pending_prompt = text
                st.rerun()

    if not prompt:
        return

    st.session_state.chat.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        # 1) memoria a lungo termine
        mm = MEMORY_RE.match(prompt)
        if mm:
            r = api_call("save_memory", {"content": mm.group(2).strip()})
            if r.get("ok"):
                get_memories(force=True)
                reply = f"🧠 Memorizzato: {mm.group(2).strip()}"
            else:
                reply = f"❌ Non sono riuscito a salvare in memoria: {r.get('error')}"
            st.markdown(reply)
            st.session_state.chat.append({"role": "assistant", "content": reply})
            return
        # 2) promemoria
        with st.spinner("Elaboro…"):
            rem = extract_and_schedule_reminder(prompt)
        if rem is not None:
            st.markdown(rem["text"])
            st.session_state.chat.append({"role": "assistant", "content": rem["text"]})
            return
        # 3) risposta AI
        mems = get_memories()
        mem_txt = "\n".join("- " + str(x.get("content", "")) for x in mems[-30:]) or "(nessuna)"
        now = datetime.now()
        system = (f"Sei un assistente AI personale, chiaro, utile e conciso. Rispondi in italiano salvo diversa richiesta. "
                  f"Oggi è {GIORNI[now.weekday()]} {now:%d/%m/%Y}, ore {now:%H:%M}. "
                  f"Informazioni che l'utente ti ha chiesto di ricordare:\n{mem_txt}")
        msgs = [{"role": "system", "content": system}] + \
               [{"role": m["role"], "content": m["content"]} for m in st.session_state.chat[-16:]]
        with st.spinner("Sto pensando…"):
            try:
                content, reasoning, eng = call_llm(msgs, st.session_state.engine, st.session_state.effort, 0.6)
            except Exception as e:
                content, reasoning, eng = f"❌ Errore AI: {e}", "", ""
        st.markdown(content)
        if reasoning:
            with st.expander("🧠 Ragionamento"):
                st.markdown(reasoning)
        if eng:
            st.caption(eng)
        st.session_state.chat.append({"role": "assistant", "content": content,
                                      "reasoning": reasoning, "engine": eng})

def page_team():
    header("👥 Team Multi-Agente", "Reporter, Analyst e Reviewer lavorano in sequenza sul tuo argomento.")
    topic = st.text_area("Argomento o domanda", height=100,
                         placeholder="Es. Impatto dell'intelligenza artificiale sul mercato del lavoro in Italia")
    c1, c2 = st.columns(2)
    use_web = c1.checkbox("🌐 Il Reporter usa il web", value=True)
    n = c2.slider("Fonti web", 3, 8, 5, disabled=not use_web)
    if not st.button("🚀 Avvia il team", type="primary"):
        if st.session_state.get("team_out"):
            st.markdown("---")
            st.markdown(st.session_state.team_out)
            export_buttons(st.session_state.get("team_title", "Report"), st.session_state.team_out, "team")
        return
    if not topic.strip():
        st.warning("Scrivi un argomento.")
        return
    eff = st.session_state.effort
    try:
        with st.status("📰 Reporter al lavoro…", expanded=False) as s:
            ctx, res = "", []
            if use_web:
                res, ctx = gather_sources(topic, n)
            m = [{"role": "system", "content": "Sei il Reporter: raccogli fatti verificabili e scrivi una bozza di report "
                  "strutturata in italiano, citando le fonti con [numero]. Non inventare."},
                 {"role": "user", "content": f"ARGOMENTO: {topic}\n\nFONTI:\n{ctx or '(nessuna fonte web: usa le tue conoscenze e dichiaralo)'}"}]
            draft, _, e1 = call_llm(m, "Google Gemini", "medium", 0.4)
            s.update(label=f"📰 Reporter completato ({e1})", state="complete")
        with st.status("🔬 Analyst al lavoro…", expanded=False) as s:
            m = [{"role": "system", "content": "Sei l'Analyst: analizza la bozza, individua trend, cause, rischi, "
                  "opportunità e implicazioni pratiche. Sii critico e concreto, in italiano."},
                 {"role": "user", "content": f"ARGOMENTO: {topic}\n\nBOZZA:\n{clip(draft)}"}]
            analysis, _, e2 = call_llm(m, "Groq (gpt-oss-120b)", "high" if eff != "low" else "low", 0.4)
            s.update(label=f"🔬 Analyst completato ({e2})", state="complete")
        with st.status("✅ Reviewer al lavoro…", expanded=False) as s:
            m = [{"role": "system", "content": "Sei il Reviewer: unisci bozza e analisi in un report finale chiaro, "
                  "corretto e ben formattato in Markdown (titolo, sintesi, sezioni, conclusioni, fonti). "
                  "Correggi errori e contraddizioni, rimuovi le ripetizioni."},
                 {"role": "user", "content": f"ARGOMENTO: {topic}\n\nBOZZA:\n{clip(draft, 7000)}\n\nANALISI:\n{clip(analysis, 6000)}"}]
            final, _, e3 = call_llm(m, st.session_state.engine, eff, 0.3)
            s.update(label=f"✅ Reviewer completato ({e3})", state="complete")
    except Exception as e:
        st.error(f"Errore: {e}")
        return
    st.session_state.team_out = final
    st.session_state.team_title = f"Report: {topic[:60]}"
    st.markdown("---")
    st.markdown(final)
    show_sources(res)
    with st.expander("📰 Bozza del Reporter"):
        st.markdown(draft)
    with st.expander("🔬 Analisi dell'Analyst"):
        st.markdown(analysis)
    export_buttons(st.session_state.team_title, final, "team")

def page_dossier():
    header("🔎 Web Search & Dossier", "Cerca sul web, legge gli articoli completi e scrive un dossier con fonti.")
    q = st.text_input("Cosa vuoi cercare?", placeholder="Es. novità sui chip per intelligenza artificiale")
    c1, c2, c3 = st.columns(3)
    mode = c1.radio("Tipo", ["Web", "Notizie"], horizontal=True)
    n = c2.slider("Numero fonti", 3, 8, 5)
    full = c3.checkbox("Leggi articoli completi", value=True)
    if st.button("🔍 Cerca e crea dossier", type="primary"):
        if not q.strip():
            st.warning("Scrivi cosa cercare.")
            return
        with st.spinner("Cerco e leggo le fonti…"):
            res, ctx = gather_sources(q, n, mode == "Notizie", full)
        if not res:
            st.error("Nessun risultato trovato. Riprova con altre parole.")
            return
        with st.spinner("Scrivo il dossier…"):
            out = ask("Sei un analista. Scrivi un dossier in italiano, in Markdown: titolo, sintesi esecutiva, punti chiave, "
                      "approfondimenti, dati e numeri, conclusioni. Cita le fonti con [numero]. Non inventare.",
                      f"RICERCA: {q}\n\nFONTI:\n{ctx}", temp=0.3)
        if out:
            st.session_state.dossier = (q, out, res)
    if st.session_state.get("dossier"):
        q0, out, res = st.session_state.dossier
        st.markdown("---")
        st.markdown(out)
        show_sources(res)
        export_buttons(f"Dossier: {q0[:60]}", out, "dossier")

def get_transcript(vid):
    from youtube_transcript_api import YouTubeTranscriptApi
    langs = ["it", "en"]
    if hasattr(YouTubeTranscriptApi, "get_transcript"):
        data = YouTubeTranscriptApi.get_transcript(vid, languages=langs)
        return " ".join(d["text"] for d in data)
    data = YouTubeTranscriptApi().fetch(vid, languages=langs)
    return " ".join((getattr(s, "text", None) or s["text"]) for s in data)

def page_video():
    header("🎬 Video Intelligence", "Incolla un link YouTube: trascrizione, riassunto e domande sul video.")
    url = st.text_input("Link YouTube", placeholder="https://www.youtube.com/watch?v=...")
    task = st.selectbox("Cosa vuoi ottenere?", ["Riassunto completo", "Punti chiave e takeaway",
                                                "Capitoli con indice", "Domanda personalizzata"])
    question = st.text_input("La tua domanda sul video") if task == "Domanda personalizzata" else ""
    if st.button("▶️ Analizza video", type="primary"):
        m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", url or "")
        if not m:
            st.warning("Link YouTube non valido.")
            return
        vid = m.group(1)
        title = ""
        try:
            title = requests.get("https://www.youtube.com/oembed",
                                 params={"url": f"https://www.youtube.com/watch?v={vid}", "format": "json"},
                                 timeout=8).json().get("title", "")
        except Exception:
            pass
        with st.spinner("Scarico la trascrizione…"):
            try:
                tr = get_transcript(vid)
            except Exception as e:
                st.error("Trascrizione non disponibile per questo video (sottotitoli disattivati o video bloccato). "
                         f"Dettaglio: {str(e)[:200]}")
                return
        st.video(f"https://www.youtube.com/watch?v={vid}")
        prompts = {
            "Riassunto completo": "Scrivi un riassunto completo e ben strutturato del video.",
            "Punti chiave e takeaway": "Elenca i punti chiave e i takeaway pratici.",
            "Capitoli con indice": "Dividi il contenuto in capitoli con titolo e breve descrizione.",
            "Domanda personalizzata": f"Rispondi a questa domanda basandoti solo sul video: {question}"}
        with st.spinner("Analizzo…"):
            out = ask("Sei un analista di contenuti video. Rispondi in italiano, in Markdown, basandoti solo sulla trascrizione.",
                      f"TITOLO: {title}\n\nTRASCRIZIONE:\n{clip(tr, 24000)}\n\nCOMPITO: {prompts[task]}", temp=0.3)
        if out:
            st.session_state.video_out = (title or vid, out)
        with st.expander("📜 Trascrizione completa"):
            st.write(tr)
    if st.session_state.get("video_out"):
        t, out = st.session_state.video_out
        st.markdown("---")
        st.markdown(out)
        export_buttons(f"Video: {t[:60]}", out, "video")

@st.cache_data(ttl=120, show_spinner=False)
def load_history(ticker, period, interval):
    import yfinance as yf
    return yf.Ticker(ticker).history(period=period, interval=interval)

def page_markets():
    header("📈 Mercati Live", "Prezzi e grafici in tempo quasi reale (dati Yahoo Finance).")
    presets = {"S&P 500": "^GSPC", "Nasdaq": "^IXIC", "FTSE MIB": "FTSEMIB.MI", "Bitcoin": "BTC-USD",
               "Ethereum": "ETH-USD", "Oro": "GC=F", "Petrolio": "CL=F", "EUR/USD": "EURUSD=X",
               "Apple": "AAPL", "Nvidia": "NVDA", "Tesla": "TSLA"}
    c1, c2, c3 = st.columns([3, 2, 1.5])
    sel = c1.multiselect("Strumenti", list(presets), default=["S&P 500", "Bitcoin"])
    extra = c2.text_input("Altri ticker", placeholder="MSFT, ENI.MI")
    period = c3.selectbox("Periodo", ["1d", "5d", "1mo", "3mo", "6mo", "1y", "5y"], index=2)
    kind = st.radio("Grafico", ["Candele", "Linea"], horizontal=True)
    interval = {"1d": "5m", "5d": "30m"}.get(period, "1d" if period != "5y" else "1wk")
    tickers = [presets[s] for s in sel] + [t.strip().upper() for t in extra.split(",") if t.strip()]
    if not tickers:
        st.info("Scegli almeno uno strumento.")
        return
    import plotly.graph_objects as go
    summary, norm = [], go.Figure()
    for t in tickers:
        try:
            h = load_history(t, period, interval)
        except Exception as e:
            st.warning(f"{t}: errore dati ({e})")
            continue
        if h is None or h.empty:
            st.warning(f"{t}: nessun dato disponibile.")
            continue
        last, first = float(h["Close"].iloc[-1]), float(h["Close"].iloc[0])
        chg = (last / first - 1) * 100 if first else 0
        summary.append(f"{t}: ultimo {last:.2f}, variazione {chg:+.2f}% su {period}")
        st.metric(t, f"{last:,.2f}", f"{chg:+.2f}%")
        fig = go.Figure()
        if kind == "Candele":
            fig.add_trace(go.Candlestick(x=h.index, open=h["Open"], high=h["High"], low=h["Low"], close=h["Close"],
                                         increasing_line_color="#5BBF8A", decreasing_line_color="#E5645A"))
            fig.update_layout(xaxis_rangeslider_visible=False)
        else:
            fig.add_trace(go.Scatter(x=h.index, y=h["Close"], mode="lines", line=dict(color="#D97757", width=2)))
        fig.update_layout(template="plotly_dark", paper_bgcolor="#141413", plot_bgcolor="#141413",
                          height=340, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig, use_container_width=True)
        norm.add_trace(go.Scatter(x=h.index, y=h["Close"] / first * 100, mode="lines", name=t))
    if len(summary) > 1:
        st.markdown("**Confronto (base 100)**")
        norm.update_layout(template="plotly_dark", paper_bgcolor="#141413", plot_bgcolor="#141413",
                           height=340, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(norm, use_container_width=True)
    if summary and st.button("🤖 Commento AI sui mercati", type="primary"):
        with st.spinner("Analizzo…"):
            out = ask("Sei un analista finanziario prudente. Commenta in italiano, in modo breve e chiaro, i dati forniti. "
                      "Non dare consigli di investimento personalizzati.", "\n".join(summary), temp=0.4)
        if out:
            st.markdown(out)

def read_table(f):
    name = f.name.lower()
    if name.endswith(".csv"):
        return pd.read_csv(f, sep=None, engine="python")
    return pd.read_excel(f)

def page_python():
    header("🐍 Python Data Studio", "Carica un file dati, chiedi un'analisi all'AI o scrivi il codice tu.")
    up = st.file_uploader("File dati (CSV o Excel) — opzionale", type=["csv", "xlsx", "xls"])
    df = None
    if up is not None:
        try:
            df = read_table(up)
            st.caption(f"Caricato: {df.shape[0]} righe × {df.shape[1]} colonne (variabile `df`)")
            st.dataframe(df.head(50), use_container_width=True)
        except Exception as e:
            st.error(f"Impossibile leggere il file: {e}")
    req = st.text_input("Chiedi all'AI di scrivere il codice", placeholder="Es. grafico a barre delle vendite per mese")
    if st.button("✨ Genera codice", type="primary"):
        if not req.strip():
            st.warning("Scrivi cosa vuoi ottenere.")
        else:
            info = ""
            if df is not None:
                info = f"DataFrame `df` con colonne e tipi:\n{df.dtypes.to_string()}\n\nPrime righe:\n{df.head(5).to_string()}"
            with st.spinner("Scrivo il codice…"):
                out = ask("Scrivi SOLO codice Python in un blocco ```python, senza spiegazioni. Sono già importati: pd, np, plt, "
                          "sns, px, go, e la variabile df (può essere None). Per i grafici usa plt (matplotlib/seaborn) oppure "
                          "plotly salvando la figura in una variabile (es. fig). Usa print() per i testi e salva le tabelle "
                          "in una variabile chiamata risultato. Non leggere file dal disco.",
                          f"{info}\n\nRICHIESTA: {req}", temp=0.2, show_engine=False)
            if out:
                st.session_state["ds_code"] = strip_fences(out)
    code = st.text_area("Codice Python", key="ds_code", height=260,
                        placeholder="print(df.describe())" if df is not None else "print('Ciao!')")
    if st.button("▶️ Esegui codice", type="primary"):
        if not code.strip():
            st.warning("Non c'è codice da eseguire.")
            return
        with st.spinner("Eseguo…"):
            res = execute_python_code(code, df)
        if res["error"]:
            st.error("Errore nel codice:")
            st.code(res["error"])
        if res["stdout"]:
            st.code(res["stdout"])
        for t in res["tables"]:
            st.dataframe(t, use_container_width=True)
            st.download_button("⬇️ Scarica tabella CSV", t.to_csv(index=False).encode("utf-8"),
                               "risultato.csv", "text/csv")
        for f in res["figs"]:
            st.pyplot(f)
        for f in res["pfigs"]:
            st.plotly_chart(f, use_container_width=True)

def page_diagrams():
    header("📊 Diagrammi & Mappe", "Descrivi un processo o un'idea: l'AI crea il diagramma.")
    types = {"Flowchart (processo)": "flowchart TD", "Sequenza": "sequenceDiagram", "Mappa mentale": "mindmap",
             "Gantt (pianificazione)": "gantt", "Classi": "classDiagram", "Database (ER)": "erDiagram",
             "Timeline": "timeline", "Torta": "pie"}
    c1, c2 = st.columns([3, 1.4])
    desc = c1.text_area("Cosa vuoi rappresentare?", height=100,
                        placeholder="Es. Processo di assunzione: candidatura, colloquio, offerta, onboarding")
    tname = c2.selectbox("Tipo", list(types))
    if st.button("✨ Genera diagramma", type="primary"):
        if not desc.strip():
            st.warning("Descrivi cosa vuoi rappresentare.")
        else:
            with st.spinner("Disegno…"):
                out = ask("Genera SOLO codice Mermaid v10 valido, senza spiegazioni e senza ```. "
                          f"Tipo di diagramma: {types[tname]}. Etichette in italiano, brevi; evita parentesi e caratteri "
                          "speciali nei testi dei nodi (usa le virgolette se servono spazi o simboli).",
                          desc, temp=0.2, show_engine=False)
            if out:
                st.session_state["mm_code"] = strip_fences(out)
    code = st.text_area("Codice Mermaid (modificabile)", key="mm_code", height=200)
    if code.strip():
        render_mermaid(code)
        st.download_button("⬇️ Scarica codice (.mmd)", code.encode("utf-8"), "diagramma.mmd")
        st.caption("Se il diagramma non appare, modifica il codice sopra o rigenera: l'AI a volte sbaglia la sintassi.")

def read_file_text(f):
    name = f.name.lower()
    data = f.getvalue()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        r = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in r.pages)
    if name.endswith(".docx"):
        from docx import Document
        d = Document(io.BytesIO(data))
        txt = "\n".join(p.text for p in d.paragraphs)
        for t in d.tables:
            for row in t.rows:
                txt += "\n" + " | ".join(c.text for c in row.cells)
        return txt
    if name.endswith((".csv", ".xlsx", ".xls")):
        f.seek(0)
        df = read_table(f)
        return f"Tabella {df.shape[0]}x{df.shape[1]}\n{df.describe(include='all').to_string()}\n\nPrime righe:\n{df.head(30).to_string()}"
    return data.decode("utf-8", errors="replace")

def page_files():
    header("📄 Analisi File & Report", "Carica documenti, tabelle o immagini e ottieni analisi ed export.")
    files = st.file_uploader("File", accept_multiple_files=True,
                             type=["pdf", "docx", "txt", "md", "csv", "xlsx", "xls", "png", "jpg", "jpeg", "webp"])
    task = st.selectbox("Cosa vuoi fare?", ["Riassunto", "Punti chiave e azioni da fare", "Analisi critica",
                                            "Estrai dati in tabella", "Domanda personalizzata"])
    q = st.text_input("La tua domanda") if task == "Domanda personalizzata" else ""
    if st.button("🔬 Analizza", type="primary"):
        if not files:
            st.warning("Carica almeno un file.")
            return
        text, images = "", []
        for f in files:
            if f.name.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                mime = "image/png" if f.name.lower().endswith(".png") else \
                       "image/webp" if f.name.lower().endswith(".webp") else "image/jpeg"
                images.append((mime, f.getvalue()))
            else:
                try:
                    text += f"\n\n=== FILE: {f.name} ===\n{read_file_text(f)}"
                except Exception as e:
                    st.warning(f"{f.name}: impossibile leggere ({e})")
        prompts = {"Riassunto": "Scrivi un riassunto chiaro e strutturato.",
                   "Punti chiave e azioni da fare": "Elenca i punti chiave e le azioni concrete da fare.",
                   "Analisi critica": "Fai un'analisi critica: punti di forza, debolezze, rischi, incoerenze.",
                   "Estrai dati in tabella": "Estrai i dati principali e presentali in tabelle Markdown.",
                   "Domanda personalizzata": f"Rispondi a questa domanda: {q}"}
        with st.spinner("Analizzo… (le immagini usano Gemini)"):
            out = ask("Sei un analista di documenti. Rispondi in italiano, in Markdown, basandoti solo sui contenuti forniti.",
                      f"{clip(text, 20000) or '(nessun testo, vedi immagini)'}\n\nCOMPITO: {prompts[task]}",
                      temp=0.3, images=images or None)
        if out:
            st.session_state.file_out = out
    if st.session_state.get("file_out"):
        st.markdown("---")
        st.markdown(st.session_state.file_out)
        export_buttons("Analisi documento", st.session_state.file_out, "file")

def page_competitor():
    header("🎯 Competitor Radar & SWOT", "Confronto con i concorrenti e analisi SWOT basata su notizie recenti.")
    me = st.text_input("La tua azienda / prodotto", placeholder="Es. Tesla")
    comp = st.text_input("Concorrenti (separati da virgola)", placeholder="Es. BYD, Volkswagen, Stellantis")
    sector = st.text_input("Settore (facoltativo)", placeholder="Es. auto elettriche")
    web = st.checkbox("🌐 Cerca notizie recenti sul web", value=True)
    if st.button("🎯 Genera analisi", type="primary"):
        names = [x.strip() for x in comp.split(",") if x.strip()]
        if not me.strip() or not names:
            st.warning("Inserisci la tua azienda e almeno un concorrente.")
            return
        ctx, allres = "", []
        if web:
            with st.spinner("Raccolgo notizie…"):
                for nme in [me.strip()] + names[:5]:
                    res = web_search(f"{nme} {sector}".strip(), 4, news=True)
                    allres += res
                    ctx += f"\n\n### {nme}\n" + "\n".join(f"- {r['title']}: {r.get('snippet','')[:250]}" for r in res)
        with st.spinner("Preparo l'analisi…"):
            out = ask("Sei un consulente di strategia. Scrivi in italiano, in Markdown: 1) Panoramica del mercato, "
                      "2) Tabella comparativa (Markdown) tra l'azienda e i concorrenti, 3) Analisi SWOT dell'azienda "
                      "(Punti di forza, Debolezze, Opportunità, Minacce), 4) Radar: mosse recenti dei concorrenti, "
                      "5) Raccomandazioni strategiche. Basati sulle notizie fornite e sulle tue conoscenze, "
                      "segnalando cosa è incerto.",
                      f"AZIENDA: {me}\nCONCORRENTI: {', '.join(names)}\nSETTORE: {sector or 'non indicato'}\n\n"
                      f"NOTIZIE RECENTI:{clip(ctx, 9000) or ' (non disponibili)'}", temp=0.4)
        if out:
            st.session_state.comp_out = (me, out, allres)
    if st.session_state.get("comp_out"):
        me0, out, allres = st.session_state.comp_out
        st.markdown("---")
        st.markdown(out)
        show_sources(allres)
        export_buttons(f"Competitor Radar: {me0}", out, "comp")

def page_briefing():
    header("🌅 Daily Briefing", "Anteprima del briefing e invio immediato su Telegram.")
    st.info("Il briefing automatico delle 8:00 parte da Google Apps Script, anche a PC spento. "
            "Qui puoi vederne un'anteprima o inviarlo subito.")
    topics = st.text_input("Argomenti", value="intelligenza artificiale OR tecnologia OR mercati finanziari")
    if st.button("📰 Genera anteprima", type="primary"):
        with st.spinner("Leggo le notizie…"):
            news = fetch_news_rss(topics, 8)
            rems, _err = get_reminders()
            today = datetime.now().strftime("%Y-%m-%d")
            todays = [f"{r.get('due_at','')[11:16]} - {r.get('message','')}" for r in (rems or [])
                      if str(r.get("due_at", "")).startswith(today)]
        if not news:
            st.error("Nessuna notizia trovata.")
            return
        with st.spinner("Scrivo il briefing…"):
            out = ask("Sei un assistente personale. Scrivi un briefing mattutino in italiano, breve (max 1500 caratteri), "
                      "in testo semplice con elenchi puntati. Sezioni: Notizie chiave (2 righe ciascuna, perché conta), "
                      "Promemoria di oggi, Un consiglio per la giornata.",
                      "NOTIZIE:\n" + "\n".join("- " + n["title"] for n in news) +
                      "\n\nPROMEMORIA DI OGGI:\n" + ("\n".join(todays) or "Nessuno"), temp=0.4)
        if out:
            links = "\n".join(n["url"] for n in news[:5])
            st.session_state.brief = (plain(out), links)
    if st.session_state.get("brief"):
        text, links = st.session_state.brief
        st.markdown('<div class="card">' + htmllib.escape(text).replace("\n", "<br>") + "</div>", unsafe_allow_html=True)
        if st.button("📨 Invia su Telegram ora", type="primary"):
            r = api_call("send_telegram", {"text": f"🌅 BRIEFING DEL {datetime.now():%d/%m/%Y}\n\n{text}\n\n🔗 Link:\n{links}"})
            st.success("Inviato! Controlla Telegram.") if r.get("ok") else st.error(f"Errore: {r.get('error')}")

def page_reminders():
    header("⏰ Promemoria", "Ti arrivano su Telegram all'ora scelta, anche con PC e browser chiusi.")
    default = datetime.now() + timedelta(minutes=10)
    with st.form("new_rem"):
        c1, c2 = st.columns(2)
        d = c1.date_input("Data", value=default.date())
        t = c2.time_input("Ora", value=default.time().replace(second=0, microsecond=0))
        msg = st.text_input("Messaggio", placeholder="Es. Chiamare il commercialista")
        go_ = st.form_submit_button("➕ Aggiungi promemoria", type="primary")
    if go_:
        due = datetime.combine(d, t)
        if not msg.strip():
            st.warning("Scrivi il messaggio.")
        elif due < datetime.now() - timedelta(minutes=1):
            st.warning("L'orario scelto è già passato.")
        else:
            r = api_call("create", {"due_at": due.strftime("%Y-%m-%d %H:%M"), "message": msg.strip()})
            if r.get("ok"):
                st.success(f"Promemoria creato per {due:%d/%m/%Y %H:%M}")
            else:
                st.error(f"Errore: {r.get('error')}")
    st.markdown("#### In attesa")
    rems, err = get_reminders()
    if rems is None:
        st.error(f"Impossibile leggere i promemoria: {err}")
        return
    if not rems:
        st.caption("Nessun promemoria in attesa. Puoi anche scriverlo in chat: «Ricordami tra 10 minuti di…»")
    for r in sorted(rems, key=lambda x: x.get("due_at", "")):
        c1, c2 = st.columns([6, 1])
        c1.markdown(f'<div class="card"><b>{htmllib.escape(str(r.get("due_at","")))}</b><br>'
                    f'{htmllib.escape(str(r.get("message","")))}</div>', unsafe_allow_html=True)
        if c2.button("🗑️", key=f"delr_{r.get('id')}", help="Elimina"):
            api_call("delete", {"id": r.get("id")})
            st.rerun()

def page_memory():
    header("🧠 Memoria", "Cose che l'assistente ricorda sempre di te. In chat puoi scrivere «Ricorda che…».")
    with st.form("new_mem"):
        txt = st.text_area("Nuova informazione da ricordare", height=80,
                           placeholder="Es. Mi chiamo Manuel e lavoro nel settore finanziario")
        ok = st.form_submit_button("💾 Salva in memoria", type="primary")
    if ok and txt.strip():
        r = api_call("save_memory", {"content": txt.strip()})
        if r.get("ok"):
            get_memories(force=True)
            st.success("Salvato!")
        else:
            st.error(f"Errore: {r.get('error')}")
    mems = get_memories(force=True)
    st.markdown(f"#### Ricordi salvati ({len(mems)})")
    if not mems:
        st.caption("Ancora nessun ricordo.")
    for m in mems:
        c1, c2 = st.columns([6, 1])
        c1.markdown(f'<div class="card">{htmllib.escape(str(m.get("content","")))}<br>'
                    f'<span style="color:#A8A69F;font-size:.8rem">{htmllib.escape(str(m.get("created_at","")))}</span></div>',
                    unsafe_allow_html=True)
        if c2.button("🗑️", key=f"delm_{m.get('id')}", help="Dimentica"):
            api_call("delete_memory", {"id": m.get("id")})
            get_memories(force=True)
            st.rerun()

def page_settings():
    header("⚙️ Impostazioni", "Stato dei servizi e strumenti di controllo.")
    st.markdown("#### Collegamento backend (Google Apps Script)")
    c1, c2 = st.columns(2)
    if c1.button("🔌 Verifica connessione", use_container_width=True):
        r = api_call("ping")
        if r.get("ok"):
            st.success(f"Connesso · versione {r.get('version')} · ora server {r.get('time')}")
            if r.get("sheet_url"):
                st.markdown(f"📗 [Apri il foglio Google]({r['sheet_url']})")
        else:
            st.error(f"Non connesso: {r.get('error')}")
    if c2.button("🧪 Invia Test Telegram Ora", type="primary", use_container_width=True):
        r = api_call("create", {"due_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                                "message": "🧪 Test dall'app AI Workspace: funziona!"})
        if r.get("ok"):
            st.success("Test registrato. Il messaggio arriva su Telegram entro circa 1 minuto.")
        else:
            st.error(f"Errore: {r.get('error')}")
    st.markdown("#### Motori AI")
    st.write(f"- Chiavi Groq configurate: **{len(get_keys('GROQ_API_KEYS'))}** · modello `{get_secret_val('GROQ_MODEL', 'openai/gpt-oss-120b')}`")
    st.write(f"- Chiavi Gemini configurate: **{len(get_keys('GEMINI_API_KEYS'))}** · modello `{get_secret_val('GEMINI_MODEL', 'gemini-2.5-flash')}`")
    st.caption("Motore e livello di ragionamento si scelgono nella barra laterale.")
    if st.button("🩺 Prova i motori AI"):
                for name in ["Groq (gpt-oss-120b)", "Google Gemini", "🚀 Potente (modelli top)"]:
            try:
                c, _r, e = call_llm([{"role": "user", "content": "Rispondi solo: OK"}], name, "low", 0)
                st.success(f"{name}: risponde ({e})")
            except Exception as ex:
                st.error(f"{name}: {str(ex)[:250]}")
    st.markdown("#### Sessione")
    c1, c2 = st.columns(2)
    if c1.button("🗑️ Cancella conversazione chat", use_container_width=True):
        st.session_state.chat = []
        st.success("Conversazione cancellata.")
    if str(get_secret_val("APP_PASSWORD", "")) and c2.button("🚪 Esci", use_container_width=True):
        st.session_state.auth = False
        st.rerun()
    st.caption(f"Ora attuale dell'app: {datetime.now():%d/%m/%Y %H:%M} (Europe/Rome)")

PAGES = {
    "💬 Chat Assistente": page_chat, "👥 Team Multi-Agente": page_team,
    "🔎 Web Search & Dossier": page_dossier, "🎬 Video Intelligence": page_video,
    "📈 Mercati Live": page_markets, "🐍 Python Data Studio": page_python,
    "📊 Diagrammi & Mappe": page_diagrams, "📄 Analisi File & Report": page_files,
    "🎯 Competitor Radar & SWOT": page_competitor, "🌅 Daily Briefing": page_briefing,
    "⏰ Promemoria": page_reminders, "🧠 Memoria": page_memory, SETTINGS_PAGE: page_settings,
}

# =====================================================================
#  AVVIO: login, sidebar, pagina
# =====================================================================
check_password()

def set_page(p):
    st.session_state.page = p

with st.sidebar:
    st.markdown('<div class="brand"><div class="brand-mark">✨</div><div>'
                '<div class="brand-name">AI Workspace</div>'
                '<div class="brand-sub">Il tuo team AI personale</div></div></div>', unsafe_allow_html=True)
    for group, items in NAV:
        st.markdown(f'<div class="navgroup">{group}</div>', unsafe_allow_html=True)
        for it in items:
            st.button(it, key=f"nav_{it}", use_container_width=True, on_click=set_page, args=(it,),
                      type="primary" if st.session_state.page == it else "secondary")
    st.markdown('<div class="navgroup">Sistema</div>', unsafe_allow_html=True)
    st.button(SETTINGS_PAGE, key="nav_settings", use_container_width=True, on_click=set_page,
              args=(SETTINGS_PAGE,), type="primary" if st.session_state.page == SETTINGS_PAGE else "secondary")
    st.markdown("---")
    with st.expander("🤖 Motore AI", expanded=False):
        st.selectbox("Motore", ENGINES, key="engine")
        st.select_slider("Ragionamento (Groq)", options=["low", "medium", "high"], key="effort")
        st.caption("Auto = Groq con ripiego automatico su Gemini (e viceversa).")

page = st.session_state.page if st.session_state.page in PAGES else CHAT_PAGE
inject_css(wide=(page != CHAT_PAGE))
PAGES[page]()
