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
# GENERAZIONE REPORT: EXPORT IN PDF & WORD (.DOCX)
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
    pdf.cell(0, 6, f"Data generazione: {now_str} | Sistema Multi-Agente PC", new_x="LMARGIN", new_y="NEXT")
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
# POTENZIAMENTO 4: YOUTUBE & VIDEO INTELLIGENCE
# ==========================================================
def extract_youtube_video_id(url: str):
    """Estrae l'ID univoco di 11 caratteri da qualsiasi link YouTube."""
    pattern = r"(?:v=|\/|youtu\.be\/|embed\/)([0-9A-Za-z_-]{11})"
    match = re.search(pattern, url.strip())
    return match.group(1) if match else None

def get_youtube_transcript_with_timestamps(video_id: str):
    """Scarica la trascrizione completa del video con indicazione dei minuti e secondi."""
    try:
        transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
        # Prova a prendere italiano o inglese, manuale o auto-generato
        try:
            transcript = transcript_list.find_transcript(['it', 'en', 'es', 'fr', 'de'])
        except Exception:
            transcript = transcript_list.find_generated_transcript(['it', 'en', 'es', 'fr', 'de'])
            
        data = transcript.fetch()
        formatted_lines = []
        for entry in data:
            start_sec = int(entry.get('start', 0))
            minutes = start_sec // 60
            seconds = start_sec % 60
            time_str = f"{minutes:02d}:{seconds:02d}"
            text = entry.get('text', '').strip()
            formatted_lines.append(f"[{time_str}] {text}")
        return "\n".join(formatted_lines), None
    except Exception as e:
        # Fallback diretto con get_transcript
        try:
            data = YouTubeTranscriptApi.get_transcript(video_id, languages=['it', 'en'])
            formatted_lines = []
            for entry in data:
                start_sec = int(entry.get('start', 0))
                minutes = start_sec // 60
                seconds = start_sec % 60
                time_str = f"{minutes:02d}:{seconds:02d}"
                text = entry.get('text', '').strip()
                formatted_lines.append(f"[{time_str}] {text}")
            return "\n".join(formatted_lines), None
        except Exception as err:
            return None, f"Trascrizione non disponibile per questo video (potrebbe avere i sottotitoli disabilitati dall'autore). Dettagli: {err}"

# ==========================================================
# PARSER PER FILE E DOCUMENTI (PDF, WORD, EXCEL, IMG)
# ==========================================================
def parse_uploaded_file(uploaded_file):
    fname = uploaded_file.name.lower()
    if fname.endswith(".pdf"):
        reader = PdfReader(uploaded_file)
        full_text = []
        for idx, page in enumerate(reader.pages):
            txt = page.extract_text()
            if txt:
                full_text.append(f"--- Pagina {idx+1} ---\n{txt}")
        return {"type": "text", "text": "\n\n".join(full_text), "info": f"PDF con {len(reader.pages)} pagine"}

    elif fname.endswith(".docx"):
        doc = docx.Document(uploaded_file)
        full_text = [p.text for p in doc.paragraphs if p.text.strip()]
        return {"type": "text", "text": "\n\n".join(full_text), "info": f"Documento Word con {len(full_text)} paragrafi"}

    elif fname.endswith((".xlsx", ".xls", ".csv")):
        df = pd.read_csv(uploaded_file) if fname.endswith(".csv") else pd.read_excel(uploaded_file)
        buffer = io.StringIO()
        df.info(buf=buffer)
        schema_info = buffer.getvalue()
        sample_csv = df.head(50).to_csv(index=False)
        summary = (
            f"STRUTTURA DATI ({df.shape[0]} righe, {df.shape[1]} colonne):\n"
            f"{schema_info}\n\n"
            f"DESCRIZIONE STATISTICA:\n{df.describe(include='all').to_string()}\n\n"
            f"CAMPIONE DATI (Prime 50 righe):\n{sample_csv}"
        )
        return {"type": "dataframe", "df": df, "text": summary, "info": f"Tabella con {df.shape[0]} righe e {df.shape[1]} colonne"}

    elif fname.endswith((".png", ".jpg", ".jpeg", ".webp")):
        img_bytes = uploaded_file.getvalue()
        b64_img = base64.b64encode(img_bytes).decode("utf-8")
        mime = uploaded_file.type or "image/jpeg"
        return {"type": "image", "b64": b64_img, "mime": mime, "info": f"Immagine ({fname})"}

    else:
        try:
            return {"type": "text", "text": uploaded_file.getvalue().decode("utf-8"), "info": "File di Testo"}
        except Exception:
            return {"type": "unknown", "text": "", "info": "Formato non supportato"}

# ==========================================================
# CHIAMATE AI (GROQ, GEMINI E VISIONE)
# ==========================================================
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
    return "⚠️ Errore nell'analisi dell'immagine: chiavi Gemini non disponibili."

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

def execute_ai_query(system_instruction, user_prompt, reasoning_effort="medium"):
    full_system_instruction = system_instruction + build_memory_system_context()
    messages = [
        {"role": "system", "content": full_system_instruction},
        {"role": "user", "content": user_prompt}
    ]
    res = call_groq_api(messages, reasoning_effort=reasoning_effort)
    if res and res["content"].strip():
        return res
    res_gemini = call_gemini_api(user_prompt, full_system_instruction)
    if res_gemini and res_gemini["content"].strip():
        return res_gemini
    return {"content": "⚠️ Connessione non riuscita su Groq e Gemini.", "reasoning": "", "engine": "None"}

# ==========================================================
# WEB SEARCH & LETTURA ARTICOLI
# ==========================================================
def extract_full_article_text(url: str, max_chars=4000) -> str:
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        resp = requests.get(url, headers=headers, timeout=8)
        if resp.status_code != 200: return ""
        soup = bs4.BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        paragraphs = [p.get_text().strip() for p in soup.find_all("p") if len(p.get_text().strip()) > 35]
        full_text = "\n\n".join(paragraphs)
        return full_text[:max_chars] if len(full_text) > max_chars else full_text
    except Exception:
        return ""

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
        except Exception:
            pass
    return results

# ==========================================================
# INTERFACCIA UTENTE PRINCIPALE
# ==========================================================
st.sidebar.title("⚡ Control Room PC")

reasoning_choice = st.sidebar.select_slider(
    "Profondità Reasoning (Groq):",
    options=["low", "medium", "high"],
    value="medium"
)

# 1. PANNELLO MEMORIA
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

    new_m = st.text_input("Aggiungi ricordo manuale:", key="new_m_input")
    if st.button("➕ Salva Ricordo", key="btn_add_mem"):
        if new_m.strip():
            save_long_term_memory(new_m.strip())
            refresh_memories()
            st.rerun()

# 2. PANNELLO PROMEMORIA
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
tab_chat, tab_docs, tab_yt, tab_news, tab_team = st.tabs([
    "💬 Chat & Assistente", 
    "📁 Analisi File & Report", 
    "🎥 YouTube & Video Intelligence",
    "🌐 Web Search & Articoli", 
    "👥 Team Multi-Agente"
])

# ----------------------------------------------------------
# TAB 1: CHAT UNIFICATA CON MEMORIA E PROMEMORIA
# ----------------------------------------------------------
with tab_chat:
    st.subheader("Assistente PC con Memoria Permanente")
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

    user_query = st.chat_input("Scrivi un messaggio, chiedi un promemoria o di' 'Ricordati che...'")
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
            reply = f"🧠 **Memorizzato nel tuo database su Google Drive:** *«{fact}»*."
            with st.chat_message("assistant"): st.markdown(reply)
            st.session_state.chat_messages.append({"role": "assistant", "content": reply, "engine": "Memory Storage"})
            st.rerun()

        elif any(k in user_query.lower() for k in ["ricordami", "promemoria"]):
            due_dt, task = parse_reminder_nlp(user_query)
            if due_dt:
                schedule_reminder(due_dt, task)
                reply = f"⏰ **Promemoria salvato!**\n\n📌 **Attività:** {task}\n📅 **Scadenza:** `{due_dt.strftime('%d/%m/%Y alle %H:%M')}`\nNotifica su Telegram Desktop garantita."
            else:
                resp = execute_ai_query("Sei un assistente personale per PC.", user_query, reasoning_choice)
                reply = resp["content"]
            with st.chat_message("assistant"): st.markdown(reply)
            st.session_state.chat_messages.append({"role": "assistant", "content": reply, "engine": "Reminder System"})
        else:
            with st.chat_message("assistant"):
                with st.spinner("Elaborazione con reasoning..."):
                    resp = execute_ai_query("Sei un assistente AI avanzato per PC con memoria permanente.", user_query, reasoning_choice)
                    if resp.get("reasoning"):
                        with st.expander("💭 Processo logico", expanded=False):
                            st.markdown(resp["reasoning"])
                    st.markdown(resp["content"])
                    st.caption(f"⚡ `{resp['engine']}`")
                    st.session_state.chat_messages.append(resp)

# ----------------------------------------------------------
# TAB 2: ANALISI DOCUMENTI (PDF, DOCX, EXCEL, IMG) + EXPORT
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
            
            if st.button("🔍 Analizza Immagine con Visione AI", key="btn_analyze_img"):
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
                    res_df = execute_ai_query("Sei un Senior Data Analyst esperto in Excel e modelli statistici.", prompt, reasoning_choice)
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
                    res_doc = execute_ai_query("Sei un Consulente Esecutivo esperto nell'analisi e sintesi di contratti e documenti aziendali.", prompt, reasoning_choice)
                st.markdown("### 📑 Report Esecutivo sul Documento")
                st.markdown(res_doc["content"])
                render_export_buttons(f"Analisi Documento: {uploaded_file.name}", res_doc["content"], "doc_exp")

# ----------------------------------------------------------
# TAB 3: POTENZIAMENTO 4 - YOUTUBE & VIDEO INTELLIGENCE
# ----------------------------------------------------------
with tab_yt:
    st.subheader("🎥 YouTube & Podcast Intelligence")
    st.markdown("Incolla l'indirizzo di qualsiasi video YouTube per estrarne il testo, creare riassunti suddivisi in capitoli con **minutaggi precisi (timestamp)** e fare domande sul contenuto.")

    yt_url = st.text_input("Incolla qui il link di YouTube:", placeholder="es. https://www.youtube.com/watch?v=... oppure https://youtu.be/...")

    if yt_url:
        vid_id = extract_youtube_video_id(yt_url)
        if not vid_id:
            st.error("Link YouTube non riconosciuto. Verifica che contenga un indirizzo valido.")
        else:
            col_video, col_info = st.columns([1, 1])
            with col_video:
                st.video(f"https://www.youtube.com/watch?v=s_{vid_id}" if "s_" in vid_id else f"https://www.youtube.com/watch?v={vid_id}")
            
            with col_info:
                st.markdown("#### Opzioni di Analisi Video")
                yt_action = st.radio(
                    "Cosa vuoi elaborare?",
                    ["Mappa Capitoli con Minutaggi (Timestamp) & Sintesi Esecutiva", "Fai una Domanda Specifica sul Video"]
                )
                custom_yt_question = ""
                if yt_action == "Fai una Domanda Specifica sul Video":
                    custom_yt_question = st.text_input("Qual è la tua domanda sul video?", placeholder="es. Cosa dice l'oratore riguardo alla gestione del rischio?")

                btn_yt_run = st.button("🚀 Elabora Contenuto Video", key="btn_yt_analyze", use_container_width=True)

            if btn_yt_run:
                with st.spinner("Estrazione della trascrizione completa dal video in corso..."):
                    transcript_text, err = get_youtube_transcript_with_timestamps(vid_id)

                if err:
                    st.error(err)
                else:
                    st.success("✅ Trascrizione estratta con successo!")
                    
                    with st.expander("📜 Trascrizione Integrale con Minutaggi", expanded=False):
                        st.text_area("Testo completo:", transcript_text, height=220)

                    # Troncamento di sicurezza se il video dura oltre 2 ore
                    safe_transcript = transcript_text[:25000]

                    if yt_action == "Mappa Capitoli con Minutaggi (Timestamp) & Sintesi Esecutiva":
                        prompt_yt = (
                            f"Ecco la trascrizione completa di un video YouTube con i relativi minutaggi [MM:SS]:\n\n"
                            f"{safe_transcript}\n\n"
                            "COMPITO:\n"
                            "1. SINTESI ESECUTIVA: Spiega in 4-5 punti chiari e approfonditi di cosa parla il video.\n"
                            "2. MAPPA DEI CAPITOLI CON MINUTAGGI (TIMESTAMPS): Crea una scaletta cronologica ordinata con i timestamp precisi (es. `[04:20] - Titolo capitolo`) e una sintesi di ciò che viene spiegato in quel blocco.\n"
                            "3. PUNTI CHIAVE E CONCLUSIONI: Elenca le lezioni pratiche o le conclusioni finali più importanti emerse."
                        )
                        with st.spinner("Il Team AI sta analizzando i capitoli e i minutaggi..."):
                            res_yt = execute_ai_query("Sei un Analista Video e Podcast senior esperto nella creazione di note operative e sintesi cronologiche.", prompt_yt, reasoning_choice)

                        st.markdown("### 📊 Report Cronologico del Video")
                        if res_yt.get("reasoning"):
                            with st.expander("💭 Processo di Ragionamento", expanded=False):
                                st.markdown(res_yt["reasoning"])
                        st.markdown(res_yt["content"])
                        render_export_buttons(f"Analisi Video YouTube {vid_id}", res_yt["content"], "yt_report_exp")

                    else:
                        prompt_yt_q = (
                            f"Ecco la trascrizione con i minutaggi [MM:SS] di un video YouTube:\n\n"
                            f"{safe_transcript}\n\n"
                            f"DOMANDA DELL'UTENTE: {custom_yt_question}\n\n"
                            "Rispondi in modo esaustivo basandoti esclusivamente sul testo del video. "
                            "Indica sempre a quale minuto e secondo [MM:SS] l'argomento viene trattato dall'oratore."
                        )
                        with st.spinner("Ricerca della risposta nei minutaggi del video..."):
                            res_yt_q = execute_ai_query("Sei un Assistente esperto nell'estrazione mirata di informazioni da video e lezioni.", prompt_yt_q, reasoning_choice)

                        st.markdown("### 🎯 Risposta alla Domanda sul Video")
                        st.markdown(res_yt_q["content"])
                        render_export_buttons(f"Risposta Video: {custom_yt_question[:30]}", res_yt_q["content"], "yt_q_exp")

# ----------------------------------------------------------
# TAB 4: WEB SEARCH & LETTORE INTEGRALE ARTICOLI + EXPORT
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
                        if s.get("full_text"):
                            st.caption(f"Articolo estratto: {len(s['full_text'])} caratteri")
                
                with st.spinner("Composizione del Report di Rassegna..."):
                    blocks = [f"TITOLO: {s['title']}\nFONTE: {s['link']}\nTESTO:\n{s.get('full_text') or s.get('snippet')}" for s in s_data]
                    analyst_prompt = f"Argomento cercato: '{search_q}'.\n\nFonti raccolte:\n" + "\n---\n".join(blocks) + "\n\nCrea un report informativo professionale e dettagliato citando le fonti."
                    news_res = execute_ai_query("Sei un Analista Informativo Senior.", analyst_prompt, reasoning_choice)
                
                st.markdown("### 📊 Report Informativo dal Web")
                st.markdown(news_res["content"])
                render_export_buttons(f"Rassegna Web: {search_q}", news_res["content"], "web_exp")
            else:
                st.warning("Nessun risultato trovato.")

# ----------------------------------------------------------
# TAB 5: TEAM MULTI-AGENTE + EXPORT
# ----------------------------------------------------------
with tab_team:
    st.subheader("👥 Collaborazione Multi-Agente (Reporter, Analyst, Reviewer)")
    team_task = st.text_area("Compito per il Team:", placeholder="es. Strategia di automazione per il lavoro d'ufficio")
    if st.button("🚀 Avvia Collaborazione Team", use_container_width=True):
        if team_task.strip():
            with st.status("1. Reporter all'opera...") as s1:
                res1 = execute_ai_query("Sei il Reporter. Esplora il tema e definisci i punti chiave.", team_task, reasoning_choice)
                s1.update(label="1. Panoramica del Reporter completata!", state="complete")
            st.markdown("#### 📝 Panoramica del Reporter")
            st.markdown(res1["content"])

            with st.status("2. Analyst all'opera...") as s2:
                res2 = execute_ai_query("Sei il Senior Analyst. Approfondisci tecnicamente la proposta del reporter.", res1["content"], reasoning_choice)
                s2.update(label="2. Analisi Tecnica completata!", state="complete")
            st.markdown("#### ⚙️ Analisi Tecnica dell'Analyst")
            st.markdown(res2["content"])

            with st.status("3. Reviewer all'opera...") as s3:
                res3 = execute_ai_query("Sei il Reviewer. Esamina criticamente, correggi debolezze ed emetti il verdetto finale operativo.", res2["content"], reasoning_choice)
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
