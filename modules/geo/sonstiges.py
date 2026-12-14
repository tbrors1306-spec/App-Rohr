# -*- coding: utf-8 -*-
"""Was sonst noch am Rohr gebraucht wird.

Eine Datei je Kachelgruppe, eine Funktion je Werkzeug. Frueher stand das
alles in einer einzigen Funktion von 813 Zeilen - wer dort etwas aendern
wollte, musste erst zwei Minuten scrollen, um seinen Fall zu finden, und
sah beim Lesen staendig fremde Rechner mit.

Jede Funktion bekommt denselben Satz Werkzeuge mit: den Rechner und die
Masstabelle. Was sie zeichnet und schreibt, haelt sie selbst.
"""
import pandas as pd
import streamlit as st

from modules.calculations import PipeCalculator, HandbookCalculator, zahl
from modules.help_texts import render_tool_help


def spalt(calc: PipeCalculator, df: pd.DataFrame):
    """Spalt-Ausgleich – Keilspalt am Stoß."""
    st.markdown("##### 📐 Keilspalt-Rechner (Angular Misalignment)")
    st.caption("Berechnet den Korrekturschnitt für nicht planparallele Rohrenden.")
    render_tool_help("geo_spalt")

    c1, c2 = st.columns([1, 1.5])

    with c1:
        with st.container(border=True):
            dn_sel = st.selectbox("Nennweite", df['DN'], index=5, key="gap_dn_geo")
            st.markdown("**Spaltmaße (mm)**")
            cg1, cg2 = st.columns(2)
            g12 = cg1.number_input("12 Uhr (Oben)", 0.0, 100.0, 5.0, step=0.5, key="g12_geo")
            g6 = cg2.number_input("6 Uhr (Unten)", 0.0, 100.0, 0.0, step=0.5, key="g6_geo")

            cg3, cg4 = st.columns(2)
            g3 = cg3.number_input("3 Uhr (Rechts)", 0.0, 100.0, 2.0, step=0.5, key="g3_geo")
            g9 = cg4.number_input("9 Uhr (Links)", 0.0, 100.0, 2.0, step=0.5, key="g9_geo")

            if st.button("Berechnen 📐", type="primary", width="stretch", key="btn_calc_wedge"):
                res = calc.calculate_wedge_gap(dn_sel, {'12': g12, '3': g3, '6': g6, '9': g9})
                st.session_state.gap_res = res

    with c2:
        if 'gap_res' in st.session_state:
            res = st.session_state.gap_res

            if res['max_gap'] == 0:
                st.success("✅ Rohrenden sind parallel!")
            else:
                m1, m2, m3 = st.columns(3)
                m1.metric("Klaffen", f"{res['angle']}°")
                m2.metric("Max. Spalt", f"{res['max_gap']} mm")
                m3.metric("Ausrichtung", res['orientation'])

                st.info(f"Die Rohrenden klaffen am stärksten bei **{res['orientation']}**. Dort ist der Spalt {res['max_gap']} mm höher.")

                st.markdown("###### ✂️ Anreiß-Tabelle (Maßband & Abtrag)")
                cut_df = pd.DataFrame(res['cut_data'])

                # Highlight Columns
                st.dataframe(
                    cut_df, 
                    width="stretch",
                    column_config={
                        "Pos": st.column_config.TextColumn("Uhrzeit"),
                        "Maßband (mm)": st.column_config.NumberColumn("Maßband (Umfang)", format="%.0f mm"),
                        "Abtrag (mm)": st.column_config.NumberColumn("Abtrag (Schnitt)", format="%.1f mm"),
                    },
                    hide_index=True
                )

                st.caption("ℹ️ 'Maßband' ist der Weg am Umfang ab 12 Uhr. 'Abtrag' ist das Maß, das weg muss.")

                with st.expander("📝 Anleitung: So überträgst du das Maß", expanded=False):
                    st.markdown("""
                    1.  **Nullpunkt (12 Uhr):** Markiere "Oben" auf dem Rohr. Das ist 0 mm.
                    2.  **Umfang anzeichnen:** Lege das Maßband an. Mache bei jedem Wert aus der Spalte `Maßband (mm)` einen kleinen Strich.
                    3.  **Tiefe übertragen:** An jedem Strich misst du nun vom Rohrende nach hinten den Wert `Abtrag (mm)` und machst ein Kreuz.
                    4.  **Verbinden:** Verbinde die Kreuze zu einer Wellenlinie (z.B. mit einem Papierstreifen).
                    5.  **Schneiden:** Diese Linie ist dein Schnitt.
                    """)


def gewicht(calc: PipeCalculator, df: pd.DataFrame):
    """Gewicht & Inhalt – Kran und Druckprobe."""
    render_tool_help("geo_gewicht")
    c1, c2 = st.columns([1, 2])
    with c1:
        with st.container(border=True):
            with st.form(key="geo_gw_form"):
                dn_gw = st.selectbox("Nennweite", df['DN'], index=8,
                                     key="gw_dn")
                wand_gw = st.number_input("Wandst\u00e4rke [mm]", value=8.0,
                                          min_value=0.1, step=0.1,
                                          key="gw_wand")
                len_gw = st.number_input("L\u00e4nge [mm]", value=12000.0,
                                         min_value=1.0, step=100.0,
                                         key="gw_len")
                ok_gw = st.form_submit_button("Berechnen \U0001F680",
                                              type="primary",
                                              width="stretch")
            if ok_gw:
                da_gw = float(calc.get_row(dn_gw)['D_Aussen'])
                st.session_state.calc_res_gw = dict(
                    HandbookCalculator.calculate_weight(da_gw, wand_gw,
                                                        len_gw),
                    da=da_gw, wand=wand_gw, laenge=len_gw, dn=dn_gw)
    with c2:
        if 'calc_res_gw' in st.session_state:
            r = st.session_state.calc_res_gw
            m1, m2 = st.columns(2)
            m1.metric("Leer", "%.0f kg" % r['total_steel'])
            m2.metric("Wassergef\u00fcllt", "%.0f kg" % r['total_filled'])
            m3, m4 = st.columns(2)
            m3.metric("je Meter", zahl(r['kg_per_m_steel'], 1, "kg/m"))
            m4.metric("Inhalt", "%.0f l" % r['volume_l'])
            st.caption("DN %d, Au\u00dfendurchmesser %s, Wand %s, "
                       "L\u00e4nge %.0f mm. Gerechnet mit 7850 kg/m\u00b3 "
                       "Stahl und 1000 kg/m\u00b3 Wasser \u2013 Richtwert "
                       "f\u00fcr Kran und B\u00f6cke, kein Wiegeschein."
                       % (r['dn'], zahl(r['da'], 1, "mm"),
                          zahl(r['wand'], 1, "mm"), r['laenge']))
