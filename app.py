from datetime import datetime, timedelta, timezone
import hmac
import html
import json
import re
from urllib.parse import quote
import uuid
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup
import feedparser
from groq import Groq
import requests
import streamlit as st

# Import sicuro del motore di ricerca Web DuckDuckGo
try:
    from duckduckgo_search import DDGS

    DDGS_AVAILABLE = True
except Exception:
    DDGS_AVAILABLE = False

st.set_page_config(
    page_title="AI Team PC — Potenziamento 1 (Web + Articoli Completi)",
    page_icon="🖥️",
    layout="wide",
)

ROME = ZoneInfo("Europe/Rome")


# ---------- 1. LOGIN ----------
def require_login():
    expected_password = str(st.secrets.get("APP_PASSWORD", "")).strip()
    if not expected_password:
        st.error("⚠️ Configura APP_PASSWORD nei Secrets di Streamlit.")
        st.stop()

    if st.session_state.get("authenticated", False):
        return

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.title("🖥️ Il Mio Hub AI per PC")
        st.caption(
            "OpenAI GPT-OSS 120B + Gemini 2.5 Flash · Ricerca Web Totale attiva"
        )
        with st.form("login_form"):
            pwd = st.text_input("Password del sito", type="password")
            if st.form_submit_button("Accedi", type="primary"):
                if hmac.compare_digest(
                    pwd.encode("utf-8"), expected_password.encode("utf-8")
                ):
                    st.session_state["authenticated"] = True
                    st.rerun()
                else:
                    st.error("Password errata.")
    st.stop()


require_login()


# ---------- 2. GESTIONE MULTI-CHIAVE E MODELLI ----------
def parse_keys(secret_names):
    keys = []
    for name in secret_names:
        raw = str(st.secrets.get(name, "")).strip()
        if raw:
            for k in raw.split(","):
                if k.strip() and k.strip() not in keys:
                    keys.append(k.strip())
    return keys


GROQ_KEYS = parse_keys(["GROQ_API_KEYS", "GROQ_API_KEY"])
GEMINI_KEYS = parse_keys(["GEMINI_API_KEYS", "GEMINI_API_KEY"])

GROQ_MODELS = [
    str(st.secrets.get("GROQ_MODEL", "openai/gpt-oss-120b")).strip(),
    "llama-3.3-70b-versatile",
]

GEMINI_MODELS = [
    str(st.secrets.get("GEMINI_MODEL", "gemini-2.5-flash")).strip(),
    "gemini-2.0-flash",
]

if not GROQ_KEYS and not GEMINI_KEYS:
    st.error(
        "⚠️ Inserisci almeno GROQ_API_KEYS o GEMINI_API_KEYS nei Secrets di Streamlit."
    )
    st.stop()


def call_groq_sdk(
    api_key,
    model,
    system_instruction,
    prompt,
    temperature=0.6,
    reasoning_effort="medium",
):
    client = Groq(api_key=api_key)
    kwargs = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_instruction},
            {"role": "user", "content": prompt},
        ],
        "temperature": temperature,
        "max_completion_tokens": 2048,
        "top_p": 1,
        "stream": False,
        "stop": None,
    }
    if "gpt-oss" in model:
        kwargs["reasoning_effort"] = reasoning_effort

    completion = client.chat.completions.create(**kwargs)
    text = str(completion.choices[0].message.content or "").strip()
    text = re.sub(r"<think>[\s\S]*?</think>", "", text).strip()

    if not text:
        raise RuntimeError(f"Risposta vuota da {model}")
    return text


def call_gemini_api(
    api_key, model, system_instruction, prompt, temperature=0.3
):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{quote(model, safe='-._')}:generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": system_instruction}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": 2048,
        },
    }
    res = requests.post(
        url,
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=45,
    )
    if not res.ok:
        raise RuntimeError(f"Gemini ({model}) HTTP {res.status_code}")

    data = res.json()
    candidates = data.get("candidates") or []
    if not candidates:
        raise RuntimeError("Nessun candidato da Gemini.")

    parts = candidates[0].get("content", {}).get("parts", [])
    text = "\n".join(
        str(p.get("text", ""))
        for p in parts
        if isinstance(p, dict)
        and p.get("text")
        and not p.get("thought", False)
    ).strip()
    if not text:
        raise RuntimeError("Risposta vuota da Gemini.")
    return text


def ask_ai(
    system_instruction,
    prompt,
    prefer="groq",
    temperature=0.5,
    reasoning_effort="medium",
):
    errors = []
    order = ["groq", "gemini"] if prefer == "groq" else ["gemini", "groq"]

    for provider in order:
        if provider == "groq" and GROQ_KEYS:
            for model in dict.fromkeys(GROQ_MODELS):
                for idx, key in enumerate(GROQ_KEYS, start=1):
                    try:
                        ans = call_groq_sdk(
                            key,
                            model,
                            system_instruction,
                            prompt,
                            temperature=temperature,
                            reasoning_effort=reasoning_effort,
                        )
                        tag = (
                            f" · Reasoning: {reasoning_effort}"
                            if "gpt-oss" in model
                            else ""
                        )
                        return ans, f"Groq ({model}{tag} · Key #{idx})"
                    except Exception as e:
                        errors.append(f"Groq {model}: {str(e)[:120]}")

        elif provider == "gemini" and GEMINI_KEYS:
            for model in dict.fromkeys(GEMINI_MODELS):
                for idx, key in enumerate(GEMINI_KEYS, start=1):
                    try:
                        ans = call_gemini_api(
                            key,
                            model,
                            system_instruction,
                            prompt,
                            temperature=temperature,
                        )
                        return ans, f"Gemini ({model} · Key #{idx})"
                    except Exception as e:
                        errors.append(f"Gemini {model}: {str(e)[:120]}")

    raise RuntimeError("Tutte le chiavi AI hanno dato errore: " + " | ".join(errors))


# ---------- 3. MOTORE PROMEMORIA ----------
def call_reminder_backend(payload):
    url = str(st.secrets.get("REMINDER_URL", "")).strip()
    token = str(st.secrets.get("REMINDER_TOKEN", "")).strip()
    if not url or not token:
        raise RuntimeError("Configura REMINDER_URL e REMINDER_TOKEN nei Secrets.")

    body = dict(payload)
    body["token"] = token
    res = requests.post(url, json=body, timeout=20)
    res.raise_for_status()
    data = res.json()
    if not data.get("ok"):
        raise RuntimeError(str(data.get("error", "Errore server promemoria.")))
    return data


def fetch_active_reminders():
    try:
        return call_reminder_backend({"action": "list"}).get("reminders", [])
    except Exception:
        return None


# ---------- 4. POTENZIAMENTO #1: RICERCA WEB TOTALE + LETTURA ARTICOLI COMPLETI ----------
def clean_html(raw_html):
    no_tags = re.sub(r"<[^>]+>", " ", str(raw_html or ""))
    return re.sub(r"\s+", " ", html.unescape(no_tags)).strip()


def extract_full_article_text(url, max_chars=2500):
    """Entra dentro il link dell'articolo, rimuove pubblicità e menu, e legge il testo vero."""
    if not url or "news.google.com" in url:
        return ""
    try:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            )
        }
        res = requests.get(url, headers=headers, timeout=8)
        if not res.ok or "text/html" not in res.headers.get("Content-Type", ""):
            return ""

        soup = BeautifulSoup(res.text, "html.parser")
        for tag in soup(
            ["script", "style", "nav", "footer", "header", "aside", "form"]
        ):
            tag.decompose()

        paragraphs = []
        for p in soup.find_all("p"):
            txt = re.sub(r"\s+", " ", p.get_text()).strip()
            if len(txt) >= 60:
                paragraphs.append(txt)

        full_text = "\n".join(paragraphs)
        return full_text[:max_chars].strip()
    except Exception:
        return ""


@st.cache_data(ttl=180, show_spinner=False)
def search_web_and_news(query, search_mode="news", read_full_articles=True):
    """Cerca su DuckDuckGo (Notizie + Web) e Google News, ed estrae il testo completo degli articoli."""
    items = []
    seen_links = set()

    # 1. Ricerca diretta con DuckDuckGo (fornisce link diretti agli articoli veri!)
    if DDGS_AVAILABLE:
        try:
            with DDGS() as ddgs:
                if search_mode == "web":
                    ddg_results = list(
                        ddgs.text(query, region="it-it", max_results=6)
                    )
                    for r in ddg_results:
                        link = str(r.get("href", "")).strip()
                        title = clean_html(r.get("title", ""))
                        body = clean_html(r.get("body", ""))
                        if link and title and link not in seen_links:
                            seen_links.add(link)
                            items.append(
                                {
                                    "title": title,
                                    "summary": body,
                                    "link": link,
                                    "source": "Ricerca Web",
                                    "published": "Web",
                                    "full_text": "",
                                }
                            )
                else:
                    ddg_news = list(
                        ddgs.news(query, region="it-it", max_results=6)
                    )
                    for r in ddg_news:
                        link = str(r.get("url", "")).strip()
                        title = clean_html(r.get("title", ""))
                        body = clean_html(r.get("body", ""))
                        source = str(r.get("source", "News Web"))
                        date = str(r.get("date", "Oggi"))[:16]
                        if link and title and link not in seen_links:
                            seen_links.add(link)
                            items.append(
                                {
                                    "title": title,
                                    "summary": body,
                                    "link": link,
                                    "source": source,
                                    "published": date,
                                    "full_text": "",
                                }
                            )
        except Exception:
            pass

    # 2. Integrazione / Fallback con Google News RSS
    if len(items) < 5:
        try:
            res = requests.get(
                "https://news.google.com/rss/search",
                params={"q": query, "hl": "it", "gl": "IT", "ceid": "IT:it"},
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=12,
            )
            if res.ok:
                feed = feedparser.parse(res.content)
                for entry in feed.entries[:6]:
                    title = clean_html(entry.get("title", ""))
                    summary = clean_html(entry.get("summary", ""))
                    link = str(entry.get("link", "")).strip()
                    src = entry.get("source", {})
                    source = (
                        src.get("title", "Google News")
                        if hasattr(src, "get")
                        else "Google News"
                    )
                    published = str(entry.get("published", "Oggi"))

                    if title and link and link not in seen_links:
                        seen_links.add(link)
                        items.append(
                            {
                                "title": title,
                                "summary": summary if summary != title else "",
                                "link": link,
                                "source": str(source),
                                "published": published,
                                "full_text": "",
                            }
                        )
        except Exception:
            pass

    # 3. Lettura completa del testo dei primi 4 articoli diretti
    if read_full_articles:
        read_count = 0
        for item in items:
            if read_count >= 4:
                break
            extracted = extract_full_article_text(item["link"])
            if extracted:
                item["full_text"] = extracted
                read_count += 1

    return items[:7]


# ---------- 5. AGENTI E COLLABORAZIONE ----------
ORCHESTRATOR_SYSTEM = """
Sei il Direttore di un sistema Multi-Agente. Analizza il messaggio dell'utente e restituisci SOLO un JSON valido:
{
  "intent": "reminder" | "news" | "web" | "chat",
  "complex": true | false,
  "search_query": "parole chiave da cercare se intent è news o web, altrimenti stringa vuota",
  "reminder_task": "attività da ricordare se intent è reminder, altrimenti stringa vuota",
  "reminder_iso": "YYYY-MM-DDTHH:MM nel fuso Europe/Rome se intent è reminder e l'ora è presente, altrimenti null",
  "clarification": "domanda in italiano se manca l'orario del promemoria, altrimenti stringa vuota"
}

Regole:
- "reminder": quando l'utente vuole essere avvisato a una certa ora o fissa un promemoria.
- "news": quando chiede ultime notizie, attualità, sport, finanza o cosa succede oggi.
- "web": quando chiede informazioni aggiornate da cercare su internet (prezzi, classifiche, siti, fatti recenti).
- "chat": per domande normali, studio, codice, scrittura o ragionamento.
"""

REPORTER_SYSTEM = """
Sei il 🕵️‍♂️ Giornalista Investigativo AI. Hai a disposizione non solo i titoli, ma anche il TESTO COMPLETO estratto dagli articoli web.
Estrai tutti i fatti concreti, i numeri, i nomi e i dettagli importanti citando sempre le fonti con [1], [2], ecc.
"""

ANALYST_SYSTEM = """
Sei il 🧠 Analista Capo (basato su GPT-OSS 120B). Il tuo compito è SPIEGARE in modo chiarissimo, approfondito e semplice i fatti estratti dagli articoli completi o risolvere il problema posto dall'utente.
"""

REVIEWER_SYSTEM = """
Sei il ⚖️ Revisore Finale. Unisci i fatti dettagliati del Giornalista e la spiegazione dell'Analista in una risposta completa, ordinata, facile da leggere e verificata rispetto alle fonti [1], [2].
"""

CHAT_SYSTEM = """
Sei un Assistente AI personale per PC estremamente intelligente, chiaro e diretto. Rispondi sempre in italiano.
"""


def run_router(user_text, preferred_provider):
    now_str = datetime.now(ROME).strftime("%Y-%m-%d %H:%M (%A)")
    prompt = f"Orario attuale (Europe/Rome): {now_str}\nMessaggio utente: {json.dumps(user_text, ensure_ascii=False)}"
    raw, _ = ask_ai(
        ORCHESTRATOR_SYSTEM,
        prompt,
        prefer=preferred_provider,
        temperature=0.0,
        reasoning_effort="low",
    )
    match = re.search(r"\{[\s\S]*\}", raw)
    if not match:
        return {"intent": "chat", "complex": False}
    try:
        return json.loads(match.group(0))
    except Exception:
        return {"intent": "chat", "complex": False}


def run_news_collaboration(query, items, collaborate, reasoning_level):
    evidence_blocks = []
    full_read_count = 0

    for i, it in enumerate(items, start=1):
        if it.get("full_text"):
            full_read_count += 1
            content_part = (
                f"TESTO COMPLETO ARTICOLO:\n{it['full_text']}"
            )
        else:
            content_part = f"Riassunto: {it['summary']}"

        evidence_blocks.append(
            f"[{i}] Titolo: {it['title']}\nFonte: {it['source']} ({it['published']})\n{content_part}"
        )

    evidence = "\n\n---\n\n".join(evidence_blocks)

    if collaborate:
        rep_text, p1 = ask_ai(
            REPORTER_SYSTEM,
            f"Tema: {query}\n\nFonti e Articoli Completi:\n{evidence}",
            prefer="gemini",
            temperature=0.2,
        )
        ana_text, p2 = ask_ai(
            ANALYST_SYSTEM,
            f"Tema: {query}\n\nFonti:\n{evidence}\n\nFatti estratti dal Giornalista:\n{rep_text}",
            prefer="groq",
            temperature=0.5,
            reasoning_effort=reasoning_level,
        )
        fin_text, p3 = ask_ai(
            REVIEWER_SYSTEM,
            f"Fonti:\n{evidence}\n\nGiornalista:\n{rep_text}\n\nAnalista:\n{ana_text}",
            prefer="groq",
            temperature=0.3,
            reasoning_effort="medium",
        )
        badge = (
            f"📄 {full_read_count} articoli completi letti · 🤝 Giornalista: {p1} · "
            f"Analista: {p2} · Revisore: {p3}"
        )
        return rep_text, ana_text, fin_text, badge
    else:
        fin_text, p1 = ask_ai(
            ANALYST_SYSTEM,
            f"Tema: {query}\n\nFonti e Articoli Completi:\n{evidence}",
            prefer="groq",
            temperature=0.5,
            reasoning_effort=reasoning_level,
        )
        badge = f"📄 {full_read_count} articoli completi letti · Spiegazione da {p1}"
        return "", "", fin_text, badge


# ---------- 6. BARRA LATERALE PC ----------
if "messages" not in st.session_state:
    st.session_state["messages"] = []
if "pending_reminder" not in st.session_state:
    st.session_state["pending_reminder"] = None
if "news_result" not in st.session_state:
    st.session_state["news_result"] = None

with st.sidebar:
    st.title("⚙️ Controllo AI")
    st.caption(
        f"Chiavi attive: **{len(GROQ_KEYS)} Groq** · **{len(GEMINI_KEYS)} Gemini**"
    )

    preferred_provider = st.selectbox(
        "Cervello Predefinito",
        options=["groq", "gemini"],
        format_func=lambda x: "Groq (openai/gpt-oss-120b)"
        if x == "groq"
        else "Google (gemini-2.5-flash)",
    )

    reasoning_level = st.select_slider(
        "Potenza Ragionamento (GPT-OSS 120B)",
        options=["low", "medium", "high"],
        value="medium",
    )

    read_full_toggle = st.checkbox(
        "📄 Leggi testo completo degli articoli", value=True
    )

    force_team = st.checkbox(
        "🤝 Collaborazione Team sempre attiva", value=False
    )

    st.divider()
    st.subheader("⏰ Promemoria Attivi")

    if st.button("🔄 Aggiorna"):
        st.rerun()

    rems = fetch_active_reminders()
    if rems is None:
        st.caption("Apps Script non ancora collegato.")
    elif len(rems) == 0:
        st.caption("Nessun promemoria in coda.")
    else:
        for r in rems:
            due_raw = r.get("due_at", "")
            try:
                dt = datetime.fromisoformat(
                    due_raw.replace("Z", "+00:00")
                ).astimezone(ROME)
                due_fmt = dt.strftime("%d/%m ore %H:%M")
            except Exception:
                due_fmt = due_raw

            with st.container(border=True):
                st.markdown(f"**{r['message']}**")
                st.caption(f"📅 {due_fmt}")
                if st.button("🗑️ Cancella", key=f"del_{r['id']}"):
                    call_reminder_backend({"action": "delete", "id": r["id"]})
                    st.rerun()

    st.divider()
    if st.button("🧹 Nuova Chat"):
        st.session_state["messages"] = []
        st.session_state["pending_reminder"] = None
        st.rerun()


# ---------- 7. INTERFACCIA PRINCIPALE ----------
st.title("🖥️ Il Mio Team di AI Personale")

tab_chat, tab_news = st.tabs(
    [
        "💬 Chat Unificata (Tuttofare, Promemoria, Web e News)",
        "📰 Reparto Notizie & Lettura Articoli",
    ]
)

with tab_chat:
    for m in st.session_state["messages"]:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            if m.get("meta"):
                st.caption(m["meta"])

    user_prompt = st.chat_input(
        "Chiedi qualsiasi cosa, cerca sul Web, chiedi notizie o imposta un promemoria..."
    )

    if user_prompt:
        st.session_state["pending_reminder"] = None
        st.session_state["messages"].append(
            {"role": "user", "content": user_prompt}
        )
        with st.chat_message("user"):
            st.markdown(user_prompt)

        with st.chat_message("assistant"):
            with st.spinner("Il Team AI sta lavorando..."):
                try:
                    route = run_router(user_prompt, preferred_provider)
                    intent = route.get("intent", "chat")

                    if intent == "reminder":
                        task = str(route.get("reminder_task") or "").strip()
                        iso_val = route.get("reminder_iso")
                        clarif = str(route.get("clarification") or "").strip()

                        if not iso_val or str(iso_val).lower() in {
                            "null",
                            "none",
                            "",
                        }:
                            reply = clarif or (
                                "Dimmi anche a che ora devo avvisarti! Esempio: "
                                "*'Ricordami di chiamare Luca domani alle 16:00'*."
                            )
                            meta = "⏰ Segretario AI"
                        else:
                            due_dt = datetime.fromisoformat(
                                str(iso_val).replace("Z", "+00:00")
                            )
                            if due_dt.tzinfo is None:
                                due_dt = due_dt.replace(tzinfo=ROME)
                            else:
                                due_dt = due_dt.astimezone(ROME)

                            if due_dt <= datetime.now(ROME) + timedelta(
                                seconds=45
                            ):
                                reply = "L'orario indicato è già passato o troppo vicino. Scegli almeno tra 1-2 minuti."
                                meta = "⏰ Segretario AI"
                            else:
                                st.session_state["pending_reminder"] = {
                                    "id": str(uuid.uuid4()),
                                    "message": task or user_prompt,
                                    "due_local": due_dt.isoformat(),
                                }
                                reply = (
                                    f"Ho preparato il promemoria per il **{due_dt.strftime('%d/%m/%Y alle %H:%M')}**. "
                                    "Premi **Conferma e Attiva** qui sotto!"
                                )
                                meta = "⏰ Segretario AI"

                    elif intent in {"news", "web"}:
                        q = (
                            str(route.get("search_query") or "").strip()
                            or user_prompt
                        )
                        mode = "web" if intent == "web" else "news"
                        items = search_web_and_news(
                            q,
                            search_mode=mode,
                            read_full_articles=read_full_toggle,
                        )
                        if not items:
                            reply = f"Non ho trovato risultati recenti su **{q}**."
                            meta = "🕵️‍♂️ Giornalista AI"
                        else:
                            _, _, explanation, meta = run_news_collaboration(
                                q, items, True, reasoning_level
                            )
                            links_md = "\n".join(
                                f"- [{i}] [{it['title']}]({it['link']}) *({it['source']})*"
                                + (
                                    " — 📄 *Articolo completo letto*"
                                    if it.get("full_text")
                                    else ""
                                )
                                for i, it in enumerate(items[:6], start=1)
                            )
                            reply = f"### 🌐 Risultati approfonditi su: {q}\n\n{explanation}\n\n**Fonti lette in tempo reale:**\n{links_md}"

                    else:
                        history_txt = "\n".join(
                            f"{'Utente' if x['role']=='user' else 'AI'}: {x['content'][:1000]}"
                            for x in st.session_state["messages"][-8:-1]
                        )
                        full_prompt = f"Conversazione precedente:\n{history_txt or '(nessuna)'}\n\nRichiesta:\n{user_prompt}"

                        if force_team or route.get("complex", False):
                            draft, p1 = ask_ai(
                                ANALYST_SYSTEM,
                                full_prompt,
                                prefer="groq",
                                temperature=0.6,
                                reasoning_effort=reasoning_level,
                            )
                            final_ans, p2 = ask_ai(
                                REVIEWER_SYSTEM,
                                f"Richiesta utente:\n{user_prompt}\n\nAnalisi di GPT-OSS 120B:\n{draft}",
                                prefer="gemini",
                                temperature=0.3,
                            )
                            reply = f"🤝 **Collaborazione GPT-OSS 120B + Gemini**\n\n{final_ans}"
                            meta = f"Analista: {p1} · Revisore: {p2}"
                        else:
                            reply, p1 = ask_ai(
                                CHAT_SYSTEM,
                                full_prompt,
                                prefer=preferred_provider,
                                temperature=0.6,
                                reasoning_effort=reasoning_level,
                            )
                            meta = f"Elaborato da {p1}"

                except Exception as e:
                    reply = "Errore nella chiamata AI. Controlla che le chiavi nei Secrets siano corrette."
                    meta = f"Errore tecnico: {str(e)[:300]}"

                st.markdown(reply)
                st.caption(meta)
                st.session_state["messages"].append(
                    {"role": "assistant", "content": reply, "meta": meta}
                )

    pending = st.session_state.get("pending_reminder")
    if pending:
        due = datetime.fromisoformat(pending["due_local"]).astimezone(ROME)
        with st.container(border=True):
            st.subheader("⏰ Conferma il tuo Promemoria")
            st.write(f"**Attività:** {pending['message']}")
            st.write(f"**Quando:** {due.strftime('%d/%m/%Y alle %H:%M')}")
            c1, c2 = st.columns(2)
            with c1:
                if st.button("✅ Conferma e Attiva", type="primary"):
                    try:
                        due_utc = (
                            due.astimezone(timezone.utc)
                            .isoformat()
                            .replace("+00:00", "Z")
                        )
                        call_reminder_backend(
                            {
                                "action": "create",
                                "id": pending["id"],
                                "message": pending["message"],
                                "due_at": due_utc,
                            }
                        )
                        st.session_state["messages"].append(
                            {
                                "role": "assistant",
                                "content": f"✅ Promemoria programmato per il **{due.strftime('%d/%m/%Y alle %H:%M')}**! Suonerà su Telegram Desktop.",
                            }
                        )
                        st.session_state["pending_reminder"] = None
                        st.rerun()
                    except Exception as e:
                        st.error(f"Errore salvataggio: {e}")
            with c2:
                if st.button("❌ Annulla"):
                    st.session_state["pending_reminder"] = None
                    st.rerun()


# ---------- 8. SCHEDA REPARTO NOTIZIE & RICERCA WEB ----------
with tab_news:
    col1, col2, col3, col4 = st.columns([2, 2, 1, 1])
    with col1:
        cat = st.selectbox(
            "Scegli il Reparto",
            [
                "Finanza e Mercati",
                "Sport",
                "Calcio Serie A",
                "Tecnologia e AI",
                "Scienza",
                "Economia",
                "Politica",
                "Argomento Libero",
            ],
        )
    with col2:
        sub = st.text_input(
            "Specifica argomento (opzionale)",
            placeholder="Es. Juventus, Azioni Nvidia, Tennis...",
        )
    with col3:
        search_type = st.selectbox(
            "Modalità",
            options=["news", "web"],
            format_func=lambda x: "📰 Notizie"
            if x == "news"
            else "🌐 Tutto il Web",
        )
    with col4:
        st.write("")
        st.write("")
        collab_news = st.checkbox("🤝 Squadra AI", value=True)

    if st.button(
        "🔍 Cerca, Leggi gli Articoli Completi e Spiega", type="primary"
    ):
        query = (
            sub.strip()
            if cat == "Argomento Libero"
            else f"{cat} {sub.strip()}".strip()
        )
        if not query:
            st.warning("Scrivi un argomento da cercare.")
        else:
            with st.spinner(
                "Cerco sul web, apro gli articoli completi e attivo la squadra AI..."
            ):
                try:
                    items = search_web_and_news(
                        query,
                        search_mode=search_type,
                        read_full_articles=read_full_toggle,
                    )
                    if not items:
                        st.warning("Nessun risultato trovato.")
                    else:
                        rep, ana, fin, badge = run_news_collaboration(
                            query, items, collab_news, reasoning_level
                        )
                        st.session_state["news_result"] = {
                            "query": query,
                            "items": items,
                            "rep": rep,
                            "ana": ana,
                            "fin": fin,
                            "badge": badge,
                        }
                except Exception as e:
                    st.error(f"Errore: {e}")

    res = st.session_state.get("news_result")
    if res:
        st.subheader(f"📌 Spiegazione Completa: {res['query']}")
        st.markdown(res["fin"])
        st.caption(res["badge"])

        if res.get("rep") or res.get("ana"):
            with st.expander(
                "🔍 Guarda come hanno collaborato il Giornalista (Gemini) e l'Analista (GPT-OSS 120B)"
            ):
                st.markdown("#### 🕵️‍♂️ Fatti estratti dagli articoli completi")
                st.markdown(res["rep"])
                st.markdown(
                    "#### 🧠 Analisi approfondita di OpenAI GPT-OSS 120B"
                )
                st.markdown(res["ana"])

        st.markdown("#### 🔗 Fonti e Testo Letto")
        for i, it in enumerate(res["items"], start=1):
            with st.container(border=True):
                badge_read = (
                    " · 📄 **Articolo completo letto dall'AI**"
                    if it.get("full_text")
                    else " · 📝 *Riassunto letto*"
                )
                st.markdown(f"**[{i}] {it['title']}**")
                st.caption(f"{it['source']} · {it['published']}{badge_read}")
                if it.get("full_text"):
                    with st.expander("Leggi il testo estratto dall'articolo"):
                        st.write(it["full_text"])
                st.link_button("Apri sito originale", it["link"])
