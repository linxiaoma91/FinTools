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
    p["Grundstücksanteil"] = st.slider("Grundstücksanteil", 0.0, 0.8, DEFAULTS["Grundstücksanteil"], 0.01, format="%.0%%")
    p["Eigenkapitalanteil"] = st.slider("Eigenkapitalanteil (ohne Kaufnebenkosten)", 0.0, 1.0, DEFAULTS["Eigenkapitalanteil"], 0.01, format="%.0%%")
    p["Zuschuss"] = st.slider("Anfänglicher Zuschuss (% Kaufpreis)", 0.0, 0.5, DEFAULTS["Zuschuss"], 0.0025, format="%.2%%")
    p["Laufzeit"] = st.slider("Betrachtungs-/Kreditlaufzeit (Jahre)", 1, 30, DEFAULTS["Laufzeit"])
    st.divider()
    p["Inflation"] = st.slider("Inflationsrate p.a.", -0.02, 0.10, DEFAULTS["Inflation"], 0.001, format="%.1%%")
    p["Wertsteigerung"] = st.slider("Immobilien-Wertsteigerung p.a. (nominal)", -0.05, 0.15, DEFAULTS["Wertsteigerung"], 0.001, format="%.1%%")
    p["Nebenkosten Kauf"] = st.slider("Kaufnebenkosten (% Kaufpreis)", 0.0, 0.25, DEFAULTS["Nebenkosten Kauf"], 0.0025, format="%.2%%")
    p["Nebenkosten Verkauf"] = st.slider("Verkaufsnebenkosten (% Verkaufspreis)", 0.0, 0.20, DEFAULTS["Nebenkosten Verkauf"], 0.0025, format="%.2%%")
    p["Kaltmiete"] = st.slider("Jährliche Kaltmiete (% Immobilienwert)", 0.0, 0.15, DEFAULTS["Kaltmiete"], 0.001, format="%.1%%")
    p["Instandhaltung"] = st.slider("Instandhaltung (% Gebäudewert p.a.)", 0.0, 0.08, DEFAULTS["Instandhaltung"], 0.001, format="%.1%%")
    p["Kreditzins"] = st.slider("Effektiver Kreditzins p.a.", 0.0, 0.15, DEFAULTS["Kreditzins"], 0.001, format="%.1%%")
    p["Rendite Alternative"] = st.slider("Nachsteuerrendite alternatives Investment p.a.", -0.05, 0.20, DEFAULTS["Rendite Alternative"], 0.001, format="%.1%%")
    p["Kosten Alternative"] = st.slider("Kaufkosten alternatives Investment", 0.0, 0.05, DEFAULTS["Kosten Alternative"], 0.001, format="%.1%%")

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
