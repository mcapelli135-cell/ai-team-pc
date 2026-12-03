import os, time
os.environ["TZ"] = "Europe/Rome"
try:
    time.tzset()
except Exception:
    pass
import os
import re
import sys
import json
import io
import traceback
import requests
import feedparser
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import dateparser
import streamlit as st
import streamlit.components.v1 as components
from groq import Groq
from bs4 import BeautifulSoup
from duckduckgo_search import DDGS
from pypdf import PdfReader
from docx import Document
from fpdf import FPDF
import plotly.graph_objects as go
import plotly.express as px
import matplotlib.pyplot as plt
import seaborn as sns
import yfinance as yf
from youtube_transcript_api import YouTubeTranscriptApi
from PIL import Image

# ---------------------------------------------------------
# CONFIGURAZIONE PAGINA & STILE CLAUDE GRAPHITE
# ---------------------------------------------------------
st.set_page_config(
    page_title="Workstation AI & Multi-Agent",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;1,6..72,400&family=JetBrains+Mono:wght@400;500&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        color: #ECEBE8;
        background-color: #141413 !important;
    }

    .stApp {
        background-color: #141413 !important;
    }

    [data-testid="stSidebar"] {
        background-color: #1A1A18 !important;
        border-right: 1px solid #2B2A27 !important;
    }

    [data-testid="stSidebar"] * {
        color: #ECEBE8 !important;
    }

    h1, h2, h3, h4 {
        font-family: 'Newsreader', Georgia, serif;
        color: #FBFBFA !important;
        font-weight: 500;
        letter-spacing: -0.02em;
    }

    p, span, label, div {
        color: #ECEBE8;
    }

    .claude-card {
        background: #1B1A17;
        border: 1px solid #2B2A27;
        border-radius: 12px;
        padding: 20px;
        margin-bottom: 16px;
        color: #ECEBE8;
    }

    .terminal-output {
        background: #0E0E0D;
        border: 1px solid #2B2A27;
        border-radius: 8px;
        padding: 14px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 13px;
        color: #7EC699;
        white-space: pre-wrap;
        margin-top: 10px;
    }

    [data-testid="stChatMessage"] {
        background-color: #1B1A17 !important;
        border: 1px solid #2B2A27 !important;
        border-radius: 12px !important;
        padding: 16px !important;
        margin-bottom: 14px !important;
        color: #ECEBE8 !important;
    }

    [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] * {
        color: #ECEBE8 !important;
    }

    div[data-baseweb="input"] > div,
    div[data-baseweb="textarea"] > div,
    [data-testid="stChatInput"] textarea {
        background-color: #201F1C !important;
        color: #ECEBE8 !important;
        border: 1px solid #34332E !important;
        border-radius: 8px !important;
    }

    .stButton > button {
        background-color: #2A2925 !important;
        color: #ECEBE8 !important;
        border: 1px solid #3C3A35 !important;
        border-radius: 8px !important;
        font-weight: 500 !important;
        transition: all 0.15s ease-in-out;
    }

    .stButton > button:hover {
        background-color: #D97757 !important;
        color: #141413 !important;
        border-color: #D97757 !important;
    }

    .stButton > button[kind="primary"],
    .stButton > button[data-testid="baseButton-primary"] {
        background-color: #D97757 !important;
        color: #141413 !important;
        font-weight: 600 !important;
        border: none !important;
    }

    button[data-baseweb="tab"] {
        color: #A3A199 !important;
        background-color: transparent !important;
        border: none !important;
        font-weight: 500 !important;
    }

    button[data-baseweb="tab"][aria-selected="true"] {
        color: #D97757 !important;
        border-bottom: 2px solid #D97757 !important;
    }

    code, pre {
        background-color: #0E0E0D !important;
        color: #E6B99D !important;
        font-family: 'JetBrains Mono', monospace !important;
        border: 1px solid #2B2A27 !important;
        border-radius: 6px !important;
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------
# GESTIONE CHIAVI E AUTENTICAZIONE
# ---------------------------------------------------------
def get_secret_val(key, default=""):
    try:
        return st.secrets.get(key, default)
    except Exception:
        return os.environ.get(key, default)

GROQ_KEYS_RAW = get_secret_val("GROQ_API_KEYS", "")
GEMINI_KEYS_RAW = get_secret_val("GEMINI_API_KEYS", "")
APP_PASSWORD = get_secret_val("APP_PASSWORD", "")
REMINDER_URL = get_secret_val("REMINDER_URL", "")
REMINDER_TOKEN = get_secret_val("REMINDER_TOKEN", "Chiave_Segreta_PC_998877")
GROQ_MODEL = get_secret_val("GROQ_MODEL", "openai/gpt-oss-120b")
GEMINI_MODEL = get_secret_val("GEMINI_MODEL", "gemini-2.5-flash")

groq_list = [k.strip() for k in GROQ_KEYS_RAW.split(",") if k.strip()]
gemini_list = [k.strip() for k in GEMINI_KEYS_RAW.split(",") if k.strip()]

if APP_PASSWORD:
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if not st.session_state.authenticated:
        st.markdown("<div class='claude-card' style='max-width:450px; margin: 80px auto;'>", unsafe_allow_html=True)
        st.markdown("<h2>⚡ Workstation PC - Accesso</h2>", unsafe_allow_html=True)
        pwd = st.text_input("Inserisci Password di sicurezza", type="password")
        if st.button("Accedi", type="primary"):
            if pwd == APP_PASSWORD:
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("Password errata.")
        st.markdown("</div>", unsafe_allow_html=True)
        st.stop()

# ---------------------------------------------------------
# MOTORE CHIAMATE AI (GROQ 120B / GEMINI 2.5 FLASH)
# ---------------------------------------------------------
def call_groq(messages, key, model=GROQ_MODEL, reasoning_effort="medium", temp=1.0):
    client = Groq(api_key=key)
    kwargs = {
        "model": model,
        "messages": messages,
        "temperature": temp,
        "top_p": 1,
        "max_completion_tokens": 2500,
    }
    if "gpt-oss-120b" in model:
        kwargs["reasoning_effort"] = reasoning_effort

    response = client.chat.completions.create(**kwargs)
    choice = response.choices[0]
    reasoning = getattr(choice.message, "reasoning", "")
    content = choice.message.content or ""
    return content, reasoning

def call_gemini(contents, key, model=GEMINI_MODEL):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    headers = {"Content-Type": "application/json"}
    payload = {"contents": contents}
    res = requests.post(url, headers=headers, json=payload, timeout=40)
    res.raise_for_status()
    data = res.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]

def call_llm(messages, preferred_engine="Auto", reasoning_effort="medium", temp=0.7):
    last_err = None
    if preferred_engine in ["Auto", "Groq (gpt-oss-120b)"]:
        for k in groq_list:
            try:
                content, r_text = call_groq(messages, k, model=GROQ_MODEL, reasoning_effort=reasoning_effort, temp=temp)
                return content, r_text, "Groq (gpt-oss-120b)"
            except Exception as e:
                last_err = e
                continue

    if preferred_engine in ["Auto", "Google Gemini"]:
        gemini_contents = []
        for m in messages:
            role = "user" if m["role"] in ["user", "system"] else "model"
            gemini_contents.append({"role": role, "parts": [{"text": m["content"]}]})
        for k in gemini_list:
            try:
                content = call_gemini(gemini_contents, k, model=GEMINI_MODEL)
                return content, "", "Google Gemini (2.5 Flash)"
            except Exception as e:
                last_err = e
                continue

    return f"Errore generazione: tutti i motori AI hanno fallito. Dettaglio: {last_err}", "", "Fallito"

# ---------------------------------------------------------
# INTERAZIONE GOOGLE APPS SCRIPT (PROMEMORIA & MEMORIA)
# ---------------------------------------------------------
def api_call(action, payload=None):
    if not REMINDER_URL:
        return {"status": "error", "message": "REMINDER_URL non impostato nei Secrets."}
    data = {"token": REMINDER_TOKEN, "action": action}
    if payload:
        data.update(payload)
    try:
        r = requests.post(REMINDER_URL, json=data, timeout=12)
        return r.json()
    except Exception as e:
        return {"status": "error", "message": str(e)}

def extract_and_schedule_reminder(user_text):
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    prompt = f"""Sei un assistente orario. La data e ora attuale sul PC dell'utente è: {now_str}.
L'utente ha scritto: "{user_text}".
Se l'utente sta chiedendo di impostare un promemoria, sveglia o notifica, rispondi con un JSON valido nel seguente formato esatto:
{{"is_reminder": true, "due_at": "YYYY-MM-DD HH:MM:00", "message": "testo sintetico del promemoria"}}
Se l'utente NON sta chiedendo di impostare un promemoria, rispondi con:
{{"is_reminder": false}}
Rispondi SOLO con il JSON e nessun altro commento."""
    try:
        raw_res, _, _ = call_llm([{"role": "user", "content": prompt}], preferred_engine="Auto", temp=0.0)
        cleaned = raw_res.replace("```json", "").replace("```", "").strip()
        data = json.loads(cleaned)
        if data.get("is_reminder") and data.get("due_at"):
            res = api_call("create", {"due_at": data["due_at"], "message": data.get("message", "Promemoria")})
            return True, data["due_at"], data.get("message", ""), res
    except Exception:
        pass
    return False, None, None, None

# ---------------------------------------------------------
# EXPORT DOCUMENTI (PDF & DOCX)
# ---------------------------------------------------------
def create_pdf(title, text):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_font("Helvetica", 'B', 16)
    pdf.cell(0, 10, title.encode('latin-1', 'replace').decode('latin-1'), ln=True, align='L')
    pdf.ln(5)
    pdf.set_font("Helvetica", size=10)
    for line in text.split('\n'):
        line_clean = line.encode('latin-1', 'replace').decode('latin-1')
        pdf.multi_cell(0, 6, line_clean)
    return pdf.output()

def create_docx(title, text):
    doc = Document()
    doc.add_heading(title, level=0)
    doc.add_paragraph(f"Generato il: {datetime.now().strftime('%d/%m/%Y %H:%M')}")
    doc.add_paragraph("---")
    for para in text.split('\n\n'):
        if para.strip():
            doc.add_paragraph(para.strip())
    bio = io.BytesIO()
    doc.save(bio)
    bio.seek(0)
    return bio.getvalue()

# ---------------------------------------------------------
# RENDERIZZATORE MERMAID.JS SCURO
# ---------------------------------------------------------
def render_mermaid(mermaid_code, height=520):
    """Renderizza diagrammi Mermaid.js ad alta definizione integrati nel tema scuro Claude."""
    clean_code = re.sub(r"^```mermaid\s*", "", mermaid_code, flags=re.MULTILINE)
    clean_code = re.sub(r"^```\s*$", "", clean_code, flags=re.MULTILINE).strip()
    
    html_code = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            body {{
                background-color: #141413;
                margin: 0;
                padding: 10px;
                display: flex;
                justify-content: center;
                align-items: center;
                font-family: 'Inter', sans-serif;
            }}
            .mermaid-container {{
                background-color: #1B1A17;
                border: 1px solid #2B2A27;
                border-radius: 12px;
                padding: 24px;
                width: 100%;
                box-sizing: border-box;
                overflow-x: auto;
                display: flex;
                justify-content: center;
            }}
        </style>
    </head>
    <body>
        <div class="mermaid-container">
            <pre class="mermaid">
{clean_code}
            </pre>
        </div>
        <script type="module">
            import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';
            mermaid.initialize({{
                startOnLoad: true,
                theme: 'dark',
                themeVariables: {{
                    darkMode: true,
                    background: '#1B1A17',
                    primaryColor: '#2A2925',
                    primaryTextColor: '#ECEBE8',
                    primaryBorderColor: '#D97757',
                    lineColor: '#ECEBE8',
                    secondaryColor: '#201F1C',
                    tertiaryColor: '#141413'
                }}
            }});
        </script>
    </body>
    </html>
    """
    components.html(html_code, height=height, scrolling=True)

# ---------------------------------------------------------
# ESECUZIONE LIVE CODICE PYTHON (CODE INTERPRETER)
# ---------------------------------------------------------
def execute_python_code(code_str, dataset_df=None):
    plt.style.use('dark_background')
    plt.rcParams['figure.facecolor'] = '#1B1A17'
    plt.rcParams['axes.facecolor'] = '#141413'
    plt.rcParams['text.color'] = '#ECEBE8'
    plt.rcParams['axes.labelcolor'] = '#ECEBE8'
    plt.rcParams['xtick.color'] = '#A3A199'
    plt.rcParams['ytick.color'] = '#A3A199'
    plt.rcParams['grid.color'] = '#2B2A27'

    old_stdout = sys.stdout
    old_stderr = sys.stderr
    redirected_output = io.StringIO()
    redirected_error = io.StringIO()
    sys.stdout = redirected_output
    sys.stderr = redirected_error

    exec_globals = {
        "np": np, "pd": pd, "plt": plt, "sns": sns,
        "px": px, "go": go, "datetime": datetime,
        "timedelta": timedelta, "df": dataset_df
    }

    figs = []
    error_msg = None

    try:
        plt.close('all')
        clean_code = re.sub(r"^```python\s*", "", code_str, flags=re.MULTILINE)
        clean_code = re.sub(r"^```\s*$", "", clean_code, flags=re.MULTILINE)
        exec(clean_code, exec_globals)
        for i in plt.get_fignums():
            figs.append(plt.figure(i))
    except Exception:
        error_msg = traceback.format_exc()
    finally:
        sys.stdout = old_stdout
        sys.stderr = old_stderr

    return redirected_output.getvalue(), redirected_error.getvalue(), figs, error_msg

# ---------------------------------------------------------
# SIDEBAR
# ---------------------------------------------------------
with st.sidebar:
    st.markdown("### ⚡ Workstation AI")
    engine_choice = st.selectbox(
        "Motore Principale:",
        ["Auto", "Groq (gpt-oss-120b)", "Google Gemini"],
        index=0
    )
    reasoning_mode = st.select_slider(
        "Ragionamento Groq (120B):",
        options=["low", "medium", "high"],
        value="medium"
    )

    st.markdown("---")
    st.markdown("#### 🔔 Promemoria Telegram")
    if st.button("🧪 Invia Test Telegram Ora", type="primary"):
        with st.spinner("Invio messaggio di test..."):
            now_test = (datetime.now() - timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:00")
            res = api_call("create", {"due_at": now_test, "message": "TEST TELEGRAM PC: Funziona perfettamente!"})
            if res.get("status") in ["ok", "created"]:
                st.success("Test inviato al foglio! Attendi 60s per la notifica Telegram.")
            else:
                st.error(f"Errore: {res.get('message', 'Errore')}")

    with st.expander("Promemoria Attivi nel Foglio"):
        rem_res = api_call("list")
        if rem_res.get("status") == "ok" and rem_res.get("reminders"):
            for rem in rem_res["reminders"]:
                col_r1, col_r2 = st.columns([3, 1])
                with col_r1:
                    st.caption(f"**{rem['due_at']}**\n{rem['message']}")
                with col_r2:
                    if st.button("❌", key=f"del_rem_{rem['id']}"):
                        api_call("delete", {"id": rem['id']})
                        st.rerun()
        else:
            st.caption("Nessun promemoria in attesa.")

    st.markdown("---")
    st.markdown("#### 🧠 Memoria a Lungo Termine")
    with st.expander("Note Permanenti"):
        mem_data = api_call("get_memories")
        if mem_data.get("status") == "ok" and mem_data.get("memories"):
            for m in mem_data["memories"]:
                col_m1, col_m2 = st.columns([3, 1])
                with col_m1:
                    st.caption(f"ID #{m['id']} - {m['date']}\n{m['content']}")
                with col_m2:
                    if st.button("🗑️", key=f"del_m_{m['id']}"):
                        api_call("delete_memory", {"id": m['id']})
                        st.rerun()
        else:
            st.caption("Nessuna nota registrata.")

# ---------------------------------------------------------
# TABS PRINCIPALI WORKSTATION
# ---------------------------------------------------------
tabs = st.tabs([
    "💬 Chat Assistente",
    "📊 Diagrammi & Mappe",
    "💻 Python Data Studio",
    "🎯 Competitor Radar & SWOT",
    "📈 Mercati Live",
    "📄 Analisi File & Report",
    "🎥 Video Intelligence",
    "🌐 Web Search & Dossier",
    "👥 Team Multi-Agente"
])

# ---------------------------------------------------------
# TAB 1: CHAT ASSISTENTE
# ---------------------------------------------------------
with tabs[0]:
    if "messages" not in st.session_state:
        st.session_state.messages = []

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            if msg.get("thinking"):
                with st.expander("💭 Processo di Ragionamento", expanded=False):
                    st.markdown(f"```text\n{msg['thinking']}\n```")
            st.markdown(msg["content"])
            if msg.get("engine"):
                st.caption(f"⚡ Generato con: {msg['engine']}")

    if user_prompt := st.chat_input("Scrivi un messaggio... (es. 'Ricordami tra 10 minuti di inviare la mail')"):
        st.session_state.messages.append({"role": "user", "content": user_prompt})
        with st.chat_message("user"):
            st.markdown(user_prompt)

        with st.spinner("Controllo promemoria..."):
            is_rem, due_at, msg_text, api_res = extract_and_schedule_reminder(user_prompt)

        if is_rem and api_res and api_res.get("status") in ["ok", "created"]:
            reply_text = f"✅ **Promemoria impostato sul foglio Google!**\n\n- ⏰ **Orario:** `{due_at}`\n- 📝 **Testo:** *{msg_text}*\n\nRiceverai una notifica su **Telegram Desktop** non appena scatterà l'ora."
            with st.chat_message("assistant"):
                st.markdown(reply_text)
            st.session_state.messages.append({"role": "assistant", "content": reply_text, "engine": "Sistema Promemoria"})
        else:
            long_term_ctx = ""
            mem_data = api_call("get_memories")
            if mem_data.get("status") == "ok" and mem_data.get("memories"):
                m_list = [f"- {m['content']}" for m in mem_data["memories"][-6:]]
                long_term_ctx = "\n\nMEMORIA PERMANENTE UTENTE:\n" + "\n".join(m_list)

            history = [{"role": "system", "content": "Sei un assistente per PC analitico, conciso e professionale." + long_term_ctx}]
            for m in st.session_state.messages[-10:]:
                history.append({"role": m["role"], "content": m["content"]})

            with st.chat_message("assistant"):
                with st.spinner("Elaborazione risposta..."):
                    reply, thinking, engine_used = call_llm(
                        history,
                        preferred_engine=engine_choice,
                        reasoning_effort=reasoning_mode
                    )
                    if thinking:
                        with st.expander("💭 Processo di Ragionamento", expanded=False):
                            st.markdown(f"```text\n{thinking}\n```")
                    st.markdown(reply)
                    st.caption(f"⚡ Generato con: {engine_used}")

            st.session_state.messages.append({
                "role": "assistant",
                "content": reply,
                "thinking": thinking,
                "engine": engine_used
            })

# ---------------------------------------------------------
# TAB 2: DIAGRAMMI & MAPPE MENTALI MERMAID (POTENZIAMENTO 2)
# ---------------------------------------------------------
with tabs[1]:
    st.markdown("### 📊 Generatore di Diagrammi & Mappe Concettuali (Mermaid.js)")
    st.caption("Crea mappe mentali, diagrammi di flusso, architetture di sistema e cronoprogrammi renderizzati live in alta definizione.")

    diag_type = st.selectbox(
        "Tipologia di Diagramma desiderata:",
        [
            "🧠 Mappa Mentale Concettuale (Mindmap)",
            "🔄 Diagramma di Flusso Decisionale (Flowchart)",
            "🏛️ Architettura Software & Database (System Design)",
            "📅 Cronoprogramma di Progetto (Gantt)",
            "⚡ Diagramma di Sequenza (Processo passo-passo)"
        ]
    )

    diag_prompt_user = st.text_area(
        "Descrivi cosa vuoi schematizzare:",
        value="Crea una mappa concettuale completa sui rami dell'Intelligenza Artificiale (Machine Learning, Deep Learning, NLP, Computer Vision e AI Generativa)",
        height=90
    )

    if "current_mermaid_code" not in st.session_state:
        st.session_state.current_mermaid_code = """mindmap
  root((Intelligenza Artificiale))
    Machine Learning
      Supervisionato
      Non Supervisionato
      Reinforcement
    Deep Learning
      Reti Neurali
      Transformer
    Generative AI
      LLM (Groq, Gemini)
      Modelli Diffusione (Immagini)
    Vision & NLP
      Computer Vision
      Speech-to-Text"""

    col_btn1, col_btn2 = st.columns([2, 1])
    with col_btn1:
        if st.button("🚀 Genera Diagramma con AI", type="primary"):
            with st.spinner("L'AI sta sintetizzando la logica e strutturando il diagramma..."):
                type_hints = {
                    "🧠 Mappa Mentale Concettuale (Mindmap)": "Usa la sintassi 'mindmap'. La radice usa root((Nome)), i nodi figli sono indentati.",
                    "🔄 Diagramma di Flusso Decisionale (Flowchart)": "Usa la sintassi 'flowchart TD' o 'flowchart LR' con frecce --> e condizioni nei rombi {condizione}.",
                    "🏛️ Architettura Software & Database (System Design)": "Usa la sintassi 'graph TD' o 'flowchart LR' raggruppando componenti con subgraph.",
                    "📅 Cronoprogramma di Progetto (Gantt)": "Usa la sintassi 'gantt' con dateFormat YYYY-MM-DD, section e task.",
                    "⚡ Diagramma di Sequenza (Processo passo-passo)": "Usa la sintassi 'sequenceDiagram' con participant e frecce ->>."
                }
                hint = type_hints.get(diag_type, "Usa la sintassi Mermaid più appropriata.")

                mermaid_sys_prompt = f"""Sei un Senior Software Architect ed esperto visivo di Mermaid.js.
L'utente vuole schematizzare: "{diag_prompt_user}".
Tipologia richiesta: {diag_type}.
Linee guida tecniche: {hint}

Regole ferree:
1. Rispondi ESCLUSIVAMENTE con il blocco di codice Mermaid valido.
2. Inizia direttamente con la dichiarazione (es: 'mindmap', 'flowchart TD', 'sequenceDiagram', 'gantt').
3. NON inserire testo introduttivo, conclusioni o commenti.
4. Evita caratteri speciali che rompono la sintassi Mermaid nelle etichette dei nodi (non usare virgolette all'interno delle parentesi o parentesi nidificate)."""

                raw_mermaid, _, _ = call_llm([{"role": "user", "content": mermaid_sys_prompt}], preferred_engine=engine_choice, temp=0.2)
                clean_m = re.sub(r"^```mermaid\s*", "", raw_mermaid, flags=re.MULTILINE)
                clean_m = re.sub(r"^```\s*$", "", clean_m, flags=re.MULTILINE).strip()
                st.session_state.current_mermaid_code = clean_m

    # Renderizzazione Diagramma Live
    st.markdown("#### Anteprima Visiva:")
    render_mermaid(st.session_state.current_mermaid_code, height=520)

    # Editor e Download
    with st.expander("🛠️ Modifica Codice Mermaid o Esporta (.mmd)", expanded=False):
        edited_code = st.text_area("Codice Sorgente Mermaid:", value=st.session_state.current_mermaid_code, height=180)
        col_ed1, col_ed2 = st.columns(2)
        with col_ed1:
            if st.button("🔄 Applica Modifiche Live"):
                st.session_state.current_mermaid_code = edited_code
                st.rerun()
        with col_ed2:
            st.download_button(
                "📥 Scarica Codice Diagramma (.mmd)",
                data=st.session_state.current_mermaid_code,
                file_name="diagramma_mermaid.mmd",
                mime="text/plain"
            )

# ---------------------------------------------------------
# TAB 3: CODE INTERPRETER & PYTHON DATA STUDIO (POTENZIAMENTO 1)
# ---------------------------------------------------------
with tabs[2]:
    st.markdown("### 💻 Python Data Studio & Code Interpreter Live")
    st.caption("Esegui calcoli complessi, simulazioni statistiche e genera grafici interattivi eseguendo vero codice Python nel browser.")

    col_u1, col_u2 = st.columns([2, 1])
    with col_u1:
        data_file = st.file_uploader("Carica Dataset (CSV o Excel) [Opzionale]:", type=["csv", "xlsx"])
    with col_u2:
        st.markdown("<div style='padding-top: 25px;'>", unsafe_allow_html=True)
        demo_btn = st.button("🎲 Carica Dataset Demo (Vendite)")
        st.markdown("</div>", unsafe_allow_html=True)

    loaded_df = None
    if demo_btn:
        np.random.seed(42)
        mesi = ["Gen", "Feb", "Mar", "Apr", "Mag", "Giu", "Lug", "Ago", "Set", "Ott", "Nov", "Dic"]
        loaded_df = pd.DataFrame({
            "Mese": mesi,
            "Fatturato": np.random.randint(15000, 45000, size=12),
            "Spese_Marketing": np.random.randint(3000, 12000, size=12),
            "Nuovi_Clienti": np.random.randint(120, 500, size=12)
        })
        st.session_state.data_studio_df = loaded_df
    elif data_file is not None:
        if data_file.name.endswith(".csv"):
            loaded_df = pd.read_csv(data_file)
        else:
            loaded_df = pd.read_excel(data_file)
        st.session_state.data_studio_df = loaded_df
    elif "data_studio_df" in st.session_state:
        loaded_df = st.session_state.data_studio_df

    if loaded_df is not None:
        with st.expander("👁️ Anteprima Dati Caricati (Variabile 'df')", expanded=False):
            st.dataframe(loaded_df.head(10), use_container_width=True)
            st.caption(f"Righe: {loaded_df.shape[0]} | Colonne: {', '.join(loaded_df.columns)}")

    studio_mode = st.radio("Modalità di lavoro:", ["🤖 Modalità AI (Genera ed Esegui da prompt)", "📝 Modalità Script Diretto (Scrivi codice Python)"], horizontal=True)

    if studio_mode == "🤖 Modalità AI (Genera ed Esegui da prompt)":
        user_ai_task = st.text_area(
            "Cosa vuoi calcolare o visualizzare?",
            value="Analizza il fatturato e le spese di marketing: calcola la correlazione e disegna un grafico a dispersione con linea di tendenza usando matplotlib o seaborn.",
            height=90
        )
        if st.button("🚀 Esegui con AI", type="primary"):
            with st.spinner("L'AI sta scrivendo ed eseguendo il codice Python..."):
                schema_info = ""
                if loaded_df is not None:
                    schema_info = f"\nLa variabile 'df' è già definita e contiene queste colonne: {list(loaded_df.columns)}.\nPrime 3 righe:\n{loaded_df.head(3).to_string()}"

                code_gen_prompt = f"""Sei un Python Data Scientist senior ed esecutore di codice.
L'utente richiede questo task: "{user_ai_task}"
{schema_info}

Scrivi SOLO ed ESCLUSIVAMENTE il codice Python eseguibile. 
Regole:
1. Non includere spiegazioni a parole, markdown o commenti introduttivi. Solo blocco Python.
2. Puoi usare: numpy as np, pandas as pd, matplotlib.pyplot as plt, seaborn as sns.
3. Se devi mostrare grafici, usa plt.plot(), plt.scatter(), sns... e termina con plt.tight_layout(). NON usare plt.show().
4. Se devi stampare numeri o conclusioni, usa print().
5. Se 'df' non esiste nel prompt, crea tu dati fittizi realistici."""

                gen_code, _, _ = call_llm([{"role": "user", "content": code_gen_prompt}], preferred_engine=engine_choice, temp=0.2)
                
                clean_py = re.sub(r"^```python\s*", "", gen_code, flags=re.MULTILINE)
                clean_py = re.sub(r"^```\s*$", "", clean_py, flags=re.MULTILINE).strip()

                st.markdown("#### Codice Generato:")
                st.code(clean_py, language="python")

                stdout_out, stderr_out, figures, error = execute_python_code(clean_py, loaded_df)

                if error:
                    st.error(f"Errore di esecuzione:\n{error}")
                else:
                    if stdout_out:
                        st.markdown("#### Output Console:")
                        st.markdown(f"<div class='terminal-output'>{stdout_out}</div>", unsafe_allow_html=True)
                    if figures:
                        st.markdown("#### Grafici Elaborati:")
                        for fig in figures:
                            st.pyplot(fig)
                            plt.close(fig)

    else:
        default_script = """# Scrivi qui il tuo script Python
# Le librerie np, pd, plt, sns sono già importate
# Se hai caricato un file, è disponibile nella variabile 'df'

print("=== REPORT RAPIDO DATI ===")
if df is not None:
    print(df.describe())
    
    plt.figure(figsize=(9, 4.5))
    plt.plot(df.iloc[:, 0], df.iloc[:, 1], marker='o', color='#D97757', linewidth=2)
    plt.title(f"Andamento {df.columns[1]}", fontsize=13)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
else:
    print("Nessun dataset caricato. Crea o calcola i tuoi dati:")
    x = np.linspace(0, 10, 100)
    y = np.sin(x)
    plt.figure(figsize=(9, 4.5))
    plt.plot(x, y, color='#D97757')
    plt.title("Onda Sinusoidale Demo")
    plt.tight_layout()
"""
        code_input = st.text_area("Editor di Codice Python:", value=default_script, height=220)
        if st.button("▶️ Esegui Script", type="primary"):
            stdout_out, stderr_out, figures, error = execute_python_code(code_input, loaded_df)
            if error:
                st.error(f"Errore:\n{error}")
            else:
                if stdout_out:
                    st.markdown("#### Output Console:")
                    st.markdown(f"<div class='terminal-output'>{stdout_out}</div>", unsafe_allow_html=True)
                if figures:
                    st.markdown("#### Grafici Elaborati:")
                    for fig in figures:
                        st.pyplot(fig)
                        plt.close(fig)

# ---------------------------------------------------------
# TAB 4: COMPETITOR RADAR & SWOT ANALYSIS (POTENZIAMENTO 18)
# ---------------------------------------------------------
with tabs[3]:
    st.markdown("### 🎯 Competitor Radar & Analisi Strategica di Mercato")
    st.caption("Conduci un'indagine comparativa approfondita con Web Scraping in tempo reale e Matrice SWOT.")

    col_c1, col_c2, col_c3 = st.columns([2, 2, 2])
    with col_c1:
        player_a = st.text_input("Player / Azienda A (es. Notion):", value="Notion").strip()
    with col_c2:
        player_b = st.text_input("Competitor / Azienda B (es. Obsidian):", value="Obsidian").strip()
    with col_c3:
        market_focus = st.text_input("Settore / Mercato (Opzionale):", value="Software gestione note e produttività").strip()

    if st.button("🚀 Avvia Indagine Competitor Radar", type="primary"):
        if not player_a or not player_b:
            st.warning("Inserisci entrambi i nomi per eseguire l'analisi comparativa.")
        else:
            with st.status("Analisi competitiva in corso...", expanded=True) as status:
                st.write(f"🔍 Scansione Web per {player_a} e {player_b}...")
                search_queries = [
                    f"{player_a} vs {player_b} comparison features pricing",
                    f"{player_a} reviews complaints pros cons",
                    f"{player_b} reviews complaints pros cons"
                ]
                
                gathered_intel = ""
                with DDGS() as ddgs:
                    for q in search_queries:
                        try:
                            results = list(ddgs.text(q, max_results=3))
                            for r in results:
                                gathered_intel += f"\n- {r['title']}: {r['body']}"
                        except Exception:
                            pass

                st.write("🧠 Elaborazione dati con Groq 120B / Gemini (SWOT & Gap Analysis)...")
                swot_prompt = f"""Sei un consulente di strategia aziendale e posizionamento di mercato senior.
Dobbiamo effettuare un'analisi competitiva rigorosa tra due player:
- Player A: {player_a}
- Player B (Competitor): {player_b}
- Settore di riferimento: {market_focus}

Dati raccolti dal Web in tempo reale:
{gathered_intel[:8000]}

Redigi un'indagine formale e dettagliata divisa esattamente in questi punti:
1. **Sintesi del Posizionamento**: chi sono i due player, target ideale e modello di business/prezzo.
2. **Tabella Comparativa**: colonne [Dimensione, {player_a}, {player_b}] per Feature chiave, Prezzo, Facilità d'uso, Punti critici.
3. **Matrice SWOT di {player_a}**:
   - Punti di Forza (Strengths)
   - Debolezze (Weaknesses)
   - Opportunità (Opportunities)
   - Minacce (Threats)
4. **Matrice SWOT di {player_b}**:
   - Punti di Forza (Strengths)
   - Debolezze (Weaknesses)
   - Opportunità (Opportunities)
   - Minacce (Threats)
5. **Strategic Gap Analysis & Verdetto Operativo**: dove vince l'uno o l'altro e la raccomandazione strategica.

Stile asciutto, rigoroso ed estremamente professionale."""

                swot_report, thinking, eng = call_llm(
                    [{"role": "user", "content": swot_prompt}],
                    preferred_engine=engine_choice,
                    reasoning_effort=reasoning_mode
                )
                status.update(label="Analisi completata con successo!", state="complete")

            st.markdown(f"<div class='claude-card'>{swot_report}</div>", unsafe_allow_html=True)

            col_d1, col_d2 = st.columns(2)
            with col_d1:
                pdf_data = create_pdf(f"Competitor Radar: {player_a} vs {player_b}", swot_report)
                st.download_button(
                    "📥 Scarica Dossier SWOT (PDF)",
                    data=pdf_data,
                    file_name=f"SWOT_{player_a}_vs_{player_b}.pdf",
                    mime="application/pdf"
                )
            with col_d2:
                docx_data = create_docx(f"Competitor Radar: {player_a} vs {player_b}", swot_report)
                st.download_button(
                    "📥 Scarica Dossier SWOT (Word DOCX)",
                    data=docx_data,
                    file_name=f"SWOT_{player_a}_vs_{player_b}.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                )

# ---------------------------------------------------------
# TAB 5: MERCATI LIVE & DATI FINANZIARI
# ---------------------------------------------------------
with tabs[4]:
    st.markdown("### 📈 Live Financial Canvas & Analisi Quantitativa")
    col_t1, col_t2, col_t3 = st.columns([2, 1, 1])
    with col_t1:
        ticker = st.text_input("Simbolo Ticker (es. NVDA, AAPL, BTC-USD):", value="NVDA").upper().strip()
    with col_t2:
        period = st.selectbox("Periodo:", ["1mo", "3mo", "6mo", "1y", "2y", "5y"], index=2)
    with col_t3:
        interval = st.selectbox("Intervallo Candele:", ["1d", "1wk", "1h"], index=0)

    if st.button("📊 Analizza Asset Finanziario", type="primary"):
        with st.spinner("Scaricamento dati in corso..."):
            try:
                stock = yf.Ticker(ticker)
                df = stock.history(period=period, interval=interval)
                if df.empty:
                    st.error("Nessun dato per il ticker specificato.")
                else:
                    df['SMA20'] = df['Close'].rolling(window=20).mean()
                    df['SMA50'] = df['Close'].rolling(window=50).mean()
                    last_price = df['Close'].iloc[-1]
                    prev_price = df['Close'].iloc[-2]
                    delta = last_price - prev_price
                    delta_pct = (delta / prev_price) * 100

                    col_m1, col_m2, col_m3 = st.columns(3)
                    col_m1.metric("Ultimo Prezzo", f"${last_price:.2f}", f"{delta:+.2f} ({delta_pct:+.2f}%)")
                    col_m2.metric("Massimo nel Periodo", f"${df['High'].max():.2f}")
                    col_m3.metric("Minimo nel Periodo", f"${df['Low'].min():.2f}")

                    fig = go.Figure()
                    fig.add_trace(go.Candlestick(
                        x=df.index, open=df['Open'], high=df['High'], low=df['Low'], close=df['Close'],
                        name="Prezzo", increasing_line_color='#26A69A', decreasing_line_color='#EF5350'
                    ))
                    fig.add_trace(go.Scatter(x=df.index, y=df['SMA20'], line=dict(color='#D97757', width=1.5), name='SMA 20'))
                    fig.add_trace(go.Scatter(x=df.index, y=df['SMA50'], line=dict(color='#4A90E2', width=1.5), name='SMA 50'))
                    fig.update_layout(
                        template='plotly_dark',
                        plot_bgcolor='#141413',
                        paper_bgcolor='#141413',
                        margin=dict(l=20, r=20, t=30, b=20),
                        height=500,
                        xaxis_rangeslider_visible=False
                    )
                    st.plotly_chart(fig, use_container_width=True)

                    data_summary = f"Ticker: {ticker}\nPrezzo: {last_price:.2f}\nVariazione: {delta_pct:.2f}%\nSMA20: {df['SMA20'].iloc[-1]:.2f}\nSMA50: {df['SMA50'].iloc[-1]:.2f}"
                    llm_report_prompt = f"Analizza questi dati finanziari e fornisci un report tecnico di trend e momentum:\n{data_summary}"
                    with st.spinner("Generazione Report AI..."):
                        rep_text, _, used_eng = call_llm([{"role": "user", "content": llm_report_prompt}], preferred_engine=engine_choice)
                        st.markdown(f"<div class='claude-card'><h4>Analisi Tecnica - {ticker}</h4>{rep_text}</div>", unsafe_allow_html=True)
            except Exception as e:
                st.error(f"Errore dati di mercato: {e}")

# ---------------------------------------------------------
# TAB 6: ANALISI FILE & REPORT
# ---------------------------------------------------------
with tabs[5]:
    st.markdown("### 📄 Analisi File & Document Generator")
    uploaded_file = st.file_uploader("Carica PDF, Word (.docx), Excel/CSV o Immagine", type=["pdf", "docx", "csv", "xlsx", "png", "jpg", "jpeg"])
    
    if uploaded_file is not None:
        extracted_text = ""
        is_image = False
        fname = uploaded_file.name

        if fname.endswith(".pdf"):
            reader = PdfReader(uploaded_file)
            extracted_text = "\n".join([page.extract_text() or "" for page in reader.pages])
        elif fname.endswith(".docx"):
            doc = Document(uploaded_file)
            extracted_text = "\n".join([p.text for p in doc.paragraphs])
        elif fname.endswith(".csv"):
            df = pd.read_csv(uploaded_file)
            extracted_text = f"Dataset CSV (prime 40 righe):\n{df.head(40).to_string()}"
        elif fname.endswith(".xlsx"):
            df = pd.read_excel(uploaded_file)
            extracted_text = f"Dataset Excel (prime 40 righe):\n{df.head(40).to_string()}"
        elif any(fname.endswith(ext) for ext in [".png", ".jpg", ".jpeg"]):
            is_image = True
            st.image(uploaded_file, caption="Immagine caricata", use_container_width=True)

        user_query_file = st.text_area("Cosa vuoi che l'AI faccia con questo file?", value="Fai un'analisi approfondita, sintetizza i punti chiave ed evidenzia conclusioni o criticità.")

        if st.button("🚀 Elabora Documento", type="primary"):
            with st.spinner("Analisi in corso..."):
                if is_image:
                    img_bytes = uploaded_file.getvalue()
                    gemini_contents = [{
                        "role": "user",
                        "parts": [
                            {"text": user_query_file},
                            {"inline_data": {"mime_type": uploaded_file.type, "data": io.BytesIO(img_bytes).read().decode('latin1', errors='ignore')}}
                        ]
                    }]
                    try:
                        rep_res = call_gemini(gemini_contents, gemini_list[0])
                    except Exception as e:
                        rep_res = f"Errore Vision: {e}"
                else:
                    file_prompt = f"DOCUMENTO:\n{extracted_text[:12000]}\n\nISTRUZIONI: {user_query_file}"
                    rep_res, _, _ = call_llm([{"role": "user", "content": file_prompt}], preferred_engine=engine_choice)

                st.markdown(f"<div class='claude-card'><h4>Esito Analisi</h4>{rep_res}</div>", unsafe_allow_html=True)
                
                col_d1, col_d2 = st.columns(2)
                with col_d1:
                    pdf_data = create_pdf(f"Report: {fname}", rep_res)
                    st.download_button("📥 Scarica Report PDF", data=pdf_data, file_name=f"Report_{fname}.pdf", mime="application/pdf")
                with col_d2:
                    docx_data = create_docx(f"Report: {fname}", rep_res)
                    st.download_button("📥 Scarica Report DOCX", data=docx_data, file_name=f"Report_{fname}.docx", mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

# ---------------------------------------------------------
# TAB 7: VIDEO INTELLIGENCE
# ---------------------------------------------------------
with tabs[6]:
    st.markdown("### 🎥 YouTube Intelligence & Trascrizione")
    yt_url = st.text_input("Incolla link YouTube:")

    if st.button("🔍 Analizza Video", type="primary"):
        if not yt_url:
            st.warning("Inserisci prima un link YouTube.")
        else:
            video_id = None
            if "v=" in yt_url:
                video_id = yt_url.split("v=")[1].split("&")[0]
            elif "youtu.be/" in yt_url:
                video_id = yt_url.split("youtu.be/")[1].split("?")[0]

            if not video_id:
                st.error("Formato URL non valido.")
            else:
                with st.spinner("Scaricamento trascrizione..."):
                    try:
                        transcripts = YouTubeTranscriptApi.get_transcript(video_id, languages=['it', 'en'])
                        full_txt = " ".join([t['text'] for t in transcripts])
                        st.success(f"Trascrizione estratta: {len(full_txt.split())} parole.")

                        yt_prompt = f"Analizza questa trascrizione di un video ed estrai: 1) Sintesi esecutiva, 2) Punti chiave e capitoli, 3) Conclusioni pratiche:\n\n{full_txt[:12000]}"
                        rep_yt, _, _ = call_llm([{"role": "user", "content": yt_prompt}], preferred_engine=engine_choice)
                        st.markdown(f"<div class='claude-card'>{rep_yt}</div>", unsafe_allow_html=True)
                    except Exception as e:
                        st.error(f"Impossibile scaricare i sottotitoli: {e}")

# ---------------------------------------------------------
# TAB 8: WEB SEARCH & DOSSIER
# ---------------------------------------------------------
with tabs[7]:
    st.markdown("### 🌐 Web Search & Dossier Sintetico")
    search_query = st.text_input("Cosa vuoi cercare sul Web?", value="Ultime novità intelligenza artificiale 2025")
    
    if st.button("🌍 Avvia Ricerca Web", type="primary"):
        with st.spinner("Scansione fonti Web..."):
            try:
                with DDGS() as ddgs:
                    results = list(ddgs.text(search_query, max_results=5))
                if not results:
                    st.warning("Nessun risultato trovato.")
                else:
                    full_sources_text = ""
                    for r in results:
                        st.markdown(f"**[{r['title']}]({r['href']})**\n{r['body']}")
                        full_sources_text += f"\n\nTITOLO: {r['title']}\nFONTE: {r['href']}\nTESTO: {r['body']}"

                    dossier_prompt = f"Elabora un dossier sintetico e professionale su questi risultati di ricerca Web:\n{full_sources_text}"
                    rep_dossier, _, _ = call_llm([{"role": "user", "content": dossier_prompt}], preferred_engine=engine_choice)
                    st.markdown(f"<div class='claude-card'><h4>Dossier di Ricerca</h4>{rep_dossier}</div>", unsafe_allow_html=True)
            except Exception as e:
                st.error(f"Errore ricerca: {e}")

# ---------------------------------------------------------
# TAB 9: TEAM MULTI-AGENTE
# ---------------------------------------------------------
with tabs[8]:
    st.markdown("### 👥 Team Collaborativo Multi-Agente")
    mission = st.text_area("Missione del Team AI:", value="Crea una strategia operativa per investire nella transizione energetica per i prossimi 3 anni.")

    if st.button("🚀 Avvia Missione del Team", type="primary"):
        with st.status("Team Multi-Agente al lavoro...") as status:
            status.update(label="Agente 1: Raccolta Dati & Reporter (Gemini)...")
            rep_p = f"Sei il Reporter. Raccogli e sintetizza dati essenziali su: '{mission}'."
            reporter_out, _, _ = call_llm([{"role": "user", "content": rep_p}], preferred_engine="Google Gemini")
            st.markdown(f"<div class='claude-card'><strong>Agente 1 (Reporter):</strong>\n{reporter_out}</div>", unsafe_allow_html=True)

            status.update(label="Agente 2: Analisi Critica (Groq 120B Reasoning)...")
            ana_p = f"Sei l'Analista Senior con Groq 120B. Fai un'analisi logica di rischi e vantaggi su:\n\n{reporter_out}"
            analyst_out, _, _ = call_llm([{"role": "user", "content": ana_p}], preferred_engine="Groq (gpt-oss-120b)", reasoning_effort="high")
            st.markdown(f"<div class='claude-card'><strong>Agente 2 (Analista):</strong>\n{analyst_out}</div>", unsafe_allow_html=True)

            status.update(label="Agente 3: Sintesi Esecutiva...")
            rev_p = f"Sei il Revisore. Sintetizza il piano in 5 punti chiari ed eseguibili:\n\n{analyst_out}"
            final_out, _, _ = call_llm([{"role": "user", "content": rev_p}], preferred_engine="Auto")
            st.markdown(f"<div class='claude-card'><strong>Agente 3 (Piano Esecutivo):</strong>\n{final_out}</div>", unsafe_allow_html=True)

            status.update(label="Missione completata!", state="complete")
