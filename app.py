import math
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px

st.set_page_config(page_title="Kaufen oder Mieten?", page_icon="🏠", layout="wide")

st.title("Kaufen-versus-Mieten-Rechner")
st.caption("Digitale Umsetzung des Excel-KVM-Tools V50 · Beträge in Euro, jährliche Perioden")

DEFAULTS = {
    "Kaufpreis": 300_000.0,
    "Grundstücksanteil": 0.20,
    "Eigenkapitalanteil": 0.10,
    "Zuschuss": 0.00,
    "Laufzeit": 20,
    "Inflation": 0.025,
    "Wertsteigerung": 0.025,
    "Nebenkosten Kauf": 0.09,
    "Nebenkosten Verkauf": 0.03,
    "Kaltmiete": 0.05,
    "Instandhaltung": 0.015,
    "Kreditzins": 0.045,
    "Rendite Alternative": 0.07,
    "Kosten Alternative": 0.005,
}

def money(x):
    return f"{x:,.0f} €".replace(",", "X").replace(".", ",").replace("X", ".")

def pct_slider(label, min_pct, max_pct, step_pct, key, decimals=1, help=None):
    """Slider expressed in percent (e.g. 2.5 = 2.5 %). Returns the fraction (0.025)."""
    v = st.slider(
        label,
        float(min_pct),
        float(max_pct),
        float(DEFAULTS[key] * 100.0),
        float(step_pct),
        format=f"%.{decimals}f%%",
        help=help,
    )
    return v / 100.0

def pct(x):
    return f"{x*100:.2f} %".replace(".", ",")

def irr(values):
    """IRR via bisection; returns None if there is no meaningful sign change/root."""
    vals = np.asarray(values, dtype=float)
    if not (np.any(vals < 0) and np.any(vals > 0)):
        return None
    def npv(rate):
        return sum(v / ((1 + rate) ** i) for i, v in enumerate(vals))
    lo, hi = -0.999, 10.0
    f_lo, f_hi = npv(lo), npv(hi)
    if not np.isfinite(f_lo) or not np.isfinite(f_hi) or f_lo * f_hi > 0:
        return None
    for _ in range(250):
        mid = (lo + hi) / 2
        f_mid = npv(mid)
        if abs(f_mid) < 1e-7:
            return mid
        if f_lo * f_mid <= 0:
            hi, f_hi = mid, f_mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2

def calculate(p, special_costs):
    price = p["Kaufpreis"]
    years = int(p["Laufzeit"])
    inflation = p["Inflation"]
    equity = price * p["Eigenkapitalanteil"]
    loan = price - equity
    rate = p["Kreditzins"]
    alt_return = p["Rendite Alternative"]
    alt_cost = p["Kosten Alternative"]
    payment = (loan / years) if abs(rate) < 1e-12 else (
        loan * rate / (1 - (1 + rate) ** (-years))
    )

    # The Excel model treats all payments as year-end payments.
    debt = loan
    property_value = price
    owner_savings = 0.0
    tenant_savings = 0.0
    rows = []
    owner_cashflows = []
    tenant_cashflows = []
    previous_rent_base = property_value

    for year in range(years + 1):
        extra = float(special_costs.get(year, 0.0))
        if year == 0:
            rent = 0.0
            debt_payment = 0.0
            maintenance = 0.0
            sale_value = 0.0
            sale_cost = 0.0
            owner_costs = extra
            grant = price * p["Zuschuss"]
            initial_equity_cashflow = -equity + grant
            purchase_cost = -price * p["Nebenkosten Kauf"]
            owner_surcharge = -(owner_costs - rent) if rent < owner_costs else 0.0
            owner_cashflow = initial_equity_cashflow + purchase_cost + extra + owner_surcharge
            tenant_saving = owner_cashflow
            tenant_savings = -tenant_saving * (1 - alt_cost)
            owner_savings = 0.0
            owner_wealth = property_value - debt
            tenant_cashflow = owner_cashflow
        else:
            rent = -property_value * p["Kaltmiete"]
            interest = debt * rate
            principal = min(max(payment - interest, 0.0), debt)
            debt_payment = -payment
            debt = max(debt - principal, 0.0)

            property_value = property_value * (1 + p["Wertsteigerung"])
            maintenance = -p["Instandhaltung"] * property_value * (1 - p["Grundstücksanteil"]) * ((1 + inflation) ** (year - 1))
            owner_costs = debt_payment + maintenance + extra
            owner_surcharge = -(owner_costs - rent) if rent < owner_costs else 0.0
            owner_savings = owner_savings * (1 + alt_return) - owner_surcharge * (1 - alt_cost)
            
            sale_value = property_value if year == years else 0.0
            sale_cost = -p["Nebenkosten Verkauf"] * property_value if year == years else 0.0
            owner_cashflow = debt_payment + sale_value + sale_cost + maintenance + extra + owner_surcharge
            tenant_saving = owner_costs - rent if rent > owner_costs else 0.0
            tenant_savings = tenant_savings * (1 + alt_return) - tenant_saving * (1 - alt_cost)
            tenant_cashflow = (rent + tenant_savings) if year == years else owner_cashflow
            owner_wealth = property_value + owner_savings + debt_payment + sale_cost + maintenance + extra if year == years else property_value + owner_savings - debt
        owner_cashflows.append(owner_cashflow)
        tenant_cashflows.append(tenant_cashflow)
        rows.append({
            "Jahr": year,
            "Kaltmiete (Cashflow)": rent,
            "Kreditrate": debt_payment,
            "Instandhaltung": maintenance,
            "Sonderkosten": extra,
            "Zuschlag / Ausgleich": owner_surcharge,
            "Verkaufserlös": sale_value,
            "Verkaufskosten": sale_cost,
            "Cashflow Eigentümer": owner_cashflow,
            "Immobilienwert": property_value,
            "Restschuld": debt,
            "Vermögen Eigentümer": owner_wealth,
            "Vermögen Mieter (Modell)": tenant_savings,
        })

    owner_end_nominal = rows[-1]["Vermögen Eigentümer"]
    tenant_end_nominal = tenant_savings
    owner_end_real = owner_end_nominal / ((1 + inflation) ** years)
    tenant_end_real = tenant_end_nominal / ((1 + inflation) ** years)
    return pd.DataFrame(rows), {
        "owner_nominal": owner_end_nominal,
        "tenant_nominal": tenant_end_nominal,
        "owner_real": owner_end_real,
        "tenant_real": tenant_end_real,
        "owner_irr": irr(owner_cashflows),
        "tenant_irr": irr(tenant_cashflows),
        "loan": loan,
        "payment": payment,
        "equity": equity,
    }

with st.sidebar:
    st.header("Annahmen")
    st.caption("Die Startwerte entsprechen den im Excel-Blatt hinterlegten Standardwerten.")
    p = {}
    p["Kaufpreis"] = st.number_input("Kaufpreis / Baupreis (€)", min_value=1_000.0, value=DEFAULTS["Kaufpreis"], step=5_000.0)
    p["Grundstücksanteil"]    = pct_slider("Grundstücksanteil",                                    0,  80,  1,    "Grundstücksanteil",    decimals=0)
    p["Eigenkapitalanteil"]   = pct_slider("Eigenkapitalanteil (ohne Kaufnebenkosten)",            0, 100,  1,    "Eigenkapitalanteil",   decimals=0)
    p["Zuschuss"]             = pct_slider("Anfänglicher Zuschuss (% Kaufpreis)",                  0,  50,  0.25, "Zuschuss",             decimals=2)
    p["Laufzeit"] = st.slider("Betrachtungs-/Kreditlaufzeit (Jahre)", 1, 30, DEFAULTS["Laufzeit"])
    st.divider()
    p["Inflation"]            = pct_slider("Inflationsrate p.a.",                                 -2,  10,  0.1,  "Inflation",            decimals=1)
    p["Wertsteigerung"]       = pct_slider("Immobilien-Wertsteigerung p.a. (nominal)",            -5,  15,  0.1,  "Wertsteigerung",       decimals=1)
    p["Nebenkosten Kauf"]     = pct_slider("Kaufnebenkosten (% Kaufpreis)",                        0,  25,  0.25, "Nebenkosten Kauf",     decimals=2)
    p["Nebenkosten Verkauf"]  = pct_slider("Verkaufsnebenkosten (% Verkaufspreis)",                0,  20,  0.25, "Nebenkosten Verkauf",  decimals=2)
    p["Kaltmiete"]            = pct_slider("Jährliche Kaltmiete (% Immobilienwert)",               0,  15,  0.1,  "Kaltmiete",            decimals=1)
    p["Instandhaltung"]       = pct_slider("Instandhaltung (% Gebäudewert p.a.)",                  0,   8,  0.1,  "Instandhaltung",       decimals=1)
    p["Kreditzins"]           = pct_slider("Effektiver Kreditzins p.a.",                           0,  15,  0.1,  "Kreditzins",           decimals=1)
    p["Rendite Alternative"]  = pct_slider("Nachsteuerrendite alternatives Investment p.a.",       -5,  20,  0.1,  "Rendite Alternative",  decimals=1)
    p["Kosten Alternative"]   = pct_slider("Kaufkosten alternatives Investment",                   0,   5,  0.1,  "Kosten Alternative",   decimals=1)

st.subheader("Einmalige Zusatzkosten")
st.write("Optional können zusätzliche Investitionen oder Kosten je Jahr erfasst werden. Positive Werte sind Auszahlungen.")
with st.expander("Zusatzkosten bearbeiten", expanded=False):
    default_costs = pd.DataFrame({"Jahr": list(range(p["Laufzeit"] + 1)), "Sonderkosten (€)": [0.0] * (p["Laufzeit"] + 1)})
    edited = st.data_editor(default_costs, hide_index=True, use_container_width=True,
                            column_config={"Jahr": st.column_config.NumberColumn(disabled=True),
                                           "Sonderkosten (€)": st.column_config.NumberColumn(format="%.2f €")})
special = {int(r["Jahr"]): float(r["Sonderkosten (€)"] or 0) for _, r in edited.iterrows()}

df, result = calculate(p, special)
difference = result["owner_real"] - result["tenant_real"]
winner = "Eigentümer" if difference > 0 else "Mieter" if difference < 0 else "Gleichstand"

st.divider()
st.subheader("Ergebnis nach " + str(p["Laufzeit"]) + " Jahren")
st.caption(
    "Vergleich der modellierten Nettovermögens-Endwerte – einmal in heutiger Kaufkraft "
    "(real, inflationsbereinigt) und einmal nominal."
)
difference_nominal = result["owner_nominal"] - result["tenant_nominal"]

st.markdown("##### In heutiger Kaufkraft (real, inflationsbereinigt)")
c1, c2, c3 = st.columns(3)
c1.metric("Nettovermögen Eigentümer (real)", money(result["owner_real"]))
c2.metric("Nettovermögen Mieter (real)", money(result["tenant_real"]))
c3.metric("Differenz Eigentümer − Mieter (real)", money(difference), delta=winner)

st.markdown("##### Nominal (nicht inflationsbereinigt)")
n1, n2, n3 = st.columns(3)
n1.metric("Nettovermögen Eigentümer (nominal)", money(result["owner_nominal"]))
n2.metric("Nettovermögen Mieter (nominal)", money(result["tenant_nominal"]))
n3.metric("Differenz Eigentümer − Mieter (nominal)", money(difference_nominal))

st.info(f"Nach den gewählten Annahmen liegt der modellierte reale Endwert auf Seiten: **{winner}**.")
m1, m2, m3 = st.columns(3)
m1.metric("Eigenkapital", money(result["equity"]))
m2.metric("Darlehen", money(result["loan"]))
m3.metric("Jährliche Kreditrate", money(result["payment"]))

tab1, tab2, tab3 = st.tabs(["Vermögensentwicklung", "Jahresübersicht", "Weitere Berechnungen"])
with tab1:
    chart_df = df.melt(id_vars="Jahr", value_vars=["Vermögen Eigentümer", "Vermögen Mieter (Modell)"],
                       var_name="Szenario", value_name="Vermögen (€)")
    fig = px.line(chart_df, x="Jahr", y="Vermögen (€)", color="Szenario", markers=True,
                  title="Modellierte Vermögensentwicklung (nominal)")
    fig.update_layout(legend_title_text="", yaxis_tickformat=",.0f")
    st.plotly_chart(fig, use_container_width=True)
    real_df = df[["Jahr", "Vermögen Eigentümer", "Vermögen Mieter (Modell)"]].copy()
    real_df["Vermögen Eigentümer"] /= (1 + p["Inflation"]) ** real_df["Jahr"]
    real_df["Vermögen Mieter (Modell)"] /= (1 + p["Inflation"]) ** real_df["Jahr"]
    real_chart = real_df.melt(id_vars="Jahr", var_name="Szenario", value_name="Vermögen in heutiger Kaufkraft (€)")
    fig2 = px.line(real_chart, x="Jahr", y="Vermögen in heutiger Kaufkraft (€)", color="Szenario",
                   markers=True, title="Vermögensentwicklung in heutiger Kaufkraft")
    fig2.update_layout(legend_title_text="", yaxis_tickformat=",.0f")
    st.plotly_chart(fig2, use_container_width=True)
with tab2:
    st.dataframe(df.style.format({c: "{:,.2f} €" for c in df.columns if c != "Jahr"}), use_container_width=True, hide_index=True)
    csv = df.to_csv(index=False).encode("utf-8-sig")
    st.download_button("Jahresübersicht als CSV herunterladen", csv, "kvm_jahresuebersicht.csv", "text/csv")
with tab3:
    st.markdown("#### Kaufnebenkosten und Anschaffungskosten")
    a, b = st.columns(2)
    extra_purchase = p["Kaufpreis"] * p["Nebenkosten Kauf"]
    a.metric("Kaufnebenkosten", money(extra_purchase))
    b.metric("Gesamte Anschaffungskosten", money(p["Kaufpreis"] + extra_purchase))
    st.markdown("#### Renditekennzahlen")
    r1, r2 = st.columns(2)
    r1.metric("Interner Zinsfuß Eigentümer", pct(result["owner_irr"]) if result["owner_irr"] is not None else "Nicht bestimmbar")
    r2.metric("Interner Zinsfuß Mieter-Cashflows", pct(result["tenant_irr"]) if result["tenant_irr"] is not None else "Nicht bestimmbar")
    st.caption("Der interne Zinsfuß hängt von der Vorzeichenfolge der modellierten Zahlungsreihe ab und kann bei mehreren Vorzeichenwechseln mehrdeutig sein.")

st.divider()
with st.expander("Modellhinweise und Abgrenzung"):
    st.markdown("""
    - Die Oberfläche übernimmt die zentralen Eingabeparameter und die Kaufen-versus-Mieten-Logik des Tabellenblatts **KVM-Calc**.
    - Die Standardannahmen sind aus den vorbelegten Eingabezellen der Arbeitsmappe übernommen.
    - Zusatzkosten können jahresweise erfasst werden; positive Werte werden als Auszahlungen behandelt.
    - Die Streamlit-Version bildet die zentralen Cashflow- und Vermögensreihen des Excel-Modells nach, ist aber keine bitgenaue Formel-zu-Formel-Konvertierung. Komplexe Hilfsreihen, Diagramm-Hilfstabellen und einzelne Excel-Arrayformeln wurden vereinfacht.
    - Ergebnisse sind Szenariorechnungen und keine Finanz- oder Steuerberatung. Steuern, Förderbedingungen, Erwerbsnebenkosten im Detail, Mietsteigerungen und individuelle Finanzierungskonditionen sollten bei einer realen Entscheidung gesondert geprüft werden.
    """)
