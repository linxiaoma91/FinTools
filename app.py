import numpy as np
import pandas as pd
import streamlit as st

# --------------------------------------------------------------------------
# Seite
# --------------------------------------------------------------------------
st.set_page_config(page_title="FinApp – Sparen vs. Immobilie",
                   page_icon="💰", layout="wide")


# --------------------------------------------------------------------------
# Hilfsfunktionen
# --------------------------------------------------------------------------
def eur(x: float, decimals: int = 0) -> str:
    """Deutsche Zahlformatierung mit Euro-Zeichen."""
    s = f"{x:,.{decimals}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".") + " €"


def fv_constant(pmt: float, rate: float, n: float) -> float:
    """Endwert einer konstanten nachschüssigen Rente."""
    if n <= 0:
        return 0.0
    if abs(rate) < 1e-12:
        return pmt * n
    return pmt * ((1 + rate) ** n - 1) / rate


def fv_growing(pmt: float, rate: float, growth: float, n: float) -> float:
    """Endwert einer mit `growth` wachsenden Rente, verzinst mit `rate`."""
    if n <= 0:
        return 0.0
    if abs(rate - growth) < 1e-12:          # Sonderfall rate == growth
        return pmt * n * (1 + rate) ** (n - 1)
    return pmt * ((1 + rate) ** n - (1 + growth) ** n) / (rate - growth)


def annuity_payment(principal: float, rate: float, n: float) -> float:
    """Annuität (monatliche Rate) eines Annuitätendarlehens."""
    if n <= 0:
        return 0.0
    if abs(rate) < 1e-12:
        return principal / n
    return principal * rate * (1 + rate) ** n / ((1 + rate) ** n - 1)


def restschuld(principal: float, rate: float, n: float, t: float) -> float:
    """Restschuld nach t Monaten."""
    if t >= n:
        return 0.0
    pmt = annuity_payment(principal, rate, n)
    if abs(rate) < 1e-12:
        return max(principal - pmt * t, 0.0)
    return max(principal * (1 + rate) ** t - pmt * ((1 + rate) ** t - 1) / rate, 0.0)


# --------------------------------------------------------------------------
# Eingaben (oben)
# --------------------------------------------------------------------------
st.title("💰 FinApp – Sparen vs. Immobilie")

st.markdown(
  "Vergleicht zwei Strategien: Miete bezahlen und in Aktien sparen ODER auf Hypothek kaufen. \n\n"
  "Annahmen: "
  "Rückzahlung der Hypothek mit konstanter Rate über gegebenen Zeitraum. Miete, Sparrate und Hauswert steigen mit der Inflation. \n\n"
  "Alles andere bleibt konstant. Keine Steuern, keine sonstigen Kosten. \n\n"
  "Das Depot zahlt am Ende des Einzahlzeitraums Rendite minus Inflation aus."
)

st.subheader("⚙️ Eingaben")

col_in_a, col_in_b = st.columns(2, gap="large")

with col_in_a:
    st.markdown("**📈 Sparplan / Miete**")
    start_betrag = st.number_input("Monatliche Einzahlung Depot (€)",
                                   min_value=0.0, value=250.0, step=25.0)

    start_miete = st.number_input("Start-Miete (€/Monat)",
                                  min_value=0.0, value=800.0, step=50.0)

    laufzeit = st.number_input("Laufzeit (Monate)",
                               min_value=1, value=240, step=12)
    jaehrl_return = st.number_input("Jährl. Return (%)",
                                    value=10.0, step=0.5, format="%.1f") / 100
    inflation = st.number_input("Inflation (%)",
                                value=2.0, step=0.1, format="%.1f") / 100

with col_in_b:
    st.markdown("**🏠 Immobilie**")
    hypothek = st.number_input("Hypothek (€)",
                               min_value=0.0, value=250000.0, step=10000.0)
    kredit_laufzeit = st.number_input("Laufzeit Kredit (Monate)",
                                      min_value=1, value=240, step=12)
    zinsen = st.number_input("Zinsen (%)",
                             value=4.0, step=0.1, format="%.1f") / 100

st.divider()


# --------------------------------------------------------------------------
# Monatsraten
# --------------------------------------------------------------------------
r_m = jaehrl_return / 12      # B3/12
i_m = inflation / 12          # I1/12
z_m = zinsen / 12             # E3/12


# --------------------------------------------------------------------------
# Berechnungen – 1:1 aus dem Sheet
# --------------------------------------------------------------------------
# B6: Gesamteinzahlung
gesamteinzahlung = fv_constant(start_betrag, i_m, laufzeit)

# B5: Gesamtwert des Depots
gesamtwert = fv_growing(start_betrag, r_m, i_m, laufzeit)

# B11: monatl. Div.  = B6 * (B3 - I1) / 12
monatl_div = gesamtwert * (jaehrl_return - inflation) / 12

# B7: Miete (kumuliert, mit Inflation steigend)
miete_gesamt = fv_constant(start_miete, i_m, laufzeit)

# B7b: monatliche Miete am Ende der Laufzeit
miete_ende = start_miete * (1 + i_m) ** laufzeit

# E6: monatliche Rate der Hypothek
mon_rate = annuity_payment(hypothek, z_m, kredit_laufzeit)

# E8: davon Zinsen Gesamt
zinsen_gesamt = mon_rate * kredit_laufzeit - hypothek

# E9: Gesamt (Darlehen + Zinsen)
gesamtkosten = hypothek + zinsen_gesamt

# E11: Hauswert nach Laufzeit
hauswert = hypothek * (1 + inflation) ** (kredit_laufzeit / 12)


# --------------------------------------------------------------------------
# Ausgabe
# --------------------------------------------------------------------------
col_a, col_b = st.columns(2, gap="large")

with col_a:
    st.subheader("📈 Sparplan / Depot")
    st.metric("Gesamteinzahlung", eur(gesamteinzahlung),
              help="B1*((1+I1/12)^B2-1)/(I1/12) – Summe aller Einzahlungen, "
                   "mit der Inflation hochgerechnet.")
    st.metric("Gesamtwert des Depots", eur(gesamtwert),
              help="Endwert des Depots: Einzahlungen wachsen mit der Inflation, "
                   "verzinst mit dem jährlichen Return.")

    st.metric("Miete bezahlt über die Laufzeit", eur(miete_gesamt),
            help="G1*((1+I1/12)^B2-1)/(I1/12) – Summe aller Mietzahlungen, "
                 "jährlich mit der Inflation steigend.")
    st.metric("Monatl. Dividende nach Laufzeit)", eur(monatl_div, 2),
              help="B6*(B3-I1)/12 – reale monatliche Ausschüttung "
                   "(Rendite minus Inflation).")
  

  
    st.metric(
      "Monatliche Miete am Ende der Laufzeit",
      eur(miete_ende, 2),
      help="G1*(1+I1/12)^B2 – monatliche Miete nach der Laufzeit, "
           "monatlich mit der Inflation gesteigert."
    )

with col_b:
    st.subheader("🏠 Immobilie")
    st.metric("Monatliche Rate", eur(mon_rate, 2),
              help="Annuität der Hypothek bei gegebener Laufzeit und Verzinsung.")
    st.metric("Gesamtkosten", eur(gesamtkosten),
              help="E1+E8 – Darlehen plus Zinsen.")
    st.metric("Davon Zinsen gesamt", eur(zinsen_gesamt),
              help="E6*E2-E1 – gesamte Zinslast über die Laufzeit.")
    st.metric("Hauswert nach Laufzeit", eur(hauswert),
              help="E1*(1+I1)^(E2/12) – Wertsteigerung des Hauses mit der Inflation.")

#st.divider()



# --------------------------------------------------------------------------
# Verlauf über die Zeit
# --------------------------------------------------------------------------
st.divider()
st.subheader("📊 Entwicklung über die Zeit")

max_n = int(max(laufzeit, kredit_laufzeit))
months = np.arange(0, max_n + 1)

depot_series = np.zeros(len(months))
for i, t in enumerate(months):
    if t <= laufzeit:
        depot_series[i] = fv_growing(start_betrag, r_m, i_m, t)
    else:  # nach Ende der Einzahlungen wächst das Depot weiter
        depot_series[i] = (fv_growing(start_betrag, r_m, i_m, laufzeit)
                           * (1 + r_m) ** (t - laufzeit))

df = pd.DataFrame({
    "Monat": months,
    "Depotwert": depot_series,
    "Hauswert": [hypothek * (1 + inflation) ** (t / 12) for t in months],
    "Restschuld": [restschuld(hypothek, z_m, kredit_laufzeit, t) for t in months],
    "Kumulierte Miete": [fv_constant(start_miete, i_m, t) for t in months],
})

st.line_chart(df.set_index("Monat"))

with st.expander("📄 Daten als Tabelle anzeigen"):
    st.dataframe(
        df.style.format({
            "Depotwert": "{:,.0f}",
            "Hauswert": "{:,.0f}",
            "Restschuld": "{:,.0f}",
            "Kumulierte Miete": "{:,.0f}",
        }),
        use_container_width=True,
        hide_index=True,
    )

with st.expander("🧮 Verwendete Formeln / Annahmen"):
    st.markdown(
        f"""
| Kennzahl | Excel-Zelle | Formel |
|---|---|---|
| Gesamteinzahlung | B6 | `B1*((1+I1/12)^B2-1)/(I1/12)` |
| Gesamtwert | B5 | `B1*((1+B3/12)^B2-(1+I1/12)^B2)/(B3/12-I1/12)` |
| Monatl. Dividende | B11 | `B6*(B3-I1)/12` |
| Miete | B7 | `G1*((1+I1/12)^B2-1)/(I1/12)` |
| Monatliche Rate | E6 | `E1*(E3/12)*(1+E3/12)^E2/((1+E3/12)^E2-1)` |
| Davon Zinsen gesamt | E8 | `E6*E2-E1` |
| Gesamt | E9 | `E1+E8` |
| Hauswert | E11 | `E1*(1+I1)^(E2/12)` |

**Annahmen**
- Einzahlungen und Miete steigen monatlich mit der Inflation (`I1/12`).
- Die Rente wird nachschüssig (am Monatsende) gezahlt.
- Die Hypothek ist ein klassisches Annuitätendarlehen mit fester Rate.
- Der Depotwert wächst nach Ende der Einzahlungsphase weiter mit dem Return,
  wird im Diagramm aber nicht mehr aufgestockt.
"""
    )
