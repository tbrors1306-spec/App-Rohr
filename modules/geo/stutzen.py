# -*- coding: utf-8 -*-
"""Stutzen und Verschneidung - Abwicklungen zum Anreissen.

Eine Datei je Kachelgruppe, eine Funktion je Werkzeug. Frueher stand das
alles in einer einzigen Funktion von 813 Zeilen - wer dort etwas aendern
wollte, musste erst zwei Minuten scrollen, um seinen Fall zu finden, und
sah beim Lesen staendig fremde Rechner mit.

Jede Funktion bekommt denselben Satz Werkzeuge mit: den Rechner und die
Masstabelle. Was sie zeichnet und schreibt, haelt sie selbst.
"""
import pandas as pd
import streamlit as st

from modules.calculations import PipeCalculator, zahl
from modules.help_texts import render_tool_help
from modules.ui_helfer import _anreiss_tabelle
from modules.utils import Visualizer, Exporter


def stutzen(calc: PipeCalculator, df: pd.DataFrame):
    """Stutzen – Abwicklung senkrecht."""
    st.markdown("##### Stutzen-Abwicklung (Sattelschnitt)")
    st.caption(
        "1:1-Schablone für einen **rechtwinklig und mittig** aufgesetzten Stutzen "
        "(Set-on). Alle Maße auf Basis der Rohr-Außendurchmesser."
    )
    render_tool_help("geo_stutzen")

    c_in, c_out = st.columns([1, 1.7])
    with c_in:
        with st.container(border=True):
            st.markdown("**Eingabe**")
            dnh = st.selectbox("Hauptrohr DN", df['DN'], index=8, key="st_dn1")
            dns = st.selectbox("Stutzen DN", df['DN'], index=5, key="st_dn2")
            n_st = st.select_slider(
                "Stationen (Umfangsteilung)", options=[8, 12, 16, 24, 36, 48],
                value=24, key="st_n"
            )

    res = calc.calculate_branch_development(dnh, dns, n_st)

    with c_out:
        if "error" in res:
            st.error(res["error"])
        else:
            with st.container(border=True):
                st.markdown(f"**Ergebnis — Stutzen DN {dns} auf Hauptrohr DN {dnh}**")
                m1, m2, m3 = st.columns(3)
                m1.metric("Stutzen-Umfang", f"{zahl(res['branch_circ'], 1)} mm")
                m2.metric("Größter Abtrag h", f"{zahl(res['h_max'], 1)} mm")
                m3.metric("Ø-Verhältnis d/D", f"{zahl(res['r'] / res['R'], 2)}")
                st.caption(
                    "**h** = Materialabtrag ab der Anreißlinie im tiefsten Punkt "
                    "(Kontakt am Hauptrohr-Scheitel). **s** = Maßband-Weg um den "
                    "Stutzen ab derselben Linie (Station 0 = Scheitelpunkt)."
                )

    if "error" not in res:
        fig = Visualizer.plot_branch_development(
            res['dev_s'], res['dev_h'], res['branch_circ'],
            res['hole_u'], res['hole_a']
        )
        st.pyplot(fig, width="stretch")

        c_tab, c_howto = st.columns([1, 1])
        with c_tab:
            st.markdown("**Anreißtabelle Stutzen**")
            tbl = pd.DataFrame(res['stations'])
            _anreiss_tabelle(tbl, "druck_stutzen", 280)
            st.download_button(
                "📥 Tabelle als Excel", Exporter.to_excel(tbl),
                f"Stutzen_DN{dns}_auf_DN{dnh}.xlsx", key="st_xls"
            )
        with c_howto:
            st.markdown("**Schablone übertragen**")
            st.markdown(
                "1. Am Stutzen eine **Anreißlinie** rundum anzeichnen "
                "(Abstand vom Rohrende frei, aber ≥ größter Abtrag).\n"
                "2. Maßband um den Stutzen legen, **Nullpunkt** = Punkt in Richtung "
                "der Hauptrohrachse (Scheitelkontakt).\n"
                "3. Bei jedem `s`-Wert einen Strich, dort `h` von der Anreißlinie "
                "**Richtung Rohrende** abtragen.\n"
                "4. Punkte zur Wellenlinie verbinden → Brennschnitt am Stutzen.\n"
                "5. Ausschnitt im Hauptrohr nach der **rechten Kurve** anzeichnen "
                "(Nullpunkt = Rohrscheitel)."
            )


def stutzen_schraeg(calc: PipeCalculator, df: pd.DataFrame):
    """Stutzen schräg/versetzt – Hillside und schräg."""
    st.markdown("##### Stutzen-Abwicklung – schräg angestellt / außermittig")
    render_tool_help("geo_stutzen_schraeg")
    c_in, c_out = st.columns([1, 1.6])
    with c_in:
        with st.container(border=True):
            st.markdown("**Eingabe**")
            dnh = st.selectbox("Hauptrohr DN", df['DN'], index=8, key="ss_dn1")
            dns = st.selectbox("Stutzen DN", df['DN'], index=5, key="ss_dn2")
            beta = st.slider("Anstellwinkel β (° aus der Senkrechten)", 0, 70, 0, 1, key="ss_b")
            ecc = st.slider("Seitlicher Versatz e (mm)", 0.0, 100.0, 0.0, 1.0, key="ss_e")
            nst = st.select_slider("Stationen", options=[12, 16, 24, 36, 48], value=24, key="ss_n")
    res = calc.calculate_branch_development(dnh, dns, nst, beta_deg=beta, offset_e=ecc)
    with c_out:
        if "error" in res:
            st.error(res["error"])
        else:
            with st.container(border=True):
                st.markdown(f"**Ergebnis — DN {dns} auf DN {dnh}, β = {zahl(res['beta_deg'], 0)}°, e = {zahl(res['offset_e'], 0)} mm**")
                m1, m2, m3 = st.columns(3)
                m1.metric("Stutzen-Umfang", f"{zahl(res['branch_circ'], 1)} mm")
                m2.metric("Größter Abtrag h", f"{zahl(res['h_max'], 1)} mm")
                m3.metric("Ø-Verhältnis d/D", f"{zahl(res['r']/res['R'], 2)}")
    if "error" not in res:
        st.pyplot(Visualizer.plot_branch_development(
            res['dev_s'], res['dev_h'], res['branch_circ'], res['hole_u'], res['hole_a']),
            width="stretch")
        _anreiss_tabelle(pd.DataFrame(res['stations']), "druck_stutzen_schraeg", 260)
        st.caption("β und e machen den Sattel unsymmetrisch – Nullpunkt der Schablone ist "
                   "weiterhin der Punkt in Richtung Hauptrohrachse. Bei β > 0 die Schablone "
                   "seitenrichtig auflegen (Markierung am Stutzen anbringen).")


def verschneidung(calc: PipeCalculator, df: pd.DataFrame):
    """Rohr-Verschneidung – Abzweig und Y."""
    st.markdown("##### Rohr-Verschneidung – gleicher Durchmesser")
    render_tool_help("geo_verschneidung")
    c_in, c_out = st.columns([1, 1.6])
    with c_in:
        with st.container(border=True):
            dn_v = st.selectbox("Nennweite (beide Rohre)", df['DN'], index=8, key="v_dn")
            mode_v = st.radio("Fall", ["Abzweig / Lateral", "Y symmetrisch"], key="v_mode")
            ang_v = st.slider("Winkel zwischen den Rohrachsen (°)", 2, 178, 90, 1,
                              key="v_ang",
                              help="90° = rechtwinkliger Abzweig. Werte nahe 180° "
                                   "sind der flache Knick - dafür gibt es die "
                                   "Kachel „Knickstoß“ mit der Eingabe, die man "
                                   "an der Säge im Kopf hat.")
            nst_v = st.select_slider("Stationen", options=[12, 16, 24, 36], value=24, key="v_n")
    rv = calc.calculate_equal_pipe_miter(dn_v, ang_v, nst_v, mode_v)
    with c_out:
        if "error" in rv:
            st.error(rv["error"])
        else:
            with st.container(border=True):
                st.markdown(f"**Ergebnis — DN {dn_v}, Achswinkel {ang_v}°**")
                m1, m2, m3 = st.columns(3)
                if rv["eben"]:
                    m1.metric("Sägeblatt-Neigung", f"{zahl(rv['miter_angle'], 1)}°",
                              help="Je Rohr, gemessen zur Querschnittsebene.")
                else:
                    m1.metric("Schnittform", "Sattel",
                              help="Zwei Ebenenstücke mit Knick bei 90° Umfang – "
                                   "keine einzelne Gehrung, also auch kein "
                                   "Sägeblattwinkel.")
                m2.metric("Rohr-Umfang", f"{zahl(rv['circ'], 1)} mm")
                m3.metric("Abtrag Ferse→Zunge", f"{zahl(rv['h_peak'], 1)} mm")
                if rv["eben"]:
                    st.caption("Zwei Rohre stumpf gegeneinander: der Schnitt liegt in "
                               "der Winkelhalbierenden und ist **eben** – eine "
                               "Gehrung. Beide Rohre werden identisch geschnitten.")
                else:
                    st.caption("Aufgesetztes Rohr gleichen Durchmessers: der Schnitt "
                               "ist **kein** ebener Gehrungsschnitt, sondern ein "
                               "**Sattel** aus zwei Ebenenstücken, die bei 90° "
                               "Umfang aufeinandertreffen. Bei genau 90° Achswinkel "
                               "deckt er sich mit der Stutzen-Abwicklung.")
    if "error" not in rv:
        titel_v = ("Gehrungs-Schablone · %s°" % zahl(rv['miter_angle'], 1)
                   if rv["eben"] else
                   "Sattel-Schablone · Achswinkel %d°" % int(ang_v))
        st.pyplot(Visualizer.plot_template_curve(
            rv['dev_s'], rv['dev_h'], rv['circ'], titel_v), width="stretch")
        _anreiss_tabelle(pd.DataFrame(rv['stations']), "druck_verschneidung", 260)
        st.caption(
            "**Übertragen:** Anreißlinie rundum anzeichnen (Abstand vom Rohrende "
            "frei, aber mindestens so groß wie der größte Abtrag). Station 0 liegt "
            "in Richtung der anderen Rohrachse. Bei jedem `s`-Wert `h` von der "
            "Anreißlinie **Richtung Rohrende** abtragen, Punkte verbinden, "
            "schneiden – unter der Linie bleibt das Rohr stehen. "
            "**Richtwert; die Spaltvorgabe der WPS geht vor.**")
