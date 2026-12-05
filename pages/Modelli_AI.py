import hmac
import re
import time

import pandas as pd
import requests
import streamlit as st

st.set_page_config(page_title="Modelli AI", page_icon="🧠", layout="wide")

BG, PANEL, TXT, ACC = "#141413", "#1A1A18", "#ECEBE8", "#D97757"

st.markdown(
    f"""<style>
.stApp {{ background:{BG}; color:{TXT}; }}
section[data-testid="stSidebar"] {{ background:{PANEL}; }}
.stButton>button[kind="primary"] {{ background:{ACC}; border:none; color:#fff; }}
</style>""",
    unsafe_allow_html=True,
)


def _secret(name, default=""):
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default


def _keys(name):
    v = _secret(name, "")
    if isinstance(v, (list, tuple)):
        items = [str(x) for x in v]
    else:
        items = re.split(r"[,\n]", str(v or ""))
    return [x.strip().strip('"').strip("'") for x in items if x.strip()]


def _gate():
    pw = str(_secret("APP_PASSWORD", "") or "")
    if not pw or st.session_state.get("fin_ok"):
        return
    st.title("🔒 Accesso")
    x = st.text_input("Password", type="password")
    if st.button("Entra", type="primary"):
        if hmac.compare_digest(x.encode(), pw.encode()):
            st.session_state["fin_ok"] = True
            st.rerun()
        else:
            st.error("Password errata.")
    st.stop()


# ------------------------------------------------------------ elenchi modelli
@st.cache_data(ttl=600, show_spinner=False)
def lista_groq(_key):
    try:
        r = requests.get(
            "https://api.groq.com/openai/v1/models",
            headers={"Authorization": f"Bearer {_key}"},
            timeout=30,
        )
    except Exception as e:
        return [], f"Errore di rete: {type(e).__name__}"
    if r.status_code != 200:
        return [], f"Groq ha risposto {r.status_code}"
    escl = ("whisper", "tts", "guard", "orpheus", "playai")
    ids = [
        m["id"] for m in r.json().get("data", [])
        if m.get("active", True) and not any(x in m["id"].lower() for x in escl)
    ]
    return sorted(ids), ""


@st.cache_data(ttl=600, show_spinner=False)
def lista_gemini(_key):
    try:
        r = requests.get(
            "https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
            headers={"x-goog-api-key": _key},
            timeout=30,
        )
    except Exception as e:
        return [], f"Errore di rete: {type(e).__name__}"
    if r.status_code != 200:
        return [], f"Google ha risposto {r.status_code}"
    escl = ("tts", "image", "embedding", "live", "audio", "veo", "imagen", "robotics", "computer-use")
    out = []
    for m in r.json().get("models", []):
        if "generateContent" not in m.get("supportedGenerationMethods", []):
            continue
        nome = str(m.get("name", "")).replace("models/", "")
        if nome and not any(x in nome.lower() for x in escl):
            out.append(nome)
    return sorted(set(out)), ""


@st.cache_data(ttl=600, show_spinner=False)
def lista_openrouter():
    try:
        r = requests.get("https://openrouter.ai/api/v1/models", timeout=30)
    except Exception as e:
        return [], f"Errore di rete: {type(e).__name__}"
    if r.status_code != 200:
        return [], f"OpenRouter ha risposto {r.status_code}"
    out = []
    for m in r.json().get("data", []):
        pr = m.get("pricing", {}) or {}
        gratis = str(pr.get("prompt")) == "0" and str(pr.get("completion")) == "0"
        mod = (m.get("architecture", {}) or {}).get("output_modalities", ["text"])
        if gratis and mod == ["text"] and m.get("id"):
            out.append(m["id"])
    return sorted(set(out)), ""


# ------------------------------------------------------------ prova modello
def prova(provider, modello, key):
    t0 = time.time()
    msg = "Rispondi solo con la parola: OK"
    try:
        if provider == "Groq":
            body = {
                "model": modello,
                "messages": [{"role": "user", "content": msg}],
                "max_tokens": 300,
            }
            if "gpt-oss" in modello:
                body["reasoning_effort"] = "low"
            r = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json=body,
                timeout=60,
            )
            if r.status_code == 200:
                t = (r.json()["choices"][0]["message"].get("content") or "").strip()
                return bool(t), (t[:60] or "risposta vuota"), time.time() - t0
        elif provider == "Gemini":
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{modello}:generateContent",
                headers={"x-goog-api-key": key},
                json={"contents": [{"role": "user", "parts": [{"text": msg}]}]},
                timeout=60,
            )
            if r.status_code == 200:
                parts = r.json()["candidates"][0]["content"]["parts"]
                t = "".join(p.get("text", "") for p in parts).strip()
                return bool(t), (t[:60] or "risposta vuota"), time.time() - t0
        else:
            r = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "model": modello,
                    "messages": [{"role": "user", "content": msg}],
                    "max_tokens": 300,
                },
                timeout=60,
            )
            if r.status_code == 200:
                t = (r.json()["choices"][0]["message"].get("content") or "").strip()
                return bool(t), (t[:60] or "risposta vuota"), time.time() - t0
        return False, f"Errore {r.status_code}: {r.text[:120]}", time.time() - t0
    except Exception as e:
        return False, f"Errore: {type(e).__name__}", time.time() - t0


# ------------------------------------------------------------ pagina
_gate()
st.title("🧠 Modelli AI gratuiti")
st.caption("Elenco dei modelli che le tue chiavi possono usare adesso, con prova di funzionamento.")

if "mod_res" not in st.session_state:
    st.session_state["mod_res"] = []

provider = st.radio("Servizio", ["Groq", "Gemini", "OpenRouter (gratuiti)"], horizontal=True)
nome_prov = provider.split(" ")[0]

chiavi = {
    "Groq": _keys("GROQ_API_KEYS"),
    "Gemini": _keys("GEMINI_API_KEYS"),
    "OpenRouter": _keys("OPENROUTER_API_KEYS"),
}[nome_prov]

if nome_prov == "OpenRouter":
    modelli, err = lista_openrouter()
elif not chiavi:
    modelli, err = [], f"Nessuna chiave {nome_prov} trovata nei Secrets."
elif nome_prov == "Groq":
    modelli, err = lista_groq(chiavi[0])
else:
    modelli, err = lista_gemini(chiavi[0])

if err:
    st.error(err)
elif not modelli:
    st.warning("Nessun modello trovato.")
else:
    st.success(f"Modelli trovati: {len(modelli)}")
    filtro = st.text_input("Filtra per nome (opzionale)", "").strip().lower()
    visibili = [m for m in modelli if filtro in m.lower()]
    scelti = st.multiselect("Scegli i modelli da provare (massimo 12 per volta)", visibili)
    if nome_prov == "OpenRouter" and not chiavi:
        st.info("Per provare i modelli OpenRouter serve `OPENROUTER_API_KEYS` nei Secrets.")
    if st.button("🧪 Prova i modelli selezionati", type="primary"):
        if not scelti:
            st.warning("Seleziona almeno un modello.")
        elif not chiavi:
            st.warning("Manca la chiave per questo servizio.")
        else:
            barra = st.progress(0.0)
            for i, mod in enumerate(scelti[:12]):
                ok, dett, sec = prova(nome_prov, mod, chiavi[0])
                st.session_state["mod_res"] = [
                    x for x in st.session_state["mod_res"]
                    if not (x["Servizio"] == nome_prov and x["Modello"] == mod)
                ] + [{
                    "Servizio": nome_prov, "Modello": mod,
                    "Esito": "✅ OK" if ok else "❌ No",
                    "Secondi": round(sec, 1), "Dettaglio": dett,
                }]
                barra.progress((i + 1) / min(len(scelti), 12))
            barra.empty()

res = st.session_state["mod_res"]
if res:
    st.subheader("Risultati delle prove")
    st.dataframe(pd.DataFrame(res), use_container_width=True, hide_index=True)
    ok_ = [x for x in res if x["Esito"].startswith("✅")]
    if ok_:
        st.subheader("Modelli funzionanti")
        for s in ("Groq", "Gemini", "OpenRouter"):
            nomi = [x["Modello"] for x in ok_ if x["Servizio"] == s]
            if nomi:
                st.markdown(f"**{s}**: " + ", ".join(f"`{n}`" for n in nomi))
        if any(x["Servizio"] == "OpenRouter" for x in ok_):
            ors = [x["Modello"] for x in ok_ if x["Servizio"] == "OpenRouter"]
            st.caption("Per i Secrets, usa lo stesso formato che hai già per `OPENROUTER_MODELS`:")
            st.code("OPENROUTER_MODELS = [" + ", ".join(f'"{m}"' for m in ors) + "]", language="toml")
            st.code('OPENROUTER_MODELS = "' + ",".join(ors) + '"', language="toml")
    if st.button("Cancella risultati"):
        st.session_state["mod_res"] = []
        st.rerun()

st.caption("I modelli gratuiti hanno limiti d'uso che cambiano nel tempo. Su OpenRouter alcuni modelli gratuiti possono usare i tuoi dati per migliorarsi: non inviare informazioni riservate.")
