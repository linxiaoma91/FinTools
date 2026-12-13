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
    "Mietsteigerung": 0.02,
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
    """Slider in percentage points (2.5 = 2.5 %). Returns the fraction (0.025)."""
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
    """IRR via bisection; None if no sign change or no root in [-0.999, 10]."""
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
    grant = price * p["Zuschuss"]
    closing = price * p["Nebenkosten Kauf"]
    sale_rate = p["Nebenkosten Verkauf"]
    loan = price - equity
    rate = p["Kreditzins"]
    alt_return = p["Rendite Alternative"]
    alt_cost = p["Kosten Alternative"]
    rent_rate = p["Kaltmiete"]
    rent_growth = p["Mietsteigerung"]
    maint_rate = p["Instandhaltung"]
    ground = p["Grundstücksanteil"]
    appreciation = p["Wertsteigerung"]

    payment = (loan / years) if abs(rate) < 1e-12 else (
        loan * rate / (1 - (1 + rate) ** (-years))
    )

    debt = loan
    property_value = price
    owner_savings = 0.0
    rows = []
    owner_cashflows = []

    # ---------- Year 0: purchase moment ----------
    extra0 = float(special_costs.get(0, 0.0))
    owner_cashflow0 = -equity + grant - closing - extra0
    tenant_initial = -owner_cashflow0                 # cash the tenant keeps (and invests)
    tenant_savings = tenant_initial * (1 - alt_cost)
    owner_wealth0 = property_value - debt             # = equity

    owner_cashflows.append(owner_cashflow0)
    rows.append({
        "Jahr": 0,
        "Kaltmiete (Opportunität)": 0.0,
        "Kreditrate": 0.0,
        "Instandhaltung": 0.0,
        "Sonderkosten": -extra0,
        "Zuschlag / Ausgleich": 0.0,
        "Verkaufserlös": 0.0,
        "Verkaufskosten": 0.0,
        "Cashflow Eigentümer": owner_cashflow0,
        "Immobilienwert": property_value,
        "Restschuld": debt,
        "Vermögen Eigentümer": owner_wealth0,
        "Vermögen Mieter (Modell)": tenant_savings,
    })

    # ---------- Years 1..N ----------
    for year in range(1, years + 1):
        extra = float(special_costs.get(year, 0.0))

        interest = debt * rate
        principal = min(max(payment - interest, 0.0), debt)
        debt = max(debt - principal, 0.0)

        maintenance = maint_rate * price * (1 - ground) * ((1 + inflation) ** (year - 1))
        rent = price * rent_rate * ((1 + rent_growth) ** (year - 1))

        owner_outflow = payment + maintenance + extra   # positive = cost

        if owner_outflow < rent:
            owner_surplus = rent - owner_outflow
            tenant_surplus = 0.0
        else:
            owner_surplus = 0.0
            tenant_surplus = owner_outflow - rent

        owner_savings = owner_savings * (1 + alt_return) + owner_surplus * (1 - alt_cost)
        tenant_savings = tenant_savings * (1 + alt_return) + tenant_surplus * (1 - alt_cost)

        property_value = property_value * (1 + appreciation)

        if year == years:
            sale_value = property_value
            sale_cost = -sale_rate * property_value
            # Liquidation: sale proceeds − sale costs − remaining debt + banked savings
            owner_cashflow = -payment - maintenance - extra + sale_value + sale_cost - debt + owner_savings
            owner_wealth = owner_cashflow
        else:
            sale_value = 0.0
            sale_cost = 0.0
            owner_cashflow = -payment - maintenance - extra
            owner_wealth = property_value + owner_savings - debt

        owner_cashflows.append(owner_cashflow)
        rows.append({
            "Jahr": year,
            "Kaltmiete (Opportunität)": -rent,
            "Kreditrate": -payment,
            "Instandhaltung": -maintenance,
            "Sonderkosten": -extra,
            "Zuschlag / Ausgleich": rent - owner_outflow,  # >0: Eigentümer günstiger, <0: Mieter günstiger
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

    owner_irr = irr(owner_cashflows)

    # Tenant "return" = CAGR of the initial non-purchase cash to terminal portfolio value.
    if tenant_initial > 0 and years > 0:
        tenant_irr = (tenant_savings / tenant_initial) ** (1.0 / years) - 1.0
    else:
        tenant_irr = None

    return pd.DataFrame(rows), {
        "owner_nominal": owner_end_nominal,
        "tenant_nominal": tenant_end_nominal,
        "owner_real": owner_end_real,
        "tenant_real": tenant_end_real,
        "owner_irr": owner_irr,
        "tenant_irr": tenant_irr,
        "loan": loan,
        "payment": payment,
        "equity": equity,
    }

# ============ Sidebar ============
with st.sidebar:
    st.header("Annahmen")
    st.caption("Die Startwerte entsprechen den im Excel-Blatt hinterlegten Standardwerten.")
    p = {}
    p["Kaufpreis"] = st.number_input(
        "Kaufpreis / Baupreis (€)", min_value=1_000.0,
        value=DEFAULTS["Kaufpreis"], step=5_000.0,
    )
    p["Grundstücksanteil"]  = pct_slider("Grundstücksanteil",                                  0,  80,  1,    "Grundstücksanteil",  decimals=0)
    p["Eigenkapitalanteil"] = pct_slider("Eigenkapitalanteil (ohne Kaufnebenkosten)",          0, 100,  1,    "Eigenkapitalanteil", decimals=0)
    p["Zuschuss"]           = pct_slider("Anfänglicher Zuschuss (% Kaufpreis)",                0,  50,  0.25, "Zuschuss",           decimals=2)
    p["Laufzeit"] = st.slider("Betrachtungs-/Kreditlaufzeit (Jahre)", 1, 30, DEFAULTS["Laufzeit"])
    st.divider()
    p["Inflation"]           = pct_slider("Inflationsrate p.a.",                              -2,  10,  0.1,  "Inflation",           decimals=1)
    p["Wertsteigerung"]      = pct_slider("Immobilien-Wertsteigerung p.a. (nominal)",         -5,  15,  0.1,  "Wertsteigerung",      decimals=1)
    p["Mietsteigerung"]      = pct_slider("Mietsteigerung p.a.",                              -2,  15,  0.1,  "Mietsteigerung",      decimals=1,
                                          help="Wachstum der Marktmiete — unabhängig von der Immobilien-Wertsteigerung.")
    p["Nebenkosten Kauf"]    = pct_slider("Kaufnebenkosten (% Kaufpreis)",                     0,  25,  0.25, "Nebenkosten Kauf",    decimals=2)
    p["Nebenkosten Verkauf"] = pct_slider("Verkaufsnebenkosten (% Verkaufspreis)",             0,  20,  0.25, "Nebenkosten Verkauf", decimals=2)
    p["Kaltmiete"]           = pct_slider("Jährliche Kaltmiete (% Immobilienwert im Jahr 1)",  0,  15,  0.1,  "Kaltmiete",           decimals=1)
    p["Instandhaltung"]      = pct_slider("Instandhaltung (% Gebäude-Anschaffungswert p.a.)",  0,   8,  0.1,  "Instandhaltung",      decimals=1)
    p["Kreditzins"]          = pct_slider("Effektiver Kreditzins p.a.",                        0,  15,  0.1,  "Kreditzins",          decimals=1)
    p["Rendite Alternative"] = pct_slider("Nachsteuerrendite alternatives Investment p.a.",    -5,  20,  0.1,  "Rendite Alternative", decimals=1)
    p["Kosten Alternative"]  = pct_slider("Kaufkosten alternatives Investment",                0,   5,  0.1,  "Kosten Alternative",  decimals=1)

# ============ Special costs ============
st.subheader("Einmalige Zusatzkosten")
st.write("Optional können zusätzliche Investitionen oder Kosten je Jahr erfasst werden. Positive Werte sind Auszahlungen.")
with st.expander("Zusatzkosten bearbeiten", expanded=False):
    default_costs = pd.DataFrame({
        "Jahr": list(range(p["Laufzeit"] + 1)),
        "Sonderkosten (€)": [0.0] * (p["Laufzeit"] + 1),
    })
    edited = st.data_editor(
        default_costs, hide_index=True, use_container_width=True,
        column_config={
            "Jahr": st.column_config.NumberColumn(disabled=True),
            "Sonderkosten (€)": st.column_config.NumberColumn(format="%.2f €"),
        },
    )
special = {int(r["Jahr"]): float(r["Sonderkosten (€)"] or 0) for _, r in edited.iterrows()}

# ============ Calculation & result block ============
df, result = calculate(p, special)
difference = result["owner_real"] - result["tenant_real"]
winner = "Eigentümer" if difference > 0 else "Mieter" if difference < 0 else "Gleichstand"

st.divider()
st.subheader("Ergebnis nach " + str(p["Laufzeit"]) + " Jahren")
st.caption("Vergleich der modellierten Nettovermögens-Endwerte in heutiger Kaufkraft.")
c1, c2, c3 = st.columns(3)
c1.metric("Nettovermögen Eigentümer (real)", money(result["owner_real"]))
c2.metric("Nettovermögen Mieter (real)", money(result["tenant_real"]))
c3.metric("Differenz Eigentümer − Mieter", money(difference), delta=winner)

st.info(f"Nach den gewählten Annahmen liegt der modellierte reale Endwert auf Seiten: **{winner}**.")

m1, m2, m3 = st.columns(3)
m1.metric("Eigenkapital", money(result["equity"]))
m2.metric("Darlehen", money(result["loan"]))
m3.metric("Jährliche Kreditrate", money(result["payment"]))

tab1, tab2, tab3 = st.tabs(["Vermögensentwicklung", "Jahresübersicht", "Weitere Berechnungen"])

with tab1:
    chart_df = df.melt(
        id_vars="Jahr",
        value_vars=["Vermögen Eigentümer", "Vermögen Mieter (Modell)"],
        var_name="Szenario", value_name="Vermögen (€)",
    )
    fig = px.line(chart_df, x="Jahr", y="Vermögen (€)", color="Szenario",
                  markers=True, title="Modellierte Vermögensentwicklung (nominal)")
    fig.update_layout(legend_title_text="", yaxis_tickformat=",.0f")
    st.plotly_chart(fig, use_container_width=True)

    real_df = df[["Jahr", "Vermögen Eigentümer", "Vermögen Mieter (Modell)"]].copy()
    real_df["Vermögen Eigentümer"]      /= (1 + p["Inflation"]) ** real_df["Jahr"]
    real_df["Vermögen Mieter (Modell)"] /= (1 + p["Inflation"]) ** real_df["Jahr"]
    real_chart = real_df.melt(
        id_vars="Jahr", var_name="Szenario",
        value_name="Vermögen in heutiger Kaufkraft (€)",
    )
    fig2 = px.line(real_chart, x="Jahr", y="Vermögen in heutiger Kaufkraft (€)",
                   color="Szenario", markers=True,
                   title="Vermögensentwicklung in heutiger Kaufkraft")
    fig2.update_layout(legend_title_text="", yaxis_tickformat=",.0f")
    st.plotly_chart(fig2, use_container_width=True)

with tab2:
    st.dataframe(
        df.style.format({c: "{:,.2f} €" for c in df.columns if c != "Jahr"}),
        use_container_width=True, hide_index=True,
    )
    csv = df.to_csv(index=False).encode("utf-8-sig")
    st.download_button("Jahresübersicht als CSV herunterladen", csv,
                       "kvm_jahresuebersicht.csv", "text/csv")

with tab3:
    st.markdown("#### Kaufnebenkosten und Anschaffungskosten")
    a, b = st.columns(2)
    extra_purchase = p["Kaufpreis"] * p["Nebenkosten Kauf"]
    a.metric("Kaufnebenkosten", money(extra_purchase))
    b.metric("Gesamte Anschaffungskosten", money(p["Kaufpreis"] + extra_purchase))

    st.markdown("#### Renditekennzahlen")
    r1, r2 = st.columns(2)
    r1.metric("Interner Zinsfuß Eigentümer",
              pct(result["owner_irr"]) if result["owner_irr"] is not None else "Nicht bestimmbar")
    r2.metric("Effektive Jahresrendite Alternativanlage Mieter",
              pct(result["tenant_irr"]) if result["tenant_irr"] is not None else "Nicht bestimmbar")
    st.caption(
        "Der IRR des Eigentümers folgt aus seiner Zahlungsreihe "
        "(Kauf, laufende Kosten, Verkaufserlös abzgl. Restschuld). "
        "Die Mieter-Kennzahl ist eine jährliche Wachstumsrate des Alternativportfolios "
        "(Anfangskapital → Endvermögen) und entspricht bei unterjährigen Überschüssen nicht "
        "exakt dem internen Zinsfuß."
    )

st.divider()
with st.expander("Modellhinweise und Abgrenzung"):
    st.markdown("""
    - Die Oberfläche übernimmt die zentralen Eingabeparameter und die Kaufen-versus-Mieten-Logik des Tabellenblatts **KVM-Calc**.
    - Die Standardannahmen sind aus den vorbelegten Eingabezellen der Arbeitsmappe übernommen.
    - Zusatzkosten werden jahresweise erfasst; positive Werte sind Auszahlungen und mindern den Eigentümer-Cashflow (und erhöhen spiegelbildlich das Mieter-Startkapital).
    - **Mietsteigerung** ist bewusst von der **Wertsteigerung** entkoppelt. Im Excel-Original wuchs die Miete implizit mit der Immobilien-Wertsteigerung; setzen Sie hier denselben Wert, um das alte Verhalten zu reproduzieren.
    - **Instandhaltung** bezieht sich auf den Gebäude-Anschaffungswert und wird mit der Inflation indexiert (nicht mit der Marktwertsteigerung).
    - **Vereinfachung (Cash-Reserve):** Beide Haushalte können ihre laufenden Basisausgaben stets aus dem Einkommen decken. Nur Überschüsse werden investiert; Unterschüsse führen nicht zu negativen Sparständen.
    - **Opportunitätskostencharakter:** Die Kaltmiete im Eigentümer-Cashflow ist die entgangene Miete (Vergleichsgröße), keine tatsächliche Einnahme.
    - Das Endjahr wird als Liquidationssicht modelliert (Verkauf, Ablösung der Restschuld, Verkaufsnebenkosten).
    - Ergebnisse sind Szenariorechnungen und keine Finanz- oder Steuerberatung. Steuern, Förderbedingungen, Erwerbsnebenkosten im Detail und individuelle Finanzierungskonditionen sollten bei einer realen Entscheidung gesondert geprüft werden.
    """)
