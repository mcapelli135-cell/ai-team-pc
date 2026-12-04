import hmac
import re

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import yfinance as yf
from plotly.subplots import make_subplots

st.set_page_config(page_title="Analisi Finanza", page_icon="📈", layout="wide")

BG, PANEL, TXT, ACC = "#141413", "#1A1A18", "#ECEBE8", "#D97757"
UP, DOWN, GRID = "#5FB98A", "#E5675A", "#2A2A27"

st.markdown(
    f"""<style>
.stApp {{ background:{BG}; color:{TXT}; }}
section[data-testid="stSidebar"] {{ background:{PANEL}; }}
.stButton>button[kind="primary"], .stFormSubmitButton>button[kind="primary"] {{
    background:{ACC}; border:none; color:#fff; }}
</style>""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------- utilità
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


def eur(x):
    return f"{x:,.0f} €".replace(",", ".")


def stile(fig, h=500):
    fig.update_layout(
        height=h,
        paper_bgcolor=BG,
        plot_bgcolor=BG,
        font=dict(color=TXT),
        margin=dict(l=10, r=10, t=40, b=10),
        legend=dict(orientation="h", y=1.04, x=0),
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


# ---------------------------------------------------------------- AI
def chiedi_ai(prompt):
    testo_sys = "Sei un assistente che spiega l'analisi tecnica in italiano semplice. Non dai consulenza finanziaria."
    modello_g = str(_secret("GROQ_MODEL", "") or "openai/gpt-oss-120b")
    for k in _keys("GROQ_API_KEYS"):
        try:
            r = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {k}"},
                json={
                    "model": modello_g,
                    "messages": [
                        {"role": "system", "content": testo_sys},
                        {"role": "user", "content": prompt},
                    ],
                    "reasoning_effort": "low",
                    "max_tokens": 1500,
                    "temperature": 0.4,
                },
                timeout=60,
            )
            if r.status_code == 200:
                t = (r.json()["choices"][0]["message"].get("content") or "").strip()
                if t:
                    return t
        except Exception:
            continue
    modello_m = str(_secret("GEMINI_MODEL", "") or "gemini-2.5-flash")
    for k in _keys("GEMINI_API_KEYS"):
        try:
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{modello_m}:generateContent",
                headers={"x-goog-api-key": k},
                json={
                    "systemInstruction": {"parts": [{"text": testo_sys}]},
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                },
                timeout=60,
            )
            if r.status_code == 200:
                parts = r.json()["candidates"][0]["content"]["parts"]
                t = "".join(p.get("text", "") for p in parts).strip()
                if t:
                    return t
        except Exception:
            continue
    return None


# ---------------------------------------------------------------- analisi tecnica
@st.cache_data(ttl=600, show_spinner=False)
def scarica(ticker, periodo, intervallo):
    try:
        df = yf.Ticker(ticker).history(period=periodo, interval=intervallo, auto_adjust=True)
    except Exception as e:
        return None, f"Errore nel download: {type(e).__name__}"
    if df is None or df.empty:
        return None, "Nessun dato trovato per questo simbolo."
    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"]).copy()
    if getattr(df.index, "tz", None) is not None:
        df.index = df.index.tz_localize(None)
    if len(df) < 5:
        return None, "Dati insufficienti."
    return df, ""


def calcola(df):
    d = df.copy()
    c = d["Close"]
    for n in (20, 50, 200):
        d[f"SMA{n}"] = c.rolling(n).mean()
    sd = c.rolling(20).std()
    d["BB_up"] = d["SMA20"] + 2 * sd
    d["BB_low"] = d["SMA20"] - 2 * sd
    delta = c.diff()
    su = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    giu = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    d["RSI"] = 100 - 100 / (1 + su / giu)
    e12 = c.ewm(span=12, adjust=False).mean()
    e26 = c.ewm(span=26, adjust=False).mean()
    d["MACD"] = e12 - e26
    d["MACD_S"] = d["MACD"].ewm(span=9, adjust=False).mean()
    d["MACD_H"] = d["MACD"] - d["MACD_S"]
    return d


def segnali(d):
    r = d.iloc[-1]
    px = r["Close"]
    out = []
    rsi = r["RSI"]
    if pd.notna(rsi):
        if rsi >= 70:
            out.append(f"RSI {rsi:.0f}: ipercomprato (la salita potrebbe essere tirata).")
        elif rsi <= 30:
            out.append(f"RSI {rsi:.0f}: ipervenduto (la discesa potrebbe essere eccessiva).")
        else:
            out.append(f"RSI {rsi:.0f}: zona neutra.")
    for nome in ("SMA50", "SMA200"):
        v = r[nome]
        if pd.notna(v):
            pos = "sopra" if px > v else "sotto"
            out.append(f"Prezzo {pos} la media a {nome[3:]} periodi ({v:.2f}).")
    h = d["MACD_H"].dropna()
    if len(h) >= 2:
        if h.iloc[-1] > 0 and h.iloc[-2] <= 0:
            out.append("MACD: appena avvenuto un incrocio rialzista.")
        elif h.iloc[-1] < 0 and h.iloc[-2] >= 0:
            out.append("MACD: appena avvenuto un incrocio ribassista.")
        elif h.iloc[-1] > 0:
            out.append("MACD sopra la linea di segnale: momentum positivo.")
        else:
            out.append("MACD sotto la linea di segnale: momentum negativo.")
    if pd.notna(r["BB_up"]):
        if px > r["BB_up"]:
            out.append("Prezzo sopra la banda di Bollinger superiore (movimento forte).")
        elif px < r["BB_low"]:
            out.append("Prezzo sotto la banda di Bollinger inferiore (movimento forte).")
        else:
            out.append("Prezzo dentro le bande di Bollinger.")
    return out


def grafico(d, ticker, m20, m50, m200, bb):
    fig = make_subplots(
        rows=4, cols=1, shared_xaxes=True, vertical_spacing=0.03,
        row_heights=[0.5, 0.13, 0.18, 0.19],
    )
    fig.add_trace(
        go.Candlestick(
            x=d.index, open=d["Open"], high=d["High"], low=d["Low"], close=d["Close"],
            increasing_line_color=UP, decreasing_line_color=DOWN, name="Prezzo",
        ), row=1, col=1,
    )
    if bb:
        fig.add_trace(go.Scatter(x=d.index, y=d["BB_up"], line=dict(color="#8A8A85", width=1, dash="dot"), name="Bollinger sup."), row=1, col=1)
        fig.add_trace(go.Scatter(x=d.index, y=d["BB_low"], line=dict(color="#8A8A85", width=1, dash="dot"), fill="tonexty", fillcolor="rgba(138,138,133,0.08)", name="Bollinger inf."), row=1, col=1)
    for attivo, col, colore in ((m20, "SMA20", "#E8C468"), (m50, "SMA50", ACC), (m200, "SMA200", "#6FA8DC")):
        if attivo:
            fig.add_trace(go.Scatter(x=d.index, y=d[col], line=dict(color=colore, width=1.5), name=col), row=1, col=1)
    cols_vol = [UP if c >= o else DOWN for o, c in zip(d["Open"], d["Close"])]
    fig.add_trace(go.Bar(x=d.index, y=d["Volume"], marker_color=cols_vol, name="Volume", showlegend=False), row=2, col=1)
    fig.add_trace(go.Scatter(x=d.index, y=d["RSI"], line=dict(color=ACC, width=1.5), name="RSI"), row=3, col=1)
    fig.add_hline(y=70, line=dict(color=DOWN, width=1, dash="dash"), row=3, col=1)
    fig.add_hline(y=30, line=dict(color=UP, width=1, dash="dash"), row=3, col=1)
    cols_h = [UP if (pd.notna(x) and x >= 0) else DOWN for x in d["MACD_H"]]
    fig.add_trace(go.Bar(x=d.index, y=d["MACD_H"], marker_color=cols_h, name="Istogramma MACD", showlegend=False), row=4, col=1)
    fig.add_trace(go.Scatter(x=d.index, y=d["MACD"], line=dict(color="#6FA8DC", width=1.3), name="MACD"), row=4, col=1)
    fig.add_trace(go.Scatter(x=d.index, y=d["MACD_S"], line=dict(color="#E8C468", width=1.3), name="Segnale"), row=4, col=1)
    fig.update_yaxes(range=[0, 100], row=3, col=1)
    fig.update_layout(xaxis_rangeslider_visible=False, title=f"{ticker}")
    fig.update_xaxes(rangeslider_visible=False)
    return stile(fig, 880)


def tab_analisi():
    c1, c2, c3 = st.columns([2, 1, 1])
    ticker = c1.text_input("Simbolo", value="AAPL", help="Esempi: AAPL, ENI.MI, BTC-USD, ^GSPC, EURUSD=X").strip().upper()
    periodo = c2.selectbox("Periodo", ["3mo", "6mo", "1y", "2y", "5y"], index=2)
    intervallo = c3.selectbox("Candele", ["1d", "1wk"], index=0, format_func=lambda x: "Giornaliere" if x == "1d" else "Settimanali")
    o1, o2, o3, o4 = st.columns(4)
    m20 = o1.checkbox("Media 20", True)
    m50 = o2.checkbox("Media 50", True)
    m200 = o3.checkbox("Media 200", False)
    bb = o4.checkbox("Bollinger", True)

    if not re.fullmatch(r"[A-Z0-9.\-=\^]{1,15}", ticker or ""):
        st.warning("Inserisci un simbolo valido (lettere, numeri e . - = ^).")
        return
    with st.spinner("Scarico i dati..."):
        df, err = scarica(ticker, periodo, intervallo)
    if df is None:
        st.error(err)
        return
    d = calcola(df)
    ultimo = float(d["Close"].iloc[-1])
    prec = float(d["Close"].iloc[-2])
    primo = float(d["Close"].iloc[0])
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Ultimo prezzo", f"{ultimo:,.2f}", f"{(ultimo / prec - 1) * 100:+.2f}% ultima candela")
    m2.metric("Variazione periodo", f"{(ultimo / primo - 1) * 100:+.1f}%")
    m3.metric("Massimo periodo", f"{float(d['High'].max()):,.2f}")
    m4.metric("Minimo periodo", f"{float(d['Low'].min()):,.2f}")

    st.plotly_chart(grafico(d, ticker, m20, m50, m200, bb), use_container_width=True)

    sig = segnali(d)
    st.subheader("Cosa dicono gli indicatori")
    for s in sig:
        st.markdown(f"- {s}")

    chiave = f"ai_{ticker}_{periodo}_{intervallo}"
    if st.button("🤖 Commento AI in parole semplici", type="primary"):
        prompt = (
            f"Simbolo: {ticker}. Ultimo prezzo {ultimo:.2f}, variazione nel periodo {(ultimo / primo - 1) * 100:+.1f}%.\n"
            "Segnali tecnici:\n" + "\n".join(f"- {s}" for s in sig) +
            "\n\nSpiega in italiano semplice, in massimo 150 parole, cosa suggeriscono questi indicatori, "
            "quali sono i limiti dell'analisi tecnica e chiudi ricordando che non è consulenza finanziaria."
        )
        with st.spinner("L'AI sta scrivendo..."):
            st.session_state[chiave] = chiedi_ai(prompt) or "Nessun motore AI disponibile al momento. Riprova tra poco."
    if st.session_state.get(chiave):
        st.info(st.session_state[chiave])


# ---------------------------------------------------------------- simulatore
PROFILI = {
    "Prudente (obbligazionario)": (3.0, 6.0),
    "Bilanciato": (5.0, 10.0),
    "Dinamico": (7.0, 16.0),
    "Azionario globale": (8.0, 18.0),
}


def simula(cap0, vers, anni, mu, sigma, costi, infl, n, seed):
    mesi = int(round(anni * 12))
    rng = np.random.default_rng(int(seed))
    mu_n = mu - costi
    drift = (mu_n - 0.5 * sigma ** 2) / 12
    vol = sigma / np.sqrt(12)
    ret = np.exp(drift + vol * rng.standard_normal((n, mesi)))
    paths = np.empty((n, mesi + 1))
    paths[:, 0] = cap0
    v = np.full(n, float(cap0))
    for m in range(mesi):
        v = (v + vers) * ret[:, m]
        paths[:, m + 1] = v
    idx = np.arange(mesi + 1)
    versato = cap0 + vers * idx
    rm = (1 + mu_n) ** (1 / 12) - 1
    det = np.empty(mesi + 1)
    det[0] = cap0
    for m in range(mesi):
        det[m + 1] = (det[m] + vers) * (1 + rm)
    defl = (1 + infl) ** (idx / 12)
    return paths, versato, det, defl, idx / 12


def tab_simulatore():
    st.caption("Simulazione Monte Carlo: migliaia di scenari casuali basati sulle ipotesi che scegli. Non è una previsione.")
    profilo = st.selectbox("Profilo di partenza", list(PROFILI.keys()) + ["Personalizzato"], index=1)
    mu0, sg0 = PROFILI.get(profilo, (6.0, 12.0))
    with st.form("form_sim"):
        a, b, c = st.columns(3)
        cap0 = a.number_input("Capitale iniziale (€)", 0, 100_000_000, 5000, 500)
        vers = b.number_input("Versamento mensile (€)", 0, 1_000_000, 300, 50)
        anni = c.slider("Orizzonte (anni)", 1, 50, 20)
        d1, d2, d3 = st.columns(3)
        mu = d1.number_input("Rendimento annuo atteso (%)", -10.0, 30.0, mu0, 0.5, key=f"mu_{profilo}")
        sg = d2.number_input("Volatilità annua (%)", 0.0, 80.0, sg0, 0.5, key=f"sg_{profilo}")
        costi = d3.number_input("Costi annui (%)", 0.0, 5.0, 0.3, 0.1)
        e1, e2, e3 = st.columns(3)
        infl = e1.number_input("Inflazione annua (%)", 0.0, 15.0, 2.0, 0.5)
        n = e2.select_slider("Numero di scenari", [500, 1000, 2000, 5000], value=2000)
        obiettivo = e3.number_input("Obiettivo finale (€, 0 = nessuno)", 0, 1_000_000_000, 0, 10000)
        reale = st.checkbox("Mostra valori reali (al netto dell'inflazione)", value=False)
        ok = st.form_submit_button("🎲 Simula", type="primary")

    if ok:
        res = simula(cap0, vers, anni, mu / 100, sg / 100, costi / 100, infl / 100, int(n), 42)
        st.session_state["sim_res"] = (res, reale, obiettivo)
    if "sim_res" not in st.session_state:
        st.info("Imposta i parametri e premi **Simula**.")
        return

    (paths, versato, det, defl, anni_x), reale, obiettivo = st.session_state["sim_res"]
    if reale:
        paths, versato, det = paths / defl, versato / defl, det / defl
    p5, p25, p50, p75, p95 = np.percentile(paths, [5, 25, 50, 75, 95], axis=0)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=anni_x, y=p95, line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=anni_x, y=p5, line=dict(width=0), fill="tonexty", fillcolor="rgba(217,119,87,0.15)", name="Intervallo 5%-95%"))
    fig.add_trace(go.Scatter(x=anni_x, y=p75, line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=anni_x, y=p25, line=dict(width=0), fill="tonexty", fillcolor="rgba(217,119,87,0.30)", name="Intervallo 25%-75%"))
    fig.add_trace(go.Scatter(x=anni_x, y=p50, line=dict(color=ACC, width=3), name="Scenario mediano"))
    fig.add_trace(go.Scatter(x=anni_x, y=det, line=dict(color=UP, width=1.5, dash="dot"), name="Rendimento costante"))
    fig.add_trace(go.Scatter(x=anni_x, y=versato, line=dict(color="#9A9A94", width=2, dash="dash"), name="Totale versato"))
    fig.update_layout(title="Evoluzione del capitale" + (" (valori reali)" if reale else ""), xaxis_title="Anni", yaxis_title="€")
    st.plotly_chart(stile(fig, 520), use_container_width=True)

    fin = paths[:, -1]
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Mediano", eur(p50[-1]))
    k2.metric("Pessimistico (5%)", eur(p5[-1]))
    k3.metric("Ottimistico (95%)", eur(p95[-1]))
    k4.metric("Totale versato", eur(versato[-1]))
    st.markdown(f"- Probabilità di finire **sotto** quanto versato: **{np.mean(fin < versato[-1]) * 100:.1f}%**")
    if obiettivo and obiettivo > 0:
        st.markdown(f"- Probabilità di raggiungere {eur(obiettivo)}: **{np.mean(fin >= obiettivo) * 100:.1f}%**")

    h = go.Figure(go.Histogram(x=fin, nbinsx=50, marker_color=ACC))
    h.add_vline(x=float(versato[-1]), line=dict(color="#9A9A94", dash="dash"), annotation_text="Versato")
    h.update_layout(title="Distribuzione dei risultati finali", xaxis_title="€", yaxis_title="Scenari")
    st.plotly_chart(stile(h, 360), use_container_width=True)


# ---------------------------------------------------------------- pagina
_gate()
st.title("📈 Analisi Finanza")
t1, t2 = st.tabs(["📈 Analisi tecnica", "🎲 Simulatore investimento"])
with t1:
    tab_analisi()
with t2:
    tab_simulatore()
st.caption("Strumento informativo ed educativo, non consulenza finanziaria. Dati Yahoo Finance gratuiti: possono essere ritardati o incompleti. Le performance passate non garantiscono quelle future.")
