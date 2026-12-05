import hmac
import re

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Heatmap Mercato", page_icon="🗺️", layout="wide")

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


def raggruppa(testo, settore):
    return {t: settore for t in testo.split()}


PRESET = {
    "S&P 500 (principali titoli)": {
        **raggruppa("AAPL MSFT NVDA AVGO ORCL AMD CRM ADBE CSCO INTC QCOM", "Tecnologia"),
        **raggruppa("GOOGL META NFLX DIS T VZ", "Comunicazioni"),
        **raggruppa("AMZN TSLA HD MCD NKE SBUX", "Consumo discrezionale"),
        **raggruppa("WMT PG KO PEP COST", "Consumo base"),
        **raggruppa("LLY JNJ UNH MRK ABBV PFE", "Salute"),
        **raggruppa("JPM BAC V MA GS BRK-B", "Finanza"),
        **raggruppa("XOM CVX", "Energia"),
        **raggruppa("CAT BA GE UPS", "Industria"),
    },
    "FTSE MIB (principali titoli)": {
        **raggruppa("ISP.MI UCG.MI BAMI.MI BPE.MI MB.MI FBK.MI BMPS.MI", "Banche"),
        **raggruppa("G.MI UNI.MI PST.MI", "Assicurazioni e servizi finanziari"),
        **raggruppa("ENI.MI TEN.MI SPM.MI", "Energia e petrolio"),
        **raggruppa("ENEL.MI TRN.MI SRG.MI A2A.MI", "Utilities"),
        **raggruppa("STLAM.MI RACE.MI PIRC.MI IVG.MI", "Auto e mezzi"),
        **raggruppa("LDO.MI PRY.MI IP.MI BZU.MI", "Industria"),
        **raggruppa("AMP.MI REC.MI DIA.MI", "Salute"),
        **raggruppa("TIT.MI INW.MI NEXI.MI", "Telecom e tecnologia"),
        **raggruppa("MONC.MI BC.MI CPR.MI", "Lusso e consumi"),
    },
    "Europa (blue chip)": {
        **raggruppa("ASML.AS SAP.DE SIE.DE", "Tecnologia e industria"),
        **raggruppa("MC.PA OR.PA ADS.DE BMW.DE ITX.MC", "Lusso e consumi"),
        **raggruppa("SAN.PA NOVN.SW ROG.SW AZN.L", "Salute"),
        **raggruppa("TTE.PA SHEL.L", "Energia"),
        **raggruppa("HSBA.L ALV.DE SAN.MC", "Finanza"),
        **raggruppa("NESN.SW ULVR.L", "Consumo base"),
        **raggruppa("AIR.PA", "Industria"),
        **raggruppa("DTE.DE IBE.MC", "Telecom e utilities"),
    },
    "ETF e indici": {
        **raggruppa("SPY QQQ IWM", "Azionario USA"),
        **raggruppa("EFA EEM VGK", "Azionario estero"),
        **raggruppa("GLD SLV USO", "Materie prime"),
        **raggruppa("TLT IEF HYG", "Obbligazioni"),
        **raggruppa("XLK XLF XLE XLV XLY XLP", "Settori USA"),
    },
    "Crypto": {
        **raggruppa("BTC-USD", "Riserva di valore"),
        **raggruppa("ETH-USD SOL-USD ADA-USD AVAX-USD BNB-USD", "Smart contract"),
        **raggruppa("XRP-USD LTC-USD", "Pagamenti"),
        **raggruppa("DOGE-USD", "Meme"),
        **raggruppa("LINK-USD TRX-USD", "Altro"),
    },
}

FINESTRE = ["1 giorno", "1 settimana", "1 mese", "3 mesi", "Da inizio anno", "1 anno"]
GIORNI = {"1 giorno": 1, "1 settimana": 5, "1 mese": 21, "3 mesi": 63}


@st.cache_data(ttl=900, show_spinner=False)
def scarica_multi(tickers):
    try:
        raw = yf.download(
            list(tickers), period="1y", interval="1d", auto_adjust=True,
            group_by="ticker", progress=False, threads=True,
        )
    except Exception as e:
        return None, None, f"Errore nel download: {type(e).__name__}"
    if raw is None or raw.empty:
        return None, None, "Nessun dato ricevuto."
    closes, vols = {}, {}
    if isinstance(raw.columns, pd.MultiIndex):
        livello0 = set(raw.columns.get_level_values(0))
        for t in tickers:
            if t not in livello0:
                continue
            sub = raw[t]
            if "Close" not in sub.columns:
                continue
            c = sub["Close"].dropna()
            if len(c) >= 2:
                closes[t] = c
                if "Volume" in sub.columns:
                    vols[t] = sub["Volume"].reindex(c.index).fillna(0)
                else:
                    vols[t] = pd.Series(0.0, index=c.index)
    elif "Close" in raw.columns and len(tickers) == 1:
        c = raw["Close"].dropna()
        if len(c) >= 2:
            closes[tickers[0]] = c
            vols[tickers[0]] = raw["Volume"].reindex(c.index).fillna(0) if "Volume" in raw.columns else pd.Series(0.0, index=c.index)
    if not closes:
        return None, None, "Nessun simbolo ha restituito dati."
    return closes, vols, ""


def variazione(c, finestra):
    ultimo = float(c.iloc[-1])
    if finestra == "1 anno":
        base = float(c.iloc[0])
    elif finestra == "Da inizio anno":
        anno = c.index[-1].year
        prima = c[c.index.year < anno]
        base = float(prima.iloc[-1]) if len(prima) else float(c[c.index.year == anno].iloc[0])
    else:
        n = GIORNI[finestra]
        base = float(c.iloc[0]) if len(c) <= n else float(c.iloc[-1 - n])
    if base == 0 or np.isnan(base):
        return np.nan
    return (ultimo / base - 1) * 100


def costruisci_tabella(mappa, closes, vols, finestra, peso_tipo):
    righe = []
    for t, sett in mappa.items():
        if t not in closes:
            continue
        c = closes[t]
        v = variazione(c, finestra)
        if np.isnan(v):
            continue
        if peso_tipo == "Controvalore scambiato":
            p = float((c * vols[t]).tail(20).mean())
        else:
            p = 1.0
        righe.append({"Simbolo": t, "Settore": sett, "Prezzo": float(c.iloc[-1]), "Var": float(v), "Peso": p})
    df = pd.DataFrame(righe)
    if df.empty:
        return df
    pos = df.loc[df["Peso"] > 0, "Peso"]
    riserva = float(pos.median()) if len(pos) else 1.0
    df["Peso"] = df["Peso"].where(df["Peso"] > 0, riserva)
    df["Peso"] = df["Peso"].fillna(riserva)
    return df


def treemap(df, lim):
    ids, labels, parents, values, colors, texts, hovers = [], [], [], [], [], [], []
    root_var = float(np.average(df["Var"], weights=df["Peso"]))
    ids.append("ROOT"); labels.append("Mercato"); parents.append("")
    values.append(0); colors.append(root_var); texts.append(""); hovers.append("")
    for sett, g in df.groupby("Settore"):
        sid = f"S::{sett}"
        v = float(np.average(g["Var"], weights=g["Peso"]))
        ids.append(sid); labels.append(sett); parents.append("ROOT")
        values.append(0); colors.append(v); texts.append(sett)
        hovers.append(f"{sett}: {v:+.2f}% (media pesata)")
        for _, r in g.iterrows():
            ids.append(f"T::{r['Simbolo']}"); labels.append(r["Simbolo"]); parents.append(sid)
            values.append(float(r["Peso"])); colors.append(float(r["Var"]))
            texts.append(f"<b>{r['Simbolo']}</b><br>{r['Var']:+.1f}%")
            hovers.append(f"{r['Simbolo']}<br>Prezzo {r['Prezzo']:,.2f}<br>Variazione {r['Var']:+.2f}%")
    fig = go.Figure(go.Treemap(
        ids=ids, labels=labels, parents=parents, values=values,
        branchvalues="remainder",
        text=texts, textinfo="text", hovertext=hovers, hoverinfo="text",
        marker=dict(
            colors=colors,
            colorscale=[[0, "#C0392B"], [0.5, "#2A2A27"], [1, "#2E9E6B"]],
            cmid=0, cmin=-lim, cmax=lim, showscale=True,
            colorbar=dict(title="%"),
            line=dict(color=BG, width=1),
        ),
        root_color=BG,
        pathbar=dict(visible=False),
    ))
    fig.update_layout(
        height=680, paper_bgcolor=BG, font=dict(color=TXT),
        margin=dict(l=5, r=5, t=10, b=5),
    )
    return fig


_gate()
st.title("🗺️ Heatmap di mercato")
st.caption("Ogni rettangolo è un titolo, raggruppato per settore. Verde = sale, rosso = scende.")

c1, c2, c3 = st.columns([2, 1, 1])
nome = c1.selectbox("Mercato", list(PRESET.keys()) + ["Lista personalizzata"])
finestra = c2.selectbox("Variazione su", FINESTRE, index=0)
peso_tipo = c3.selectbox("Dimensione rettangoli", ["Controvalore scambiato", "Tutti uguali"])

if nome == "Lista personalizzata":
    testo = st.text_area("Simboli separati da virgola o spazio", "AAPL, MSFT, ENI.MI, BTC-USD", height=80)
    elenco = [x.strip().upper() for x in re.split(r"[,\s]+", testo) if x.strip()]
    elenco = list(dict.fromkeys(elenco))
    validi = [x for x in elenco if re.fullmatch(r"[A-Z0-9.\-=\^]{1,15}", x)]
    if len(validi) != len(elenco):
        st.warning("Alcuni simboli non sono validi e sono stati ignorati.")
    if len(validi) > 60:
        st.warning("Uso solo i primi 60 simboli.")
        validi = validi[:60]
    mappa = {t: "Personalizzata" for t in validi}
else:
    mappa = PRESET[nome]

if len(mappa) < 2:
    st.info("Inserisci almeno 2 simboli.")
    st.stop()

with st.spinner("Scarico i dati di mercato..."):
    closes, vols, err = scarica_multi(tuple(mappa.keys()))
if closes is None:
    st.error(err)
    st.stop()

df = costruisci_tabella(mappa, closes, vols, finestra, peso_tipo)
if df.empty:
    st.error("Nessun dato utilizzabile per questa selezione.")
    st.stop()

mancanti = [t for t in mappa if t not in set(df["Simbolo"])]
lim = float(max(1.0, np.nanpercentile(np.abs(df["Var"]), 90)))
pesi_media = float(np.average(df["Var"], weights=df["Peso"]))

k1, k2, k3, k4 = st.columns(4)
k1.metric("Titoli mostrati", len(df))
k2.metric("In rialzo", int((df["Var"] > 0).sum()))
k3.metric("In ribasso", int((df["Var"] < 0).sum()))
k4.metric("Media pesata", f"{pesi_media:+.2f}%")

st.plotly_chart(treemap(df, lim), use_container_width=True)

if mancanti:
    st.caption("Simboli senza dati (non disponibili su Yahoo Finance in questo momento): " + ", ".join(mancanti))

a, b = st.columns(2)
ordinato = df.sort_values("Var", ascending=False)
vista = lambda d: d[["Simbolo", "Settore", "Prezzo", "Var"]].rename(columns={"Var": "Variazione %"}).round(2)
with a:
    st.subheader("🔝 Migliori")
    st.dataframe(vista(ordinato.head(8)), hide_index=True, use_container_width=True)
with b:
    st.subheader("🔻 Peggiori")
    st.dataframe(vista(ordinato.tail(8).iloc[::-1]), hide_index=True, use_container_width=True)

st.subheader("Per settore")
sett = (
    df.groupby("Settore")
    .apply(lambda g: pd.Series({"Titoli": len(g), "Media %": float(np.average(g["Var"], weights=g["Peso"]))}))
    .reset_index()
    .sort_values("Media %", ascending=False)
)
sett["Media %"] = sett["Media %"].round(2)
sett["Titoli"] = sett["Titoli"].astype(int)
st.dataframe(sett, hide_index=True, use_container_width=True)

st.caption("Strumento informativo, non consulenza finanziaria. Dati Yahoo Finance gratuiti, possibili ritardi o simboli mancanti. Il controvalore mescola valute diverse ed è solo indicativo.")
