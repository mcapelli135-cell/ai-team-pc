import os
import re
import json
import requests
import feedparser
import pandas as pd
from datetime import datetime, timedelta
import dateparser
import streamlit as st
from groq import Groq
from bs4 import BeautifulSoup
from duckduckgo_search import DDGS
from pypdf import PdfReader
from docx import Document
from fpdf import FPDF
import io
import plotly.graph_objects as go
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

    h1, h2, h3 {
        font-family: 'Newsreader', Georgia, serif;
        color: #FBFBFA !important;
        font-weight: 500;
        letter-spacing: -0.02em;
    }

    p, span, label, div {
        color: #ECEBE8;
    }

    .claude-card {
        background: #1F1E1B;
        border: 1px solid #2E2D29;
        border-radius: 12px;
        padding: 20px;
        margin-bottom: 16px;
        color: #ECEBE8;
    }

    .claude-accent {
        color: #D97757;
        font-weight: 600;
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
        "max_completion_tokens": 2048,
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

    return f"Errore nella generazione: tutti i motori AI hanno fallito. Dettaglio: {last_err}", "", "Fallito"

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
    """Usa l'AI per rilevare se l'utente vuole un promemoria e ne estrae orario e messaggio."""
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
# SIDEBAR: STATO, TEST TELEGRAM E IMPOSTAZIONI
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
    st.markdown("#### 🔔 Test Telegram & Promemoria")
    
    # Test diretto istantaneo Telegram
    if st.button("🧪 Invia Test Telegram Ora", type="primary"):
        with st.spinner("Invio messaggio di test in corso..."):
            now_test = (datetime.now() - timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:00")
            res = api_call("create", {"due_at": now_test, "message": "TEST ISTANTANEO TELEGRAM: Funziona perfettamente!"})
            if res.get("status") in ["ok", "created"]:
                st.success("Riga inserita nel foglio con successo! Attendi 60 secondi che lo script la invii a Telegram Desktop.")
            else:
                st.error(f"Errore di connessione: {res.get('message', 'Controllare URL')}")

    # Lista Promemoria Attivi
    with st.expander("Promemoria Attivi nel Foglio"):
        if st.button("🔄 Ricarica Promemoria"):
            pass
        rem_res = api_call("list")
        if rem_res.get("status") == "ok" and rem_res.get("reminders"):
            for rem in rem_res["reminders"]:
                col_r1, col_r2 = st.columns([3, 1])
                with col_r1:
                    st.markdown(f"**{rem['due_at']}**\n{rem['message']}")
                with col_r2:
                    if st.button("❌", key=f"del_rem_{rem['id']}"):
                        api_call("delete", {"id": rem['id']})
                        st.rerun()
        else:
            st.caption("Nessun promemoria in attesa.")

    # Memoria a Lungo Termine
    st.markdown("---")
    st.markdown("#### 🧠 Memoria AI")
    with st.expander("Note Permanenti Salvate"):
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
            st.caption("Nessuna nota permanente presente.")

# ---------------------------------------------------------
# TABS PRINCIPALI WORKSTATION
# ---------------------------------------------------------
tabs = st.tabs([
    "💬 Chat Assistente",
    "📈 Mercati Live",
    "📄 Analisi File & Report",
    "🎥 Video Intelligence",
    "🌐 Web Search & Dossier",
    "👥 Team Multi-Agente"
])

# ---------------------------------------------------------
# TAB 1: CHAT CON RILEVATORE PROMEMORIA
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

    if user_prompt := st.chat_input("Scrivi qui... (es. 'Ricordami tra 5 minuti di spegnere il forno')"):
        st.session_state.messages.append({"role": "user", "content": user_prompt})
        with st.chat_message("user"):
            st.markdown(user_prompt)

        # 1. Controllo Promemoria Automatico
        with st.spinner("Controllo promemoria..."):
            is_rem, due_at, msg_text, api_res = extract_and_schedule_reminder(user_prompt)

        if is_rem and api_res and api_res.get("status") in ["ok", "created"]:
            reply_text = f"✅ **Promemoria registrato sul tuo foglio Google con successo!**\n\n- ⏰ **Scadenza:** `{due_at}`\n- 📝 **Messaggio:** *{msg_text}*\n\nRiceverai una notifica su **Telegram Desktop** non appena scatterà l'orario."
            with st.chat_message("assistant"):
                st.markdown(reply_text)
            st.session_state.messages.append({"role": "assistant", "content": reply_text, "engine": "Sistema Promemoria"})
        else:
            # Recupero contesto di memoria a lungo termine
            long_term_ctx = ""
            mem_data = api_call("get_memories")
            if mem_data.get("status") == "ok" and mem_data.get("memories"):
                m_list = [f"- {m['content']}" for m in mem_data["memories"][-6:]]
                long_term_ctx = "\n\nMEMORIA PERMANENTE UTENTE:\n" + "\n".join(m_list)

            history = [{"role": "system", "content": "Sei un assistente personale di alto livello per PC. Fornisci risposte analitiche, precise e professionali." + long_term_ctx}]
            for m in st.session_state.messages[-10:]:
                history.append({"role": m["role"], "content": m["content"]})

            with st.chat_message("assistant"):
                with st.spinner("Elaborazione in corso..."):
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
# TAB 2: MERCATI LIVE & DATI FINANZIARI
# ---------------------------------------------------------
with tabs[1]:
    st.markdown("### 📈 Live Financial Canvas & Analisi Quantitativa")
    col_t1, col_t2, col_t3 = st.columns([2, 1, 1])
    with col_t1:
        ticker = st.text_input("Simbolo Ticker (es. AAPL, NVDA, TSLA, BTC-USD, EURUSD=X):", value="NVDA").upper().strip()
    with col_t2:
        period = st.selectbox("Periodo Storico:", ["1mo", "3mo", "6mo", "1y", "2y", "5y"], index=2)
    with col_t3:
        interval = st.selectbox("Intervallo Candele:", ["1d", "1wk", "1h"], index=0)

    if st.button("📊 Analizza Asset Finanziario", type="primary"):
        with st.spinner("Scaricamento dati di borsa in corso..."):
            try:
                stock = yf.Ticker(ticker)
                df = stock.history(period=period, interval=interval)
                if df.empty:
                    st.error("Nessun dato trovato per il simbolo indicato.")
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

                    data_summary = f"Ticker: {ticker}\nPrezzo Recente: {last_price:.2f}\nVariazione: {delta_pct:.2f}%\nSMA20: {df['SMA20'].iloc[-1]:.2f}\nSMA50: {df['SMA50'].iloc[-1]:.2f}\nMax: {df['High'].max():.2f}\nMin: {df['Low'].min():.2f}"
                    llm_report_prompt = f"Analizza questi dati quantitativi e fornisci un'analisi tecnica di supporto, resistenza, trend e momentum:\n{data_summary}"
                    with st.spinner("Generazione Report Tecnico AI..."):
                        rep_text, _, used_eng = call_llm([{"role": "user", "content": llm_report_prompt}], preferred_engine=engine_choice)
                        st.markdown(f"<div class='claude-card'><h4>Analisi Tecnica - {ticker}</h4>{rep_text}</div>", unsafe_allow_html=True)
            except Exception as e:
                st.error(f"Errore durante l'elaborazione dei dati di mercato: {e}")

# ---------------------------------------------------------
# TAB 3: ANALISI FILE & REPORT MAKER
# ---------------------------------------------------------
with tabs[2]:
    st.markdown("### 📄 File Reader & Generatore di Documenti")
    uploaded_file = st.file_uploader("Trascina o carica PDF, Word (.docx), Excel/CSV o Immagini", type=["pdf", "docx", "csv", "xlsx", "png", "jpg", "jpeg"])
    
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

        user_query_file = st.text_area("Cosa vuoi che l'AI faccia con questo documento?", value="Fai un'analisi approfondita, sintetizza i punti chiave ed evidenzia conclusioni o criticità.")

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
                        rep_res = f"Errore analisi Vision: {e}"
                else:
                    file_prompt = f"DOCUMENTO:\n{extracted_text[:12000]}\n\nISTRUZIONI: {user_query_file}"
                    rep_res, _, _ = call_llm([{"role": "user", "content": file_prompt}], preferred_engine=engine_choice)

                st.markdown(f"<div class='claude-card'><h4>Esito Analisi</h4>{rep_res}</div>", unsafe_allow_html=True)
                
                # Download Report
                col_d1, col_d2 = st.columns(2)
                with col_d1:
                    pdf_data = create_pdf(f"Report: {fname}", rep_res)
                    st.download_button("📥 Scarica Report PDF", data=pdf_data, file_name=f"Report_{fname}.pdf", mime="application/pdf")
                with col_d2:
                    docx_data = create_docx(f"Report: {fname}", rep_res)
                    st.download_button("📥 Scarica Report DOCX", data=docx_data, file_name=f"Report_{fname}.docx", mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

# ---------------------------------------------------------
# TAB 4: VIDEO INTELLIGENCE (YOUTUBE)
# ---------------------------------------------------------
with tabs[3]:
    st.markdown("### 🎥 YouTube Intelligence & Mappatura Contenuti")
    yt_url = st.text_input("Incolla link YouTube (es. https://www.youtube.com/watch?v=...):")

    if st.button("🔍 Estrai e Analizza Video", type="primary"):
        if not yt_url:
            st.warning("Inserisci prima un URL di YouTube.")
        else:
            video_id = None
            if "v=" in yt_url:
                video_id = yt_url.split("v=")[1].split("&")[0]
            elif "youtu.be/" in yt_url:
                video_id = yt_url.split("youtu.be/")[1].split("?")[0]

            if not video_id:
                st.error("Formato URL non valido.")
            else:
                with st.spinner("Scaricamento trascrizione ufficiale..."):
                    try:
                        transcripts = YouTubeTranscriptApi.get_transcript(video_id, languages=['it', 'en'])
                        full_txt = " ".join([t['text'] for t in transcripts])
                        st.success(f"Trascrizione estratta con successo! Lunghezza: {len(full_txt.split())} parole.")

                        yt_prompt = f"Analizza questa trascrizione di un video YouTube ed estrai: 1) Sintesi esecutiva, 2) Capitoli con timestamp e argomenti chiave, 3) Punti essenziali e conclusioni:\n\n{full_txt[:12000]}"
                        rep_yt, _, _ = call_llm([{"role": "user", "content": yt_prompt}], preferred_engine=engine_choice)
                        st.markdown(f"<div class='claude-card'>{rep_yt}</div>", unsafe_allow_html=True)
                    except Exception as e:
                        st.error(f"Impossibile scaricare i sottotitoli per questo video (potrebbero essere disattivati): {e}")

# ---------------------------------------------------------
# TAB 5: WEB SEARCH & DOSSIER
# ---------------------------------------------------------
with tabs[4]:
    st.markdown("### 🌐 Web Search & Sintesi Articoli Completi")
    search_query = st.text_input("Cosa vuoi cercare sul Web?", value="Ultime novità intelligenza artificiale 2025")
    
    if st.button("🌍 Avvia Ricerca Web", type="primary"):
        with st.spinner("Scansione fonti Web in corso..."):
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
                st.error(f"Errore durante la ricerca: {e}")

# ---------------------------------------------------------
# TAB 6: TEAM MULTI-AGENTE
# ---------------------------------------------------------
with tabs[5]:
    st.markdown("### 👥 Team Collaborativo Multi-Agente")
    mission = st.text_area("Assegna una missione al Team AI:", value="Crea una strategia operativa per investire nella transizione energetica per i prossimi 3 anni.")

    if st.button("🚀 Avvia Missione del Team", type="primary"):
        with st.status("Team Multi-Agente al lavoro...") as status:
            # Agente 1: Gemini Reporter
            status.update(label="Agente 1: Raccolta Dati & Reporter (Gemini)...")
            rep_p = f"Sei l'Agente Reporter. Raccogli e sintetizza tutti i dati essenziali, fatti storici e variabili sulla missione: '{mission}'."
            reporter_out, _, _ = call_llm([{"role": "user", "content": rep_p}], preferred_engine="Google Gemini")
            st.markdown(f"<div class='claude-card'><strong>Agente 1 (Reporter):</strong>\n{reporter_out}</div>", unsafe_allow_html=True)

            # Agente 2: Groq 120B Analyst
            status.update(label="Agente 2: Analisi Critica & Strategia (Groq 120B Reasoning)...")
            ana_p = f"Sei l'Agente Analista Senior con Groq 120B. Prendi il report del Reporter e fai una rigorosa analisi logica di rischi, vantaggi e piano operativo:\n\n{reporter_out}"
            analyst_out, _, _ = call_llm([{"role": "user", "content": ana_p}], preferred_engine="Groq (gpt-oss-120b)", reasoning_effort="high")
            st.markdown(f"<div class='claude-card'><strong>Agente 2 (Analista):</strong>\n{analyst_out}</div>", unsafe_allow_html=True)

            # Agente 3: Reviewer
            status.update(label="Agente 3: Revisione Finale & Sintesi Esecutiva...")
            rev_p = f"Sei l'Agente Revisore. Rivedi l'intero lavoro ed estrai un Piano Esecutivo in 5 punti chiari:\n\n{analyst_out}"
            final_out, _, _ = call_llm([{"role": "user", "content": rev_p}], preferred_engine="Auto")
            st.markdown(f"<div class='claude-card'><strong>Agente 3 (Piano Esecutivo Finale):</strong>\n{final_out}</div>", unsafe_allow_html=True)

            status.update(label="Missione completata con successo!", state="complete")
