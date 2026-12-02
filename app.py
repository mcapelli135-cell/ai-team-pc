import os
import re
import io
import json
import base64
import requests
import datetime
import dateparser
import feedparser
import bs4
import pandas as pd
import plotly.graph_objects as go
import yfinance as yf
from pypdf import PdfReader
import docx
from fpdf import FPDF
from PIL import Image
from youtube_transcript_api import YouTubeTranscriptApi
import streamlit as st
from groq import Groq
from duckduckgo_search import DDGS

# ==========================================================
# CONFIGURAZIONE PAGINA
# ==========================================================
st.set_page_config(
    page_title="AI Workspace PC - Complete Suite",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================================
# GESTIONE CHIAVI E SECRETS
# ==========================================================
GROQ_KEYS_RAW = st.secrets.get("GROQ_API_KEYS", "")
GEMINI_KEYS_RAW = st.secrets.get("GEMINI_API_KEYS", "")
GROQ_KEY_LIST = [k.strip() for k in GROQ_KEYS_RAW.split(",") if k.strip()]
GEMINI_KEY_LIST = [k.strip() for k in GEMINI_KEYS_RAW.split(",") if k.strip()]

APP_PASSWORD = st.secrets.get("APP_PASSWORD", "")
REMINDER_BACKEND_URL = st.secrets.get("REMINDER_URL", "")
REMINDER_BACKEND_TOKEN = st.secrets.get("REMINDER_TOKEN", "")

GROQ_DEFAULT_MODEL = st.secrets.get("GROQ_MODEL", "openai/gpt-oss-120b")
GEMINI_DEFAULT_MODEL = st.secrets.get("GEMINI_MODEL", "gemini-2.5-flash")

if APP_PASSWORD:
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if not st.session_state.authenticated:
        st.title("🔒 Accesso Riservato AI Workspace PC")
        pwd_input = st.text_input("Inserisci la password:", type="password")
        if st.button("Accedi"):
            if pwd_input == APP_PASSWORD:
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("Password errata!")
        st.stop()

# ==========================================================
# GESTIONE MEMORIA & PROMEMORIA (GAS)
# ==========================================================
def call_gas_backend(action: str, payload_extra: dict = None):
    if not REMINDER_BACKEND_URL or not REMINDER_BACKEND_TOKEN:
        return {"ok": False, "error": "Credenziali Google Apps Script non configurate nei secrets."}
    payload = {"action": action, "token": REMINDER_BACKEND_TOKEN}
    if payload_extra:
        payload.update(payload_extra)
    try:
        resp = requests.post(REMINDER_BACKEND_URL, json=payload, timeout=15)
        return resp.json()
    except Exception as e:
        return {"ok": False, "error": str(e)}

def fetch_long_term_memories():
    res = call_gas_backend("get_memories")
    return res.get("memories", []) if res.get("ok") else []

def save_long_term_memory(note: str):
    return call_gas_backend("save_memory", {"note": note})

def delete_long_term_memory(mem_id: str):
    return call_gas_backend("delete_memory", {"id": mem_id})

if "memories" not in st.session_state:
    st.session_state.memories = fetch_long_term_memories()

def refresh_memories():
    st.session_state.memories = fetch_long_term_memories()

def build_memory_system_context():
    mems = st.session_state.memories
    if not mems:
        return ""
    bullet_list = "\n".join([f"- [{m.get('date', '')}] {m.get('note', '')}" for m in mems])
    return (
        "\n\n==================================================\n"
        "MEMORIA PERMANENTE UTENTE (GOOGLE DRIVE):\n"
        f"{bullet_list}\n"
        "Usa queste informazioni per personalizzare le risposte tenendo conto del contesto passato.\n"
        "==================================================\n"
    )

def fetch_active_reminders():
    res = call_gas_backend("list")
    return res.get("reminders", []) if res.get("ok") else []

def schedule_reminder(due_dt: datetime.datetime, text: str):
    return call_gas_backend("create", {
        "due_at": due_dt.strftime("%Y-%m-%d %H:%M:00"),
        "message": text
    })

def delete_reminder(rem_id: str):
    return call_gas_backend("delete", {"id": rem_id})

def parse_reminder_nlp(text: str):
    now = datetime.datetime.now()
    clean_text = text.strip()
    match = re.search(r"ricordami\s+(?:di\s+)?(.+?)\s+(tra\s+\d+\s+\w+|domani.*|oggi.*|alle\s+\d+[:.]\d+.*|il\s+\d+.*)", clean_text, re.IGNORECASE)
    if match:
        msg_part = match.group(1).strip()
        time_part = match.group(2).strip()
    else:
        parts = re.split(r"\b(tra|domani|oggi|alle|il)\b", clean_text, maxsplit=1, flags=re.IGNORECASE)
        if len(parts) >= 3:
            msg_part = parts[0].replace("ricordami", "").replace("promemoria", "").strip()
            time_part = parts[1] + parts[2]
        else:
            return None, None

    dt = dateparser.parse(time_part, languages=['it'], settings={'PREFER_DATES_FROM': 'future', 'RELATIVE_BASE': now})
    if dt and dt <= now:
        dt = dt + datetime.timedelta(days=1)
    return dt, msg_part if msg_part else clean_text

# ==========================================================
# REPORT EXPORTER (PDF & WORD)
# ==========================================================
def create_pdf_report(title: str, text_content: str) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", style="B", size=18)
    pdf.cell(0, 12, "AI Workspace - Executive Report", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.set_font("Helvetica", style="B", size=13)
    pdf.set_text_color(40, 40, 120)
    pdf.multi_cell(0, 8, f"Oggetto: {title}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", style="I", size=9)
    pdf.set_text_color(100, 100, 100)
    now_str = datetime.datetime.now().strftime("%d/%m/%Y ore %H:%M")
    pdf.cell(0, 6, f"Data: {now_str} | AI Workspace PC", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)
    pdf.set_draw_color(200, 200, 200)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(6)
    pdf.set_font("Helvetica", size=10)
    pdf.set_text_color(20, 20, 20)
    clean_body = text_content.replace("’", "'").replace("“", '"').replace("”", '"').replace("–", "-")
    clean_body = re.sub(r"[^\x00-\xFF]", " ", clean_body)
    pdf.multi_cell(0, 6, clean_body)
    return bytes(pdf.output())

def create_docx_report(title: str, text_content: str) -> io.BytesIO:
    doc = docx.Document()
    doc.add_heading("AI Workspace - Executive Report", level=0)
    doc.add_paragraph(f"Oggetto: {title}", style="Intense Quote")
    now_str = datetime.datetime.now().strftime("%d/%m/%Y alle ore %H:%M")
    p_meta = doc.add_paragraph(f"Generato il: {now_str} tramite AI Workspace PC")
    p_meta.runs[0].font.italic = True
    doc.add_heading("Contenuto Analitico", level=1)
    for p in text_content.split("\n\n"):
        if p.strip():
            doc.add_paragraph(p.strip())
    bio = io.BytesIO()
    doc.save(bio)
    bio.seek(0)
    return bio

def render_export_buttons(title: str, content: str, unique_key: str):
    if not content.strip():
        return
    st.markdown("##### 📥 Esporta questo Report sul PC")
    col_pdf, col_docx = st.columns(2)
    try:
        pdf_bytes = create_pdf_report(title, content)
        col_pdf.download_button(
            label="📄 Scarica Report in PDF",
            data=pdf_bytes,
            file_name=f"Report_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
            mime="application/pdf",
            key=f"pdf_{unique_key}",
            use_container_width=True
        )
    except Exception as e:
        col_pdf.caption(f"PDF non disponibile: {e}")
        
    try:
        docx_bytes = create_docx_report(title, content)
        col_docx.download_button(
            label="📝 Scarica Documento Word (.docx)",
            data=docx_bytes.getvalue(),
            file_name=f"Report_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            key=f"docx_{unique_key}",
            use_container_width=True
        )
    except Exception as e:
        col_docx.caption(f"Word non disponibile: {e}")

# ==========================================================
# CHIAMATE AI (MOTORI SELEZIONABILI: GROQ, GEMINI, IBRIDO)
# ==========================================================
def call_groq_api(messages, reasoning_effort="medium", temperature=1.0, max_tokens=2048):
    for key in GROQ_KEY_LIST:
        try:
            client = Groq(api_key=key)
            kwargs = {
                "model": GROQ_DEFAULT_MODEL,
                "messages": messages,
                "temperature": temperature,
                "max_completion_tokens": max_tokens,
                "top_p": 1.0,
            }
            if "gpt-oss" in GROQ_DEFAULT_MODEL.lower():
                kwargs["reasoning_effort"] = reasoning_effort

            chat_completion = client.chat.completions.create(**kwargs)
            choice = chat_completion.choices[0]
            reasoning = getattr(getattr(choice, "message", None), "reasoning", "")
            content = choice.message.content or ""
            return {"content": content, "reasoning": reasoning, "engine": f"Groq ({GROQ_DEFAULT_MODEL})"}
        except Exception:
            continue
    return None

def call_gemini_api(prompt_text, system_instruction=""):
    for key in GEMINI_KEY_LIST:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_DEFAULT_MODEL}:generateContent?key={key}"
            payload = {
                "contents": [{"parts": [{"text": prompt_text}]}],
                "generationConfig": {"temperature": 0.7, "maxOutputTokens": 2048}
            }
            if system_instruction:
                payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}
            resp = requests.post(url, json=payload, timeout=20)
            if resp.status_code == 200:
                data = resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return {"content": text, "reasoning": "", "engine": f"Google Gemini ({GEMINI_DEFAULT_MODEL})"}
        except Exception:
            continue
    return None

def call_gemini_vision(b64_image, mime_type, prompt_text):
    for key in GEMINI_KEY_LIST:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_DEFAULT_MODEL}:generateContent?key={key}"
            payload = {
                "contents": [{
                    "parts": [
                        {"text": prompt_text},
                        {"inlineData": {"mimeType": mime_type, "data": b64_image}}
                    ]
                }]
            }
            resp = requests.post(url, json=payload, timeout=25)
            if resp.status_code == 200:
                return resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        except Exception:
            continue
    return "⚠️ Errore nell'analisi visiva con Gemini."

def execute_ai_query(system_instruction, user_prompt, reasoning_effort="medium", engine_pref="Ibrido (Groq con fallback Gemini)"):
    full_system_instruction = system_instruction + build_memory_system_context()
    
    # 1. Se l'utente ha scelto esplicitamente Gemini
    if "Gemini" in engine_pref and "Ibrido" not in engine_pref:
        res_gemini = call_gemini_api(user_prompt, full_system_instruction)
        if res_gemini and res_gemini["content"].strip():
            return res_gemini
        return {"content": "⚠️ Errore: Gemini non raggiungibile.", "reasoning": "", "engine": "None"}

    # 2. Se l'utente ha scelto solo Groq
    if "Groq" in engine_pref and "Ibrido" not in engine_pref:
        messages = [{"role": "system", "content": full_system_instruction}, {"role": "user", "content": user_prompt}]
        res_groq = call_groq_api(messages, reasoning_effort=reasoning_effort)
        if res_groq and res_groq["content"].strip():
            return res_groq
        return {"content": "⚠️ Errore: Groq non raggiungibile.", "reasoning": "", "engine": "None"}

    # 3. Modalità Ibrida (Default: Prova Groq, poi Fallback su Gemini)
    messages = [{"role": "system", "content": full_system_instruction}, {"role": "user", "content": user_prompt}]
    res = call_groq_api(messages, reasoning_effort=reasoning_effort)
    if res and res["content"].strip():
        return res
    res_gemini = call_gemini_api(user_prompt, full_system_instruction)
    if res_gemini and res_gemini["content"].strip():
        return res_gemini
    return {"content": "⚠️ Tutte le chiavi API Groq e Gemini sono esaurite.", "reasoning": "", "engine": "None"}

# ==========================================================
# PARSER PER FILE E YOUTUBE
# ==========================================================
def parse_uploaded_file(uploaded_file):
    fname = uploaded_file.name.lower()
    if fname.endswith(".pdf"):
        reader = PdfReader(uploaded_file)
        full_text = [f"--- Pagina {idx+1} ---\n{p.extract_text()}" for idx, p in enumerate(reader.pages) if p.extract_text()]
        return {"type": "text", "text": "\n\n".join(full_text), "info": f"PDF con {len(reader.pages)} pagine"}
    elif fname.endswith(".docx"):
        doc = docx.Document(uploaded_file)
        full_text = [p.text for p in doc.paragraphs if p.text.strip()]
        return {"type": "text", "text": "\n\n".join(full_text), "info": f"Documento Word con {len(full_text)} paragrafi"}
    elif fname.endswith((".xlsx", ".xls", ".csv")):
        df = pd.read_csv(uploaded_file) if fname.endswith(".csv") else pd.read_excel(uploaded_file)
        buffer = io.StringIO()
        df.info(buf=buffer)
        summary = f"STRUTTURA DATI ({df.shape[0]}x{df.shape[1]}):\n{buffer.getvalue()}\nSTATISTICHE:\n{df.describe(include='all').to_string()}\nCAMPIONE:\n{df.head(40).to_csv(index=False)}"
        return {"type": "dataframe", "df": df, "text": summary, "info": f"Tabella ({df.shape[0]} righe, {df.shape[1]} colonne)"}
    elif fname.endswith((".png", ".jpg", ".jpeg", ".webp")):
        img_bytes = uploaded_file.getvalue()
        b64_img = base64.b64encode(img_bytes).decode("utf-8")
        return {"type": "image", "b64": b64_img, "mime": uploaded_file.type or "image/jpeg", "info": f"Immagine ({fname})"}
    return {"type": "text", "text": uploaded_file.getvalue().decode("utf-8", errors="ignore"), "info": "File di Testo"}

def extract_youtube_video_id(url: str):
    pattern = r"(?:v=|\/|youtu\.be\/|embed\/)([0-9A-Za-z_-]{11})"
    m = re.search(pattern, url.strip())
    return m.group(1) if m else None

def get_youtube_transcript_with_timestamps(video_id: str):
    try:
        t_list = YouTubeTranscriptApi.list_transcripts(video_id)
        try: transcript = t_list.find_transcript(['it', 'en', 'es', 'fr', 'de'])
        except Exception: transcript = t_list.find_generated_transcript(['it', 'en', 'es', 'fr', 'de'])
        data = transcript.fetch()
        lines = [f"[{int(e.get('start',0))//60:02d}:{int(e.get('start',0))%60:02d}] {e.get('text','').strip()}" for e in data]
        return "\n".join(lines), None
    except Exception as e:
        try:
            data = YouTubeTranscriptApi.get_transcript(video_id, languages=['it', 'en'])
            lines = [f"[{int(e.get('start',0))//60:02d}:{int(e.get('start',0))%60:02d}] {e.get('text','').strip()}" for e in data]
            return "\n".join(lines), None
        except Exception as err:
            return None, f"Sottotitoli non disponibili per questo video: {err}"

# ==========================================================
# WEB SEARCH
# ==========================================================
def extract_full_article_text(url: str, max_chars=4000) -> str:
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        resp = requests.get(url, headers=headers, timeout=8)
        if resp.status_code != 200: return ""
        soup = bs4.BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]): tag.decompose()
        pars = [p.get_text().strip() for p in soup.find_all("p") if len(p.get_text().strip()) > 35]
        full_text = "\n\n".join(pars)
        return full_text[:max_chars] if len(full_text) > max_chars else full_text
    except Exception: return ""

def search_web_and_news(query: str, search_mode="Web Completo", read_full_articles=False, max_results=4):
    results = []
    if search_mode == "Ultime Notizie (RSS)":
        encoded_q = requests.utils.quote(query)
        feed = feedparser.parse(f"https://news.google.com/rss/search?q={encoded_q}&hl=it&gl=IT&ceid=IT:it")
        for entry in feed.entries[:max_results]:
            body = extract_full_article_text(entry.link) if read_full_articles else ""
            results.append({"title": entry.title, "link": entry.link, "snippet": entry.summary if hasattr(entry, "summary") else "", "full_text": body})
    else:
        try:
            with DDGS() as ddgs:
                for r in ddgs.text(query, region="it-it", max_results=max_results):
                    link = r.get("href", "")
                    body = extract_full_article_text(link) if (read_full_articles and link) else ""
                    results.append({"title": r.get("title", ""), "link": link, "snippet": r.get("body", ""), "full_text": body})
        except Exception: pass
    return results

# ==========================================================
# INTERFACCIA UTENTE PRINCIPALE (SIDEBAR)
# ==========================================================
st.sidebar.title("⚡ Control Room PC")

# SELETTORE MODELLO PREFERITO
engine_preference = st.sidebar.selectbox(
    "🤖 Motore AI Attivo:",
    [
        "Ibrido (Groq con fallback Gemini)",
        "Google Gemini (gemini-2.5-flash)",
        "Groq (openai/gpt-oss-120b)"
    ],
    index=0,
    help="Scegli con quale cervello AI lavorare. Puoi forzare Google Gemini o Groq in qualsiasi momento!"
)

reasoning_choice = st.sidebar.select_slider(
    "Profondità Reasoning (Groq):",
    options=["low", "medium", "high"],
    value="medium"
)

# PANNELLO MEMORIA
with st.sidebar.expander(f"🧠 Memoria Permanente ({len(st.session_state.memories)})", expanded=False):
    if st.session_state.memories:
        for mem in st.session_state.memories:
            c1, c2 = st.columns([5, 1])
            c1.markdown(f"• **{mem.get('note')}**\n<small style='color:gray;'>{mem.get('date')}</small>", unsafe_allow_html=True)
            if c2.button("🗑️", key=f"del_mem_{mem.get('id')}"):
                delete_long_term_memory(mem.get('id'))
                refresh_memories()
                st.rerun()
    else:
        st.caption("Nessun ricordo salvato. Scrivi 'Ricordati che...' nella chat.")

    new_m = st.text_input("Aggiungi ricordo:", key="new_m_input")
    if st.button("➕ Salva Ricordo", key="btn_add_mem"):
        if new_m.strip():
            save_long_term_memory(new_m.strip())
            refresh_memories()
            st.rerun()

# PANNELLO PROMEMORIA
with st.sidebar.expander("⏰ Promemoria Telegram", expanded=False):
    rems = fetch_active_reminders()
    if rems:
        for r in rems:
            c1, c2 = st.columns([4, 1])
            c1.markdown(f"**{r.get('message')}**\n📅 `{r.get('due_time')}`")
            if c2.button("🗑️", key=f"del_rem_{r.get('id')}"):
                delete_reminder(r.get('id'))
                st.rerun()
    else:
        st.caption("Nessun promemoria in attesa.")

# ==========================================================
# TABS PRINCIPALI DELL'APPLICAZIONE
# ==========================================================
tab_chat, tab_market, tab_docs, tab_yt, tab_news, tab_team = st.tabs([
    "💬 Chat & Assistente",
    "📈 Dati Finanziari & Mercati",
    "📁 Analisi File & Report", 
    "🎥 YouTube Intelligence",
    "🌐 Web Search & Articoli", 
    "👥 Team Multi-Agente"
])

# ----------------------------------------------------------
# TAB 1: CHAT UNIFICATA
# ----------------------------------------------------------
with tab_chat:
    st.subheader(f"Assistente PC [Motore: {engine_preference}]")
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []

    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]):
            if msg.get("reasoning"):
                with st.expander("💭 Processo logico", expanded=False):
                    st.markdown(msg["reasoning"])
            st.markdown(msg["content"])
            if msg.get("engine"):
                st.caption(f"⚡ `{msg['engine']}`")

    user_query = st.chat_input("Scrivi un messaggio, imposta un promemoria o di' 'Ricordati che...'")
    if user_query:
        st.session_state.chat_messages.append({"role": "user", "content": user_query})
        with st.chat_message("user"):
            st.markdown(user_query)

        m_match = re.search(r"^(?:ricordati\s+che|memorizza\s+che|tieni\s+a\s+mente\s+che)\s+(.+)$", user_query.strip(), re.IGNORECASE)
        if m_match:
            fact = m_match.group(1).strip()
            with st.spinner("Salvataggio memoria..."):
                save_long_term_memory(fact)
                refresh_memories()
            reply = f"🧠 **Memorizzato nel tuo database Google Drive:** *«{fact}»*."
            with st.chat_message("assistant"): st.markdown(reply)
            st.session_state.chat_messages.append({"role": "assistant", "content": reply, "engine": "Memory Storage"})
            st.rerun()

        elif any(k in user_query.lower() for k in ["ricordami", "promemoria"]):
            due_dt, task = parse_reminder_nlp(user_query)
            if due_dt:
                schedule_reminder(due_dt, task)
                reply = f"⏰ **Promemoria salvato!**\n\n📌 **Attività:** {task}\n📅 **Scadenza:** `{due_dt.strftime('%d/%m/%Y alle %H:%M')}`\nNotifica inviata su Telegram Desktop."
            else:
                resp = execute_ai_query("Sei un assistente personale per PC.", user_query, reasoning_choice, engine_preference)
                reply = resp["content"]
            with st.chat_message("assistant"): st.markdown(reply)
            st.session_state.chat_messages.append({"role": "assistant", "content": reply, "engine": "Reminder System"})
        else:
            with st.chat_message("assistant"):
                with st.spinner("Elaborazione risposta con l'AI..."):
                    resp = execute_ai_query("Sei un assistente AI avanzato per PC con memoria permanente.", user_query, reasoning_choice, engine_preference)
                    if resp.get("reasoning"):
                        with st.expander("💭 Processo logico", expanded=False):
                            st.markdown(resp["reasoning"])
                    st.markdown(resp["content"])
                    st.caption(f"⚡ `{resp['engine']}`")
                    st.session_state.chat_messages.append(resp)

# ----------------------------------------------------------
# TAB 2: POTENZIAMENTO 5 - DATI FINANZIARI & MERCATI LIVE
# ----------------------------------------------------------
with tab_market:
    st.subheader("📈 Analisi Finanziaria Live & Grafici a Candela Interattivi")
    st.markdown("Monitora azioni, criptovalute, indici o materie prime in tempo reale con grafici dinamici e analisi tecnica AI.")

    col_t1, col_t2, col_t3 = st.columns([3, 2, 2])
    preset_choice = col_t1.selectbox(
        "Seleziona un Asset di Mercato:",
        [
            "Nvidia (NVDA)", "Apple (AAPL)", "Tesla (TSLA)", "Microsoft (MSFT)",
            "Bitcoin (BTC-USD)", "Ethereum (ETH-USD)", "Solana (SOL-USD)",
            "Oro / Gold (GC=F)", "Petrolio Greggio (CL=F)", "EUR/USD (EURUSD=X)",
            "Altro Ticker Personalizzato"
        ]
    )

    if preset_choice == "Altro Ticker Personalizzato":
        ticker_symbol = col_t2.text_input("Inserisci il Ticker Yahoo Finance (es. AMZN, SPY):", value="AMZN").upper().strip()
    else:
        ticker_symbol = preset_choice.split("(")[-1].replace(")", "").strip()

    time_period = col_t3.selectbox("Intervallo Temporale:", ["1mo", "3mo", "6mo", "1y", "2y", "5y"], index=2)

    btn_fetch_stock = st.button("📊 Carica Dati & Grafico Live", use_container_width=True)

    if btn_fetch_stock or f"stock_data_{ticker_symbol}" in st.session_state:
        with st.spinner(f"Scaricamento dati per {ticker_symbol}..."):
            try:
                stock = yf.Ticker(ticker_symbol)
                df_stock = stock.history(period=time_period)

                if df_stock.empty:
                    st.error(f"Nessun dato trovato per il ticker `{ticker_symbol}`. Verifica il simbolo.")
                else:
                    st.session_state[f"stock_data_{ticker_symbol}"] = True
                    
                    # Metriche rapide
                    last_price = df_stock['Close'].iloc[-1]
                    prev_price = df_stock['Close'].iloc[-2] if len(df_stock) > 1 else last_price
                    delta_pct = ((last_price - prev_price) / prev_price) * 100
                    high_p = df_stock['High'].max()
                    low_p = df_stock['Low'].min()

                    m1, m2, m3, m4 = st.columns(4)
                    m1.metric("Ultimo Prezzo", f"{last_price:.2f} $", f"{delta_pct:+.2f} %")
                    m2.metric("Massimo Periodo", f"{high_p:.2f} $")
                    m3.metric("Minimo Periodo", f"{low_p:.2f} $")
                    m4.metric("Volumi Ultima Seduta", f"{int(df_stock['Volume'].iloc[-1]):,}")

                    # Calcolo Medie Mobili
                    df_stock['SMA20'] = df_stock['Close'].rolling(window=20).mean()
                    df_stock['SMA50'] = df_stock['Close'].rolling(window=50).mean()

                    # Grafico Interattivo Plotly a Candele
                    fig = go.Figure()
                    fig.add_trace(go.Candlestick(
                        x=df_stock.index,
                        open=df_stock['Open'],
                        high=df_stock['High'],
                        low=df_stock['Low'],
                        close=df_stock['Close'],
                        name="Prezzo Candele"
                    ))
                    fig.add_trace(go.Scatter(
                        x=df_stock.index, y=df_stock['SMA20'],
                        mode='lines', line=dict(color='orange', width=1.5),
                        name="Media Mobile 20 gg (SMA20)"
                    ))
                    fig.add_trace(go.Scatter(
                        x=df_stock.index, y=df_stock['SMA50'],
                        mode='lines', line=dict(color='blue', width=1.5),
                        name="Media Mobile 50 gg (SMA50)"
                    ))
                    fig.update_layout(
                        title=f"Andamento Tecnico: {ticker_symbol} ({time_period})",
                        yaxis_title="Prezzo ($)",
                        xaxis_rangeslider_visible=False,
                        template="plotly_dark",
                        height=500,
                        margin=dict(l=10, r=10, t=40, b=10)
                    )
                    st.plotly_chart(fig, use_container_width=True)

                    # Analisi Tecnica con AI
                    st.markdown("#### 🧠 Report di Analisi Tecnica & Fondamentale AI")
                    if st.button(f"🔍 Genera Analisi Approfondita su {ticker_symbol}", key=f"btn_ai_stock_{ticker_symbol}", use_container_width=True):
                        with st.spinner("L'AI sta analizzando indicatori, trend e livelli di supporto/resistenza..."):
                            recent_data_csv = df_stock.tail(15)[['Open', 'High', 'Low', 'Close', 'Volume']].to_csv()
                            prompt_finance = (
                                f"Ecco i dati storici recenti e le metriche di mercato per il titolo '{ticker_symbol}':\n"
                                f"Ultimo Prezzo: {last_price:.2f} $, Variazione: {delta_pct:.2f}%\n"
                                f"Massimo: {high_p:.2f} $, Minimo: {low_p:.2f} $\n\n"
                                f"DATI RECENTI DELLE CANDELE (Ultime sedute):\n{recent_data_csv}\n\n"
                                "COMPITO:\n"
                                "1. ANALISI DEL TREND: Spiega la direzione del prezzo (rialzista, ribassista, laterale).\n"
                                "2. LIVELLI TECNICI CHIAVE: Identifica possibili livelli di Supporto e Resistenza.\n"
                                "3. VOLUMI E MOMENTUM: Commenta l'attività dei volumi e le medie mobili.\n"
                                "4. VALUTAZIONE STRATEGICA: Fornisci un commento esecutivo sui rischi e sulle opportunità (includi sempre il disclaimer che non si tratta di consulenza finanziaria personalizzata)."
                            )
                            res_fin = execute_ai_query("Sei un Senior Financial & Quantitative Analyst per hedge fund.", prompt_finance, reasoning_choice, engine_preference)

                        st.markdown("### 📊 Esito Analisi di Mercato")
                        if res_fin.get("reasoning"):
                            with st.expander("💭 Ragionamento Tecnico", expanded=False):
                                st.markdown(res_fin["reasoning"])
                        st.markdown(res_fin["content"])
                        render_export_buttons(f"Analisi Tecnica {ticker_symbol}", res_fin["content"], f"fin_{ticker_symbol}")

            except Exception as e:
                st.error(f"Errore durante il recupero dei dati di mercato: {e}")

# ----------------------------------------------------------
# TAB 3: ANALISI FILE (PDF, DOCX, EXCEL, IMG)
# ----------------------------------------------------------
with tab_docs:
    st.subheader("📁 Analisi Documenti & File da PC")
    uploaded_file = st.file_uploader(
        "Carica un file dal tuo PC:",
        type=["pdf", "docx", "xlsx", "xls", "csv", "png", "jpg", "jpeg"],
        key="doc_uploader"
    )

    if uploaded_file:
        parsed_data = parse_uploaded_file(uploaded_file)
        st.info(f"📄 **File caricato:** `{uploaded_file.name}` ({parsed_data.get('info')})")

        if parsed_data["type"] == "image":
            img = Image.open(uploaded_file)
            st.image(img, caption="Anteprima Immagine", width=400)
            img_prompt = st.text_area("Cosa vuoi che l'AI analizzi in questa immagine?", value="Descrivi in dettaglio il contenuto di questa immagine, estraendo tutto il testo, i dati numerici o i punti chiave visibili.")
            
            if st.button("🔍 Analizza Immagine con Visione Gemini", key="btn_analyze_img"):
                with st.spinner("Gemini Vision sta esaminando l'immagine..."):
                    img_result = call_gemini_vision(parsed_data["b64"], parsed_data["mime"], img_prompt)
                st.markdown("### 👁️ Esito dell'Analisi Visiva")
                st.markdown(img_result)
                render_export_buttons(f"Analisi Immagine: {uploaded_file.name}", img_result, "img_exp")

        elif parsed_data["type"] == "dataframe":
            df = parsed_data["df"]
            st.markdown("##### 📊 Anteprima Tabella Dati:")
            st.dataframe(df.head(20), use_container_width=True)
            doc_task = st.text_area("Cosa vuoi sapere o calcolare su questi dati?", value="Analizza questo dataset: sintetizza i trend principali, evidenzia eventuali anomalie e fornisci un riepilogo statistico e strategico.")
            if st.button("📊 Elabora Analisi Dati", key="btn_analyze_df"):
                with st.spinner("Il modello sta esaminando le tabelle numeriche..."):
                    prompt = f"DATI TABELLARI:\n{parsed_data['text']}\n\nOBIETTIVO UTENTE:\n{doc_task}"
                    res_df = execute_ai_query("Sei un Senior Data Analyst esperto in Excel e modelli statistici.", prompt, reasoning_choice, engine_preference)
                st.markdown("### 📈 Report Analitico Dati")
                st.markdown(res_df["content"])
                render_export_buttons(f"Analisi Dataset: {uploaded_file.name}", res_df["content"], "df_exp")

        elif parsed_data["type"] == "text":
            with st.expander("👁️ Mostra testo estratto dal documento", expanded=False):
                st.text_area("Estratto testo:", parsed_data["text"][:3000] + ("..." if len(parsed_data["text"]) > 3000 else ""), height=200)

            doc_task = st.text_area("Istruzioni di analisi sul documento:", value="Fornisci una sintesi esecutiva dettagliata di questo documento, suddivisa per punti chiave, conclusioni e azioni operative consigliate.")
            if st.button("📑 Avvia Analisi Approfondita Documento", key="btn_analyze_doc"):
                with st.spinner("Lettura del testo e composizione del documento in corso..."):
                    prompt = f"CONTENUTO DOCUMENTO:\n{parsed_data['text'][:15000]}\n\nISTRUZIONI DI ANALISI:\n{doc_task}"
                    res_doc = execute_ai_query("Sei un Consulente Esecutivo esperto nell'analisi e sintesi di contratti e documenti aziendali.", prompt, reasoning_choice, engine_preference)
                st.markdown("### 📑 Report Esecutivo sul Documento")
                st.markdown(res_doc["content"])
                render_export_buttons(f"Analisi Documento: {uploaded_file.name}", res_doc["content"], "doc_exp")

# ----------------------------------------------------------
# TAB 4: YOUTUBE & VIDEO INTELLIGENCE
# ----------------------------------------------------------
with tab_yt:
    st.subheader("🎥 YouTube & Video Intelligence")
    yt_url = st.text_input("Incolla qui il link di YouTube:", placeholder="es. https://www.youtube.com/watch?v=... oppure https://youtu.be/...")

    if yt_url:
        vid_id = extract_youtube_video_id(yt_url)
        if not vid_id:
            st.error("Link YouTube non valido.")
        else:
            c_v, c_i = st.columns([1, 1])
            with c_v:
                st.video(f"https://www.youtube.com/watch?v={vid_id}")
            with c_i:
                yt_action = st.radio("Cosa vuoi elaborare?", ["Capitoli con Minutaggi & Sintesi", "Fai una Domanda"])
                custom_yt_q = st.text_input("La tua domanda:") if yt_action == "Fai una Domanda" else ""
                btn_run_yt = st.button("🚀 Elabora Video", use_container_width=True)

            if btn_run_yt:
                with st.spinner("Estrazione trascrizione con minutaggi..."):
                    t_text, err = get_youtube_transcript_with_timestamps(vid_id)
                if err:
                    st.error(err)
                else:
                    st.success("Trascrizione estratta!")
                    with st.expander("📜 Trascrizione Integrale", expanded=False):
                        st.text_area("Testo:", t_text, height=200)

                    safe_t = t_text[:25000]
                    if yt_action == "Capitoli con Minutaggi & Sintesi":
                        p_yt = f"Trascrizione video con minutaggi:\n{safe_t}\n\nFornisci: 1. Sintesi Esecutiva; 2. Scaletta con Timestamp [MM:SS]; 3. Punti chiave."
                    else:
                        p_yt = f"Trascrizione video con minutaggi:\n{safe_t}\n\nDomanda: {custom_yt_q}\nRispondi citando il minuto preciso [MM:SS]."
                    
                    with st.spinner("Analisi del video in corso..."):
                        res_yt = execute_ai_query("Sei un Analista Video e Podcast senior.", p_yt, reasoning_choice, engine_preference)
                    st.markdown("### 📊 Report Video")
                    st.markdown(res_yt["content"])
                    render_export_buttons(f"Analisi Video {vid_id}", res_yt["content"], f"yt_{vid_id}")

# ----------------------------------------------------------
# TAB 5: WEB SEARCH & LETTORE ARTICOLI
# ----------------------------------------------------------
with tab_news:
    st.subheader("🌐 Ricerca Notizie & Web con Analisi Integrale Articoli")
    c_q, c_m, c_b = st.columns([4, 2, 2])
    search_q = c_q.text_input("Argomento da cercare:", placeholder="es. Ultime scoperte intelligenza artificiale 2025")
    search_mode = c_m.selectbox("Modalità:", ["Web Completo", "Ultime Notizie (RSS)"])
    read_full = st.checkbox("📖 Leggi testo integrale articoli (Web Scraper)", value=True)

    if c_b.button("🔍 Cerca sul Web", use_container_width=True):
        if search_q.strip():
            with st.spinner("Ricerca e download fonti web..."):
                s_data = search_web_and_news(search_q, search_mode=search_mode, read_full_articles=read_full, max_results=4)
            if s_data:
                with st.expander("📑 Fonti e link trovati", expanded=False):
                    for idx, s in enumerate(s_data, 1):
                        st.markdown(f"**{idx}. [{s['title']}]({s['link']})**")
                
                with st.spinner("Composizione del Report di Rassegna..."):
                    blocks = [f"TITOLO: {s['title']}\nFONTE: {s['link']}\nTESTO:\n{s.get('full_text') or s.get('snippet')}" for s in s_data]
                    analyst_prompt = f"Argomento: '{search_q}'.\n\nFonti:\n" + "\n---\n".join(blocks) + "\n\nCrea un report informativo professionale citando le fonti."
                    news_res = execute_ai_query("Sei un Analista Informativo Senior.", analyst_prompt, reasoning_choice, engine_preference)
                
                st.markdown("### 📊 Report Informativo dal Web")
                st.markdown(news_res["content"])
                render_export_buttons(f"Rassegna Web: {search_q}", news_res["content"], "web_exp")
            else:
                st.warning("Nessun risultato trovato.")

# ----------------------------------------------------------
# TAB 6: TEAM MULTI-AGENTE
# ----------------------------------------------------------
with tab_team:
    st.subheader("👥 Collaborazione Multi-Agente (Reporter, Analyst, Reviewer)")
    st.markdown("I tre agenti collaborano in successione. Il Reporter esplora, l'Analyst scompone tecnicamente, il Reviewer formula il verdetto finale.")
    team_task = st.text_area("Compito per il Team:", placeholder="es. Strategia operativa per creare una startup nel settore dell'automazione AI")
    
    if st.button("🚀 Avvia Collaborazione Team", use_container_width=True):
        if team_task.strip():
            with st.status("1. Reporter (Gemini 2.5 Flash) all'opera...") as s1:
                res1 = execute_ai_query("Sei il Reporter. Esplora il tema e definisci i punti chiave in modo ampio ed esauriente.", team_task, reasoning_choice, "Google Gemini (gemini-2.5-flash)")
                s1.update(label="1. Panoramica del Reporter completata!", state="complete")
            st.markdown("#### 📝 Panoramica del Reporter (Google Gemini)")
            st.markdown(res1["content"])

            with st.status("2. Analyst (Groq openai/gpt-oss-120b) all'opera...") as s2:
                res2 = execute_ai_query("Sei il Senior Analyst. Approfondisci tecnicamente con rigoroso reasoning logico la proposta del reporter.", res1["content"], reasoning_choice, "Groq (openai/gpt-oss-120b)")
                s2.update(label="2. Analisi Tecnica completata!", state="complete")
            st.markdown("#### ⚙️ Analisi Tecnica dell'Analyst (Groq Reasoning)")
            if res2.get("reasoning"):
                with st.expander("💭 Ragionamento Logico Groq", expanded=False):
                    st.markdown(res2["reasoning"])
            st.markdown(res2["content"])

            with st.status("3. Reviewer all'opera...") as s3:
                res3 = execute_ai_query("Sei il Reviewer. Esamina criticamente, correggi debolezze ed emetti il verdetto finale operativo.", res2["content"], reasoning_choice, engine_preference)
                s3.update(label="3. Verdetto finale pronto!", state="complete")
            st.markdown("#### 🎯 Verdetto Finale del Reviewer")
            st.markdown(res3["content"])

            full_team_dossier = (
                f"OBIETTIVO INIZIALE:\n{team_task}\n\n"
                f"1. RAPPORTO REPORTER:\n{res1['content']}\n\n"
                f"2. ANALISI TECNICA ANALYST:\n{res2['content']}\n\n"
                f"3. VERDETTO FINALE REVIEWER:\n{res3['content']}"
            )
            render_export_buttons(f"Dossier Multi-Agente: {team_task[:35]}", full_team_dossier, "team_exp")
