import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

import ai_core as core

st.set_page_config(page_title="Qualità AI", page_icon="⚖️", layout="wide")
core.stile()
core.gate()

st.title("⚖️ Qualità AI")
st.caption("Giuria · Router · Miglioratore di prompt")

catalogo = core.catalogo()
if not catalogo:
    st.error("Nessun modello disponibile: controlla le chiavi nei Secrets.")
    st.stop()

with st.sidebar:
    effort = core.effort_box("qa_effort")

SISTEMA = (
    "Sei un assistente esperto. Rispondi sempre in italiano, in modo chiaro, preciso e ben strutturato. "
    "Se non sei sicuro di un'informazione, dillo apertamente."
)
SISTEMA_GIUDICE = (
    "Sei un giudice imparziale ed esigente. Valuti risposte anonime di assistenti AI. "
    "Scrivi in italiano e segnala senza esitazioni errori o affermazioni non verificabili."
)

# categoria: (etichetta, espressione regolare, modelli preferiti in ordine)
CATEGORIE = {
    "codice": (
        "💻 Codice e programmazione",
        r"\b(python|javascript|java|sql|html|css|codice|funzione|script|bug|debug|programma|algoritmo|api|regex|classe|libreria|traceback|stacktrace)\b",
        ["gpt-oss-120b", "qwen", "nemotron-3-ultra", "gemini-3-flash"],
    ),
    "matematica": (
        "🧮 Matematica e logica",
        r"(\b(calcola|equazione|derivata|integrale|probabilit\w*|teorema|dimostra|matrice|logaritmo|statistic\w*|percentuale)\b|\d\s*[\+\-\*/\^]\s*\d)",
        ["gpt-oss-120b", "nemotron-3-ultra", "gemini-3-flash", "nemotron-3-nano-omni"],
    ),
    "finanza": (
        "📈 Finanza e investimenti",
        r"\b(azioni|etf|obbligazion\w*|portafoglio|investi\w*|borsa|dividend\w*|mutuo|tasse|inflazione|bilancio|crypto|bitcoin|rendimento|titolo)\b",
        ["gemini-3-flash", "gpt-oss-120b", "nemotron-3-ultra"],
    ),
    "scrittura": (
        "✍️ Scrittura creativa e professionale",
        r"\b(email|mail|lettera|articolo|post|racconto|poesia|storia|slogan|discorso|scrivi|riscrivi|presentazione)\b",
        ["gemini-3-flash", "gemma-4", "gpt-oss-120b"],
    ),
    "riassunto": (
        "📝 Riassunto, traduzione, correzione",
        r"\b(riassumi|riassunto|sintetizza|traduci|traduzione|correggi|parafrasa)\b",
        ["gemini", "gemma-4", "gpt-oss-20b"],
    ),
    "ricerca": (
        "🔎 Fatti, spiegazioni, attualità",
        r"(\b(chi è|chi era|quando|dove|capitale|notizie|attualità|spiegami|cos'è|che cos'è|differenza|differenze)\b)",
        ["gemini-3-flash", "gpt-oss-120b", "gemma-4"],
    ),
    "generale": ("💬 Conversazione generale", "", ["gpt-oss-120b", "gemini-3-flash", "gemma-4"]),
}


def classifica_regole(testo):
    punteggi = {}
    for chiave, (_, regex, _) in CATEGORIE.items():
        if regex:
            n = len(re.findall(regex, testo, flags=re.IGNORECASE))
            if n:
                punteggi[chiave] = n
    if not punteggi:
        return "generale"
    return max(punteggi, key=punteggi.get)


def classifica_ai(testo):
    prompt = (
        "Classifica la richiesta seguente in UNA sola categoria. Categorie: "
        + ", ".join(CATEGORIE)
        + ". Rispondi solo con il nome della categoria.\n\nRichiesta:\n"
        + testo[:2000]
    )
    t, e, mid, sec = core.chiedi(
        core.messaggi("Sei un classificatore. Rispondi con una sola parola.", prompt),
        effort="low",
        max_tokens=300,
    )
    if not t:
        return "", e
    basso = t.lower()
    trovate = [(basso.find(k), k) for k in CATEGORIE if basso.find(k) >= 0]
    if not trovate:
        return "", "Risposta non riconosciuta: " + t[:80]
    return min(trovate)[1], ""


def modelli_per(categoria):
    ordine = []
    for pattern in CATEGORIE[categoria][2]:
        for m in catalogo:
            if pattern.lower() in m.lower() and m not in ordine:
                ordine.append(m)
    return ordine or core.ordine_auto()


def mostra_giuria(d):
    if d["risposte"]:
        st.markdown("### Risposte dei giurati")
        colonne = st.columns(len(d["risposte"]))
        for col, r in zip(colonne, d["risposte"]):
            with col:
                st.markdown("**Risposta " + r["lettera"] + "** · " + core.fmt(r["mid"]) + " · " + format(r["sec"], ".1f") + " s")
                st.markdown(r["testo"])
    if d["verdetto"]:
        st.markdown("### Verdetto del giudice")
        st.caption("Giudice: " + core.fmt(d["giudice"]))
        st.markdown(d["verdetto"])
    elif len(d["risposte"]) == 1:
        st.warning("Ha risposto un solo modello: senza almeno 2 risposte il giudice non può confrontare.")
    elif not d["risposte"]:
        st.error("Nessun modello ha risposto.")
    core.mostra_errori(d["errori"])


def mostra_router(d):
    st.markdown("**Categoria riconosciuta:** " + CATEGORIE[d["categoria"]][0] + " (metodo: " + d["metodo"] + ")")
    st.caption("Ordine dei modelli proposti: " + " → ".join(core.fmt(m) for m in d["proposti"][:4]))
    if d["testo"]:
        st.caption("Ha risposto: " + core.fmt(d["usato"]) + " · " + format(d["sec"], ".1f") + " s")
        st.markdown(d["testo"])
    core.mostra_errori(d["errori"])


def mostra_miglioratore(d):
    st.markdown("### Prompt migliorato")
    st.code(d["migliorato"], language="text")
    st.caption("Usa l'icona in alto a destra del riquadro per copiarlo. Modello usato: " + core.fmt(d["mid"]))
    sinistra, destra = st.columns(2)
    with sinistra:
        st.markdown("**Risposta al prompt originale**")
        st.markdown(d["risp_originale"] or "_Nessuna risposta._")
    with destra:
        st.markdown("**Risposta al prompt migliorato**")
        st.markdown(d["risp_migliorata"] or "_Nessuna risposta._")
    core.mostra_errori(d["errori"])


tab_giuria, tab_router, tab_miglio = st.tabs(["Giuria", "Router", "Miglioratore di prompt"])

# ------------------------------------------------------------------ GIURIA
with tab_giuria:
    st.subheader("Giuria di modelli")
    st.write(
        "Più modelli rispondono alla stessa domanda. Poi un modello giudice, che vede le risposte in forma "
        "anonima, le confronta e scrive la risposta finale."
    )
    domanda = st.text_area(
        "Domanda",
        height=120,
        key="g_domanda",
        placeholder="Es.: Quali sono i pro e i contro di un ETF a distribuzione rispetto a uno ad accumulo?",
    )
    giurati = st.multiselect(
        "Modelli della giuria (da 2 a 5)",
        catalogo,
        default=core.ordine_auto()[:3],
        format_func=core.fmt,
        key="g_giurati",
    )
    giudice = core.scelta_modello("Modello giudice", "g_giudice")
    st.caption("Richieste previste: " + str(len(giurati)) + " giurati + 1 giudice = " + str(len(giurati) + 1) + ".")

    if st.button("⚖️ Avvia la giuria", type="primary", key="g_avvia"):
        if not domanda.strip():
            st.warning("Scrivi una domanda.")
        elif len(giurati) < 2:
            st.warning("Scegli almeno 2 modelli.")
        elif len(giurati) > 5:
            st.warning("Scegli al massimo 5 modelli.")
        else:
            with st.spinner("I modelli stanno rispondendo..."):
                compiti = [
                    {
                        "mid": m,
                        "messaggi": core.messaggi(SISTEMA, domanda.strip()),
                        "kw": {"effort": effort, "max_tokens": 1500},
                    }
                    for m in giurati
                ]
                risultati = core.parallelo(compiti, max_workers=4)
                risposte, errori = [], []
                for m, (t, e, s, c) in zip(giurati, risultati):
                    if t:
                        risposte.append({"lettera": chr(65 + len(risposte)), "mid": m, "testo": t, "sec": s})
                    else:
                        errori.append(core.fmt(m) + ": " + str(e))
                verdetto, mid_giudice = "", ""
                if len(risposte) >= 2:
                    blocchi = "\n\n".join(
                        "### Risposta " + r["lettera"] + "\n" + r["testo"][:3500] for r in risposte
                    )
                    prompt = (
                        "Domanda dell'utente:\n" + domanda.strip() + "\n\nQui sotto ci sono "
                        + str(len(risposte)) + " risposte anonime di modelli diversi.\n\n" + blocchi
                        + "\n\nCompito: 1) valuta ogni risposta in una riga (correttezza, completezza, chiarezza); "
                        "2) indica i punti su cui concordano e le divergenze importanti, segnalando errori evidenti; "
                        "3) scrivi la RISPOSTA FINALE migliore in italiano, unendo il meglio delle risposte. "
                        "Usa i titoli: Valutazioni, Accordi e divergenze, Risposta finale."
                    )
                    verdetto, err_g, mid_giudice, _ = core.chiedi(
                        core.messaggi(SISTEMA_GIUDICE, prompt),
                        scelta=giudice,
                        effort=effort,
                        max_tokens=2500,
                    )
                    if not verdetto:
                        errori.append("Giudice: " + str(err_g))
            st.session_state["g_ris"] = {
                "risposte": risposte,
                "verdetto": verdetto,
                "giudice": mid_giudice,
                "errori": errori,
            }

    if "g_ris" in st.session_state:
        mostra_giuria(st.session_state["g_ris"])

# ------------------------------------------------------------------ ROUTER
with tab_router:
    st.subheader("Router: il modello giusto per ogni domanda")
    st.write(
        "Riconosce il tipo di domanda e prova prima i modelli che ritengo più adatti. "
        "La tabella categoria → modelli è una **mia ipotesi, non è stata misurata**."
    )
    richiesta = st.text_area(
        "Domanda",
        height=120,
        key="r_domanda",
        placeholder="Es.: Scrivi una funzione Python che ordina una lista",
    )
    metodo = st.radio(
        "Come classificare la domanda",
        ["Regole semplici (veloce, nessuna richiesta all'AI)", "Con l'AI (più precisa, 1 richiesta in più)"],
        key="r_metodo",
    )
    if st.button("🧭 Instrada e rispondi", type="primary", key="r_avvia"):
        if not richiesta.strip():
            st.warning("Scrivi una domanda.")
        else:
            errori = []
            with st.spinner("Classifico e rispondo..."):
                if metodo.startswith("Con l'AI"):
                    categoria, err_c = classifica_ai(richiesta)
                    if categoria:
                        nome_metodo = "AI"
                    else:
                        categoria = classifica_regole(richiesta)
                        nome_metodo = "regole (l'AI non ha risposto)"
                        errori.append("Classificazione AI: " + str(err_c))
                else:
                    categoria = classifica_regole(richiesta)
                    nome_metodo = "regole"
                proposti = modelli_per(categoria)
                t, e, usato, sec = core.chiedi(
                    core.messaggi(SISTEMA, richiesta.strip()),
                    ordine=proposti,
                    n=4,
                    effort=effort,
                    max_tokens=1800,
                )
                if not t:
                    errori.append(str(e))
            st.session_state["r_ris"] = {
                "categoria": categoria,
                "metodo": nome_metodo,
                "proposti": proposti,
                "testo": t,
                "usato": usato,
                "sec": sec,
                "errori": errori,
            }

    if "r_ris" in st.session_state:
        mostra_router(st.session_state["r_ris"])

# ------------------------------------------------------------- MIGLIORATORE
with tab_miglio:
    st.subheader("Miglioratore di prompt")
    st.write("Riscrive una richiesta vaga in una più chiara e mostra le due risposte affiancate.")
    vago = st.text_area("Richiesta (anche vaga)", height=100, key="m_vago", placeholder="Es.: Parlami di investimenti")
    contesto = st.text_input("Obiettivo o contesto (facoltativo)", key="m_contesto")
    modello_m = core.scelta_modello("Modello", "m_modello")
    st.caption("Richieste previste: 3 (miglioramento + 2 risposte).")

    if st.button("✨ Migliora e confronta", type="primary", key="m_avvia"):
        if not vago.strip():
            st.warning("Scrivi una richiesta.")
        else:
            errori = []
            with st.spinner("Miglioro il prompt e confronto le risposte..."):
                istruzioni = (
                    "Sei un esperto di prompt engineering. Riscrivi la richiesta dell'utente in un prompt migliore: "
                    "specifica ruolo, obiettivo, contesto, formato dell'output e criteri di qualità, senza inventare "
                    "fatti e mantenendo l'intento originale. Scrivi in italiano. "
                    "Rispondi SOLO con il prompt migliorato, senza commenti e senza virgolette."
                )
                utente = "Richiesta originale:\n" + vago.strip()
                if contesto.strip():
                    utente += "\n\nObiettivo o contesto: " + contesto.strip()
                migliorato, err_m, mid, sec = core.chiedi(
                    core.messaggi(istruzioni, utente),
                    scelta=modello_m,
                    effort=effort,
                    max_tokens=1200,
                )
                if not migliorato:
                    st.error("Non sono riuscito a migliorare il prompt.")
                    core.mostra_errori([err_m])
                else:
                    compiti = [
                        {
                            "mid": mid,
                            "messaggi": core.messaggi(SISTEMA, testo_prompt),
                            "kw": {"effort": effort, "max_tokens": 1500},
                        }
                        for testo_prompt in (vago.strip(), migliorato)
                    ]
                    risultati = core.parallelo(compiti, max_workers=2)
                    for nome, r in zip(("originale", "migliorato"), risultati):
                        if not r[0]:
                            errori.append("Risposta al prompt " + nome + ": " + str(r[1]))
                    st.session_state["m_ris"] = {
                        "migliorato": migliorato,
                        "mid": mid,
                        "risp_originale": risultati[0][0],
                        "risp_migliorata": risultati[1][0],
                        "errori": errori,
                    }

    if "m_ris" in st.session_state:
        mostra_miglioratore(st.session_state["m_ris"])
