import hmac
import ipaddress
import json
import os
import re
import socket
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import requests
import streamlit as st

AUTO = "Automatico (con failover)"

_NOMI = {"groq": "Groq", "gemini": "Gemini", "openrouter": "OpenRouter"}
_VARIABILI = {
    "groq": ("GROQ_API_KEYS", "GROQ_API_KEY"),
    "gemini": ("GEMINI_API_KEYS", "GEMINI_API_KEY"),
    "openrouter": ("OPENROUTER_API_KEYS", "OPENROUTER_API_KEY"),
}
_GROQ_BASE = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]
_GEMINI_BASE = ["gemini-3-flash-preview", "gemini-3.1-flash-lite"]
_OR_BASE = [
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3.5-super-vl:free",
    "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
    "baidu/ernie-5.5-flash-preview:free",
    "openrouter/free",
]
_CHIAVI = {}


# ---------------------------------------------------------------- aspetto
def stile():
    st.markdown(
        """
<style>
.stApp, [data-testid="stAppViewContainer"] { background-color: #141413; color: #ECEBE8; }
[data-testid="stHeader"] { background-color: #141413; }
[data-testid="stSidebar"] { background-color: #1A1A18; }
h1, h2, h3, h4, h5, h6, label, .stMarkdown p, .stMarkdown li { color: #ECEBE8; }
button[kind="primary"], [data-testid="stBaseButton-primary"] {
    background-color: #D97757; border-color: #D97757; color: #141413;
}
</style>
""",
        unsafe_allow_html=True,
    )


def stile_fig(fig, altezza=400):
    fig.update_layout(
        paper_bgcolor="#141413",
        plot_bgcolor="#1A1A18",
        font=dict(color="#ECEBE8"),
        height=altezza,
        margin=dict(l=10, r=10, t=40, b=10),
    )
    return fig


# ---------------------------------------------------------------- segreti
def secret(nome, default=""):
    try:
        return st.secrets[nome]
    except Exception:
        return os.environ.get(nome, default)


def elenco(valore):
    if valore is None:
        return []
    if isinstance(valore, str):
        parti = re.split(r"[,;\n]", valore)
    else:
        try:
            parti = [str(x) for x in list(valore)]
        except Exception:
            parti = [str(valore)]
    pulite = []
    for p in parti:
        p = p.strip().strip("\"'").strip()
        if p and p not in pulite:
            pulite.append(p)
    return pulite


def keys(nome):
    return elenco(secret(nome, ""))


def chiavi(servizio):
    if servizio in _CHIAVI:
        return list(_CHIAVI[servizio])
    lista = []
    for nome in _VARIABILI.get(servizio, ()):
        for k in keys(nome):
            if k not in lista:
                lista.append(k)
    if lista:
        _CHIAVI[servizio] = lista
    return list(lista)


def gate():
    password = str(secret("APP_PASSWORD", "") or "")
    if not password or st.session_state.get("fin_ok"):
        return
    st.title("🔒 Accesso")
    inserita = st.text_input("Password", type="password", key="gate_password")
    if st.button("Entra", type="primary", key="gate_entra"):
        if hmac.compare_digest(inserita.encode("utf-8"), password.encode("utf-8")):
            st.session_state["fin_ok"] = True
            st.rerun()
        else:
            st.error("Password errata.")
    st.stop()


# ---------------------------------------------------------------- modelli
def spezza(mid):
    if "::" in mid:
        servizio, modello = mid.split("::", 1)
        return servizio, modello
    return "", mid


def fmt(mid):
    servizio, modello = spezza(mid)
    return _NOMI.get(servizio, servizio) + " · " + modello


def catalogo():
    uscita = []

    def agg(servizio, modello):
        modello = str(modello or "").strip()
        if modello.startswith("models/"):
            modello = modello[7:]
        mid = servizio + "::" + modello
        if modello and mid not in uscita:
            uscita.append(mid)

    if chiavi("groq"):
        for m in [secret("GROQ_MODEL", "")] + elenco(secret("GROQ_MODELS", "")) + _GROQ_BASE:
            agg("groq", m)
    if chiavi("gemini"):
        for m in (
            [secret("GEMINI_MODEL", ""), secret("GEMINI_PRO_MODEL", "")]
            + elenco(secret("GEMINI_MODELS", ""))
            + _GEMINI_BASE
        ):
            agg("gemini", m)
    if chiavi("openrouter"):
        for m in elenco(secret("OPENROUTER_MODELS", "")) or _OR_BASE:
            agg("openrouter", m)
    for mid in st.session_state.get("modelli_extra", []):
        servizio, modello = spezza(str(mid))
        if servizio in _NOMI and chiavi(servizio):
            agg(servizio, modello)
    return uscita


def opzioni():
    return [AUTO] + catalogo()


def scelta_modello(etichetta="Modello", chiave="scelta_modello"):
    voce = st.selectbox(
        etichetta,
        opzioni(),
        format_func=lambda x: x if x == AUTO else fmt(x),
        key=chiave,
    )
    return None if voce == AUTO else voce


def effort_box(chiave="effort"):
    return st.selectbox(
        "Ragionamento di Groq (reasoning_effort)",
        ["low", "medium", "high"],
        index=1,
        key=chiave,
        help="Vale solo per i modelli Groq gpt-oss. 'high' è lento e può dare risposte vuote.",
    )


def messaggi(sistema, utente):
    lista = []
    if sistema:
        lista.append({"role": "system", "content": sistema})
    lista.append({"role": "user", "content": utente})
    return lista


def mostra_errori(errori, titolo="Dettagli tecnici degli errori"):
    righe = [str(e) for e in errori if e]
    if righe:
        with st.expander(titolo + " (" + str(len(righe)) + ")"):
            for r in righe:
                st.code(r, language="text")


def proteggi_cella(v):
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


# ---------------------------------------------------------------- chiamate
def _pulisci_errore(msg):
    return re.sub(r"(gsk_|AIza|sk-or-)[A-Za-z0-9_\-]+", "[chiave]", str(msg))


def _errore_http(r):
    try:
        j = r.json()
        e = j.get("error", j) if isinstance(j, dict) else j
        if isinstance(e, dict):
            msg = e.get("message") or json.dumps(e)[:200]
        else:
            msg = str(e)
    except Exception:
        msg = (r.text or "")[:200]
    return "HTTP " + str(r.status_code) + ": " + _pulisci_errore(msg)[:220]


def _richiesta(servizio, modello, chiave, msgs, effort, max_tokens, temperatura, timeout):
    if servizio == "gemini":
        sistema = "\n".join(m["content"] for m in msgs if m["role"] == "system")
        contenuti = []
        for m in msgs:
            if m["role"] == "system":
                continue
            ruolo = "model" if m["role"] == "assistant" else "user"
            contenuti.append({"role": ruolo, "parts": [{"text": m["content"]}]})
        corpo = {
            "contents": contenuti,
            "generationConfig": {
                "maxOutputTokens": max(int(max_tokens), 2048),
                "temperature": temperatura,
            },
        }
        if sistema:
            corpo["systemInstruction"] = {"parts": [{"text": sistema}]}
        url = "https://generativelanguage.googleapis.com/v1beta/models/" + modello + ":generateContent"
        headers = {"x-goog-api-key": chiave, "Content-Type": "application/json"}
        return requests.post(url, headers=headers, json=corpo, timeout=timeout)

    corpo = {
        "model": modello,
        "messages": msgs,
        "temperature": temperatura,
        "max_tokens": int(max_tokens),
    }
    headers = {"Authorization": "Bearer " + chiave, "Content-Type": "application/json"}
    if servizio == "groq":
        url = "https://api.groq.com/openai/v1/chat/completions"
        if modello.startswith("openai/gpt-oss"):
            corpo["reasoning_effort"] = effort
            minimo = {"low": 1500, "medium": 2500, "high": 4500}.get(effort, 2500)
            corpo["max_tokens"] = max(int(max_tokens), minimo)
    else:
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers["HTTP-Referer"] = "https://streamlit.io"
        headers["X-Title"] = "AI Team PC"
    return requests.post(url, headers=headers, json=corpo, timeout=timeout)


def _leggi_risposta(servizio, r):
    try:
        j = r.json()
    except Exception:
        return "", "Risposta non valida."
    if not isinstance(j, dict):
        return "", "Risposta non valida."
    if servizio == "gemini":
        candidati = j.get("candidates") or []
        if not candidati:
            blocco = (j.get("promptFeedback") or {}).get("blockReason")
            extra = " (bloccata: " + str(blocco) + ")" if blocco else ""
            return "", "Nessuna risposta" + extra + "."
        parti = (candidati[0].get("content") or {}).get("parts") or []
        testo = "".join(p.get("text", "") for p in parti if not p.get("thought"))
        if not testo.strip():
            return "", "Risposta vuota (motivo: " + str(candidati[0].get("finishReason", "?")) + ")."
        return testo.strip(), ""
    if j.get("error"):
        e = j["error"]
        msg = e.get("message") if isinstance(e, dict) else e
        return "", "Errore: " + _pulisci_errore(msg)[:200]
    scelte = j.get("choices") or []
    if not scelte:
        return "", "Nessuna risposta."
    messaggio = scelte[0].get("message") or {}
    testo = (messaggio.get("content") or "").strip()
    if not testo:
        return "", "Risposta vuota: il modello ha usato i token per ragionare. Prova 'low' o 'medium'."
    senza = re.sub(r"<think>.*?</think>", "", testo, flags=re.S).strip()
    return senza or testo, ""


def chiama(mid, msgs, effort="medium", max_tokens=1500, temperatura=0.3, timeout=60):
    """Restituisce (testo, errore, secondi, codice). Non tocca st.session_state."""
    t0 = time.time()
    servizio, modello = spezza(mid)
    lista = chiavi(servizio)
    if not lista:
        return "", "Nessuna chiave per " + (servizio or "?") + ".", 0.0, 0
    ultimo_err, ultimo_cod = "Nessuna risposta.", 0
    for k in lista:
        try:
            r = _richiesta(servizio, modello, k, msgs, effort, max_tokens, temperatura, timeout)
        except requests.exceptions.Timeout:
            ultimo_err, ultimo_cod = "Tempo scaduto.", 0
            break
        except Exception as e:
            ultimo_err, ultimo_cod = "Errore di rete (" + type(e).__name__ + ").", 0
            continue
        if r.status_code == 200:
            testo, err = _leggi_risposta(servizio, r)
            if testo:
                return testo, "", time.time() - t0, 200
            ultimo_err, ultimo_cod = err or "Risposta vuota.", 200
            break
        ultimo_err, ultimo_cod = _errore_http(r), r.status_code
        if r.status_code == 404:
            break
    return "", ultimo_err, time.time() - t0, ultimo_cod


def registra(mid, ok, secondi, codice=0):
    uso = st.session_state.setdefault("uso", {})
    r = uso.setdefault(mid, {"richieste": 0, "ok": 0, "errori": 0, "limiti": 0, "secondi": 0.0})
    r["richieste"] += 1
    if ok:
        r["ok"] += 1
    else:
        r["errori"] += 1
    if codice == 429:
        r["limiti"] += 1
    r["secondi"] += float(secondi or 0)


def esegui(mid, msgs, **kw):
    """Come chiama, ma registra l'uso. Solo dal thread principale."""
    testo, err, sec, cod = chiama(mid, msgs, **kw)
    registra(mid, not err, sec, cod)
    return testo, err, sec, cod


def parallelo(compiti, max_workers=4):
    """compiti: lista di dict {"mid":..., "messaggi":[...], "kw":{...}}. Restituisce le tuple di chiama."""
    risultati = [None] * len(compiti)
    if not compiti:
        return risultati
    lavoratori = max(1, min(int(max_workers), len(compiti)))
    with ThreadPoolExecutor(max_workers=lavoratori) as ex:
        futuri = {}
        for i, c in enumerate(compiti):
            futuri[ex.submit(chiama, c["mid"], c["messaggi"], **c.get("kw", {}))] = i
        for f in as_completed(futuri):
            i = futuri[f]
            try:
                risultati[i] = f.result()
            except Exception as e:
                risultati[i] = ("", "Errore interno (" + type(e).__name__ + ").", 0.0, 0)
    for c, r in zip(compiti, risultati):
        registra(c["mid"], not r[1], r[2], r[3])
    return risultati


def ordine_auto(preferiti=None):
    cat = catalogo()
    ordine = [m for m in (preferiti or []) if m in cat]
    primi = []
    for servizio in ("groq", "gemini", "openrouter"):
        for m in cat:
            if m.startswith(servizio + "::"):
                primi.append(m)
                break
    for m in primi + cat:
        if m not in ordine:
            ordine.append(m)
    return ordine


def lista_tentativi(scelta=None, n=4, ordine=None):
    base = list(ordine) if ordine else ordine_auto()
    if scelta and scelta != AUTO:
        lista = [scelta] + [m for m in base if m != scelta]
    else:
        lista = list(base)
    for m in ordine_auto():
        if m not in lista:
            lista.append(m)
    return lista[: max(1, int(n))]


def chiedi(msgs, scelta=None, n=4, ordine=None, **kw):
    """Prova i modelli in sequenza (failover). Restituisce (testo, errore, modello_usato, secondi)."""
    errori = []
    for mid in lista_tentativi(scelta, n, ordine):
        testo, err, sec, cod = esegui(mid, msgs, **kw)
        if testo:
            return testo, "", mid, sec
        errori.append(fmt(mid) + ": " + str(err))
    if not errori:
        return "", "Nessun modello disponibile: controlla le chiavi nei Secrets.", "", 0.0
    return "", "\n".join(errori), "", 0.0


# ---------------------------------------------------------------- utilità
def estrai_json(testo):
    if not testo:
        return None
    t = re.sub(r"```(?:json|JSON)?", "", testo).strip()
    try:
        return json.loads(t)
    except ValueError:
        pass
    decoder = json.JSONDecoder()
    tentativi = 0
    for i, ch in enumerate(t):
        if ch in "{[":
            tentativi += 1
            if tentativi > 60:
                break
            try:
                oggetto, _ = decoder.raw_decode(t[i:])
                return oggetto
            except ValueError:
                continue
    return None


def url_sicuro(url):
    try:
        p = urlparse(str(url).strip())
        host = p.hostname
        porta = p.port
    except Exception:
        return False, "Indirizzo non valido."
    if p.scheme not in ("http", "https") or not host:
        return False, "Sono ammessi solo indirizzi http o https."
    try:
        info = socket.getaddrinfo(
            host, porta or (443 if p.scheme == "https" else 80), proto=socket.IPPROTO_TCP
        )
    except Exception:
        return False, "Indirizzo non risolvibile."
    for voce in info:
        try:
            ip = ipaddress.ip_address(voce[4][0].split("%")[0])
        except ValueError:
            return False, "Indirizzo non valido."
        mappato = getattr(ip, "ipv4_mapped", None)
        if mappato:
            ip = mappato
        if not ip.is_global:
            return False, "Indirizzo non consentito (rete privata o locale)."
    return True, ""


_BASE_SALTA = {"script", "style", "noscript", "svg", "template", "head", "title"}
_LAYOUT_SALTA = {"nav", "footer", "header", "form", "iframe", "aside"}
_BLOCCHI = {
    "p", "br", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6",
    "section", "article", "ul", "ol", "table",
}


class _Estrattore(HTMLParser):
    def __init__(self, salta):
        super().__init__(convert_charrefs=True)
        self.salta = salta
        self.livello = 0
        self.parti = []

    def handle_starttag(self, tag, attrs):
        if tag in self.salta:
            self.livello += 1
        elif tag in _BLOCCHI and self.livello == 0:
            self.parti.append("\n")

    def handle_endtag(self, tag):
        if tag in self.salta:
            if self.livello > 0:
                self.livello -= 1
        elif tag in _BLOCCHI and self.livello == 0:
            self.parti.append("\n")

    def handle_data(self, dati):
        if self.livello == 0:
            self.parti.append(re.sub(r"\s+", " ", dati))


def _pulisci_testo(t):
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    t = re.sub(r" ?\n ?", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def _estrai_html(html):
    t = ""
    for salta in (_BASE_SALTA | _LAYOUT_SALTA, _BASE_SALTA):
        p = _Estrattore(salta)
        try:
            p.feed(html)
            p.close()
        except Exception:
            pass
        t = _pulisci_testo("".join(p.parti))
        if len(t) >= 300:
            return t
    return t


_UA = {
    "User-Agent": "Mozilla/5.0 (compatible; WorkspaceAI/1.0)",
    "Accept": "text/html,text/plain;q=0.9,*/*;q=0.5",
    "Accept-Language": "it,en;q=0.7",
}


def leggi_pagina(url, max_car=6000, timeout=15):
    """Restituisce (testo, errore). Non tocca st.session_state."""
    corrente = str(url).strip()
    for _ in range(4):
        ok, msg = url_sicuro(corrente)
        if not ok:
            return "", msg
        try:
            r = requests.get(corrente, headers=_UA, timeout=timeout, stream=True, allow_redirects=False)
        except Exception as e:
            return "", "Pagina non raggiungibile (" + type(e).__name__ + ")."
        try:
            if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("Location"):
                corrente = urljoin(corrente, r.headers["Location"])
                continue
            if r.status_code != 200:
                return "", "HTTP " + str(r.status_code) + "."
            tipo = r.headers.get("Content-Type", "").lower()
            if "html" not in tipo and "text/plain" not in tipo:
                return "", "Tipo di contenuto non leggibile (" + (tipo or "sconosciuto") + ")."
            dati = b""
            for blocco in r.iter_content(65536):
                dati += blocco
                if len(dati) > 1500000:
                    break
        except Exception as e:
            return "", "Lettura fallita (" + type(e).__name__ + ")."
        finally:
            r.close()
        m = re.search(r"charset=([\w\-]+)", tipo)
        codifica = m.group(1) if m else "utf-8"
        try:
            html = dati.decode(codifica, errors="replace")
        except LookupError:
            html = dati.decode("utf-8", errors="replace")
        testo = _estrai_html(html) if "html" in tipo else _pulisci_testo(html)
        if not testo:
            return "", "Nessun testo trovato nella pagina."
        return testo[: int(max_car)], ""
    return "", "Troppi reindirizzamenti."
