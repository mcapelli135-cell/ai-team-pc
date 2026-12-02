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
    page_title="Claude Studio PC",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================================
# VERO STILE CLAUDE DARK (ANTHROPIC GRAPHITE & TERRACOTTA)
# ==========================================================
CLAUDE_DARK_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

    /* 1. Sfondo generale e tipografia */
    html, body, [class*="css"], .stApp {
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
        background-color: #141413 !important;
        color: #ECEBE8 !important;
    }

    header[data-testid="stHeader"] {
        background-color: transparent !important;
    }

    /* 2. Barra Laterale Claude Dark */
    section[data-testid="stSidebar"] {
        background-color: #1A1A18 !important;
        border-right: 1px solid #282825 !important;
    }
    
    /* Risolve il bug delle scritte invisibili nei menu laterali */
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
    section[data-testid="stSidebar"] span,
    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] h3 {
        color: #EDEDEB !important;
        font-weight: 500 !important;
    }

    /* 3. Campi di input, menu a tendina e slider perfettamente integrati */
    .stTextInput input, .stTextArea textarea, [data-baseweb="select"] > div {
        background-color: #1E1E1C !important;
        color: #FFFFFF !important;
        border: 1px solid #33322E !important;
        border-radius: 8px !important;
    }
    .stTextInput input:focus, .stTextArea textarea:focus, [data-baseweb="select"] > div:focus-within {
        border-color: #D97757 !important;
        box-shadow: 0 0 0 1px #D97757 !important;
    }

    /* 4. Chat Input unificato */
    [data-testid="stChatInput"] {
        background-color: #1E1E1C !important;
        border: 1px solid #33322E !important;
        border-radius: 12px !important;
    }
    [data-testid="stChatInput"] textarea {
        color: #FFFFFF !important;
    }

    /* 5. Pulsante primario Terracotta Claude */
    .stButton > button[data-testid="baseButton-primary"] {
        background-color: #D97757 !important;
        border: 1px solid #D97757 !important;
        color: #FFFFFF !important;
        border-radius: 8px !important;
        font-weight: 500 !important;
        transition: all 0.2s ease !important;
    }
    .stButton > button[data-testid="baseButton-primary"]:hover {
        background-color: #C15F3D !important;
        border-color: #C15F3D !important;
    }

    /* 6. Pulsanti secondari */
    .stButton > button {
        background-color: #1E1E1C !important;
        border: 1px solid #33322E !important;
        color: #ECEBE8 !important;
        border-radius: 8px !important;
        font-weight: 500 !important;
        transition: all 0.2s ease !important;
    }
    .stButton > button:hover {
        border-color: #D97757 !important;
        color: #D97757 !important;
        background-color: #242421 !important;
    }

    /* 7. Schede (Tabs) orizzontali minimali */
    .stTabs [data-baseweb="tab-list"] {
        gap: 16px !important;
        border-bottom: 1px solid #282825 !important;
        background-color: transparent !important;
    }
    .stTabs [data-baseweb="tab"] {
        padding: 8px 12px !important;
        font-size: 0.90rem !important;
        font-weight: 500 !important;
        color: #8C887E !important;
        background-color: transparent !important;
        border-bottom: 2px solid transparent !important;
    }
    .stTabs [aria-selected="true"] {
        color: #ECEBE8 !important;
        font-weight: 600 !important;
        border-bottom: 2px solid #D97757 !important;
    }

    /* 8. Riquadri di espansione (Expander) */
    .streamlit-expanderHeader {
        background-color: #1E1E1C !important;
        border-radius: 8px !important;
        color: #EDEDEB !important;
        border: 1px solid #2D2C28 !important;
    }
    .streamlit-expanderContent {
        background-color: #181816 !important;
        border-left: 1px solid #2D2C28 !important;
        border-right: 1px solid #2D2C28 !important;
        border-bottom: 1px solid #2D2C28 !important;
        border-radius: 0 0 8px 8px !important;
    }

    /* 9. Box Stile 'Claude Thinking' */
    .claude-thinking {
        background-color: #1B1B19;
        border-left: 3px solid #D97757;
        padding: 12px 16px;
        margin: 10px 0 16px 0;
        border-radius: 0 8px 8px 0;
        font-size: 0.88rem;
        color: #BBB8AF;
        line-height: 1.5;
    }

    /* 10. Badge Modello */
    .model-badge {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.72rem;
        background: #242421;
        color: #9E9D96;
        padding: 3px 8px;
        border-radius: 6px;
        display: inline-block;
        margin-top: 6px;
        border: 1px solid #33322E;
    }

    /* 11. Card container con bordi puliti */
    [data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #1A1A18 !important;
        border: 1px solid #2B2A27 !important;
        border-radius: 12px !important;
    }
</style>
"""
st.markdown(CLAUDE_DARK_CSS, unsafe_allow_html=True)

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
        st.markdown("### Accesso Riservato Claude Studio")
        pwd_input = st.text_input("Password:", type="password")
        if st.button("Sblocca", type="primary"):
            if pwd_input == APP_PASSWORD:
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("Password errata.")
        st.stop()

# ==========================================================
# BACKEND MEMORIA E PROMEMORIA (GAS)
# ==========================================================
def call_gas_backend(action: str, payload_extra: dict = None):
    if not REMINDER_BACKEND_URL or not REMINDER_BACKEND_TOKEN:
        return {"ok": False, "error": "Credenziali Google Apps Script mancanti."}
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
        "MEMORIA A LUNGO TERMINE UTENTE (GOOGLE DRIVE):\n"
        f"{bullet_list}\n"
        "Tieni conto di queste preferenze personali in tutte le risposte future.\n"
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
    pdf.set_font("Helvetica", style="B", size=16)
    pdf.cell(0, 10, "Claude Studio - Executive Report", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.set_font("Helvetica", style="B", size=12)
    pdf.set_text_color(60, 60, 60)
    pdf.multi_cell(0, 8, f"Titolo: {title}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", style="I", size=9)
    pdf.set_text_color(120, 120, 120)
    now_str = datetime.datetime.now().strftime("%d/%m/%Y ore %H:%M")
    pdf.cell(0, 6, f"Data: {now_str}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.set_draw_color(220, 215, 205)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(5)
    pdf.set_font("Helvetica", size=10)
    pdf.set_text_color(35, 35, 35)
    clean_body = text_content.replace("’", "'").replace("“", '"').replace("”", '"').replace("–", "-")
    clean_body = re.sub(r"[^\x00-\xFF]", " ", clean_body)
    pdf.multi_cell(0, 6, clean_body)
    return bytes(pdf.output())

def create_docx_report(title: str, text_content: str) -> io.BytesIO:
    doc = docx.Document()
    doc.add_heading("Claude Studio - Executive Report", level=0)
    doc.add_paragraph(f"Oggetto: {title}", style="Intense Quote")
    now_str = datetime.datetime.now().strftime("%d/%m/%Y alle ore %H:%M")
    p_meta = doc.add_paragraph(f"Generato il: {now_str}")
    p_meta.runs[0].font.italic = True
    doc.add_heading("Report Analitico", level=1)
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
    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
    c_pdf, c_docx = st.columns(2)
    try:
        pdf_bytes = create_pdf_report(title, content)
        c_pdf.download_button(
            label="Scarica PDF",
            data=pdf_bytes,
            file_name=f"Report_{datetime.datetime.now().strftime('%Y%m%d_%H%M')}.pdf",
            mime="application/pdf",
            key=f"pdf_{unique_key}",
            use_container_width=True
        )
    except Exception:
        pass

    try:
        docx_bytes = create_docx_report(title, content)
        c_docx.download_button(
            label="Scarica Word (.docx)",
            data=docx_bytes.getvalue(),
            file_name=f"Report_{datetime.datetime.now().strftime('%Y%m%d_%H%M')}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            key=f"docx_{unique_key}",
            use_container_width=True
        )
    except Exception:
        pass

# ==========================================================
# CHIAMATE AI (SELETTORE MOTORI CON FAILOVER)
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
                return {"content": text, "reasoning": "", "engine": f"Gemini ({GEMINI_DEFAULT_MODEL})"}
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
    return "Impossibile analizzare l'immagine tramite Gemini."

def execute_ai_query(system_instruction, user_prompt, reasoning_effort="medium", engine_pref="Ibrido (Groq + Gemini Failover)"):
    full_system_instruction = system_instruction + build_memory_system_context()

    if "Gemini" in engine_pref and "Ibrido" not in engine_pref:
        res_gemini = call_gemini_api(user_prompt, full_system_instruction)
        if res_gemini and res_gemini["content"].strip():
            return res_gemini
        return {"content": "Errore: Connessione a Google Gemini non riuscita.", "reasoning": "", "engine": "None"}

    if "Groq" in engine_pref and "Ibrido" not in engine_pref:
        messages = [{"role": "system", "content": full_system_instruction}, {"role": "user", "content": user_prompt}]
        res_groq = call_groq_api(messages, reasoning_effort=reasoning_effort)
        if res_groq and res_groq["content"].strip():
            return res_groq
        return {"content": "Errore: Connessione a Groq non riuscita.", "reasoning": "", "engine": "None"}

    messages = [{"role": "system", "content": full_system_instruction}, {"role": "user", "content": user_prompt}]
    res = call_groq_api(messages, reasoning_effort=reasoning_effort)
    if res and res["content"].strip():
        return res
    res_gemini = call_gemini_api(user_prompt, full_system_instruction)
    if res_gemini and res_gemini["content"].strip():
        return res_gemini
    return {"content": "Attenzione: tutte le chiavi Groq e Gemini sono esaurite.", "reasoning": "", "engine": "None"}

# ==========================================================
# PARSER PER FILE E YOUTUBE
# ==========================================================
def parse_uploaded_file(uploaded_file):
    fname = uploaded_file.name.lower()
    if fname.endswith(".pdf"):
        reader = PdfReader(uploaded_file)
        full_text = [f"--- Pagina {idx+1} ---\n{p.extract_text()}" for idx, p in enumerate(reader.pages) if p.extract_text()]
        return {"type": "text", "text": "\n\n".join(full_text), "info": f"PDF ({len(reader.pages)} pagine)"}
    elif fname.endswith(".docx"):
        doc = docx.Document(uploaded_file)
        full_text = [p.text for p in doc.paragraphs if p.text.strip()]
        return {"type": "text", "text": "\n\n".join(full_text), "info": f"Word ({len(full_text)} paragrafi)"}
    elif fname.endswith((".xlsx", ".xls", ".csv")):
        df = pd.read_csv(uploaded_file) if fname.endswith(".csv") else pd.read_excel(uploaded_file)
        buffer = io.StringIO()
        df.info(buf=buffer)
        summary = f"STRUTTURA ({df.shape[0]}x{df.shape[1]}):\n{buffer.getvalue()}\nSTATISTICHE:\n{df.describe(include='all').to_string()}\nCAMPIONE:\n{df.head(40).to_csv(index=False)}"
        return {"type": "dataframe", "df": df, "text": summary, "info": f"Tabella ({df.shape[0]} righe x {df.shape[1]} colonne)"}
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
            return None, f"Trascrizione non disponibile: {err}"

# ==========================================================
# WEB SEARCH & ARTICOLI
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
# SIDEBAR NITIDA & PROFESSIONALE
# ==========================================================
with st.sidebar:
    st.markdown("### Configurazione")
    
    engine_preference = st.selectbox(
        "Modello di Calcolo",
        [
            "Ibrido (Groq + Gemini Failover)",
            "Google Gemini (gemini-2.5-flash)",
            "Groq (openai/gpt-oss-120b)"
        ],
        index=0
    )

    reasoning_choice = st.select_slider(
        "Ragionamento Groq (Reasoning)",
        options=["low", "medium", "high"],
        value="medium"
    )

    st.markdown("<hr style='border:none; border-top:1px solid #282825; margin: 16px 0;'>", unsafe_allow_html=True)

    with st.expander(f"🧠 Memoria a Lungo Termine ({len(st.session_state.memories)})", expanded=False):
        if st.session_state.memories:
            for mem in st.session_state.memories:
                c1, c2 = st.columns([5, 1])
                c1.markdown(f"<div style='font-size:0.85rem; color:#EDEDEB;'>• {mem.get('note')}</div><div style='font-size:0.75rem; color:#8C887E;'>{mem.get('date')}</div>", unsafe_allow_html=True)
                if c2.button("✕", key=f"del_mem_{mem.get('id')}", help="Elimina"):
                    delete_long_term_memory(mem.get('id'))
                    refresh_memories()
                    st.rerun()
        else:
            st.caption("Nessuna nota permanente. Scrivi 'Ricordati che...' in chat.")

        new_m = st.text_input("Aggiungi ricordo manuale:", key="new_m_input")
        if st.button("Salva Ricordo", key="btn_add_mem", use_container_width=True):
            if new_m.strip():
                save_long_term_memory(new_m.strip())
                refresh_memories()
                st.rerun()

    with st.expander("⏰ Promemoria Telegram", expanded=False):
        rems = fetch_active_reminders()
        if rems:
            for r in rems:
                c1, c2 = st.columns([4, 1])
                c1.markdown(f"<div style='font-size:0.85rem; color:#EDEDEB;'><b>{r.get('message')}</b></div><div style='font-size:0.75rem; color:#8C887E;'>{r.get('due_time')}</div>", unsafe_allow_html=True)
                if c2.button("✕", key=f"del_rem_{r.get('id')}", help="Elimina"):
                    delete_reminder(r.get('id'))
                    st.rerun()
        else:
            st.caption("Nessun promemoria in sospeso.")

# ==========================================================
# INTESTAZIONE PRINCIPALE
# ==========================================================
st.markdown("""
<div style="display:flex; justify-content:space-between; align-items:center; padding-bottom:12px; margin-bottom:16px; border-bottom:1px solid #282825;">
    <h2 style="margin:0; font-weight:600; font-size:1.45rem; color:#EDEDEB; letter-spacing:-0.02em;">Claude Studio</h2>
    <span style="font-size:0.80rem; background:#242421; color:#D97757; border:1px solid #33322E; padding:4px 10px; border-radius:6px; font-weight:600;">WORKSPACE PC</span>
</div>
""", unsafe_allow_html=True)

# ==========================================================
# SCHEDE PRINCIPALI
# ==========================================================
tab_chat, tab_market, tab_docs, tab_yt, tab_news, tab_team = st.tabs([
    "Chat", 
    "Mercati Live", 
    "Analisi File", 
    "Video Intelligence", 
    "Web Search", 
    "Team Multi-Agente"
])

# ----------------------------------------------------------
# 1. TAB CHAT
# ----------------------------------------------------------
with tab_chat:
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []

    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]):
            if msg.get("reasoning"):
                st.markdown(f"<div class='claude-thinking'><b>Processo di pensiero:</b><br>{msg['reasoning']}</div>", unsafe_allow_html=True)
            st.markdown(msg["content"])
            if msg.get("engine"):
                st.markdown(f"<span class='model-badge'>{msg['engine']}</span>", unsafe_allow_html=True)

    user_query = st.chat_input("Scrivi a Claude, imposta un promemoria o dì 'Ricordati che...'")
    if user_query:
        st.session_state.chat_messages.append({"role": "user", "content": user_query})
        with st.chat_message("user"):
            st.markdown(user_query)

        # Ricordo permanente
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

        # Promemoria
        elif any(k in user_query.lower() for k in ["ricordami", "promemoria"]):
            due_dt, task = parse_reminder_nlp(user_query)
            if due_dt:
                schedule_reminder(due_dt, task)
                reply = f"Promemoria programmato con successo.\n\n- **Attività:** {task}\n- **Scadenza:** `{due_dt.strftime('%d/%m/%Y alle %H:%M')}`\nNotifica in arrivo su Telegram Desktop."
            else:
                resp = execute_ai_query("Sei un assistente per professionisti.", user_query, reasoning_choice, engine_preference)
                reply = resp["content"]
            with st.chat_message("assistant"): st.markdown(reply)
            st.session_state.chat_messages.append({"role": "assistant", "content": reply, "engine": "Reminder System"})
        else:
            with st.chat_message("assistant"):
                with st.spinner("Claude sta elaborando..."):
                    resp = execute_ai_query("Sei Claude Workspace, un assistente AI calmo, profondo, rigoroso e sintetico.", user_query, reasoning_choice, engine_preference)
                    if resp.get("reasoning"):
                        st.markdown(f"<div class='claude-thinking'><b>Processo di pensiero:</b><br>{resp['reasoning']}</div>", unsafe_allow_html=True)
                    st.markdown(resp["content"])
                    st.markdown(f"<span class='model-badge'>{resp['engine']}</span>", unsafe_allow_html=True)
                    st.session_state.chat_messages.append(resp)

# ----------------------------------------------------------
# 2. TAB MERCATI LIVE
# ----------------------------------------------------------
with tab_market:
    with st.container(border=True):
        col_t1, col_t2, col_t3 = st.columns([3, 2, 2])
        preset_choice = col_t1.selectbox(
            "Asset di Mercato",
            [
                "Nvidia (NVDA)", "Apple (AAPL)", "Tesla (TSLA)", "Microsoft (MSFT)",
                "Bitcoin (BTC-USD)", "Ethereum (ETH-USD)", "Solana (SOL-USD)",
                "Oro (GC=F)", "Petrolio (CL=F)", "EUR/USD (EURUSD=X)", "Altro Ticker"
            ]
        )
        ticker_symbol = col_t2.text_input("Ticker Yahoo:", value="AMZN").upper().strip() if preset_choice == "Altro Ticker" else preset_choice.split("(")[-1].replace(")", "").strip()
        time_period = col_t3.selectbox("Orizzonte Temporale", ["1mo", "3mo", "6mo", "1y", "2y", "5y"], index=2)

        btn_stock = st.button("Aggiorna Grafico", type="primary", use_container_width=True)

    if btn_stock or f"stock_data_{ticker_symbol}" in st.session_state:
        with st.spinner("Recupero dati mercato..."):
            try:
                stock = yf.Ticker(ticker_symbol)
                df_stock = stock.history(period=time_period)

                if df_stock.empty:
                    st.error(f"Nessun dato per il simbolo {ticker_symbol}.")
                else:
                    st.session_state[f"stock_data_{ticker_symbol}"] = True
                    last_price = df_stock['Close'].iloc[-1]
                    prev_price = df_stock['Close'].iloc[-2] if len(df_stock) > 1 else last_price
                    delta_pct = ((last_price - prev_price) / prev_price) * 100

                    c_m1, c_m2, c_m3, c_m4 = st.columns(4)
                    c_m1.metric("Prezzo", f"${last_price:,.2f}", f"{delta_pct:+.2f}%")
                    c_m2.metric("Max Periodo", f"${df_stock['High'].max():,.2f}")
                    c_m3.metric("Min Periodo", f"${df_stock['Low'].min():,.2f}")
                    c_m4.metric("Volume Seduta", f"{int(df_stock['Volume'].iloc[-1]):,}")

                    df_stock['SMA20'] = df_stock['Close'].rolling(window=20).mean()
                    df_stock['SMA50'] = df_stock['Close'].rolling(window=50).mean()

                    # Grafico Plotly scuro perfettamente intonato a Claude Dark
                    fig = go.Figure()
                    fig.add_trace(go.Candlestick(
                        x=df_stock.index, open=df_stock['Open'], high=df_stock['High'],
                        low=df_stock['Low'], close=df_stock['Close'], name="Prezzo",
                        increasing_line_color='#34D399', decreasing_line_color='#D97757'
                    ))
                    fig.add_trace(go.Scatter(x=df_stock.index, y=df_stock['SMA20'], mode='lines', line=dict(color='#FBBF24', width=1.5), name="SMA 20"))
                    fig.add_trace(go.Scatter(x=df_stock.index, y=df_stock['SMA50'], mode='lines', line=dict(color='#60A5FA', width=1.5), name="SMA 50"))
                    fig.update_layout(
                        paper_bgcolor="#141413", plot_bgcolor="#141413",
                        font=dict(family="Plus Jakarta Sans", color="#ECEBE8"),
                        xaxis=dict(gridcolor="#282825", rangeslider_visible=False),
                        yaxis=dict(gridcolor="#282825"),
                        height=460, margin=dict(l=10, r=10, t=20, b=10)
                    )
                    st.plotly_chart(fig, use_container_width=True)

                    if st.button(f"Genera Report Tecnico su {ticker_symbol}", type="primary"):
                        with st.spinner("Analisi in corso..."):
                            prompt_fin = (
                                f"Dati di mercato per {ticker_symbol}:\nPrezzo: {last_price:.2f}$, Variazione: {delta_pct:.2f}%\n"
                                f"Ultime sedute:\n{df_stock.tail(15)[['Open', 'High', 'Low', 'Close', 'Volume']].to_csv()}\n\n"
                                "Svolgi una valutazione oggettiva su trend, livelli di supporto, resistenza e indicatori."
                            )
                            res_fin = execute_ai_query("Sei un Quantitative Financial Analyst esperto.", prompt_fin, reasoning_choice, engine_preference)
                        st.markdown(res_fin["content"])
                        render_export_buttons(f"Analisi_{ticker_symbol}", res_fin["content"], f"fin_{ticker_symbol}")
            except Exception as e:
                st.error(f"Errore caricamento dati: {e}")

# ----------------------------------------------------------
# 3. TAB ANALISI DOCUMENTI
# ----------------------------------------------------------
with tab_docs:
    uploaded_file = st.file_uploader("Trascina qui un file da analizzare:", type=["pdf", "docx", "xlsx", "xls", "csv", "png", "jpg", "jpeg"])
    if uploaded_file:
        parsed_data = parse_uploaded_file(uploaded_file)
        st.caption(f"Documento caricato: **{uploaded_file.name}** ({parsed_data.get('info')})")

        if parsed_data["type"] == "image":
            st.image(Image.open(uploaded_file), width=360)
            img_p = st.text_area("Cosa vuoi che l'AI analizzi nell'immagine?", value="Estrai e descrivi testi, dati numerici e dettagli chiave.")
            if st.button("Analizza Immagine", type="primary"):
                with st.spinner("Gemini Vision in corso..."):
                    res_img = call_gemini_vision(parsed_data["b64"], parsed_data["mime"], img_p)
                st.markdown(res_img)
                render_export_buttons(f"Analisi_Img_{uploaded_file.name}", res_img, "img_exp")

        elif parsed_data["type"] == "dataframe":
            st.dataframe(parsed_data["df"].head(15), use_container_width=True)
            df_task = st.text_area("Cosa calcolare sui dati?", value="Sintetizza i punti chiave, trend e anomalie di questa tabella.")
            if st.button("Elabora Dati", type="primary"):
                with st.spinner("Analisi dati in corso..."):
                    res_df = execute_ai_query("Sei un Senior Data Analyst.", f"DATI:\n{parsed_data['text']}\n\nOBIETTIVO:\n{df_task}", reasoning_choice, engine_preference)
                st.markdown(res_df["content"])
                render_export_buttons(f"Dataset_{uploaded_file.name}", res_df["content"], "df_exp")

        elif parsed_data["type"] == "text":
            doc_task = st.text_area("Istruzioni sul documento:", value="Fornisci una sintesi esecutiva strutturata per punti chiave e conclusioni operative.")
            if st.button("Analizza Documento", type="primary"):
                with st.spinner("Lettura documento..."):
                    res_doc = execute_ai_query("Sei un consulente aziendale senior.", f"TESTO:\n{parsed_data['text'][:16000]}\n\nISTRUZIONI:\n{doc_task}", reasoning_choice, engine_preference)
                st.markdown(res_doc["content"])
                render_export_buttons(f"Documento_{uploaded_file.name}", res_doc["content"], "doc_exp")

# ----------------------------------------------------------
# 4. TAB VIDEO INTELLIGENCE
# ----------------------------------------------------------
with tab_yt:
    yt_url = st.text_input("Indirizzo video YouTube:", placeholder="https://www.youtube.com/watch?v=...")
    if yt_url:
        vid_id = extract_youtube_video_id(yt_url)
        if vid_id:
            c1, c2 = st.columns([1, 1])
            with c1:
                st.video(f"https://www.youtube.com/watch?v={vid_id}")
            with c2:
                yt_mode = st.radio("Operazione:", ["Capitoli con Minutaggi e Sintesi", "Domanda Mirata"])
                yt_question = st.text_input("Qual è la tua domanda?") if yt_mode == "Domanda Mirata" else ""
                btn_yt = st.button("Analizza Contenuto Video", type="primary", use_container_width=True)

            if btn_yt:
                with st.spinner("Estrazione trascrizione video..."):
                    t_text, err = get_youtube_transcript_with_timestamps(vid_id)
                if err:
                    st.error(err)
                else:
                    safe_t = t_text[:25000]
                    p_yt = f"Trascrizione video:\n{safe_t}\n\nCrea una scaletta cronologica con timestamp [MM:SS] e sintesi per capitoli." if yt_mode == "Capitoli con Minutaggi e Sintesi" else f"Trascrizione:\n{safe_t}\n\nRispondi citando il timestamp esatto [MM:SS] a: {yt_question}"
                    with st.spinner("Sintesi video in corso..."):
                        res_yt = execute_ai_query("Sei un analista di contenuti multimediali.", p_yt, reasoning_choice, engine_preference)
                    st.markdown(res_yt["content"])
                    render_export_buttons(f"Video_{vid_id}", res_yt["content"], f"yt_{vid_id}")

# ----------------------------------------------------------
# 5. TAB WEB SEARCH
# ----------------------------------------------------------
with tab_news:
    with st.container(border=True):
        col_w1, col_w2, col_w3 = st.columns([4, 2, 2])
        q_web = col_w1.text_input("Cosa vuoi cercare sul Web?", placeholder="es. Ultime scoperte intelligenza artificiale")
        m_web = col_w2.selectbox("Modalità Ricerca", ["Web Completo", "Ultime Notizie (RSS)"])
        read_full = st.checkbox("Scraper testo integrale pagine", value=True)
        btn_search = col_w3.button("Avvia Ricerca Web", type="primary", use_container_width=True)

    if btn_search:
        if q_web.strip():
            with st.spinner("Esplorazione web e lettura fonti..."):
                s_data = search_web_and_news(q_web, search_mode=m_web, read_full_articles=read_full, max_results=4)
            if s_data:
                blocks = [f"FONTE: {s['title']} ({s['link']})\nTESTO: {s.get('full_text') or s.get('snippet')}" for s in s_data]
                p_web = f"Quesito: '{q_web}'.\nFonti raccolte live:\n" + "\n---\n".join(blocks) + "\n\nRedigi un'analisi oggettiva e dettagliata citando le fonti."
                with st.spinner("Redazione report informativo..."):
                    res_web = execute_ai_query("Sei un ricercatore documentale senior.", p_web, reasoning_choice, engine_preference)
                st.markdown(res_web["content"])
                render_export_buttons(f"Ricerca_{q_web[:25]}", res_web["content"], "web_exp")
            else:
                st.warning("Nessun dato trovato sul web.")

# ----------------------------------------------------------
# 6. TAB TEAM MULTI-AGENTE
# ----------------------------------------------------------
with tab_team:
    st.markdown("<p style='color:#9E9D96; font-size:0.90rem;'>Tre agenti specializzati collaborano: Gemini raccoglie la panoramica, Groq 120B approfondisce con reasoning logico, il Reviewer formula il verdetto finale operativo.</p>", unsafe_allow_html=True)
    task_team = st.text_area("Compito per il Team Multi-Agente:", placeholder="es. Strategia operativa per creare una società di software B2B")
    
    if st.button("Avvia Collaborazione Agenti", type="primary"):
        if task_team.strip():
            with st.status("Fase 1: Panoramica (Gemini 2.5 Flash)...") as s1:
                r1 = execute_ai_query("Sei il Reporter. Raccogli e delinea i punti salienti del problema in modo chiaro.", task_team, reasoning_choice, "Google Gemini (gemini-2.5-flash)")
                s1.update(label="Fase 1 completata.", state="complete")
            st.markdown("##### 1. Panoramica del Reporter")
            st.markdown(r1["content"])

            with st.status("Fase 2: Analisi Tecnica (Groq 120B Reasoning)...") as s2:
                r2 = execute_ai_query("Sei il Senior Analyst. Esamina con rigore logico i punti emersi.", r1["content"], reasoning_choice, "Groq (openai/gpt-oss-120b)")
                s2.update(label="Fase 2 completata.", state="complete")
            st.markdown("##### 2. Analisi Tecnica dell'Analyst")
            if r2.get("reasoning"):
                st.markdown(f"<div class='claude-thinking'><b>Ragionamento Analyst:</b><br>{r2['reasoning']}</div>", unsafe_allow_html=True)
            st.markdown(r2["content"])

            with st.status("Fase 3: Revisione Finale...") as s3:
                r3 = execute_ai_query("Sei il Reviewer. Correggi eventuali criticità e stabilisci il piano finale.", r2["content"], reasoning_choice, engine_preference)
                s3.update(label="Fase 3 completata.", state="complete")
            st.markdown("##### 3. Verdetto Finale")
            st.markdown(r3["content"])

            dossier = f"OBIETTIVO:\n{task_team}\n\n1. REPORTER:\n{r1['content']}\n\n2. ANALYST:\n{r2['content']}\n\n3. VERDETTO:\n{r3['content']}"
            render_export_buttons("Dossier_Team_AI", dossier, "team_exp")
