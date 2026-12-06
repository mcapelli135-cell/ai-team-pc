# -*- coding: utf-8 -*-
import os
import time
os.environ["TZ"] = "Europe/Rome"
try:
    time.tzset()
except Exception:
    pass
import io
import re
import json
import base64
import threading
import contextlib
import traceback
from datetime import datetime, timedelta, date
from html import escape as esc
import requests
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
st.set_page_config(page_title="AI Team", page_icon="🤖", layout="wide", initial_sidebar_state="expanded")
# ============================ COSTANTI ============================
ENGINES = ["Auto", "Groq (gpt-oss-120b)", "Google Gemini", "🚀 Potente (modelli top)"]
AUTO_LABEL = "🔄 Automatico (motore della barra laterale)"
HOME = "🏠 Home"
CHAT = "💬 Chat Assistente"
TEAM = "👥 Team Multi-Agente"
SEARCH = "🔎 Web Search & Dossier"
VIDEO = "🎬 Video Intelligence"
MARKETS = "📈 Mercati Live"
STUDIO = "🐍 Python Data Studio"
DIAGRAMS = "📊 Diagrammi & Mappe"
FILES = "📄 Analisi File & Report"
RADAR = "🎯 Competitor Radar & SWOT"
BRIEFING = "🌅 Daily Briefing"
REMINDERS = "⏰ Promemoria"
MEMORY = "🧠 Memoria"
HISTORY = "🗂️ Cronologia"
SETTINGS = "⚙️ Impostazioni"
QUICK = [HOME, CHAT, TEAM]
NAV_TOOLS = {
    "Ricerca": [SEARCH, VIDEO, MARKETS],
    "Strumenti": [STUDIO, DIAGRAMS, FILES, RADAR],
    "Automazione": [BRIEFING, REMINDERS, MEMORY, HISTORY],
}
TOOL_PAGES = [p for items in NAV_TOOLS.values() for p in items]
EXTRA_ICONS = {
    "Analisi_Finanza": "💹", "Heatmap_Mercato": "🟩", "Studio_AI": "🧪", "Modelli_AI": "🧬",
    "Monitor_Modelli": "📡", "Qualita_AI": "⚖️", "Ricerca_Approfondita": "🔬",
    "Documenti_AI": "📚", "Sentiment_Notizie": "📰",
}
UPLOAD_TYPES = ["pdf", "docx", "xlsx", "xls", "csv", "txt", "md", "png", "jpg", "jpeg"]
SUGGESTIONS = [
    "📰 Riassumi le ultime notizie sull'intelligenza artificiale",
    "⏰ Ricordami tra 10 minuti di fare una pausa",
    "🧠 Spiegami il machine learning con un esempio semplice",
    "✍️ Scrivi una email professionale per chiedere un preventivo",
]
GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
        "settembre", "ottobre", "novembre", "dicembre"]
REM_HINT = re.compile(
    r"\b(ricordami|ricorda|ricordarmi|promemoria|avvisami|svegliami)\b"
    r"|\btra\s+\d+\s*(minut|or[ae]|giorn)"
    r"|\bogni\s+(giorno|mattina|sera|luned|marted|mercoled|gioved|venerd|sabato|domenica|settimana|mese)",
    re.I,
)
MEM_RE = re.compile(r"^(?:ricorda che|ricordati che|memorizza|tieni a mente|salva in memoria)[:\s]+(.+)$", re.I | re.S)
REPORTER_SYS = ("Sei il REPORTER di un team di analisti. Scrivi in italiano una bozza chiara e ben strutturata "
                "(titoli, elenchi) basata sulle fonti fornite. Cita le fonti come [n]. Non inventare dati.")
ANALYST_SYS = ("Sei l'ANALYST. Leggi la bozza e produci un'analisi critica in italiano: punti chiave, rischi, "
               "opportunità, lacune e 3 raccomandazioni concrete. Sii preciso e sintetico.")
REVIEWER_SYS = ("Sei il REVIEWER. Unisci bozza e analisi in un documento finale in italiano, corretto, coerente e ben "
                "formattato in Markdown (titoli ##, elenchi). Correggi errori e incongruenze. Mantieni le citazioni [n].")
DOSSIER_SYS = ("Sei un ricercatore. Con le fonti numerate fornite scrivi in italiano un documento ben strutturato in "
               "Markdown nel formato richiesto. Cita le fonti come [n]. Se le fonti non bastano, dillo.")
TITLE_SYS = ("Scrivi un titolo di massimo 5 parole, in italiano, per questa conversazione. "
             "Rispondi SOLO con il titolo, senza virgolette, senza punto finale, senza spiegazioni.")
TITLE_TAG = "TITLE§§"
FOLLOW_SYS = ("Proponi esattamente 3 possibili domande successive che l'utente potrebbe voler fare dopo questa risposta. "
              "Scrivile in italiano, in prima persona, come se le scrivesse l'utente, brevi (massimo 12 parole), "
              "diverse tra loro e concrete. Rispondi SOLO con le 3 domande, una per riga, senza numeri, "
              "senza trattini, senza virgolette e senza commenti.")
# ============================ SECRETS / CHIAVI ============================
def get_secret_val(name, default=""):
    try:
        v = st.secrets.get(name, None)
    except Exception:
        v = None
    if v is None:
        v = os.environ.get(name, default)
    return v if v is not None else default
def get_keys(name):
    v = get_secret_val(name, "")
    if isinstance(v, (list, tuple)):
        items = [str(x) for x in v]
    elif v and not isinstance(v, str) and hasattr(v, "__iter__"):
        items = [str(x) for x in v]
    else:
        items = re.split(r"[,\n;]+", str(v))
    return [x.strip().strip("\"'") for x in items if x and x.strip()]
def _split_list(raw):
    return [x.strip().strip("\"'") for x in re.split(r"[,\n;]+", str(raw or "")) if x.strip()]
def _uniq(items):
    out = []
    for x in items:
        if x and x not in out:
            out.append(x)
    return out
# ============================ MOTORI AI ============================
def _sse_lines(r):
    """Restituisce i contenuti delle righe 'data: ...' di una risposta in streaming."""
    for raw in r.iter_lines(chunk_size=None):
        if not raw:
            continue
        try:
            line = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
        except Exception:
            continue
        if line.startswith("data:"):
            yield line[5:].strip()
def _stream_openai(url, payload, headers, timeout, cb):
    """Streaming per le API compatibili OpenAI (Groq, OpenRouter). Ritorna (testo, ragionamento)."""
    body = dict(payload)
    body["stream"] = True
    text, reasoning = "", ""
    with requests.post(url, json=body, headers=headers, timeout=timeout, stream=True) as r:
        if r.status_code != 200:
            raise RuntimeError("%s: %s" % (r.status_code, r.text[:160]))
        for data in _sse_lines(r):
            if data == "[DONE]":
                break
            try:
                j = json.loads(data)
            except Exception:
                continue
            if isinstance(j, dict) and j.get("error"):
                raise RuntimeError(str(j["error"])[:160])
            choices = (j.get("choices") or [{}]) if isinstance(j, dict) else [{}]
            delta = (choices[0] or {}).get("delta") or {}
            rs = delta.get("reasoning") or delta.get("reasoning_content") or ""
            if rs:
                reasoning += rs
            piece = delta.get("content") or ""
            if piece:
                text += piece
                try:
                    cb(text)
                except Exception:
                    pass
    return text.strip(), reasoning.strip()
def call_groq(messages, effort="medium", temp=0.7, max_tokens=4096, model=None, stream_cb=None):
    keys = get_keys("GROQ_API_KEYS") or get_keys("GROQ_API_KEY")
    if not keys:
        raise RuntimeError("nessuna chiave Groq")
    model = model or str(get_secret_val("GROQ_MODEL", "openai/gpt-oss-120b") or "openai/gpt-oss-120b")
    last = ""
    for k in keys:
        try:
            payload = {"model": model, "messages": messages, "temperature": temp, "top_p": 1,
                       "max_completion_tokens": max_tokens}
            if "gpt-oss" in model:
                payload["reasoning_effort"] = effort
            if stream_cb:
                text, rs = _stream_openai("https://api.groq.com/openai/v1/chat/completions", payload,
                                          {"Authorization": "Bearer " + k}, 120, stream_cb)
                if text:
                    return text, rs
                last = "Groq %s: risposta vuota" % model
                continue
            r = requests.post("https://api.groq.com/openai/v1/chat/completions", json=payload,
                              headers={"Authorization": "Bearer " + k}, timeout=120)
            if r.status_code == 200:
                msg = r.json()["choices"][0]["message"]
                text = (msg.get("content") or "").strip()
                if text:
                    return text, (msg.get("reasoning") or "").strip()
                last = "Groq %s: risposta vuota" % model
            else:
                last = "Groq %s %s: %s" % (model, r.status_code, r.text[:160])
        except Exception as e:
            last = "Groq %s: %s" % (model, e)
    raise RuntimeError(last)
def call_gemini(messages, temp=0.7, max_tokens=4096, images=None, model=None, stream_cb=None):
    keys = get_keys("GEMINI_API_KEYS") or get_keys("GEMINI_API_KEY")
    if not keys:
        raise RuntimeError("nessuna chiave Gemini")
    model = model or str(get_secret_val("GEMINI_MODEL", "gemini-2.5-flash") or "gemini-2.5-flash")
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    contents = []
    for m in messages:
        if m["role"] == "system":
            continue
        contents.append({"role": "model" if m["role"] == "assistant" else "user",
                         "parts": [{"text": m["content"]}]})
    if not contents:
        contents = [{"role": "user", "parts": [{"text": "Procedi."}]}]
    if images:
        for idx in range(len(contents) - 1, -1, -1):
            if contents[idx]["role"] == "user":
                for mime, data in images:
                    contents[idx]["parts"].append(
                        {"inline_data": {"mime_type": mime, "data": base64.b64encode(data).decode()}})
                break
    payload = {"contents": contents,
               "generationConfig": {"temperature": temp, "maxOutputTokens": max(max_tokens, 8192)}}
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}
    last = ""
    base = "https://generativelanguage.googleapis.com/v1beta/models/%s" % model
    url = base + ":generateContent"
    surl = base + ":streamGenerateContent?alt=sse"
    for k in keys:
        try:
            if stream_cb:
                text = ""
                with requests.post(surl, json=payload, headers={"x-goog-api-key": k}, timeout=180,
                                   stream=True) as r:
                    if r.status_code != 200:
                        last = "Gemini %s: %s" % (r.status_code, r.text[:160])
                        continue
                    for data in _sse_lines(r):
                        try:
                            j = json.loads(data)
                        except Exception:
                            continue
                        if isinstance(j, dict) and j.get("error"):
                            raise RuntimeError(str(j["error"])[:160])
                        cand = ((j.get("candidates") or [{}])[0]) if isinstance(j, dict) else {}
                        parts = (cand.get("content") or {}).get("parts") or []
                        piece = "".join(p.get("text", "") for p in parts)
                        if piece:
                            text += piece
                            try:
                                stream_cb(text)
                            except Exception:
                                pass
                text = text.strip()
                if text:
                    return text, ""
                last = "Gemini: risposta vuota"
                continue
            r = requests.post(url, json=payload, headers={"x-goog-api-key": k}, timeout=180)
            if r.status_code == 200:
                j = r.json()
                parts = j.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                text = "".join(p.get("text", "") for p in parts).strip()
                if text:
                    return text, ""
                last = "Gemini: risposta vuota"
            else:
                last = "Gemini %s: %s" % (r.status_code, r.text[:160])
        except Exception as e:
            last = "Gemini: %s" % e
    raise RuntimeError(last)
def call_openrouter(messages, temp=0.7, max_tokens=4096, models=None, stream_cb=None):
    keys = get_keys("OPENROUTER_API_KEYS") or get_keys("OPENROUTER_API_KEY")
    if not keys:
        raise RuntimeError("nessuna chiave OpenRouter")
    if not models:
        raw = str(get_secret_val("OPENROUTER_MODELS", "deepseek/deepseek-r1-0528:free, qwen/qwen3-235b-a22b:free"))
        models = [m.strip() for m in re.split(r"[,\n]+", raw) if m.strip()]
    last = ""
    for k in keys:
        for mdl in models:
            try:
                payload = {"model": mdl, "messages": messages, "temperature": temp, "max_tokens": max_tokens}
                if stream_cb:
                    text, rs = _stream_openai("https://openrouter.ai/api/v1/chat/completions", payload,
                                              {"Authorization": "Bearer " + k}, 150, stream_cb)
                    if text:
                        return text, rs
                    last = "OpenRouter %s: vuoto" % mdl
                    continue
                r = requests.post("https://openrouter.ai/api/v1/chat/completions",
                                  json=payload, headers={"Authorization": "Bearer " + k}, timeout=150)
                if r.status_code == 200:
                    msg = r.json()["choices"][0]["message"]
                    text = (msg.get("content") or "").strip()
                    if text:
                        return text, (msg.get("reasoning") or "").strip()
                    last = "OpenRouter %s: vuoto" % mdl
                else:
                    last = "OpenRouter %s %s" % (mdl, r.status_code)
            except Exception as e:
                last = "OpenRouter %s: %s" % (mdl, e)
    raise RuntimeError(last)
def chat_model_options():
    """Modelli scelibili nella chat: etichetta -> (servizio, modello). Automatico -> None."""
    opts = {AUTO_LABEL: None}
    if get_keys("GROQ_API_KEYS") or get_keys("GROQ_API_KEY"):
        main = str(get_secret_val("GROQ_MODEL", "openai/gpt-oss-120b") or "openai/gpt-oss-120b")
        extra = _split_list(get_secret_val("GROQ_MODELS", "openai/gpt-oss-20b, qwen/qwen3.8-27b"))
        for m in _uniq([main] + extra):
            opts["Groq · " + m] = ("groq", m)
    if get_keys("GEMINI_API_KEYS") or get_keys("GEMINI_API_KEY"):
        main = str(get_secret_val("GEMINI_MODEL", "gemini-2.5-flash") or "gemini-2.5-flash")
        pro = str(get_secret_val("GEMINI_PRO_MODEL", "") or "")
        extra = _split_list(get_secret_val("GEMINI_MODELS", "gemini-3.1-flash-lite"))
        for m in _uniq([main, pro] + extra):
            opts["Gemini · " + m] = ("gemini", m)
    if get_keys("OPENROUTER_API_KEYS") or get_keys("OPENROUTER_API_KEY"):
        raw = get_secret_val("OPENROUTER_MODELS", "deepseek/deepseek-r1-0528:free, qwen/qwen3-235b-a22b:free")
        for m in _uniq(_split_list(raw)):
            opts["OpenRouter · " + m] = ("openrouter", m)
    return opts
def call_llm(messages, preferred_engine=None, reasoning_effort=None, temp=0.6, images=None, max_tokens=4096,
             model_choice=None, failover=True, stream_cb=None):
    eng = preferred_engine or st.session_state.get("engine", "Auto")
    eff = reasoning_effort or st.session_state.get("effort", "medium")
    pro = str(get_secret_val("GEMINI_PRO_MODEL", "gemini-2.5-pro") or "gemini-2.5-pro")
    def g():
        return call_gemini(messages, temp, max_tokens, images, stream_cb=stream_cb)
    def gp():
        return call_gemini(messages, temp, max_tokens, images, model=pro, stream_cb=stream_cb)
    def q(e=None):
        return call_groq(messages, e or eff, temp, max_tokens, stream_cb=stream_cb)
    def o():
        return call_openrouter(messages, temp, max_tokens, stream_cb=stream_cb)
    if images:
        steps = [("Gemini", g), ("Gemini Pro", gp)]
    elif eng.startswith("Google"):
        steps = [("Gemini", g), ("Groq gpt-oss-120b", q)]
    elif eng.startswith("🚀"):
        steps = [("Gemini Pro", gp), ("OpenRouter", o), ("Groq (high)", lambda: q("high")), ("Gemini", g)]
    else:
        steps = [("Groq gpt-oss-120b", q), ("Gemini", g)]
    if model_choice and not images:
        kind, mdl = model_choice
        if kind == "groq":
            first = ("Groq · " + mdl,
                     lambda: call_groq(messages, eff, temp, max_tokens, model=mdl, stream_cb=stream_cb))
        elif kind == "gemini":
            first = ("Gemini · " + mdl,
                     lambda: call_gemini(messages, temp, max_tokens, None, model=mdl, stream_cb=stream_cb))
        else:
            first = ("OpenRouter · " + mdl,
                     lambda: call_openrouter(messages, temp, max_tokens, models=[mdl], stream_cb=stream_cb))
        steps = ([first] + steps) if failover else [first]
    errors = []
    for label, fn in steps:
        try:
            content, reasoning = fn()
            if content:
                return content, reasoning, label
            errors.append("%s: risposta vuota" % label)
        except Exception as e:
            errors.append("%s: %s" % (label, e))
    raise RuntimeError(" | ".join(errors))
def ask(prompt, system="", history=None, temp=0.5, images=None, effort=None, engine=None, max_tokens=4096):
    msgs = []
    if system:
        msgs.append({"role": "system", "content": system})
    if history:
        msgs.extend(history)
    msgs.append({"role": "user", "content": prompt})
    content, reasoning, label = call_llm(msgs, engine, effort, temp, images, max_tokens)
    st.session_state["last_engine"] = label
    return content
def run_ai(prompt, **kw):
    try:
        return ask(prompt, **kw)
    except Exception as e:
        st.error("⚠️ Nessun motore AI ha risposto: %s" % e)
        return None
# ============================ UTILITA' ============================
def clip(t, n=6000):
    t = str(t or "")
    return t if len(t) <= n else t[:n] + " …"
def strip_fences(t):
    t = str(t or "").strip()
    t = re.sub(r"^```[a-zA-Z0-9_+-]*\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    return t.strip()
def plain(t):
    t = str(t or "")
    t = t.replace("**", "").replace("__", "").replace("`", "")
    t = re.sub(r"^#{1,6}\s*", "", t, flags=re.M)
    return t.strip()
def cached(key, fn, ttl=30):
    c = st.session_state.setdefault("_cache", {})
    now = time.time()
    if key in c and now - c[key][0] < ttl:
        return c[key][1]
    val = fn()
    c[key] = (now, val)
    return val
def invalidate(*keys):
    c = st.session_state.setdefault("_cache", {})
    if not keys:
        c.clear()
    for k in keys:
        c.pop(k, None)
def set_page(p):
    st.session_state["page"] = p
# ============================ BACKEND (Apps Script) ============================
def api_call(action, payload=None, timeout=45):
    url = str(get_secret_val("REMINDER_URL", "")).strip()
    token = str(get_secret_val("REMINDER_TOKEN", "")).strip()
    if not url:
        raise RuntimeError("REMINDER_URL non è configurato nei Secrets")
    body = {"token": token, "action": action}
    body.update(payload or {})
    r = requests.post(url, json=body, timeout=timeout)
    try:
        data = r.json()
    except Exception:
        raise RuntimeError("Il backend non ha risposto in JSON: controlla l'URL /exec, l'accesso 'Chiunque' e la nuova versione")
    if isinstance(data, dict) and data.get("ok") is False:
        raise RuntimeError(data.get("error") or "Errore del backend")
    return data
def save_chat_async(role, content, source="app"):
    url = str(get_secret_val("REMINDER_URL", "")).strip()
    token = str(get_secret_val("REMINDER_TOKEN", "")).strip()
    if not url or not content:
        return
    def _w():
        try:
            requests.post(url, json={"token": token, "action": "save_chat", "role": role,
                                     "content": str(content)[:3000], "source": source}, timeout=30)
        except Exception:
            pass
    threading.Thread(target=_w, daemon=True).start()
def norm_rem(x):
    def g(*ks):
        for k in ks:
            if x.get(k) not in (None, ""):
                return str(x[k])
        return ""
    return {"id": g("id", "ID"), "due": g("due", "Scadenza", "scadenza"),
            "message": g("message", "Messaggio", "messaggio"),
            "status": g("status", "Stato", "stato").lower(), "repeat": g("repeat", "Ricorrenza", "ricorrenza")}
def describe_rec(rec):
    m = re.match(r"^(daily|weekly|monthly)(?::(\d{1,2}))?@(\d{1,2}):(\d{2})$", rec or "")
    if not m:
        return ""
    t = "%02d:%s" % (int(m.group(3)), m.group(4))
    if m.group(1) == "daily":
        return "ogni giorno alle " + t
    if m.group(1) == "weekly":
        try:
            return "ogni %s alle %s" % (GIORNI[int(m.group(2)) - 1], t)
        except Exception:
            return "ogni settimana alle " + t
    return "ogni mese il giorno %s alle %s" % (m.group(2), t)
def get_reminders(force=False):
    if force:
        invalidate("rem")
    def f():
        d = api_call("list")
        items = d.get("reminders") or d.get("items") or d.get("data") or []
        return [norm_rem(i) for i in items]
    return cached("rem", f, 20)
def get_memories(force=False):
    if force:
        invalidate("mem")
    def f():
        d = api_call("get_memories")
        items = d.get("memories") or d.get("items") or d.get("data") or []
        out = []
        for i in items:
            out.append({"id": str(i.get("id") or i.get("ID") or ""),
                        "content": str(i.get("content") or i.get("memory") or i.get("text") or ""),
                        "date": str(i.get("date") or i.get("Data_Registrazione") or "")})
        return out
    return cached("mem", f, 20)
def create_reminder(message, due, repeat="none"):
    api_call("create", {"message": message, "due": due.strftime("%Y-%m-%d %H:%M:%S"), "repeat": repeat})
    invalidate("rem")
def extract_and_schedule_reminder(text, force=False):
    """Restituisce un testo di conferma se è un promemoria, altrimenti None."""
    if not force and not REM_HINT.search(text):
        return None
    now = datetime.now()
    system = ("Sei un parser di promemoria. Data e ora attuali (Europe/Rome): %s (%s). "
              "Se il messaggio chiede di ricordare o avvisare qualcosa, rispondi SOLO con JSON: "
              '{"reminder":true,"message":"cosa ricordare, breve","when":"yyyy-MM-dd HH:mm","repeat":"none"}. '
              "repeat può essere none, daily, weekly o monthly. 'when' è la PRIMA volta, sempre nel futuro. "
              'Se non è un promemoria rispondi {"reminder":false}.') % (now.strftime("%Y-%m-%d %H:%M"), GIORNI[now.weekday()])
    try:
        raw = ask(text, system=system, temp=0, max_tokens=500)
        m = re.search(r"\{.*\}", strip_fences(raw), re.S)
        data = json.loads(m.group(0))
        if not data.get("reminder"):
            return None
        due = datetime.strptime(str(data["when"]).strip(), "%Y-%m-%d %H:%M")
        msg = str(data.get("message") or "Promemoria").strip()
        rep = str(data.get("repeat") or "none").lower()
    except Exception:
        return None
    if due < now - timedelta(minutes=1):
        return "⚠️ La data del promemoria è nel passato. Riprova indicando un momento futuro."
    if rep not in ("none", "daily", "weekly", "monthly"):
        rep = "none"
    try:
        create_reminder(msg, due, rep)
    except Exception as e:
        return "⚠️ Non sono riuscito a creare il promemoria: %s" % e
    extra = {"daily": " (ogni giorno)", "weekly": " (ogni settimana)", "monthly": " (ogni mese)"}.get(rep, "")
    return "✅ Promemoria impostato per il **%s**%s: %s" % (due.strftime("%d/%m/%Y %H:%M"), extra, msg)
# ============================ CHAT RECENTI (dalla Cronologia) ============================
def _parse_dt(s):
    s = str(s or "").strip()
    try:
        m = re.search(r"(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2}))?", s)
        if m:
            g = [int(x) if x else 0 for x in m.groups()]
            return datetime(g[0], g[1], g[2], g[3], g[4], g[5])
        m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})[ ,]+(\d{1,2}):(\d{2})(?::(\d{2}))?", s)
        if m:
            g = [int(x) if x else 0 for x in m.groups()]
            return datetime(g[2], g[1], g[0], g[3], g[4], g[5])
    except Exception:
        return None
    return None
def _clean_title(t, n=34):
    t = re.sub(r"[*_`#<>\[\]]", "", str(t or ""))
    t = re.sub(r"\s+", " ", t).strip()
    if not t:
        return "Nuova chat"
    return t if len(t) <= n else t[:n].rstrip() + "…"
def _title_key(text):
    t = str(text or "").replace("\u200b", "")
    return re.sub(r"\s+", " ", t).strip()[:80]
def _chat_key(msgs):
    for m in msgs:
        if m.get("role") == "user":
            return _title_key(m.get("content"))
    return ""
def _chat_title(msgs):
    key = _chat_key(msgs)
    ai = (st.session_state.get("chat_titles") or {}).get(key)
    if ai:
        return ai
    for m in msgs:
        if m.get("role") == "user":
            return _clean_title(m.get("content"))
    return "Nuova chat"
def _make_title(question, answer):
    keep = st.session_state.get("last_engine")
    raw = ""
    try:
        raw = ask("Domanda: %s\n\nRisposta: %s" % (clip(question, 500), clip(answer, 500)),
                  system=TITLE_SYS, temp=0.3, effort="low", engine="Auto", max_tokens=200)
    except Exception:
        raw = ""
    if keep is not None:
        st.session_state["last_engine"] = keep
    t = str(raw or "").strip()
    t = t.splitlines()[0] if t else ""
    t = t.strip(" \"'«»“”.*#")
    return _clean_title(t, 40) if t else ""
def _make_followups(question, answer):
    """Chiede all'AI 3 possibili domande successive. Se qualcosa va storto restituisce una lista vuota."""
    keep = st.session_state.get("last_engine")
    raw = ""
    try:
        raw = ask("Domanda dell'utente: %s\n\nRisposta dell'assistente: %s" % (clip(question, 400), clip(answer, 1200)),
                  system=FOLLOW_SYS, temp=0.6, effort="low", engine="Auto", max_tokens=400)
    except Exception:
        raw = ""
    if keep is not None:
        st.session_state["last_engine"] = keep
    out = []
    for line in str(raw or "").splitlines():
        t = re.sub(r"^\s*(?:[-*•]+|\d+[\.\)])\s*", "", line)
        t = t.strip(" \"'«»“”*#`")
        if len(t) < 8 or len(t) > 140:
            continue
        if t.lower() in [x.lower() for x in out]:
            continue
        out.append(t)
        if len(out) == 3:
            break
    return out
def _group_chats(rows):
    groups, cur, last = [], None, None
    for dt, role, content in rows:
        marker = role == "user" and content.startswith("\u200b")
        if cur is None or marker or (dt - last).total_seconds() > 1800:
            cur = {"start": dt, "msgs": []}
            groups.append(cur)
        cur["msgs"].append({"role": role, "content": content.lstrip("\u200b")})
        last = dt
    out = []
    for g in groups:
        first_user = ""
        for m in g["msgs"]:
            if m["role"] == "user":
                first_user = m["content"]
                break
        if not first_user:
            continue
        g["title"] = _clean_title(first_user)
        g["key"] = _title_key(first_user)
        out.append(g)
    out.sort(key=lambda g: g["start"], reverse=True)
    return out[:60]
def load_chat_groups():
    def f():
        try:
            d = api_call("get_chats", {"q": "", "limit": 300}, timeout=30)
        except Exception:
            return []
        items = d.get("chats") or d.get("items") or d.get("data") or []
        rows = []
        title_rows = []
        for i in items:
            content = str(i.get("content") or "")
            dt = _parse_dt(i.get("date"))
            if content.startswith(TITLE_TAG):
                try:
                    key, ttl = content[len(TITLE_TAG):].rsplit("§§", 1)
                    if key and ttl.strip():
                        title_rows.append((dt or datetime.min, key.strip(), ttl.strip()))
                except Exception:
                    pass
                continue
            if str(i.get("source", "app")).lower() != "app":
                continue
            role = "user" if str(i.get("role")) == "user" else "assistant"
            if dt and content:
                rows.append((dt, role, content))
        rows.sort(key=lambda x: x[0])
        title_rows.sort(key=lambda x: x[0])
        titles = {}
        for _dt, key, ttl in title_rows:
            titles[key] = ttl
        groups = _group_chats(rows)
        for g in groups:
            if g.get("key") in titles:
                g["title"] = _clean_title(titles[g["key"]], 40)
        return groups
    try:
        return cached("chats", f, 45)
    except Exception:
        return []
def _bucket(dt):
    d = (date.today() - dt.date()).days
    if d <= 0:
        return "Oggi"
    if d == 1:
        return "Ieri"
    if d <= 7:
        return "Ultimi 7 giorni"
    if d <= 30:
        return "Ultimi 30 giorni"
    return "%s %d" % (MESI[dt.month - 1].capitalize(), dt.year)
def new_chat():
    st.session_state["messages"] = []
    st.session_state["chat_doc"] = []
    st.session_state["edit_idx"] = None
    st.session_state["upl_n"] = st.session_state.get("upl_n", 0) + 1
    st.session_state["page"] = CHAT
    invalidate("chats")
def load_chat(msgs):
    st.session_state["messages"] = [dict(m) for m in msgs]
    st.session_state["chat_doc"] = []
    st.session_state["edit_idx"] = None
    st.session_state["upl_n"] = st.session_state.get("upl_n", 0) + 1
    st.session_state["page"] = CHAT
def extra_pages():
    out = []
    try:
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pages")
        for fn in sorted(os.listdir(base)):
            if fn.endswith(".py") and not fn.startswith("_"):
                stem = fn[:-3]
                out.append(("pages/" + fn, stem.replace("_", " "), EXTRA_ICONS.get(stem, "📄")))
    except Exception:
        pass
    return out
# ============================ EXPORT ============================
def _latin(s):
    s = str(s).replace("•", "-").replace("–", "-").replace("—", "-").replace("’", "'").replace("“", '"').replace("”", '"')
    return s.encode("latin-1", "replace").decode("latin-1")
def _wrap_long(s, n=70):
    return re.sub(r"(\S{%d})(?=\S)" % n, r"\1 ", s)
def create_pdf(title, text):
    from fpdf import FPDF
    pdf = FPDF()
    pdf.set_auto_page_break(True, 15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(0, 9, _wrap_long(_latin(title)), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    for line in str(text).split("\n"):
        l = line.rstrip()
        if l.startswith("#"):
            pdf.set_font("Helvetica", "B", 12)
            l = l.lstrip("# ").strip()
        else:
            pdf.set_font("Helvetica", "", 10.5)
        l = _wrap_long(_latin(l.replace("**", "").replace("__", "").replace("`", "")))
        if not l.strip():
            pdf.ln(3)
            continue
        pdf.multi_cell(0, 5.8, l, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())
def create_docx(title, text):
    import docx
    clean = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(text))
    d = docx.Document()
    d.add_heading(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(title)), 0)
    for line in clean.split("\n"):
        s = line.rstrip()
        if not s.strip():
            continue
        if s.startswith("### "):
            d.add_heading(s[4:].replace("**", ""), 3)
        elif s.startswith("## "):
            d.add_heading(s[3:].replace("**", ""), 2)
        elif s.startswith("# "):
            d.add_heading(s[2:].replace("**", ""), 1)
        elif re.match(r"^\s*[-*•]\s+", s):
            d.add_paragraph(re.sub(r"^\s*[-*•]\s+", "", s).replace("**", ""), style="List Bullet")
        else:
            d.add_paragraph(s.replace("**", ""))
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()
def export_buttons(title, text, key):
    c1, c2, c3 = st.columns(3)
    c1.download_button("⬇️ Markdown", data=str(text).encode("utf-8"), file_name="%s.md" % key,
                       mime="text/markdown", key="dl_md_" + key, use_container_width=True)
    try:
        c2.download_button("⬇️ PDF", data=create_pdf(title, text), file_name="%s.pdf" % key,
                           mime="application/pdf", key="dl_pdf_" + key, use_container_width=True)
    except Exception as e:
        c2.caption("PDF non disponibile: %s" % e)
    try:
        c3.download_button("⬇️ Word", data=create_docx(title, text), file_name="%s.docx" % key,
                           mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                           key="dl_docx_" + key, use_container_width=True)
    except Exception as e:
        c3.caption("Word non disponibile: %s" % e)
# ============================ WEB / NEWS ============================
def fetch_news_rss(q, n=5):
    try:
        import feedparser
        from urllib.parse import quote
        url = "https://news.google.com/rss/search?q=%s&hl=it&gl=IT&ceid=IT:it" % quote(q)
        feed = feedparser.parse(url)
        out = []
        for e in feed.entries[:n]:
            out.append({"title": e.get("title", ""), "link": e.get("link", ""),
                        "summary": re.sub(r"<[^>]+>", " ", e.get("summary", "")).strip(),
                        "published": e.get("published", "")})
        return out
    except Exception:
        return []
def web_search(q, n=6):
    try:
        try:
            from duckduckgo_search import DDGS
        except ImportError:
            from ddgs import DDGS
        with DDGS() as d:
            res = list(d.text(q, region="it-it", max_results=n))
        return [{"title": r.get("title", ""), "url": r.get("href", ""), "snippet": r.get("body", "")} for r in res]
    except Exception:
        return []
def fetch_article(url, max_chars=3500):
    try:
        from bs4 import BeautifulSoup
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        soup = BeautifulSoup(r.text, "html.parser")
        for t in soup(["script", "style", "nav", "footer", "header", "aside"]):
            t.decompose()
        text = " ".join(p.get_text(" ", strip=True) for p in soup.find_all("p"))
        return text[:max_chars]
    except Exception:
        return ""
def gather_sources(query, n_web=5, n_news=5, deep=2):
    items = []
    if n_web:
        for r in web_search(query, n_web):
            items.append({"title": r["title"], "url": r["url"], "snippet": r["snippet"], "kind": "web"})
    if n_news:
        for r in fetch_news_rss(query, n_news):
            items.append({"title": r["title"], "url": r["link"], "snippet": r.get("summary", ""), "kind": "news"})
    for it in items[:deep]:
        it["text"] = fetch_article(it["url"])
    lines = []
    for i, it in enumerate(items, 1):
        body = it.get("text") or it.get("snippet", "")
        lines.append("[%d] %s (%s)\n%s" % (i, it["title"], it["url"], clip(body, 1500)))
    return "\n\n".join(lines), items
def render_sources(items):
    for i, it in enumerate(items, 1):
        st.markdown("**[%d]** [%s](%s) · _%s_" % (i, it["title"] or it["url"], it["url"], it.get("kind", "")))
# ============================ MERMAID / PYTHON ============================
def render_mermaid(code, height=520):
    safe = json.dumps(code).replace("</", "<\\/")
    html = (
        "<div id='out' style='background:#1A1A18;border-radius:12px;padding:16px;color:#ECEBE8;"
        "min-height:%dpx;overflow:auto;font-family:sans-serif'></div>"
        "<script type='module'>"
        "import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';"
        "mermaid.initialize({startOnLoad:false, theme:'dark'});"
        "try { const r = await mermaid.render('g1', %s); document.getElementById('out').innerHTML = r.svg; }"
        "catch(e) { document.getElementById('out').innerText = 'Errore nel diagramma: ' + e.message; }"
        "</script>" % (height - 40, safe)
    )
    components.html(html, height=height, scrolling=True)
def execute_python_code(code, df=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ns = {"pd": pd, "df": df, "plt": plt}
    try:
        import numpy as np
        ns["np"] = np
    except Exception:
        pass
    try:
        import plotly.express as px
        ns["px"] = px
    except Exception:
        pass
    plt.close("all")
    buf = io.StringIO()
    err = None
    try:
        with contextlib.redirect_stdout(buf):
            exec(code, ns)
    except Exception:
        err = traceback.format_exc(limit=3)
    figs = [plt.figure(n) for n in plt.get_fignums()]
    return buf.getvalue(), figs, ns.get("fig"), err
def read_table(f):
    name = f.name.lower()
    data = f.getvalue()
    if name.endswith(".csv"):
        try:
            return pd.read_csv(io.BytesIO(data))
        except Exception:
            return pd.read_csv(io.BytesIO(data), encoding="latin-1", sep=None, engine="python")
    return pd.read_excel(io.BytesIO(data))
def extract_text(f):
    name = f.name.lower()
    data = f.getvalue()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        r = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in r.pages)
    if name.endswith(".docx"):
        import docx
        d = docx.Document(io.BytesIO(data))
        return "\n".join(p.text for p in d.paragraphs)
    if name.endswith((".csv", ".xlsx", ".xls")):
        df = read_table(f)
        return "Colonne: %s\nRighe: %d\n\n%s" % (list(df.columns), len(df), df.head(200).to_csv(index=False))
    return data.decode("utf-8", errors="ignore")
# ============================ STILE / LAYOUT ============================
def inject_css(wide=True):
    css = """<style>@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');</style><style>
.stApp,.stApp button,.stApp input,.stApp textarea,[data-testid="stMarkdownContainer"]{font-family:'Inter',-apple-system,'Segoe UI',Roboto,sans-serif}
.stApp{background:#141413;color:#ECEBE8}
[data-testid="stHeader"]{background:transparent}
#MainMenu,footer{visibility:hidden}
.block-container{padding-top:2.2rem;padding-bottom:7rem}
.stApp p,.stApp label,.stApp li,.stMarkdown{color:#ECEBE8}
h1,h2,h3,h4{color:#ECEBE8!important;font-weight:600}
[data-testid="stSidebarNav"]{display:none}
[data-testid="stSidebar"]{background:#1A1A18;border-right:1px solid #2A2A27}
[data-testid="stSidebar"] .stButton>button{justify-content:flex-start;text-align:left;border:none;background:transparent;color:#ECEBE8;font-weight:400;padding:.45rem .7rem}
[data-testid="stSidebar"] .stButton>button:hover{background:#262624}
[data-testid="stSidebar"] [data-testid="stExpander"]{background:transparent;border:1px solid #2A2A27;border-radius:12px}
[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]{border-radius:8px;color:#CFCDC6}
[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:hover{background:#262624}
.stButton>button,.stDownloadButton>button,[data-testid="stFormSubmitButton"]>button{border-radius:10px;border:1px solid #3A3A36;background:#1F1F1D;color:#ECEBE8}
.stButton>button:hover,.stDownloadButton>button:hover{border-color:#D97757;color:#D97757}
.stButton>button[kind="primary"],.stButton>button[data-testid="stBaseButton-primary"],[data-testid="stFormSubmitButton"]>button[kind="primary"]{background:#D97757;border-color:#D97757;color:#141413;font-weight:600}
.stButton>button[kind="primary"]:hover,.stButton>button[data-testid="stBaseButton-primary"]:hover{background:#E58A6C;color:#141413}
[data-testid="stSidebar"] .stButton>button[kind="primary"],[data-testid="stSidebar"] .stButton>button[data-testid="stBaseButton-primary"]{background:rgba(217,119,87,.18);border:none;color:#D97757;font-weight:600}
.stTextInput input,.stTextArea textarea,.stNumberInput input,.stDateInput input,.stTimeInput input{background:#1F1F1D!important;color:#ECEBE8!important;border:1px solid #3A3A36!important;border-radius:10px!important}
[data-baseweb="select"]>div{background:#1F1F1D!important;color:#ECEBE8!important;border-color:#3A3A36!important;border-radius:12px!important}
[data-testid="stMetric"]{background:#1F1F1D;border:1px solid #2E2E2B;border-radius:12px;padding:12px 16px}
[data-testid="stExpander"]{border:1px solid #2E2E2B;border-radius:12px;background:#1A1A18}
.pg-title{font-size:1.9rem;font-weight:600;color:#ECEBE8;margin-bottom:.1rem}
.pg-sub{color:#A8A69E;margin-bottom:1.2rem}
.brand{display:flex;align-items:center;gap:.55rem;font-size:1.3rem;font-weight:700;color:#ECEBE8;padding:.1rem .4rem .8rem}
.brand span{color:#D97757;font-size:1.6rem;line-height:1}
.nav-group{font-size:.72rem;letter-spacing:.08em;text-transform:uppercase;color:#8A887F;padding:.9rem .5rem .2rem}
.rec-group{font-size:.74rem;color:#8A887F;font-weight:500;padding:.8rem .6rem .15rem}
.card{background:#1F1F1D;border:1px solid #2E2E2B;border-radius:14px;padding:14px 18px;margin-bottom:10px}
.login-title{font-size:2rem;font-weight:700;color:#D97757;text-align:center;margin:3rem 0 1rem}
.stApp [data-testid="stSidebar"] [class*="st-key-newchat"] button{height:2.8rem;border-radius:999px;background:#2B2B28;border:1px solid #3A3A36;color:#ECEBE8;font-weight:600;justify-content:center;text-align:center}
.stApp [data-testid="stSidebar"] [class*="st-key-newchat"] button:hover{background:#2B2B28;border-color:#D97757;color:#D97757}
.stApp [data-testid="stSidebar"] [class*="st-key-hc_"] button{font-size:.88rem;color:#CFCDC6;padding:.32rem .6rem;min-height:2rem;border-radius:8px}
.stApp [data-testid="stSidebar"] [class*="st-key-hc_"] button p{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.hero2{text-align:center;margin:16vh 0 1.4rem}
.hero2 .logo{color:#D97757;font-size:2.3rem;margin-right:.6rem;vertical-align:-.1em}
.hero2 .t{font-size:2.1rem;font-weight:600;letter-spacing:-.01em}
[data-testid="stChatMessage"]{background:transparent;border:none;padding:.6rem 0;gap:.8rem}
[data-testid="stChatMessageAvatarUser"],[data-testid="stChatMessageAvatarAssistant"],[data-testid="stChatMessageAvatarCustom"]{display:none}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]){background:#232321;border:1px solid #2E2E2B;border-radius:18px;padding:.7rem 1rem;width:fit-content;max-width:85%;margin-left:auto}
[data-testid="stChatMessage"] p{line-height:1.7;font-size:1.02rem}
[data-testid="stChatMessage"] li{line-height:1.6}
[data-testid="stChatInput"]{background:#1F1F1D;border:1px solid #3A3A36;border-radius:24px;box-shadow:0 6px 28px rgba(0,0,0,.28)}
[data-testid="stChatInput"]:focus-within{border-color:#D97757}
[data-testid="stChatInput"] div,[data-testid="stChatInput"] textarea{background:transparent!important;border-color:transparent!important;box-shadow:none!important;color:#ECEBE8!important}
[data-testid="stChatInputSubmitButton"]:not(:disabled){background:#D97757!important;color:#141413!important;border-radius:50%}
[data-testid="stBottom"]>div,[data-testid="stBottomBlockContainer"]{background:#141413}
.chip-row{display:flex;gap:.5rem;flex-wrap:wrap;margin:.2rem 0 .6rem}
.chip{display:inline-block;background:#1F1F1D;border:1px solid #2E2E2B;border-radius:999px;padding:.12rem .7rem;font-size:.78rem;color:#A8A69E}
.chip b{color:#D97757;font-weight:600}
[data-testid="stPopover"] button{border-radius:999px;border:1px solid #3A3A36;background:#1F1F1D;min-height:2.3rem}
[data-testid="stPopoverBody"]{background:#1F1F1D;border:1px solid #3A3A36;border-radius:16px}
.stApp [class*="st-key-pill"] button{border-radius:999px;font-size:.84rem;white-space:nowrap;padding:.2rem .8rem;min-height:2.3rem;background:transparent;border:1px solid #3A3A36;color:#C9C7BF}
.stApp [class*="st-key-pill"] button:hover{border-color:#D97757;color:#D97757}
.stApp [class*="st-key-pill"] button[kind="primary"],.stApp [class*="st-key-pill"] button[data-testid="stBaseButton-primary"]{background:rgba(217,119,87,.16);border-color:#D97757;color:#D97757;font-weight:500}
.stApp [class*="st-key-ctl"] button{border-radius:999px;min-height:2.3rem;padding:.2rem}
.stApp [class*="st-key-sug"] button{background:transparent;border:none;color:#A8A69E;justify-content:flex-start;text-align:left;padding:.55rem .7rem;border-radius:12px;font-size:.98rem;height:auto;white-space:normal}
.stApp [class*="st-key-sug"] button:hover{background:#1F1F1D;color:#ECEBE8}
.stApp [class*="st-key-fu_"] button{background:transparent;border:1px solid #2E2E2B;color:#C9C7BF;justify-content:flex-start;text-align:left;padding:.5rem .9rem;border-radius:14px;font-size:.95rem;height:auto;white-space:normal}
.stApp [class*="st-key-fu_"] button:hover{background:#1F1F1D;border-color:#D97757;color:#D97757}
.stApp [class*="st-key-act"] button{border-radius:10px;min-height:2.4rem;padding:.1rem .6rem;font-size:.85rem;background:#1F1F1D;border:1px solid #3A3A36;color:#C9C7BF}
.stApp [class*="st-key-act"] button:hover{border-color:#D97757;color:#D97757}
</style>"""
    css += "<style>.block-container{max-width:%s}</style>" % ("1200px" if wide else "900px")
    st.markdown(css, unsafe_allow_html=True)
def header(title, subtitle=""):
    st.markdown("<div class='pg-title'>%s</div><div class='pg-sub'>%s</div>" % (title, subtitle),
                unsafe_allow_html=True)
def check_password():
    pw = str(get_secret_val("APP_PASSWORD", "")).strip()
    if not pw or st.session_state.get("authed"):
        return True
    st.markdown("<div class='login-title'>🔐 AI Team</div>", unsafe_allow_html=True)
    with st.form("login"):
        p = st.text_input("Password", type="password")
        ok = st.form_submit_button("Entra", type="primary")
    if ok:
        if p == pw:
            st.session_state["authed"] = True
            st.rerun()
        else:
            st.error("Password errata")
    return False
def _nav_button(p, cur):
    st.button(p, key="nav_" + p, on_click=set_page, args=(p,), use_container_width=True,
              type="primary" if p == cur else "secondary")
def sidebar():
    cur = st.session_state.get("page", HOME)
    with st.sidebar:
        st.markdown("<div class='brand'><span>✳</span>AI Team</div>", unsafe_allow_html=True)
        st.button("＋  Nuova chat", key="newchat", on_click=new_chat, use_container_width=True)
        st.write("")
        for p in QUICK:
            _nav_button(p, cur)
        with st.expander("🧰 Strumenti e pagine", expanded=cur in TOOL_PAGES):
            for group, items in NAV_TOOLS.items():
                st.markdown("<div class='nav-group'>%s</div>" % group, unsafe_allow_html=True)
                for p in items:
                    _nav_button(p, cur)
            extras = extra_pages()
            if extras:
                st.markdown("<div class='nav-group'>Pagine extra</div>", unsafe_allow_html=True)
                for path, label, icon in extras:
                    try:
                        st.page_link(path, label=label, icon=icon)
                    except Exception:
                        st.caption("%s %s" % (icon, label))
        st.markdown("<div class='nav-group'>Chat</div>", unsafe_allow_html=True)
        q = st.text_input("Cerca", key="chat_q", placeholder="Cerca nelle chat", label_visibility="collapsed")
        ql = q.strip().lower()
        cur_msgs = st.session_state.get("messages") or []
        cur_title = _chat_title(cur_msgs)
        cur_key = _chat_key(cur_msgs)
        ai_titles = st.session_state.get("chat_titles") or {}
        rows = []
        if cur_msgs and (not ql or any(ql in str(m.get("content", "")).lower() for m in cur_msgs)
                         or ql in cur_title.lower()):
            rows.append(("In corso", cur_title, None, True))
        for g in load_chat_groups():
            if cur_msgs and cur_key and g.get("key") == cur_key:
                continue
            gtitle = ai_titles.get(g.get("key")) or g["title"]
            if ql and not (ql in gtitle.lower() or any(ql in m["content"].lower() for m in g["msgs"])):
                continue
            rows.append((_bucket(g["start"]), gtitle, g["msgs"], False))
        limit = 40 if st.session_state.get("rec_all") else 10
        last_b = None
        for i, (b, title, gm, is_cur) in enumerate(rows[:limit]):
            if b != last_b:
                st.markdown("<div class='rec-group'>%s</div>" % esc(b), unsafe_allow_html=True)
                last_b = b
            if is_cur:
                st.button(title, key="hc_cur", on_click=set_page, args=(CHAT,), use_container_width=True,
                          type="primary" if cur == CHAT else "secondary")
            else:
                st.button(title, key="hc_%d" % i, on_click=load_chat, args=(gm,), use_container_width=True)
        if len(rows) > limit:
            st.button("Mostra altre (%d)" % (len(rows) - limit), key="rec_more",
                      on_click=lambda: st.session_state.update(rec_all=True), use_container_width=True)
        if not rows:
            st.caption("Nessuna chat trovata.")
        st.divider()
        _nav_button(SETTINGS, cur)
        with st.expander("🤖 Motore AI"):
            st.selectbox("Motore", ENGINES, key="engine")
            st.select_slider("Ragionamento", options=["low", "medium", "high"], value="medium", key="effort")
            st.checkbox("Chat: se il modello scelto non risponde, prova gli altri", value=True, key="chat_failover")
            st.checkbox("Chat: proponi 3 domande successive (1 richiesta AI in più)", value=True,
                        key="chat_followups")
            st.caption("Ultimo usato: %s" % st.session_state.get("last_engine", "-"))
# ============================ PAGINE ============================
def page_home():
    now = datetime.now()
    h = now.hour
    greet = "Buongiorno" if h < 13 else ("Buon pomeriggio" if h < 18 else "Buonasera")
    header("%s 👋" % greet, "%s %d %s %d · %s" % (GIORNI[now.weekday()].capitalize(), now.day,
                                                  MESI[now.month - 1], now.year, now.strftime("%H:%M")))
    c = st.columns(4)
    for col, (label, target) in zip(c, [("💬 Chiedi all'AI", CHAT), ("⏰ Nuovo promemoria", REMINDERS),
                                        ("🔎 Cerca sul web", SEARCH), ("🌅 Briefing", BRIEFING)]):
        col.button(label, key="home_" + target, on_click=set_page, args=(target,), use_container_width=True)
    st.write("")
    rems, mems = None, None
    try:
        rems = get_reminders()
    except Exception as e:
        st.warning("Backend non raggiungibile: %s" % e)
    try:
        mems = get_memories() if rems is not None else None
    except Exception:
        mems = None
    pend = [r for r in (rems or []) if r["status"] == "in attesa"]
    m1, m2, m3 = st.columns(3)
    m1.metric("Promemoria in attesa", len(pend) if rems is not None else "-")
    m2.metric("Cose in memoria", len(mems) if mems is not None else "-")
    m3.metric("Motore AI", st.session_state.get("engine", "Auto").split(" (")[0])
    left, right = st.columns(2)
    with left:
        st.markdown("#### ⏰ Prossimi promemoria")
        if rems is None:
            st.caption("Non disponibili.")
        elif not pend:
            st.caption("Nessun promemoria in attesa.")
        else:
            for r in sorted(pend, key=lambda x: x["due"])[:6]:
                rt = describe_rec(r["repeat"])
                st.markdown("<div class='card'><b>%s</b><br><span style='color:#A8A69E'>%s%s</span></div>" % (
                    r["message"], r["due"][:16], (" · 🔁 " + rt) if rt else ""), unsafe_allow_html=True)
    with right:
        st.markdown("#### 📈 Mercati")
        quotes = {"FTSE MIB": "FTSEMIB.MI", "S&P 500": "^GSPC", "Bitcoin": "BTC-USD", "EUR/USD": "EURUSD=X"}
        def load_quotes():
            import yfinance as yf
            out = {}
            for name, sym in quotes.items():
                try:
                    hh = yf.Ticker(sym).history(period="5d")
                    if len(hh) >= 2:
                        last = float(hh["Close"].iloc[-1])
                        prev = float(hh["Close"].iloc[-2])
                        out[name] = (last, (last / prev - 1) * 100)
                except Exception:
                    pass
            return out
        try:
            q = cached("quotes", load_quotes, 300)
        except Exception:
            q = {}
        if not q:
            st.caption("Dati di mercato non disponibili ora.")
        else:
            cols = st.columns(2)
            for i, (name, (last, chg)) in enumerate(q.items()):
                cols[i % 2].metric(name, "{:,.2f}".format(last), "%+.2f%%" % chg)
    st.markdown("#### 📰 Notizie di oggi")
    topic = st.text_input("Argomento", value="intelligenza artificiale", key="home_topic", label_visibility="collapsed")
    news = cached("news_" + topic, lambda: fetch_news_rss(topic, 5), 600)
    if not news:
        st.caption("Nessuna notizia trovata.")
    for n in news:
        st.markdown("- [%s](%s)" % (n["title"], n["link"]))
# ---------------------------- CHAT ----------------------------
def _save_chat_model():
    st.session_state["chat_model_saved"] = st.session_state.get("chat_model_w", AUTO_LABEL)
def _toggle(key):
    st.session_state[key] = not st.session_state.get(key, False)
def _chat_as_markdown(msgs):
    parts = ["# Conversazione - %s\n" % datetime.now().strftime("%d/%m/%Y %H:%M")]
    for m in msgs:
        who = "Tu" if m["role"] == "user" else "AI"
        parts.append("## %s\n\n%s\n" % (who, m["content"]))
        if m.get("engine"):
            parts.append("_Modello: %s_\n" % m["engine"])
    return "\n".join(parts)
def _queue_message(text, files=None):
    docs, images, names = [], [], []
    for f in files or []:
        names.append(f.name)
        low = f.name.lower()
        if low.endswith((".png", ".jpg", ".jpeg")):
            images.append(("image/png" if low.endswith(".png") else "image/jpeg", f.getvalue()))
        else:
            try:
                docs.append((f.name, clip(extract_text(f), 30000)))
            except Exception as e:
                docs.append((f.name, "[Impossibile leggere il file: %s]" % e))
    text = (text or "").strip()
    if not text and (docs or images):
        text = "Analizza il file allegato e fammi un riassunto."
    if not text:
        return
    st.session_state["edit_idx"] = None
    st.session_state["pending_send"] = {
        "text": text, "docs": docs, "images": images, "names": names,
        "deep": bool(st.session_state.get("deep_on", False)),
        "web": bool(st.session_state.get("web_on", False)),
    }
    if files:
        st.session_state["upl_n"] = st.session_state.get("upl_n", 0) + 1
def _pick_suggestion(s):
    _queue_message(s.split(" ", 1)[1], [])
def _pick_followup(q):
    _queue_message(q, [])
def _popover(dg, label):
    try:
        return dg.popover(label, use_container_width=True)
    except Exception:
        return dg.expander(label)
def _hero():
    h = datetime.now().hour
    greet = "Buongiorno" if h < 13 else ("Buon pomeriggio" if h < 18 else "Buonasera")
    st.markdown("<div class='hero2'><span class='logo'>✳</span><span class='t'>%s. Come posso aiutarti?</span></div>" % greet,
                unsafe_allow_html=True)
def _suggestions():
    for i, s in enumerate(SUGGESTIONS):
        st.button(s, key="sug%d" % i, on_click=_pick_suggestion, args=(s,), use_container_width=True)
def _chat_controls(labels, msgs):
    has_msgs = bool(msgs)
    saved = st.session_state.get("chat_model_saved", AUTO_LABEL)
    if saved not in labels:
        saved = AUTO_LABEL
    deep = bool(st.session_state.get("deep_on", False))
    web = bool(st.session_state.get("web_on", False))
    upl_key = "upl_%d" % st.session_state.get("upl_n", 0)
    nprev = len(st.session_state.get(upl_key) or [])
    cols = st.columns([1, 5, 4, 4, 1, 1] if has_msgs else [1, 5, 4, 4])
    with _popover(cols[0], ("📎 %d" % nprev) if nprev else "＋"):
        files = st.file_uploader("Allega file", type=UPLOAD_TYPES, accept_multiple_files=True, key=upl_key)
        st.caption("PDF, Word, Excel, CSV, testo e immagini. Il documento resta disponibile finché non apri una nuova chat.")
    cols[1].selectbox("Modello", labels, index=labels.index(saved), key="chat_model_w",
                      on_change=_save_chat_model, label_visibility="collapsed")
    cols[2].button("💭 Pensiero profondo", key="pill_deep", on_click=_toggle, args=("deep_on",),
                   type="primary" if deep else "secondary", use_container_width=True,
                   help="Ragionamento più lungo (ha effetto sui modelli Groq gpt-oss)")
    cols[3].button("🌐 Ricerca intelligente", key="pill_web", on_click=_toggle, args=("web_on",),
                   type="primary" if web else "secondary", use_container_width=True,
                   help="Cerca sul web prima di rispondere e cita le fonti")
    if has_msgs:
        cols[4].button("🗑️", key="ctl_new", on_click=new_chat, help="Nuova chat", use_container_width=True)
        cols[5].download_button("⬇️", data=_chat_as_markdown(msgs).encode("utf-8"), file_name="chat.md",
                                mime="text/markdown", key="ctl_dl", help="Scarica la conversazione",
                                use_container_width=True)
    if files:
        st.caption("📎 " + ", ".join(f.name for f in files))
    return files
# ---- pulsanti sotto le risposte (Copia / Rigenera / Telegram) ----
def _notify(msg, ok=True):
    try:
        st.toast(msg)
    except Exception:
        if ok:
            st.success(msg)
        else:
            st.error(msg)
def _copy_button(text):
    safe = json.dumps(str(text)).replace("</", "<\\/")
    html = ("<html><head><meta charset='utf-8'></head><body style='margin:0;background:transparent'>"
            "<button id='b' style='width:100%;height:38px;border-radius:10px;border:1px solid #3A3A36;"
            "background:#1F1F1D;color:#C9C7BF;font:500 13.5px Inter,Segoe UI,Arial,sans-serif;cursor:pointer'>"
            "📋 Copia</button>"
            "<script>"
            "const T=__T__;const b=document.getElementById('b');"
            "function fb(){const a=document.createElement('textarea');a.value=T;a.style.position='fixed';"
            "a.style.opacity='0';document.body.appendChild(a);a.select();let ok=false;"
            "try{ok=document.execCommand('copy');}catch(e){}document.body.removeChild(a);return ok;}"
            "b.onclick=async()=>{let ok=false;try{await navigator.clipboard.writeText(T);ok=true;}"
            "catch(e){ok=fb();}"
            "b.textContent=ok?'✅ Copiato':'⚠️ Non riuscito';"
            "setTimeout(()=>{b.textContent='📋 Copia';},1800);};"
            "b.onmouseover=()=>{b.style.borderColor='#D97757';b.style.color='#D97757';};"
            "b.onmouseout=()=>{b.style.borderColor='#3A3A36';b.style.color='#C9C7BF';};"
            "</script></body></html>").replace("__T__", safe)
    components.html(html, height=42)
def _regenerate():
    msgs = st.session_state.get("messages") or []
    st.session_state["edit_idx"] = None
    idx = None
    for i in range(len(msgs) - 1, -1, -1):
        if msgs[i].get("role") == "user":
            idx = i
            break
    if idx is None:
        return
    last_user = msgs[idx]
    del msgs[idx + 1:]
    st.session_state["regen_send"] = {
        "text": last_user["content"], "docs": [], "images": list(last_user.get("images") or []),
        "names": [], "deep": bool(st.session_state.get("deep_on", False)),
        "web": bool(st.session_state.get("web_on", False)), "regen": True,
    }
# ---- modifica dell'ultimo messaggio ----
def _last_user_index(msgs):
    for i in range(len(msgs) - 1, -1, -1):
        if msgs[i].get("role") == "user":
            return i
    return -1
def _start_edit(i):
    msgs = st.session_state.get("messages") or []
    if 0 <= i < len(msgs) and msgs[i].get("role") == "user":
        st.session_state["edit_idx"] = i
        st.session_state["edit_txt"] = str(msgs[i].get("content", ""))
def _cancel_edit():
    st.session_state["edit_idx"] = None
def _apply_edit():
    msgs = st.session_state.get("messages") or []
    idx = st.session_state.get("edit_idx")
    new = str(st.session_state.get("edit_txt", "")).strip()
    st.session_state["edit_idx"] = None
    if idx is None or idx < 0 or idx >= len(msgs) or msgs[idx].get("role") != "user" or not new:
        return
    if idx != _last_user_index(msgs):
        return
    msg = msgs[idx]
    del msgs[idx + 1:]
    msg["content"] = new
    save_chat_async("user", ("\u200b" if idx == 0 else "") + new)
    st.session_state["regen_send"] = {
        "text": new, "docs": [], "images": list(msg.get("images") or []),
        "names": [], "deep": bool(st.session_state.get("deep_on", False)),
        "web": bool(st.session_state.get("web_on", False)), "regen": True,
    }
def _send_to_telegram(text):
    try:
        api_call("send_telegram", {"text": clip(plain(text), 3800)})
        _notify("✈️ Inviato su Telegram")
    except Exception as e:
        _notify("Invio non riuscito: %s" % e, ok=False)
def _msg_actions(m, i, last):
    text = str(m.get("content", ""))
    if not text.strip():
        return
    is_err = text.startswith("⚠️")
    if is_err and not last:
        return
    if is_err:
        st.button("🔄 Rigenera", key="act_rg_%d" % i, on_click=_regenerate)
        return
    spec = [1.2, 1.3, 1.5, 6] if last else [1.2, 1.5, 6.3]
    cols = st.columns(spec)
    with cols[0]:
        _copy_button(text)
    k = 1
    if last:
        cols[1].button("🔄 Rigenera", key="act_rg_%d" % i, on_click=_regenerate, use_container_width=True)
        k = 2
    if cols[k].button("✈️ Telegram", key="act_tg_%d" % i, use_container_width=True):
        _send_to_telegram(text)
    if last:
        with st.expander("📄 Testo semplice (con icona di copia)"):
            st.code(text, language="markdown")
def _render_msg(m, i=0, last=False, can_edit=False, editing=False):
    if m["role"] == "user" and editing:
        st.text_area("Modifica il messaggio", key="edit_txt", height=130, label_visibility="collapsed")
        ec = st.columns([2, 1.3, 5])
        ec[0].button("✅ Invia modifica", key="act_edok_%d" % i, on_click=_apply_edit, use_container_width=True)
        ec[1].button("Annulla", key="act_edno_%d" % i, on_click=_cancel_edit, use_container_width=True)
        return
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("files"):
            st.markdown("<div class='chip-row'>%s</div>" % "".join(
                "<span class='chip'>📎 %s</span>" % esc(n) for n in m["files"]), unsafe_allow_html=True)
        if m["role"] == "assistant":
            if m.get("reasoning"):
                with st.expander("💭 Ragionamento"):
                    st.markdown(m["reasoning"])
            if m.get("sources"):
                with st.expander("🔗 Fonti (%d)" % len(m["sources"])):
                    render_sources(m["sources"])
            if m.get("engine"):
                st.markdown("<span class='chip'>⚙️ %s</span>" % esc(m["engine"]), unsafe_allow_html=True)
            _msg_actions(m, i, last)
    if m["role"] == "user" and can_edit:
        uc = st.columns([7, 1.8])
        uc[1].button("✏️ Modifica", key="act_ed_%d" % i, on_click=_start_edit, args=(i,), use_container_width=True)
    if m["role"] == "assistant" and last and m.get("followups"):
        st.caption("💡 Per continuare:")
        for j, fq in enumerate(m["followups"]):
            st.button(fq, key="fu_%d_%d" % (i, j), on_click=_pick_followup, args=(fq,), use_container_width=True)
def _generate_answer(pend, msgs, chosen, failover):
    prompt = pend["text"]
    regen = bool(pend.get("regen"))
    with st.chat_message("assistant"):
        answer, engine, reasoning, sources = None, "", "", []
        ph = st.empty()
        mm = None if regen else MEM_RE.match(prompt.strip())
        if mm:
            try:
                api_call("save_memory", {"content": mm.group(1).strip()})
                invalidate("mem")
                answer = "🧠 Ok, lo ricorderò: **%s**" % mm.group(1).strip()
            except Exception as e:
                answer = "⚠️ Non sono riuscito a salvare in memoria: %s" % e
        has_att = bool(pend["docs"] or pend["images"])
        if answer is None and not regen and not has_att and REM_HINT.search(prompt):
            with st.spinner("Controllo se è un promemoria…"):
                answer = extract_and_schedule_reminder(prompt)
        if answer is None:
            memo = ""
            try:
                memo = "\n".join("- " + x["content"] for x in get_memories()[-20:])
            except Exception:
                pass
            docs_all = list(st.session_state.get("chat_doc") or []) + list(pend["docs"])
            st.session_state["chat_doc"] = docs_all[-3:]
            ctx_web = ""
            if pend["web"]:
                with st.spinner("🌐 Cerco sul web…"):
                    ctx_web, sources = gather_sources(clip(prompt, 200), 5, 4, 2)
            now = datetime.now()
            system = ("Sei un assistente AI personale, preciso e cordiale. Rispondi in italiano, in modo chiaro, "
                      "usando Markdown quando serve. Data e ora attuali: %s %s." % (
                          GIORNI[now.weekday()], now.strftime("%d/%m/%Y %H:%M")))
            if memo:
                system += "\nCose che sai dell'utente:\n" + memo
            if docs_all:
                system += "\n\nDocumenti allegati dall'utente (usali per rispondere):\n" + clip(
                    "\n\n".join("=== %s ===\n%s" % (d[0], d[1]) for d in docs_all), 45000)
            if ctx_web:
                system += "\n\nFonti web (cita come [n]; se non bastano, dillo):\n" + ctx_web
            hist = [{"role": m["role"], "content": m["content"]} for m in msgs[:-1][-12:]]
            ph.markdown("⏳ _Sto ragionando…_" if pend["deep"] else "⏳ _Sto pensando…_")
            tick = {"t": 0.0}
            def _on_delta(txt):
                t_now = time.time()
                if t_now - tick["t"] >= 0.07:
                    tick["t"] = t_now
                    ph.markdown(txt + " ▌")
            try:
                content, reasoning, engine = call_llm(
                    [{"role": "system", "content": system}] + hist + [{"role": "user", "content": prompt}],
                    reasoning_effort="high" if pend["deep"] else None,
                    images=pend["images"] or None,
                    max_tokens=6000 if pend["deep"] else 4096,
                    model_choice=chosen, failover=failover, stream_cb=_on_delta)
                st.session_state["last_engine"] = engine
                answer = content
            except Exception as e:
                answer = "⚠️ Nessun motore AI ha risposto: %s" % e
        ph.markdown(answer)
        if reasoning:
            with st.expander("💭 Ragionamento"):
                st.markdown(reasoning)
        if sources:
            with st.expander("🔗 Fonti (%d)" % len(sources)):
                render_sources(sources)
        if engine:
            st.markdown("<span class='chip'>⚙️ %s</span>" % esc(engine), unsafe_allow_html=True)
    amsg = {"role": "assistant", "content": answer, "engine": engine,
            "reasoning": reasoning, "sources": sources}
    msgs.append(amsg)
    if not str(answer).startswith("⚠️"):
        save_chat_async("assistant", answer)
    # titolo automatico: solo alla prima risposta di una chat nuova
    if engine and not str(answer).startswith("⚠️") and len(msgs) == 2 and msgs[0].get("role") == "user":
        key = _chat_key(msgs)
        titles = st.session_state.setdefault("chat_titles", {})
        if key and key not in titles:
            with st.spinner("Creo il titolo della chat…"):
                ttl = _make_title(msgs[0]["content"], answer)
            if ttl:
                titles[key] = ttl
                save_chat_async("assistant", TITLE_TAG + key + "§§" + ttl, source="titolo")
    # domande successive cliccabili (1 richiesta AI in più)
    if engine and not str(answer).startswith("⚠️") and st.session_state.get("chat_followups", True):
        with st.spinner("Preparo le domande successive…"):
            fu = _make_followups(prompt, answer)
        if fu:
            amsg["followups"] = fu
    invalidate("chats")
    st.rerun()
def page_chat():
    msgs = st.session_state.setdefault("messages", [])
    pend = st.session_state.pop("pending_send", None)
    regen = st.session_state.pop("regen_send", None)
    if pend:
        msgs.append({"role": "user", "content": pend["text"], "files": pend["names"],
                     "images": pend["images"]})
        save_chat_async("user", ("\u200b" if len(msgs) == 1 else "") + pend["text"])
    elif regen and msgs and msgs[-1].get("role") == "user":
        pend = regen
    opts = chat_model_options()
    labels = list(opts.keys())
    saved = st.session_state.get("chat_model_saved", AUTO_LABEL)
    if saved not in opts:
        saved = AUTO_LABEL
    chosen = opts.get(saved)
    failover = bool(st.session_state.get("chat_failover", True))
    typed = None
    files = []
    if not msgs:
        st.markdown("<style>.block-container{max-width:780px}</style>", unsafe_allow_html=True)
        _hero()
        with st.container():
            typed = st.chat_input("Scrivi un messaggio a AI Team…", key="chat_in_hero")
        files = _chat_controls(labels, msgs)
        st.write("")
        _suggestions()
    else:
        last_user = _last_user_index(msgs)
        edit_idx = st.session_state.get("edit_idx")
        for i, m in enumerate(msgs):
            is_last_user = (i == last_user) and not pend
            _render_msg(m, i, i == len(msgs) - 1, can_edit=is_last_user,
                        editing=is_last_user and edit_idx == i)
        if not pend and edit_idx is None and msgs[-1].get("role") == "user":
            st.button("🔄 Genera la risposta", key="act_retry", on_click=_regenerate)
        if pend:
            _generate_answer(pend, msgs, chosen, failover)
        files = _chat_controls(labels, msgs)
        typed = st.chat_input("Scrivi un messaggio a AI Team…", key="chat_in")
    if typed is not None and str(typed).strip():
        _queue_message(str(typed).strip(), files)
        st.rerun()
def page_team():
    header(TEAM, "Reporter → Analyst → Reviewer lavorano in sequenza sul tuo compito.")
    task = st.text_area("Compito per il team", height=110, key="team_task",
                        placeholder="Es. Analizza il mercato italiano delle auto elettriche e dammi 3 raccomandazioni")
    use_web = st.checkbox("Il Reporter cerca fonti sul web", value=True)
    if st.button("🚀 Avvia il team", type="primary") and task.strip():
        ctx, items = "", []
        with st.status("Il team sta lavorando…", expanded=True) as status:
            if use_web:
                st.write("🔎 Reporter: cerco le fonti…")
                ctx, items = gather_sources(task, 5, 4, 2)
            st.write("📝 Reporter: scrivo la bozza…")
            rep = run_ai("Compito: %s\n\nFonti:\n%s" % (task, ctx or "nessuna fonte disponibile"),
                         system=REPORTER_SYS, temp=0.4, max_tokens=5000)
            if not rep:
                status.update(label="Errore", state="error")
                return
            st.write("📊 Analyst: analizzo la bozza…")
            ana = run_ai("Compito: %s\n\nBozza:\n%s" % (task, rep), system=ANALYST_SYS, temp=0.3, max_tokens=4000)
            if not ana:
                status.update(label="Errore", state="error")
                return
            st.write("✅ Reviewer: revisione finale…")
            fin = run_ai("Compito: %s\n\nBozza:\n%s\n\nAnalisi:\n%s" % (task, rep, ana),
                         system=REVIEWER_SYS, temp=0.2, max_tokens=6000)
            if not fin:
                status.update(label="Errore", state="error")
                return
            status.update(label="Lavoro completato", state="complete")
        st.session_state["team"] = {"task": task, "rep": rep, "ana": ana, "fin": fin, "items": items}
    t = st.session_state.get("team")
    if t:
        tabs = st.tabs(["📄 Documento finale", "📝 Reporter", "📊 Analyst", "🔗 Fonti"])
        with tabs[0]:
            st.markdown(t["fin"])
            export_buttons("Team: " + t["task"][:60], t["fin"], "team")
        with tabs[1]:
            st.markdown(t["rep"])
        with tabs[2]:
            st.markdown(t["ana"])
        with tabs[3]:
            if t["items"]:
                render_sources(t["items"])
            else:
                st.caption("Nessuna fonte usata.")
def page_search():
    header(SEARCH, "Cerca sul web e nelle notizie, poi genera un dossier con le fonti.")
    q = st.text_input("Argomento da cercare", key="srch_q", placeholder="Es. mercato auto elettriche Italia")
    c1, c2, c3 = st.columns(3)
    nweb = c1.slider("Risultati web", 0, 10, 5)
    nnews = c2.slider("Notizie", 0, 10, 5)
    deep = c3.slider("Articoli da leggere", 0, 4, 2)
    fmt = st.selectbox("Formato", ["Dossier completo", "Riassunto breve", "Elenco puntato dei fatti chiave"])
    if st.button("🔎 Cerca e genera", type="primary") and q.strip():
        with st.spinner("Cerco e leggo le fonti…"):
            ctx, items = gather_sources(q, nweb, nnews, deep)
        if not items:
            st.warning("Nessuna fonte trovata. Prova con altre parole.")
            return
        with st.spinner("Scrivo il documento…"):
            out = run_ai("Argomento: %s\nFormato richiesto: %s\n\nFonti:\n%s" % (q, fmt, ctx),
                         system=DOSSIER_SYS, temp=0.3, max_tokens=6000)
        if out:
            st.session_state["dossier"] = (q, out, items)
    res = st.session_state.get("dossier")
    if res:
        st.markdown(res[1])
        export_buttons("Dossier: " + res[0][:60], res[1], "dossier")
        with st.expander("🔗 Fonti"):
            render_sources(res[2])
def get_transcript(video_id):
    from youtube_transcript_api import YouTubeTranscriptApi
    langs = ["it", "en"]
    err = None
    try:
        api = YouTubeTranscriptApi()
        if hasattr(api, "fetch"):
            fetched = api.fetch(video_id, languages=langs)
            return " ".join((s.text if hasattr(s, "text") else s["text"]) for s in fetched)
    except Exception as e:
        err = e
    try:
        data = YouTubeTranscriptApi.get_transcript(video_id, languages=langs)
        return " ".join(d["text"] for d in data)
    except Exception as e2:
        raise RuntimeError(str(err or e2))
def page_video():
    header(VIDEO, "Riassunti, punti chiave e quiz da un video YouTube.")
    url = st.text_input("Link del video YouTube", key="yt_url")
    mode = st.selectbox("Cosa vuoi ottenere", ["Riassunto", "Punti chiave e azioni", "Capitoli con timestamp indicativi",
                                               "Quiz di 5 domande", "Analisi critica"])
    manual = st.text_area("Se la trascrizione automatica non funziona, incollala qui (facoltativo)", height=100,
                          key="yt_manual")
    if st.button("🎬 Analizza il video", type="primary"):
        m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", url or "")
        text = manual.strip()
        if m:
            st.image("https://img.youtube.com/vi/%s/hqdefault.jpg" % m.group(1), width=320)
        if not text:
            if not m:
                st.error("Link non valido.")
                return
            try:
                with st.spinner("Scarico la trascrizione…"):
                    text = get_transcript(m.group(1))
            except Exception as e:
                st.error("Trascrizione non disponibile (YouTube spesso blocca i server cloud): %s. "
                         "Incolla la trascrizione a mano nel riquadro sopra." % str(e)[:200])
                return
        with st.spinner("Analizzo…"):
            out = run_ai("Modalità: %s\n\nTrascrizione:\n%s" % (mode, clip(text, 30000)),
                         system="Sei un analista di contenuti video. Rispondi in italiano con Markdown ben "
                                "strutturato, seguendo esattamente la modalità richiesta.", temp=0.3, max_tokens=5000)
        if out:
            st.session_state["video_out"] = out
    if st.session_state.get("video_out"):
        st.markdown(st.session_state["video_out"])
        export_buttons("Video Intelligence", st.session_state["video_out"], "video")
def page_markets():
    header(MARKETS, "Grafici da Yahoo Finance.")
    c1, c2, c3 = st.columns([2, 1, 1])
    sym = c1.text_input("Simbolo", value="AAPL", key="mk_sym").strip().upper()
    period = c2.selectbox("Periodo", ["1d", "5d", "1mo", "3mo", "6mo", "1y", "5y"], index=2, key="mk_per")
    interval = c3.selectbox("Intervallo", ["1m", "5m", "15m", "1h", "1d", "1wk"], index=4, key="mk_int")
    st.caption("Esempi: AAPL, TSLA, FTSEMIB.MI, ENI.MI, ^GSPC, BTC-USD, EURUSD=X. "
               "Gli intervalli da 1m a 1h funzionano solo con periodi brevi (1d, 5d, 1mo).")
    ma = st.checkbox("Mostra media mobile a 20 periodi", value=True)
    if not sym:
        return
    try:
        import yfinance as yf
        import plotly.graph_objects as go
        from plotly.subplots import make_subplots
        with st.spinner("Scarico i dati…"):
            h = yf.Ticker(sym).history(period=period, interval=interval)
    except Exception as e:
        st.error("Errore nel download dei dati: %s" % e)
        return
    if h is None or h.empty:
        st.warning("Nessun dato: controlla il simbolo e la combinazione periodo/intervallo.")
        return
    last = float(h["Close"].iloc[-1])
    first = float(h["Close"].iloc[0])
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Ultimo prezzo", "{:,.2f}".format(last), "%+.2f%%" % ((last / first - 1) * 100))
    m2.metric("Massimo", "{:,.2f}".format(float(h["High"].max())))
    m3.metric("Minimo", "{:,.2f}".format(float(h["Low"].min())))
    m4.metric("Punti dati", len(h))
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.75, 0.25], vertical_spacing=0.03)
    fig.add_trace(go.Candlestick(x=h.index, open=h["Open"], high=h["High"], low=h["Low"], close=h["Close"],
                                 name=sym), row=1, col=1)
    if ma and len(h) >= 20:
        fig.add_trace(go.Scatter(x=h.index, y=h["Close"].rolling(20).mean(), name="MM20",
                                 line=dict(color="#D97757", width=1.5)), row=1, col=1)
    if "Volume" in h.columns:
        fig.add_trace(go.Bar(x=h.index, y=h["Volume"], name="Volume", marker_color="#6B6A63"), row=2, col=1)
    fig.update_layout(template="plotly_dark", paper_bgcolor="#141413", plot_bgcolor="#141413", height=620,
                      xaxis_rangeslider_visible=False, margin=dict(l=10, r=10, t=30, b=10), showlegend=False)
    st.plotly_chart(fig, use_container_width=True)
    if st.button("🤖 Commento AI sull'andamento", key="mk_ai"):
        summary = h["Close"].describe().to_string()
        out = run_ai("Simbolo %s, periodo %s, intervallo %s. Primo %.2f, ultimo %.2f.\nStatistiche:\n%s\n\n"
                     "Commenta l'andamento in modo prudente e didattico (non è consulenza finanziaria)." % (
                         sym, period, interval, first, last, summary),
                     system="Sei un analista di mercato. Rispondi in italiano, breve e prudente.", temp=0.4)
        if out:
            st.markdown(out)
def page_studio():
    header(STUDIO, "Carica un file di dati, chiedi un'analisi o scrivi codice Python.")
    f = st.file_uploader("Carica CSV o Excel", type=["csv", "xlsx", "xls"], key="ds_file")
    if f is not None:
        try:
            st.session_state["ds_df"] = read_table(f)
        except Exception as e:
            st.error("Impossibile leggere il file: %s" % e)
    df = st.session_state.get("ds_df")
    if df is None:
        st.info("Carica un file per iniziare.")
        return
    st.dataframe(df.head(100), use_container_width=True)
    with st.expander("📋 Statistiche"):
        st.dataframe(df.describe(include="all").transpose(), use_container_width=True)
    req = st.text_area("Cosa vuoi analizzare o disegnare?", height=90, key="ds_req",
                       placeholder="Es. Mostra l'andamento mensile delle vendite e una tabella dei top 5 prodotti")
    if st.button("🤖 Genera il codice", type="primary") and req.strip():
        info = "Colonne e tipi:\n%s\n\nPrime righe:\n%s" % (df.dtypes.to_string(), df.head(5).to_string())
        out = run_ai("Richiesta: %s\n\n%s" % (req, info),
                     system="Scrivi SOLO codice Python eseguibile, senza spiegazioni e senza ```. Il DataFrame è già "
                            "caricato nella variabile df; sono già disponibili pd, np, plt, px. Usa print() per testi e "
                            "tabelle, matplotlib (plt) per grafici oppure plotly salvando la figura nella variabile fig. "
                            "Non leggere file e non usare input().", temp=0.1, max_tokens=3000)
        if out:
            st.session_state["ds_code"] = strip_fences(out)
    code = st.text_area("Codice Python (modificabile)", value=st.session_state.get("ds_code", ""), height=240,
                        key="ds_code_area")
    if st.button("▶️ Esegui", key="ds_run") and code.strip():
        stdout, figs, pfig, err = execute_python_code(code, df.copy())
        if stdout:
            st.code(stdout)
        for fg in figs:
            st.pyplot(fg)
        if pfig is not None and hasattr(pfig, "to_plotly_json"):
            st.plotly_chart(pfig, use_container_width=True)
        if err:
            st.error("Errore nel codice:")
            st.code(err)
def page_diagrams():
    header(DIAGRAMS, "Descrivi un processo e ottieni un diagramma Mermaid modificabile.")
    kind = st.selectbox("Tipo", ["Flowchart", "Sequence diagram", "Mind map", "Gantt", "Class diagram",
                                 "ER diagram", "State diagram"])
    desc = st.text_area("Descrizione", height=110, key="mm_desc",
                        placeholder="Es. Processo di gestione di un ordine online, dal carrello alla consegna")
    if st.button("📊 Genera il diagramma", type="primary") and desc.strip():
        out = run_ai("Tipo di diagramma: %s\nDescrizione: %s" % (kind, desc),
                     system="Scrivi SOLO codice Mermaid valido (versione 10), senza spiegazioni e senza ```. "
                            "Usa etichette brevi in italiano, senza caratteri speciali o parentesi nelle etichette.",
                     temp=0.2, max_tokens=2500)
        if out:
            st.session_state["mm_area"] = strip_fences(out)
    st.text_area("Codice Mermaid (modificabile)", height=220, key="mm_area")
    code = st.session_state.get("mm_area", "")
    if code.strip():
        render_mermaid(code)
def page_files():
    header(FILES, "Carica documenti o immagini: riassunti, analisi, domande e report.")
    files = st.file_uploader("File (PDF, Word, Excel, CSV, TXT, immagini)", accept_multiple_files=True,
                             type=["pdf", "docx", "xlsx", "xls", "csv", "txt", "md", "png", "jpg", "jpeg"], key="fa_files")
    task = st.selectbox("Cosa vuoi fare", ["Riassunto", "Analisi dettagliata", "Punti chiave e azioni da fare",
                                           "Rispondi a una domanda", "Report professionale"])
    question = st.text_area("Domanda o istruzioni aggiuntive (facoltativo)", height=80, key="fa_q")
    if st.button("📄 Elabora", type="primary"):
        if not files:
            st.warning("Carica almeno un file.")
            return
        texts, images = [], []
        for f in files:
            if f.name.lower().endswith((".png", ".jpg", ".jpeg")):
                images.append(("image/png" if f.name.lower().endswith(".png") else "image/jpeg", f.getvalue()))
                continue
            try:
                texts.append("=== %s ===\n%s" % (f.name, extract_text(f)))
            except Exception as e:
                st.warning("Non riesco a leggere %s: %s" % (f.name, e))
        body = clip("\n\n".join(texts), 40000)
        with st.spinner("Elaboro…"):
            out = run_ai("Compito: %s\nIstruzioni: %s\n\nContenuto dei file:\n%s" % (task, question or "nessuna", body or "(solo immagini)"),
                         system="Sei un analista di documenti. Rispondi in italiano con Markdown ben strutturato. "
                                "Basati solo sul contenuto fornito.", temp=0.3, images=images or None, max_tokens=6000)
        if out:
            st.session_state["fa_out"] = (task, out)
    res = st.session_state.get("fa_out")
    if res:
        st.markdown(res[1])
        export_buttons("Report: " + res[0], res[1], "report")
def page_radar():
    header(RADAR, "Analisi competitiva con SWOT e grafico radar.")
    c1, c2 = st.columns(2)
    me = c1.text_input("La tua azienda / prodotto", key="rd_me")
    sector = c2.text_input("Settore", key="rd_sector")
    comps = st.text_input("Concorrenti (separati da virgola)", key="rd_comps")
    if st.button("🎯 Analizza", type="primary") and me.strip():
        names = [c.strip() for c in comps.split(",") if c.strip()]
        ctxs, items = [], []
        with st.spinner("Raccolgo informazioni…"):
            for n in [me] + names[:4]:
                ctx, its = gather_sources("%s %s" % (n, sector), 3, 3, 1)
                ctxs.append("### %s\n%s" % (n, ctx))
                items.extend(its)
        base = "Azienda: %s\nSettore: %s\nConcorrenti: %s\n\nInformazioni raccolte:\n%s" % (
            me, sector, ", ".join(names) or "da individuare", clip("\n\n".join(ctxs), 20000))
        with st.spinner("Scrivo l'analisi…"):
            out = run_ai(base, system="Sei un analista strategico. In italiano, Markdown: 1) Sintesi, 2) SWOT in 4 elenchi, "
                                      "3) Tabella di confronto con i concorrenti, 4) Opportunità, 5) Minacce, "
                                      "6) Raccomandazioni. Non inventare dati: segnala le incertezze.",
                         temp=0.3, max_tokens=6000)
        scores = None
        if out and names:
            raw = run_ai(base, system='Rispondi SOLO con JSON: {"assi":["Prezzo","Qualità","Innovazione","Brand","Servizio"],'
                                      '"punteggi":{"Nome":[1-10,...]}} con un punteggio 1-10 stimato per ogni azienda '
                                      "(la tua e i concorrenti) su ogni asse.", temp=0, max_tokens=800)
            try:
                scores = json.loads(re.search(r"\{.*\}", strip_fences(raw or ""), re.S).group(0))
            except Exception:
                scores = None
        if out:
            st.session_state["radar"] = (me, out, scores, items)
    res = st.session_state.get("radar")
    if res:
        st.markdown(res[1])
        sc = res[2]
        if sc and sc.get("assi") and sc.get("punteggi"):
            try:
                import plotly.graph_objects as go
                fig = go.Figure()
                axes = sc["assi"]
                for name, vals in sc["punteggi"].items():
                    fig.add_trace(go.Scatterpolar(r=list(vals) + [vals[0]], theta=list(axes) + [axes[0]],
                                                  fill="toself", name=name))
                fig.update_layout(template="plotly_dark", paper_bgcolor="#141413", height=480,
                                  polar=dict(radialaxis=dict(range=[0, 10])))
                st.plotly_chart(fig, use_container_width=True)
                st.caption("Punteggi stimati dall'AI: sono indicativi.")
            except Exception:
                pass
        export_buttons("Competitor Radar: " + res[0], res[1], "radar")
        with st.expander("🔗 Fonti"):
            render_sources(res[3])
def page_briefing():
    header(BRIEFING, "Le notizie che ti interessano, riassunte dall'AI.")
    topics = st.text_input("Argomenti (separati da virgola)", value="intelligenza artificiale, economia italiana, tecnologia",
                           key="br_topics")
    if st.button("🌅 Genera il briefing", type="primary"):
        blocks = []
        with st.spinner("Leggo le notizie…"):
            for t in [x.strip() for x in topics.split(",") if x.strip()]:
                n = fetch_news_rss(t + " when:1d", 5) or fetch_news_rss(t, 5)
                if n:
                    blocks.append("%s\n%s" % (t.upper(), "\n".join("- " + i["title"] for i in n)))
        if not blocks:
            st.warning("Nessuna notizia trovata.")
            return
        out = run_ai("\n\n".join(blocks),
                     system="Scrivi un briefing in italiano: per ogni argomento 2-3 righe di sintesi, poi 3 punti chiave "
                            "della giornata. Usa Markdown.", temp=0.3, max_tokens=3000)
        if out:
            st.session_state["briefing"] = out
    b = st.session_state.get("briefing")
    if b:
        st.markdown(b)
        c1, c2 = st.columns(2)
        with c1:
            export_buttons("Daily Briefing", b, "briefing")
        if c2.button("📲 Invia su Telegram", key="br_send"):
            try:
                api_call("send_telegram", {"text": "🌅 Briefing\n\n" + clip(plain(b), 3800)})
                st.success("Inviato su Telegram.")
            except Exception as e:
                st.error("Invio non riuscito: %s" % e)
    st.caption("Il briefing automatico delle 8:00 arriva già da solo su Telegram dallo script.")
def page_reminders():
    header(REMINDERS, "Arrivano su Telegram anche con il PC spento.")
    st.markdown("#### ➕ Nuovo promemoria")
    msg = st.text_input("Cosa devo ricordarti?", key="rem_msg")
    st.session_state.setdefault("rem_date", date.today())
    st.session_state.setdefault("rem_time", (datetime.now() + timedelta(minutes=10)).time().replace(second=0, microsecond=0))
    c1, c2, c3 = st.columns(3)
    d = c1.date_input("Data", key="rem_date")
    t = c2.time_input("Ora", key="rem_time")
    rep_label = c3.selectbox("Ripeti", ["Mai", "Ogni giorno", "Ogni settimana", "Ogni mese"], key="rem_rep")
    if st.button("💾 Crea promemoria", type="primary", key="rem_create"):
        due = datetime.combine(d, t)
        rep = {"Mai": "none", "Ogni giorno": "daily", "Ogni settimana": "weekly", "Ogni mese": "monthly"}[rep_label]
        if not msg.strip():
            st.warning("Scrivi cosa devo ricordarti.")
        elif rep == "none" and due <= datetime.now():
            st.warning("La data/ora è nel passato.")
        else:
            try:
                create_reminder(msg.strip(), due, rep)
                st.success("Promemoria creato per il %s." % due.strftime("%d/%m/%Y %H:%M"))
            except Exception as e:
                st.error("Errore: %s" % e)
    st.markdown("**Oppure scrivi in italiano:**")
    nl = st.text_input("Es. Ricordami ogni lunedì alle 9 di inviare il report", key="rem_nl")
    if st.button("✨ Crea da frase", key="rem_nl_btn") and nl.strip():
        with st.spinner("Interpreto la frase…"):
            res = extract_and_schedule_reminder(nl, force=True)
        if res:
            st.markdown(res)
        else:
            st.warning("Non ho capito la data/ora. Prova a essere più preciso.")
    st.divider()
    try:
        rems = get_reminders(force=True)
    except Exception as e:
        st.error("Non riesco a leggere i promemoria: %s" % e)
        return
    pend = sorted([r for r in rems if r["status"] == "in attesa"], key=lambda x: x["due"])
    st.markdown("#### ⏳ In attesa (%d)" % len(pend))
    if not pend:
        st.caption("Nessun promemoria in attesa.")
    for r in pend:
        c1, c2 = st.columns([6, 1])
        rt = describe_rec(r["repeat"])
        c1.markdown("<div class='card'><b>%s</b><br><span style='color:#A8A69E'>%s%s</span></div>" % (
            r["message"], r["due"][:16], (" · 🔁 " + rt) if rt else ""), unsafe_allow_html=True)
        if c2.button("🗑️", key="rd_" + r["id"], help="Elimina"):
            try:
                api_call("delete", {"id": r["id"]})
                invalidate("rem")
                st.rerun()
            except Exception as e:
                st.error(str(e))
    past = [r for r in rems if r["status"] != "in attesa"][-15:]
    if past:
        with st.expander("📜 Storico (inviati ed errori)"):
            for r in reversed(past):
                icon = "✅" if r["status"] == "inviato" else "⚠️"
                st.markdown("%s %s · %s" % (icon, r["due"][:16], r["message"]))
def page_memory():
    header(MEMORY, "Le cose che l'AI ricorda di te (usate in chat e su Telegram).")
    new = st.text_input("Aggiungi un ricordo", key="mem_new", placeholder="Es. Preferisco risposte brevi")
    if st.button("💾 Salva", type="primary", key="mem_save") and new.strip():
        try:
            api_call("save_memory", {"content": new.strip()})
            invalidate("mem")
            st.success("Salvato.")
        except Exception as e:
            st.error("Errore: %s" % e)
    try:
        mems = get_memories(force=True)
    except Exception as e:
        st.error("Non riesco a leggere la memoria: %s" % e)
        return
    st.markdown("#### Ricordi (%d)" % len(mems))
    if not mems:
        st.caption("Nessun ricordo salvato.")
    for m in mems:
        c1, c2 = st.columns([6, 1])
        c1.markdown("<div class='card'>%s<br><span style='color:#A8A69E;font-size:.8rem'>%s</span></div>" % (
            m["content"], m["date"][:16]), unsafe_allow_html=True)
        if c2.button("🗑️", key="mdel_" + m["id"], help="Elimina"):
            try:
                api_call("delete_memory", {"id": m["id"]})
                invalidate("mem")
                st.rerun()
            except Exception as e:
                st.error(str(e))
def page_history():
    header(HISTORY, "Tutte le conversazioni (app e Telegram) salvate nel tuo Google Sheet.")
    c1, c2, c3 = st.columns([3, 1, 1])
    q = c1.text_input("Cerca nel testo", key="h_q")
    src = c2.selectbox("Fonte", ["Tutte", "app", "telegram"], key="h_src")
    lim = c3.selectbox("Quanti", [50, 100, 200, 500], index=1, key="h_lim")
    try:
        d = api_call("get_chats", {"q": q, "limit": lim})
    except Exception as e:
        st.error("Non riesco a leggere la cronologia: %s. Hai fatto la nuova versione dello script?" % e)
        return
    items = d.get("chats") or d.get("items") or d.get("data") or []
    items = [i for i in items if not str(i.get("content", "")).startswith(TITLE_TAG)]
    if src != "Tutte":
        items = [i for i in items if i.get("source") == src]
    st.caption("%d messaggi" % len(items))
    if items:
        df = pd.DataFrame(items)[["date", "source", "role", "content"]]
        st.download_button("⬇️ Scarica CSV", data=df.to_csv(index=False).encode("utf-8"),
                           file_name="cronologia.csv", mime="text/csv", key="h_dl")
    for i in items:
        role = "user" if i.get("role") == "user" else "assistant"
        with st.chat_message(role):
            st.markdown(str(i.get("content", "")).lstrip("\u200b"))
            st.caption("%s · %s" % (str(i.get("date", ""))[:16], i.get("source", "")))
    st.divider()
    with st.expander("⚠️ Zona pericolosa"):
        ok = st.checkbox("Confermo di voler cancellare TUTTA la cronologia", key="h_confirm")
        if st.button("🗑️ Cancella tutto", key="h_clear", disabled=not ok):
            try:
                api_call("clear_chats")
                invalidate("chats")
                st.session_state["chat_titles"] = {}
                st.success("Cronologia cancellata.")
                st.rerun()
            except Exception as e:
                st.error(str(e))
def page_settings():
    header(SETTINGS, "Stato dei collegamenti.")
    def flag(ok):
        return "✅" if ok else "❌"
    st.markdown("- %s Chiavi Groq: %d" % (flag(get_keys("GROQ_API_KEYS") or get_keys("GROQ_API_KEY")),
                                          len(get_keys("GROQ_API_KEYS") or get_keys("GROQ_API_KEY"))))
    st.markdown("- %s Chiavi Gemini: %d" % (flag(get_keys("GEMINI_API_KEYS") or get_keys("GEMINI_API_KEY")),
                                            len(get_keys("GEMINI_API_KEYS") or get_keys("GEMINI_API_KEY"))))
    st.markdown("- %s Chiavi OpenRouter (facoltative): %d" % (flag(get_keys("OPENROUTER_API_KEYS")),
                                                              len(get_keys("OPENROUTER_API_KEYS"))))
    st.markdown("- %s REMINDER_URL" % flag(bool(get_secret_val("REMINDER_URL", ""))))
    st.markdown("- %s REMINDER_TOKEN" % flag(bool(get_secret_val("REMINDER_TOKEN", ""))))
    st.markdown("- %s APP_PASSWORD" % flag(bool(get_secret_val("APP_PASSWORD", ""))))
    c1, c2, c3 = st.columns(3)
    if c1.button("🔌 Test backend", key="st_ping"):
        try:
            r = api_call("ping")
            st.success("Backend OK · promemoria in attesa: %s" % r.get("pending", "?"))
        except Exception as e:
            st.error(str(e))
    if c2.button("📲 Test Telegram", key="st_tg"):
        try:
            api_call("send_telegram", {"text": "✅ Test dall'app: Telegram funziona."})
            st.success("Messaggio inviato.")
        except Exception as e:
            st.error(str(e))
    if c3.button("🧹 Svuota cache", key="st_cache"):
        invalidate()
        st.success("Cache svuotata.")
    if st.button("🤖 Test AI", key="st_ai"):
        out = run_ai("Rispondi con una sola frase: dimmi quale motore sei.", max_tokens=200)
        if out:
            st.success("%s (motore: %s)" % (out, st.session_state.get("last_engine", "-")))
    if get_secret_val("APP_PASSWORD", "") and st.button("🚪 Esci", key="st_logout"):
        st.session_state["authed"] = False
        st.rerun()
PAGES = {
    HOME: page_home, CHAT: page_chat, TEAM: page_team, SEARCH: page_search, VIDEO: page_video,
    MARKETS: page_markets, STUDIO: page_studio, DIAGRAMS: page_diagrams, FILES: page_files,
    RADAR: page_radar, BRIEFING: page_briefing, REMINDERS: page_reminders, MEMORY: page_memory,
    HISTORY: page_history, SETTINGS: page_settings,
}
def main():
    st.session_state.setdefault("page", HOME)
    inject_css(wide=st.session_state["page"] != CHAT)
    if not check_password():
        st.stop()
    sidebar()
    PAGES.get(st.session_state["page"], page_home)()
main()
