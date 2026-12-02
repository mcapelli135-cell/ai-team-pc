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
    page_title="Workspace Studio AI",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================================
# STILE CLAUDE (CSS PROFESSIONALE, MINIMALE E CALDO)
# ==========================================================
CLAUDE_STYLE = """
<style>
    /* Tipografia e sfondo generale stile Claude */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600&display=swap');
    
    html, body, [class*="css"], .stApp {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
        background-color: #FAF9F5 !important;
        color: #1F1E1D !important;
    }

    /* Rimuove barra decorativa superiore di Streamlit */
    header[data-testid="stHeader"] {
        background-color: transparent !important;
    }

    /* Sidebar minimalista e pulita */
    section[data-testid="stSidebar"] {
        background-color: #F3F1EC !important;
        border-right: 1px solid #E6E2D8 !important;
    }
    section[data-testid="stSidebar"] h1, 
    section[data-testid="stSidebar"] h2, 
    section[data-testid="stSidebar"] h3 {
        color: #2D2B28 !important;
        font-weight: 600 !important;
        letter-spacing: -0.02em !important;
    }

    /* Schede (Tabs) stile Claude: minimali con linea inferiore sottile */
    .stTabs [data-baseweb="tab-list"] {
        gap: 24px !important;
        border-bottom: 1px solid #E6E2D8 !important;
        background-color: transparent !important;
        padding-bottom: 2px !important;
    }
    .stTabs [data-baseweb="tab"] {
        padding: 10px 4px !important;
        font-size: 0.92rem !important;
        font-weight: 500 !important;
        color: #6B6862 !important;
        background-color: transparent !important;
        border: none !important;
        border-bottom: 2px solid transparent !important;
        transition: all 0.2s ease !important;
    }
    .stTabs [aria-selected="true"] {
        color: #1F1E1D !important;
        font-weight: 600 !important;
        border-bottom: 2px solid #C15F3D !important; /* Terracotta Claude */
    }

    /* Pulsanti d'azione stile Anthropic */
    .stButton > button {
        border-radius: 8px !important;
        border: 1px solid #D8D4CA !important;
        background-color: #FFFFFF !important;
        color: #2D2B28 !important;
        font-weight: 500 !important;
        font-size: 0.88rem !important;
        padding: 6px 14px !important;
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04) !important;
        transition: all 0.15s ease-in-out !important;
    }
    .stButton > button:hover {
        background-color: #F5F3ED !important;
        border-color: #C15F3D !important;
        color: #C15F3D !important;
    }
    .stButton > button[kind="primary"] {
        background-color: #C15F3D !important;
        border: 1px solid #C15F3D !important;
        color: #FFFFFF !important;
    }
    .stButton > button[kind="primary"]:hover {
        background-color: #AB5234 !important;
        border-color: #AB5234 !important;
    }

    /* Campi di input testuali */
    .stTextInput input, .stTextArea textarea, .stSelectbox [data-baseweb="select"] {
        background-color: #FFFFFF !important;
        border: 1px solid #D8D4CA !important;
        border-radius: 8px !important;
        color: #1F1E1D !important;
        font-size: 0.92rem !important;
    }
    .stTextInput input:focus, .stTextArea textarea:focus {
        border-color: #C15F3D !important;
        box-shadow: 0 0 0 1px #C15F3D !important;
    }

    /* Messaggi di Chat */
    [data-testid="stChatMessage"] {
        background-color: transparent !important;
        border: none !important;
        padding: 1.1rem 0 !important;
        border-bottom: 1px solid #EFECE6 !important;
    }
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
        background-color: #F5F3ED !important;
        border-radius: 12px !important;
        padding: 1rem !important;
        border-bottom: none !important;
        margin-bottom: 0.8rem !important;
    }

    /* Expander e riquadri informativi */
    .streamlit-expanderHeader {
        background-color: #F5F3ED !important;
        border-radius: 8px !important;
        font-size: 0.88rem !important;
        color: #4A4742 !important;
        border: 1px solid #E6E2D8 !important;
    }
    .streamlit-expanderContent {
        border-left: 1px solid #E6E2D8 !important;
        border-right: 1px solid #E6E2D8 !important;
        border-bottom: 1px solid #E6E2D8 !important;
        border-radius: 0 0 8px 8px !important;
        background-color: #FFFFFF !important;
    }

    /* Metriche finanziarie */
    [data-testid="stMetricValue"] {
        font-size: 1.45rem !important;
        font-weight: 600 !important;
        color: #1F1E1D !important;
    }
    [data-testid="stMetricLabel"] {
        color: #6B6862 !important;
        font-size: 0.82rem !important;
        text-transform: uppercase !important;
        letter-spacing: 0.04em !important;
    }

    /* Intestazione minimale */
    .studio-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 0.5rem 0 1.5rem 0;
        border-bottom: 1px solid #E6E2D8;
        margin-bottom: 1.5rem;
    }
    .studio-title {
        font-size: 1.35rem;
        font-weight: 600;
        color: #1F1E1D;
        letter-spacing: -0.02em;
        margin: 0;
    }
    .studio-badge {
        font-size: 0.78rem;
        background-color: #EDEAE3;
        color: #5E5B54;
        padding: 3px 10px;
        border-radius: 14px;
        font-weight: 500;
        border: 1px solid #DCD8CF;
    }
</style>
"""
st.markdown(CLAUDE_STYLE, unsafe_allow_html=True)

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
        st.markdown("<div class='studio-header'><h1 class='studio-title'>Accesso Studio AI</h1></div>", unsafe_allow_html=True)
        pwd_input = st.text_input("Password di accesso:", type="password")
        if st.button("Sblocca Area di Lavoro", kind="primary"):
            if pwd_input == APP_PASSWORD:
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("Credenziali non valide.")
        st.stop()

# ==========================================================
# GESTIONE BACKEND GAS (MEMORIA & PROMEMORIA)
# ==========================================================
def call_gas_backend(action: str, payload_extra: dict = None):
    if not REMINDER_BACKEND_URL or not REMINDER_BACKEND_TOKEN:
        return {"ok": False, "error": "Credenziali Google Apps Script non configurate."}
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
        "Utilizza queste preferenze e fatti per contestualizzare ogni risposta.\n"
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
    pdf.set_font("Helvetica", style="B", size=17)
    pdf.cell(0, 12, "Studio AI - Executive Report", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.set_font("Helvetica", style="B", size=12)
    pdf.set_text_color(50, 50, 50)
    pdf.multi_cell(0, 8, f"Oggetto: {title}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", style="I", size=9)
    pdf.set_text_color(110, 110, 110)
    now_str = datetime.datetime.now().strftime("%d/%m/%Y ore %H:%M")
    pdf.cell(0, 6, f"Data di generazione: {now_str}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_draw_color(220, 215, 205)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(6)
    pdf.set_font("Helvetica", size=10)
    pdf.set_text_color(30, 30, 30)
    clean_body = text_content.replace("’", "'").replace("“", '"').replace("”", '"').replace("–", "-")
    clean_body = re.sub(r"[^\x00-\xFF]", " ", clean_body)
    pdf.multi_cell(0, 6, clean_body)
    return bytes(pdf.output())

def create_docx_report(title: str, text_content: str) -> io.BytesIO:
    doc = docx.Document()
    doc.add_heading("Studio AI - Executive Report", level=0)
    doc.add_paragraph(f"Oggetto: {title}", style="Intense Quote")
    now_str = datetime.datetime.now().strftime("%d/%m/%Y alle ore %H:%M")
    p_meta = doc.add_paragraph(f"Generato il: {now_str}")
    p_meta.runs[0].font.italic = True
    doc.add_heading("Riepilogo Dettagliato", level=1)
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
    st.markdown("<p style='font-size:0.85rem; color:#6B6862; margin-top:1.2rem;'><b>Esporta questo documento:</b></p>", unsafe_allow_html=True)
    col_pdf, col_docx = st.columns(2)
    try:
        pdf_bytes = create_pdf_report(title, content)
        col_pdf.download_button(
            label="Scarica PDF",
            data=pdf_bytes,
            file_name=f"Report_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
            mime="application/pdf",
            key=f"pdf_{unique_key}",
            use_container_width=True
        )
    except Exception:
        pass
        
    try:
        docx_bytes = create_docx_report(title, content)
        col_docx.download_button(
            label="Scarica Word (.docx)",
            data=docx_bytes.getvalue(),
            file_name=f"Report_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            key=f"docx_{unique_key}",
            use_container_width=True
        )
    except Exception:
        pass

# ==========================================================
# CHIAMATE AI (SELETTORE MODELLI CON FALLBACK)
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
    return "Impossibile analizzare l'immagine: API Gemini momentaneamente non disponibile."

def execute_ai_query(system_instruction, user_prompt, reasoning_effort="medium", engine_pref="Ibrido (Groq + Gemini Failover)"):
    full_system_instruction = system_instruction + build_memory_system_context()
    
    if "Gemini" in engine_pref and "Ibrido" not in engine_pref:
        res_gemini = call_gemini_api(user_prompt, full_system_instruction)
        if res_gemini and res_gemini["content"].strip():
            return res_gemini
        return {"content": "Errore: Connessione con Gemini non riuscita.", "reasoning": "", "engine": "None"}

    if "Groq" in engine_pref and "Ibrido" not in engine_pref:
        messages = [{"role": "system", "content": full_system_instruction}, {"role": "user", "content": user_prompt}]
        res_groq = call_groq_api(messages, reasoning_effort=reasoning_effort)
        if res_groq and res_groq["content"].strip():
            return res_groq
        return {"content": "Errore: Connessione con Groq non riuscita.", "reasoning": "", "engine": "None"}

    messages = [{"role": "system", "content": full_system_instruction}, {"role": "user", "content": user_prompt}]
    res = call_groq_api(messages, reasoning_effort=reasoning_effort)
    if res and res["content"].strip():
        return res
    res_gemini = call_gemini_api(user_prompt, full_system_instruction)
    if res_gemini and res_gemini["content"].strip():
        return res_gemini
    return {"content": "Servizio momentaneamente non disponibile (quota API esaurita).", "reasoning": "", "engine": "None"}

# ==========================================================
# PARSER PER FILE E YOUTUBE
# ==========================================================
def parse_uploaded_file(uploaded_file):
    fname = uploaded_file.name.lower()
    if fname.endswith(".pdf"):
        reader = PdfReader(uploaded_file)
        full_text = [f"--- Pagina {idx+1} ---\n{p.extract_text()}" for idx, p in enumerate(reader.pages) if p.extract_text()]
        return {"type": "text", "text": "\n\n".join(full_text), "info": f"PDF ({len(reader.pages)} pag.)"}
    elif fname.endswith(".docx"):
        doc = docx.Document(uploaded_file)
        full_text = [p.text for p in doc.paragraphs if p.text.strip()]
        return {"type": "text", "text": "\n\n".join(full_text), "info": f"Word ({len(full_text)} par.)"}
    elif fname.endswith((".xlsx", ".xls", ".csv")):
        df = pd.read_csv(uploaded_file) if fname.endswith(".csv") else pd.read_excel(uploaded_file)
        buffer = io.StringIO()
        df.info(buf=buffer)
        summary = f"STRUTTURA ({df.shape[0]}x{df.shape[1]}):\n{buffer.getvalue()}\nSTATISTICHE:\n{df.describe(include='all').to_string()}\nCAMPIONE:\n{df.head(40).to_csv(index=False)}"
        return {"type": "dataframe", "df": df, "text": summary, "info": f"Tabella ({df.shape[0]}r x {df.shape[1]}c)"}
    elif fname.endswith((".png", ".jpg", ".jpeg", ".webp")):
        img_bytes = uploaded_file.getvalue()
        b64_img = base64.b64encode(img_bytes).decode("utf-8")
        return {"type": "image", "b64": b64_img, "mime": uploaded_file.type or "image/jpeg", "info": "Immagine"}
    return {"type": "text", "text": uploaded_file.getvalue().decode("utf-8", errors="ignore"), "info": "Testo"}

def extract_youtube_video_id(url: str):
    m = re.search(r"(?:v=|\/|youtu\.be\/|embed\/)([0-9A-Za-z_-]{11})", url.strip())
    return m.group(1) if m else None

def get_youtube_transcript_with_timestamps(video_id: str):
    try:
        t_list = YouTubeTranscriptApi.list_transcripts(video_id)
        try: transcript = t_list.find_transcript(['it', 'en', 'es', 'fr'])
        except Exception: transcript = t_list.find_generated_transcript(['it', 'en', 'es', 'fr'])
        data = transcript.fetch()
        lines = [f"[{int(e.get('start',0))//60:02d}:{int(e.get('start',0))%60:02d}] {e.get('text','').strip()}" for e in data]
        return "\n".join(lines), None
    except Exception as e:
        try:
            data = YouTubeTranscriptApi.get_transcript(video_id, languages=['it', 'en'])
            lines = [f"[{int(e.get('start',0))//60:02d}:{int(e.get('start',0))%60:02d}] {e.get('text','').strip()}" for e in data]
            return "\n".join(lines), None
        except Exception as err:
            return None, f"Trascrizione non disponibile per questo video ({err})"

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
# SIDEBAR MINIMALISTA & PULITA
# ==========================================================
with st.sidebar:
    st.markdown("### Studio Config")
    
    engine_preference = st.selectbox(
        "Modello di calcolo",
        [
            "Ibrido (Groq + Gemini Failover)",
            "Google Gemini (gemini-2.5-flash)",
            "Groq (openai/gpt-oss-120b)"
        ],
        index=0
    )

    reasoning_choice = st.select_slider(
        "Impegno di pensiero (Reasoning)",
        options=["low", "medium", "high"],
        value="medium"
    )

    st.markdown("---")

    # Sezione Memoria Permanente
    with st.expander(f"Memoria a Lungo Termine ({len(st.session_state.memories)})", expanded=False):
        if st.session_state.memories:
            for mem in st.session_state.memories:
                c1, c2 = st.columns([5, 1])
                c1.markdown(f"<p style='font-size:0.85rem; margin:0;'>{mem.get('note')}</p><small style='color:#8C887E;'>{mem.get('date')}</small>", unsafe_allow_html=True)
                if c2.button("✕", key=f"del_mem_{mem.get('id')}", help="Rimuovi ricordo"):
                    delete_long_term_memory(mem.get('id'))
                    refresh_memories()
                    st.rerun()
        else:
            st.caption("Nessuna nota permanente. Scrivi 'Ricordati che...' in chat.")

        new_m = st.text_input("Aggiungi ricordo manuale:", key="new_m_input")
        if st.button("Salva nella memoria", key="btn_add_mem"):
            if new_m.strip():
                save_long_term_memory(new_m.strip())
                refresh_memories()
                st.rerun()

    # Sezione Promemoria Telegram
    with st.expander("Promemoria Telegram", expanded=False):
        rems = fetch_active_reminders()
        if rems:
            for r in rems:
                c1, c2 = st.columns([4, 1])
                c1.markdown(f"<p style='font-size:0.85rem; margin:0;'><b>{r.get('message')}</b></p><small style='color:#8C887E;'>{r.get('due_time')}</small>", unsafe_allow_html=True)
                if c2.button("✕", key=f"del_rem_{r.get('id')}", help="Elimina promemoria"):
                    delete_reminder(r.get('id'))
                    st.rerun()
        else:
            st.caption("Nessun promemoria in sospeso.")

# ==========================================================
# INTESTAZIONE PRINCIPALE
# ==========================================================
st.markdown(
    f"""
    <div class="studio-header">
        <h1 class="studio-title">Workspace Studio AI</h1>
        <span class="studio-badge">{engine_preference.split('(')[0].strip()}</span>
    </div>
    """,
    unsafe_allow_html=True
)

# ==========================================================
# SCHEDE PRINCIPALI
# ==========================================================
tab_chat, tab_market, tab_docs, tab_yt, tab_news, tab_team = st.tabs([
    "Chat", 
    "Mercati & Finanza", 
    "Analisi File", 
    "Video & Podcast", 
    "Ricerca Web", 
    "Team Multi-Agente"
])

# ----------------------------------------------------------
# 1. CHAT
# ----------------------------------------------------------
with tab_chat:
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []

    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]):
            if msg.get("reasoning"):
                with st.expander("Processo di pensiero (Reasoning)", expanded=False):
                    st.markdown(msg["reasoning"])
            st.markdown(msg["content"])
            if msg.get("engine"):
                st.caption(f"Elaborato tramite {msg['engine']}")

    user_query = st.chat_input("Chiedi qualcosa, imposta un promemoria o scrivi 'Ricordati che...'")
    if user_query:
        st.session_state.chat_messages.append({"role": "user", "content": user_query})
        with st.chat_message("user"):
            st.markdown(user_query)

        # Rilevamento memoria
        m_match = re.search(r"^(?:ricordati\s+che|memorizza\s+che|tieni\s+a\s+mente\s+che)\s+(.+)$", user_query.strip(), re.IGNORECASE)
        if m_match:
            fact = m_match.group(1).strip()
            with st.spinner("Salvataggio memoria permanente..."):
                save_long_term_memory(fact)
                refresh_memories()
            reply = f"Ho registrato nella memoria permanente: *«{fact}»*."
            with st.chat_message("assistant"): st.markdown(reply)
            st.session_state.chat_messages.append({"role": "assistant", "content": reply, "engine": "Memory Storage"})
            st.rerun()

        # Rilevamento promemoria
        elif any(k in user_query.lower() for k in ["ricordami", "promemoria"]):
            due_dt, task = parse_reminder_nlp(user_query)
            if due_dt:
                schedule_reminder(due_dt, task)
                reply = f"Promemoria programmato con successo.\n\n- **Attività:** {task}\n- **Scadenza:** `{due_dt.strftime('%d/%m/%Y alle %H:%M')}`\nRiceverai la notifica su Telegram Desktop."
            else:
                resp = execute_ai_query("Sei un assistente per professionisti.", user_query, reasoning_choice, engine_preference)
                reply = resp["content"]
            with st.chat_message("assistant"): st.markdown(reply)
            st.session_state.chat_messages.append({"role": "assistant", "content": reply, "engine": "Reminder System"})
        else:
            with st.chat_message("assistant"):
                with st.spinner("Elaborazione in corso..."):
                    resp = execute_ai_query("Sei Claude Workspace, un assistente AI calmo, profondo, rigoroso e sintetico.", user_query, reasoning_choice, engine_preference)
                    if resp.get("reasoning"):
                        with st.expander("Processo di pensiero (Reasoning)", expanded=False):
                            st.markdown(resp["reasoning"])
                    st.markdown(resp["content"])
                    st.caption(f"Elaborato tramite {resp['engine']}")
                    st.session_state.chat_messages.append(resp)

# ----------------------------------------------------------
# 2. MERCATI & FINANZA
# ----------------------------------------------------------
with tab_market:
    col_t1, col_t2, col_t3 = st.columns([3, 2, 2])
    preset_choice = col_t1.selectbox(
        "Seleziona Asset:",
        [
            "Nvidia (NVDA)", "Apple (AAPL)", "Tesla (TSLA)", "Microsoft (MSFT)",
            "Bitcoin (BTC-USD)", "Ethereum (ETH-USD)", "Solana (SOL-USD)",
            "Oro (GC=F)", "Petrolio (CL=F)", "EUR/USD (EURUSD=X)", "Altro Ticker"
        ]
    )
    ticker_symbol = col_t2.text_input("Ticker Symbol:", value="AMZN").upper().strip() if preset_choice == "Altro Ticker" else preset_choice.split("(")[-1].replace(")", "").strip()
    time_period = col_t3.selectbox("Orizzonte:", ["1mo", "3mo", "6mo", "1y", "2y", "5y"], index=2)

    if st.button("Aggiorna Grafico di Mercato", kind="primary") or f"stock_data_{ticker_symbol}" in st.session_state:
        with st.spinner("Recupero quotazioni live..."):
            try:
                stock = yf.Ticker(ticker_symbol)
                df_stock = stock.history(period=time_period)

                if df_stock.empty:
                    st.error("Nessun dato disponibile per questo simbolo.")
                else:
                    st.session_state[f"stock_data_{ticker_symbol}"] = True
                    last_price = df_stock['Close'].iloc[-1]
                    prev_price = df_stock['Close'].iloc[-2] if len(df_stock) > 1 else last_price
                    delta_pct = ((last_price - prev_price) / prev_price) * 100

                    m1, m2, m3, m4 = st.columns(4)
                    m1.metric("Prezzo", f"${last_price:,.2f}", f"{delta_pct:+.2f}%")
                    m2.metric("Max Periodo", f"${df_stock['High'].max():,.2f}")
                    m3.metric("Min Periodo", f"${df_stock['Low'].min():,.2f}")
                    m4.metric("Volume Seduta", f"{int(df_stock['Volume'].iloc[-1]):,}")

                    df_stock['SMA20'] = df_stock['Close'].rolling(window=20).mean()
                    df_stock['SMA50'] = df_stock['Close'].rolling(window=50).mean()

                    # Grafico con stile Claude (sfondo pulito e candele essenziali)
                    fig = go.Figure()
                    fig.add_trace(go.Candlestick(
                        x=df_stock.index, open=df_stock['Open'], high=df_stock['High'],
                        low=df_stock['Low'], close=df_stock['Close'], name="Prezzo",
                        increasing_line_color='#2A7E5E', decreasing_line_color='#C15F3D'
                    ))
                    fig.add_trace(go.Scatter(x=df_stock.index, y=df_stock['SMA20'], mode='lines', line=dict(color='#C1883D', width=1.5), name="SMA 20"))
                    fig.add_trace(go.Scatter(x=df_stock.index, y=df_stock['SMA50'], mode='lines', line=dict(color='#5B6B7C', width=1.5), name="SMA 50"))
                    fig.update_layout(
                        paper_bgcolor="#FAF9F5", plot_bgcolor="#FAF9F5",
                        font=dict(family="Inter", color="#383532"),
                        xaxis=dict(gridcolor="#ECE8DF", rangeslider_visible=False),
                        yaxis=dict(gridcolor="#ECE8DF"),
                        height=480, margin=dict(l=10, r=10, t=30, b=10)
                    )
                    st.plotly_chart(fig, use_container_width=True)

                    if st.button(f"Genera Valutazione Finanziaria su {ticker_symbol}"):
                        with st.spinner("Composizione analisi tecnica..."):
                            prompt_fin = (
                                f"Dati di mercato recenti per {ticker_symbol}:\n"
                                f"Prezzo: {last_price:.2f}$, Variazione: {delta_pct:.2f}%\n"
                                f"Tabella sedute recenti:\n{df_stock.tail(15)[['Open', 'High', 'Low', 'Close', 'Volume']].to_csv()}\n\n"
                                "Elabora una panoramica tecnica e quantitativa essenziale su supporto, resistenze e trend attuali."
                            )
                            res_fin = execute_ai_query("Sei un analista quantitativo di livello istituzionale.", prompt_fin, reasoning_choice, engine_preference)
                        st.markdown(res_fin["content"])
                        render_export_buttons(f"Analisi_{ticker_symbol}", res_fin["content"], f"fin_{ticker_symbol}")
            except Exception as e:
                st.error(f"Errore caricamento dati: {e}")

# ----------------------------------------------------------
# 3. ANALISI FILE
# ----------------------------------------------------------
with tab_docs:
    uploaded_file = st.file_uploader("Seleziona un documento (PDF, Word, Excel, Immagine):", type=["pdf", "docx", "xlsx", "xls", "csv", "png", "jpg", "jpeg"])
    if uploaded_file:
        parsed_data = parse_uploaded_file(uploaded_file)
        st.caption(f"Caricato: **{uploaded_file.name}** ({parsed_data.get('info')})")

        if parsed_data["type"] == "image":
            st.image(Image.open(uploaded_file), width=380)
            img_p = st.text_area("Cosa vuoi esaminare nell'immagine?", value="Estrai e analizza tutti i testi, dati e dettagli chiave visibili.")
            if st.button("Analizza Immagine", kind="primary"):
                with st.spinner("Gemini Vision al lavoro..."):
                    res_img = call_gemini_vision(parsed_data["b64"], parsed_data["mime"], img_p)
                st.markdown(res_img)
                render_export_buttons(f"Analisi_Img_{uploaded_file.name}", res_img, "img_exp")

        elif parsed_data["type"] == "dataframe":
            st.dataframe(parsed_data["df"].head(15), use_container_width=True)
            df_task = st.text_area("Istruzioni per i dati:", value="Sintetizza i punti chiave e le correlazioni emergenti da questo foglio.")
            if st.button("Elabora Dati", kind="primary"):
                with st.spinner("Analisi dataset..."):
                    res_df = execute_ai_query("Sei un Senior Data Analyst.", f"DATI:\n{parsed_data['text']}\n\nOBIETTIVO:\n{df_task}", reasoning_choice, engine_preference)
                st.markdown(res_df["content"])
                render_export_buttons(f"Dataset_{uploaded_file.name}", res_df["content"], "df_exp")

        elif parsed_data["type"] == "text":
            doc_task = st.text_area("Istruzioni per il documento:", value="Fornisci un riepilogo esecutivo chiaro, strutturato per punti salienti e azioni suggerite.")
            if st.button("Sintetizza Documento", kind="primary"):
                with st.spinner("Lettura del documento in corso..."):
                    res_doc = execute_ai_query("Sei un consulente di direzione.", f"TESTO:\n{parsed_data['text'][:16000]}\n\nISTRUZIONI:\n{doc_task}", reasoning_choice, engine_preference)
                st.markdown(res_doc["content"])
                render_export_buttons(f"Documento_{uploaded_file.name}", res_doc["content"], "doc_exp")

# ----------------------------------------------------------
# 4. YOUTUBE & VIDEO
# ----------------------------------------------------------
with tab_yt:
    yt_url = st.text_input("Link YouTube:", placeholder="https://www.youtube.com/watch?v=...")
    if yt_url:
        vid_id = extract_youtube_video_id(yt_url)
        if vid_id:
            c1, c2 = st.columns([1, 1])
            with c1:
                st.video(f"https://www.youtube.com/watch?v={vid_id}")
            with c2:
                yt_mode = st.radio("Operazione:", ["Mappa Capitoli con Minutaggi", "Domanda Specifica"])
                yt_question = st.text_input("Domanda:") if yt_mode == "Domanda Specifica" else ""
                btn_yt = st.button("Analizza Video", kind="primary", use_container_width=True)

            if btn_yt:
                with st.spinner("Download trascrizione..."):
                    t_text, err = get_youtube_transcript_with_timestamps(vid_id)
                if err:
                    st.error(err)
                else:
                    safe_t = t_text[:25000]
                    p_yt = f"Trascrizione video:\n{safe_t}\n\nCrea una scaletta cronologica con timestamp [MM:SS] e sintesi per capitoli." if yt_mode == "Mappa Capitoli con Minutaggi" else f"Trascrizione:\n{safe_t}\n\nRispondi citando il timestamp esatto a: {yt_question}"
                    with st.spinner("Composizione sintesi video..."):
                        res_yt = execute_ai_query("Sei un analista di contenuti multimediali.", p_yt, reasoning_choice, engine_preference)
                    st.markdown(res_yt["content"])
                    render_export_buttons(f"Video_{vid_id}", res_yt["content"], f"yt_{vid_id}")

# ----------------------------------------------------------
# 5. RICERCA WEB
# ----------------------------------------------------------
with tab_news:
    col_w1, col_w2, col_w3 = st.columns([4, 2, 2])
    q_web = col_w1.text_input("Argomento o quesito di ricerca:", placeholder="es. Novità modelli linguistici open-source")
    m_web = col_w2.selectbox("Sorgente:", ["Web Completo", "Ultime Notizie (RSS)"])
    read_full = st.checkbox("Leggi articoli completi (Scraper)", value=True)

    if col_w3.button("Esegui Ricerca", kind="primary", use_container_width=True):
        if q_web.strip():
            with st.spinner("Esplorazione web in corso..."):
                s_data = search_web_and_news(q_web, search_mode=m_web, read_full_articles=read_full, max_results=4)
            if s_data:
                blocks = [f"FONTE: {s['title']} ({s['link']})\nTESTO: {s.get('full_text') or s.get('snippet')}" for s in s_data]
                p_web = f"Quesito: '{q_web}'.\nFonti raccolte in tempo reale:\n" + "\n---\n".join(blocks) + "\n\nRedigi un'analisi oggettiva e dettagliata citando le fonti."
                with st.spinner("Composizione rapporto informativo..."):
                    res_web = execute_ai_query("Sei un ricercatore documentale esperto.", p_web, reasoning_choice, engine_preference)
                st.markdown(res_web["content"])
                render_export_buttons(f"Ricerca_{q_web[:25]}", res_web["content"], "web_exp")
            else:
                st.warning("Nessuna informazione reperita.")

# ----------------------------------------------------------
# 6. TEAM MULTI-AGENTE
# ----------------------------------------------------------
with tab_team:
    st.markdown("<p style='color:#6B6862; font-size:0.9rem;'>Collaborazione a tre agenti: Gemini analizza e raccoglie, Groq approfondisce tecnicamente con reasoning, il Reviewer formula il verdetto operativo finale.</p>", unsafe_allow_html=True)
    task_team = st.text_area("Obiettivo per il team:", placeholder="es. Piano strategico per la digitalizzazione dei processi d'ufficio con strumenti AI locali")
    
    if st.button("Avvia Sessione Multi-Agente", kind="primary"):
        if task_team.strip():
            with st.status("Fase 1: Raccolta panoramica (Gemini 2.5 Flash)...") as s1:
                r1 = execute_ai_query("Sei il Reporter. Raccogli e delinea i punti salienti del problema in modo chiaro.", task_team, reasoning_choice, "Google Gemini (gemini-2.5-flash)")
                s1.update(label="Fase 1 completata.", state="complete")
            st.markdown("##### 1. Panoramica del Reporter")
            st.markdown(r1["content"])

            with st.status("Fase 2: Analisi logica e tecnica (Groq 120B Reasoning)...") as s2:
                r2 = execute_ai_query("Sei il Senior Analyst. Esamina con rigore tecnico i punti emersi e definisci l'architettura logica.", r1["content"], reasoning_choice, "Groq (openai/gpt-oss-120b)")
                s2.update(label="Fase 2 completata.", state="complete")
            st.markdown("##### 2. Analisi Tecnica dell'Analyst")
            if r2.get("reasoning"):
                with st.expander("Processo logico Groq", expanded=False):
                    st.markdown(r2["reasoning"])
            st.markdown(r2["content"])

            with st.status("Fase 3: Revisione critica e piano d'azione...") as s3:
                r3 = execute_ai_query("Sei il Reviewer. Correggi eventuali criticità e stabilisci il piano operativo definitivo.", r2["content"], reasoning_choice, engine_preference)
                s3.update(label="Fase 3 completata.", state="complete")
            st.markdown("##### 3. Verdetto Finale")
            st.markdown(r3["content"])

            dossier = f"OBIETTIVO:\n{task_team}\n\n1. REPORTER:\n{r1['content']}\n\n2. ANALYST:\n{r2['content']}\n\n3. VERDETTO:\n{r3['content']}"
            render_export_buttons("Dossier_Team_AI", dossier, "team_exp")
