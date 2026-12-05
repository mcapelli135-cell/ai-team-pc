import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import streamlit as st

import ai_core as core

st.set_page_config(page_title="Monitor Modelli", page_icon="📡", layout="wide")
core.stile()
core.gate()

st.title("📡 Monitor Modelli")
st.caption("Prova i modelli configurati e controlla quante richieste hai fatto in questa sessione.")

catalogo = core.catalogo()

with st.sidebar:
    effort = core.effort_box("mon_effort")

tab_monitor, tab_uso = st.tabs(["Monitor", "Contatore d'uso"])

with tab_monitor:
    if not catalogo:
        st.error("Nessun modello disponibile: controlla le chiavi nei Secrets.")
    else:
        c1, c2, c3 = st.columns(3)
        c1.metric("Chiavi Groq", len(core.chiavi("groq")))
        c2.metric("Chiavi Gemini", len(core.chiavi("gemini")))
        c3.metric("Chiavi OpenRouter", len(core.chiavi("openrouter")))

        scelti = st.multiselect(
            "Modelli da provare",
            catalogo,
            default=catalogo,
            format_func=core.fmt,
            key="mon_scelti",
        )
        st.caption(
            "Verrà fatta 1 richiesta per modello (" + str(len(scelti)) + "), a gruppi di 4. "
            "Il test chiede solo 'OK': non misura la qualità."
        )

        if st.button("▶️ Prova i modelli selezionati", type="primary", key="mon_avvia", disabled=not scelti):
            righe = []
            barra = st.progress(0.0, text="Avvio...")
            prova = [{"role": "user", "content": "Rispondi solo con la parola OK."}]
            for i in range(0, len(scelti), 4):
                gruppo = scelti[i : i + 4]
                compiti = [
                    {
                        "mid": m,
                        "messaggi": prova,
                        "kw": {"effort": effort, "max_tokens": 200, "timeout": 45},
                    }
                    for m in gruppo
                ]
                risultati = core.parallelo(compiti, max_workers=4)
                for m, (testo, err, sec, cod) in zip(gruppo, risultati):
                    servizio, modello = core.spezza(m)
                    dettaglio = (testo or err or "").replace("\n", " ")[:160]
                    righe.append(
                        {
                            "_mid": m,
                            "Stato": "✅" if testo else "❌",
                            "Servizio": servizio,
                            "Modello": modello,
                            "Secondi": round(sec, 1),
                            "Risposta o errore": dettaglio,
                        }
                    )
                fatti = min(len(scelti), i + len(gruppo))
                barra.progress(fatti / len(scelti), text="Provati " + str(fatti) + " di " + str(len(scelti)))
            barra.empty()
            st.session_state["mon_righe"] = righe

        righe = st.session_state.get("mon_righe")
        if righe:
            funzionanti = [r for r in righe if r["Stato"] == "✅"]
            st.success(str(len(funzionanti)) + " modelli ✅ su " + str(len(righe)) + " provati.")
            df = pd.DataFrame(righe).drop(columns=["_mid"])
            st.dataframe(df, hide_index=True)

            protetto = df.copy()
            for colonna in protetto.columns:
                protetto[colonna] = protetto[colonna].map(core.proteggi_cella)
            st.download_button(
                "⬇️ Scarica la tabella in CSV",
                protetto.to_csv(index=False).encode("utf-8-sig"),
                file_name="monitor_modelli.csv",
                mime="text/csv",
                key="mon_csv",
            )

            groq_ok = [core.spezza(r["_mid"])[1] for r in funzionanti if r["_mid"].startswith("groq::")]
            gem_ok = [core.spezza(r["_mid"])[1] for r in funzionanti if r["_mid"].startswith("gemini::")]
            or_ok = [core.spezza(r["_mid"])[1] for r in funzionanti if r["_mid"].startswith("openrouter::")]
            suggerite = []
            if groq_ok:
                suggerite.append('GROQ_MODEL = "' + groq_ok[0] + '"')
            if gem_ok:
                suggerite.append('GEMINI_MODEL = "' + gem_ok[0] + '"')
                suggerite.append('GEMINI_PRO_MODEL = "' + gem_ok[0] + '"')
            if or_ok:
                suggerite.append('OPENROUTER_MODELS = "' + ",".join(or_ok) + '"')
            if suggerite:
                st.markdown("**Righe suggerite per i Secrets** (usale solo se vuoi cambiare i modelli):")
                st.code("\n".join(suggerite), language="toml")
                st.caption("Queste righe non contengono chiavi. Non incollare mai chiavi in chat.")

with tab_uso:
    uso = st.session_state.get("uso", {})
    if not uso:
        st.info("Nessuna richiesta registrata in questa sessione.")
    else:
        righe_uso = []
        for mid, d in uso.items():
            servizio, modello = core.spezza(mid)
            medio = d["secondi"] / max(1, d["richieste"])
            righe_uso.append(
                {
                    "Servizio": servizio,
                    "Modello": modello,
                    "Richieste": d["richieste"],
                    "Riuscite": d["ok"],
                    "Errori": d["errori"],
                    "Limiti (429)": d["limiti"],
                    "Secondi medi": round(medio, 1),
                }
            )
        df_uso = pd.DataFrame(righe_uso)
        m1, m2, m3 = st.columns(3)
        m1.metric("Richieste totali", int(df_uso["Richieste"].sum()))
        m2.metric("Riuscite", int(df_uso["Riuscite"].sum()))
        m3.metric("Limiti raggiunti (429)", int(df_uso["Limiti (429)"].sum()))
        st.dataframe(df_uso, hide_index=True)
        if st.button("🧹 Azzera il contatore", key="uso_azzera"):
            st.session_state["uso"] = {}
            st.rerun()

st.caption("Il contatore conta solo le richieste fatte da queste pagine (non la chat principale) e riparte a ogni nuova sessione.")
