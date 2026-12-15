# -*- coding: utf-8 -*-
"""Etage - einen Versatz ueberbruecken.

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
from modules.ui_helfer import (
    MASS_TOLERANZ, _glatt, _an_saege, _versprung_ansicht,
)
from modules.utils import Visualizer


def etage_2bogen(calc: PipeCalculator, df: pd.DataFrame):
    """Etage aus zwei Bögen – Winkel gibst du vor."""
    render_tool_help("geo_2d")
    c1, c2 = st.columns([1, 2])
    with c1:
        with st.container(border=True):
            with st.form(key="geo_2d_form"):
                dn = st.selectbox("Nennweite", df['DN'], index=5, key="2d_dn")
                offset = st.number_input("Versprung (H) [mm]", value=500.0,
                                         min_value=1.0, step=10.0, key="2d_off")
                angle = st.number_input("Fittings (°)", value=45.0, min_value=0.1, max_value=90.0, step=0.5, key="2d_ang")
                submit_2d = st.form_submit_button("Berechnen 🚀", type="primary", width="stretch")

            if submit_2d:
                res = calc.calculate_2d_offset(dn, offset, angle)
                st.session_state.calc_res_2d = res 

    with c2:
        if 'calc_res_2d' in st.session_state:
            res = st.session_state.calc_res_2d
            if "error" in res: st.error(res["error"])
            else:
                st.markdown("**Ergebnis**")
                m1, m2 = st.columns(2)
                m1.metric("Sägelänge", f"{zahl(res['cut_length'], 1)} mm")
                m2.metric("Etagenlänge", f"{zahl(res['hypotenuse'], 1)} mm")
                st.info(f"Benötigter Platz (Länge): {zahl(res['run'], 1)} mm")
                if res.get("warnung"):
                    st.error("\u26a0\ufe0f " + res["warnung"])

                # Eine Saegelaenge unter null gibt es nicht - der Knopf wuerde
                # sie an die Saege schicken, als waere sie ein Mass.
                if res["cut_length"] <= 0:
                    st.caption("Kein Rohrstück zwischen den Bögen – nichts zu "
                               "sägen.")
                elif st.button("➡️ An Säge (2D)", key="btn_2d_saw"):
                    _an_saege(res['cut_length'])


def etage_festmass(calc: PipeCalculator, df: pd.DataFrame):
    """Etage, festes Maß – Länge steht fest, Winkel gesucht."""
    render_tool_help("geo_etage_fest")
    c1, c2 = st.columns([1, 2])
    with c1:
        with st.container(border=True):
            with st.form(key="geo_ef_form"):
                dn_ef = st.selectbox("Nennweite", df['DN'], index=5,
                                     key="ef_dn")
                off_ef = st.number_input("Versatz [mm]", value=800.0,
                                         min_value=0.1, step=10.0,
                                         key="ef_off")
                lauf_ef = st.number_input("Länge [mm]", value=1200.0,
                                          min_value=0.1, step=10.0,
                                          key="ef_lauf")
                ok_ef = st.form_submit_button("Berechnen \U0001F680",
                                              type="primary",
                                              width="stretch")
            if ok_ef:
                st.session_state.calc_res_ef = \
                    calc.calculate_2d_offset_fixed(dn_ef, off_ef, lauf_ef)
    with c2:
        if 'calc_res_ef' in st.session_state:
            r = st.session_state.calc_res_ef
            if "error" in r:
                st.error(r["error"])
            else:
                m1, m2, m3 = st.columns(3)
                m1.metric("N\u00f6tiger Winkel", zahl(r['angle'], 2) + "\u00b0")
                m2.metric("S\u00e4gel\u00e4nge", zahl(r['cut_length'], 1, "mm"))
                m3.metric("Rohrweg", zahl(r['hypotenuse'], 1, "mm"))
                st.info("Z-Ma\u00df je Bogen %s \u2013 das zieht an "
                        "jeder Ecke vom Nachbarrohr ab."
                        % zahl(r['z_mass_single'], 1, "mm"))
                if r['std_delta'] < 0.05:
                    st.success("Das ist genau ein %g\u00b0-Bogen \u2013 "
                               "Formteil aus dem Regal, nichts "
                               "schneiden." % r['std_angle'])
                else:
                    st.warning(
                        "Kein Standardwinkel. N\u00e4chster w\u00e4re "
                        "%g\u00b0 (%s\u00b0 daneben) \u2013 daf\u00fcr "
                        "br\u00e4uchte es %.0f mm Länge statt %.0f mm. "
                        "Sonst Bogen schneiden."
                        % (r['std_angle'], zahl(r['std_delta'], 2),
                           r['run_fuer_std'], r['run']))
                if r.get("warnung"):
                    st.error("\u26a0\ufe0f " + r["warnung"])
                if st.button("\u27a1\ufe0f An S\u00e4ge", key="btn_ef_saw"):
                    _an_saege(r['cut_length'])
                # Winkel und Rohrweg mitgeben: bei **diesem** Rechner
                # ist der Winkel das Ergebnis - ihn in der Zeichnung
                # wegzulassen war Unsinn.
                st.pyplot(Visualizer.plot_2d_offset(
                    r['run'], r['offset'], rohrweg=r['hypotenuse'],
                    winkel=r['angle']), width="stretch")


def etage_90(calc: PipeCalculator, df: pd.DataFrame):
    """Vollversatz 90° – zwei 90er, keine Länge."""
    render_tool_help("geo_etage_90")
    c1, c2 = st.columns([1, 2])
    with c1:
        with st.container(border=True):
            with st.form(key="geo_e90_form"):
                dn_90 = st.selectbox("Nennweite", df['DN'], index=5,
                                     key="e90_dn")
                off_90 = st.number_input("Versatz [mm]", value=1500.0,
                                         min_value=0.1, step=10.0,
                                         key="e90_off")
                luft_90 = st.number_input("Luft / Wurzelspalt [mm]",
                                          value=0.0, min_value=0.0,
                                          step=1.0, key="e90_luft")
                ok_90 = st.form_submit_button("Berechnen \U0001F680",
                                              type="primary",
                                              width="stretch")
            if ok_90:
                st.session_state.calc_res_e90 = \
                    calc.calculate_full_offset_90(dn_90, off_90, luft_90)
    with c2:
        if 'calc_res_e90' in st.session_state:
            r = st.session_state.calc_res_e90
            m1, m2 = st.columns(2)
            m1.metric("S\u00e4gel\u00e4nge", zahl(r['cut_length'], 1, "mm"))
            m1.caption("das Zwischenrohr zwischen den beiden 90ern")
            m2.metric("Mindestversatz", "%.0f mm" % r['minimum'])
            st.info("Zwei 90er, Z-Ma\u00df je Bogen %.0f mm. In "
                    "Laufrichtung kostet das gar nichts \u2013 daf\u00fcr "
                    "frisst es zweimal den vollen Radius."
                    % r['z_mass_single'])
            if r.get("warnung"):
                st.error("\u26a0\ufe0f " + r["warnung"])
            elif st.button("\u27a1\ufe0f An S\u00e4ge", key="btn_e90_saw"):
                _an_saege(r['cut_length'])


def etage_rolling(calc: PipeCalculator, df: pd.DataFrame):
    """Verdrehte Etage – Höhe und Seite zugleich."""
    render_tool_help("geo_3d")
    c1, c2 = st.columns([1, 2])
    with c1:
        with st.container(border=True):
            with st.form(key="geo_3d_form"):
                dn_roll = st.selectbox("Nennweite", df['DN'], index=5, key="3d_dn")
                roll = st.number_input("Roll (Seite) [mm]", value=300.0, step=10.0)
                set_val = st.number_input("Set (Höhe) [mm]", value=400.0, step=10.0)
                fit_angle = st.number_input("Fitting Typ (°)", value=45.0, min_value=1.0,
                                            max_value=89.0, step=0.5, format="%.1f")
                submit_3d = st.form_submit_button("Berechnen 🚀", type="primary", width="stretch")

            if submit_3d:
                # reiner Rolling-Offset: ΔX = 0, der Versatz steckt in Roll (Y) + Set (Z)
                sp = calc.calculate_spool_3d(0.0, roll, set_val, fit_angle)
                if "error" in sp:
                    st.error(sp["error"])
                else:
                    ded = calc.calculate_bend_details(dn_roll, fit_angle)["vorbau"]
                    st.session_state.calc_res_3d = {
                        "roll_val": roll, "set_val": set_val,
                        "travel_center": sp["travel"],
                        "run_length": sp["run"],
                        "cut_length": sp["travel"] - 2 * ded,
                        "deduction": ded,
                        "angle": fit_angle,
                        "roll_angle": sp["roll_angle"],
                    }

    with c2:
        if 'calc_res_3d' in st.session_state:
            res = st.session_state.calc_res_3d

            col_res1, col_res2 = st.columns(2)
            col_res1.metric("Sägelänge", f"{zahl(res['cut_length'], 1)} mm")
            col_res1.caption(f"Abzug 2x {zahl(res['deduction'], 1)} mm")

            col_res2.metric("Rohrweg (Mitte)", f"{zahl(res['travel_center'], 1)} mm")
            col_res2.caption(f"Hypotenuse bei {zahl(res['angle'], 1)}°")

            st.info(f"Benötigte Baulänge (Run): {zahl(res['run_length'], 1)} mm · "
                    f"Verdrehung (Roll) {zahl(res['roll_angle'], 1)}°")
            if res['cut_length'] < -MASS_TOLERANZ:
                st.warning("⚠️ Negative Sägelänge – die zwei Bögen brauchen mehr "
                           "Weg, als der Versatz hergibt. Steileren Bogenwinkel wählen.")

            if st.button("➡️ An Säge (3D)", key="btn_3d_saw"):
                _an_saege(res['cut_length'])

            _versprung_ansicht("roll_ansicht", res['roll_val'],
                               res['set_val'], res['run_length'],
                               rohrweg=res['travel_center'],
                               winkel=res['angle'])


def etage_rolling_fest(calc: PipeCalculator, df: pd.DataFrame):
    """Verdreht, festes Maß – Höhe, Seite und Länge stehen fest."""
    render_tool_help("geo_rolling_fest")
    c1, c2 = st.columns([1, 2])
    with c1:
        with st.container(border=True):
            with st.form(key="geo_rf_form"):
                dn_rf = st.selectbox("Nennweite", df['DN'], index=5,
                                     key="rf_dn")
                h_rf = st.number_input("H\u00f6he [mm]", value=600.0,
                                       step=10.0, key="rf_h")
                s_rf = st.number_input("Seite [mm]", value=400.0,
                                       step=10.0, key="rf_s")
                l_rf = st.number_input("Länge [mm]", value=1500.0,
                                       min_value=0.1, step=10.0,
                                       key="rf_l")
                ok_rf = st.form_submit_button("Berechnen \U0001F680",
                                              type="primary",
                                              width="stretch")
            if ok_rf:
                st.session_state.calc_res_rf = \
                    calc.calculate_rolling_offset_fixed(dn_rf, h_rf,
                                                        s_rf, l_rf)
    with c2:
        if 'calc_res_rf' in st.session_state:
            r = st.session_state.calc_res_rf
            if "error" in r:
                st.error(r["error"])
            else:
                m1, m2, m3 = st.columns(3)
                m1.metric("N\u00f6tiger Winkel", zahl(r['angle'], 2) + "\u00b0")
                m2.metric("Verdrehung", zahl(r['roll_angle'], 1) + "\u00b0")
                m3.metric("S\u00e4gel\u00e4nge", zahl(r['cut_length'], 1, "mm"))
                st.info("Wahrer Versatz %s, Raumdiagonale %s, "
                        "Z-Ma\u00df je Bogen %s. Verdrehung 0\u00b0 = "
                        "rein nach oben, 90\u00b0 = rein zur Seite."
                        % (zahl(r['true_offset'], 1, "mm"),
                           zahl(r['hypotenuse'], 1, "mm"),
                           zahl(r['z_mass_single'], 1, "mm")))
                if r['std_delta'] < 0.05:
                    st.success("Das ist genau ein %g\u00b0-Bogen."
                               % r['std_angle'])
                else:
                    st.warning("Kein Standardwinkel \u2013 n\u00e4chster "
                               "w\u00e4re %g\u00b0 (%s\u00b0 daneben)."
                               % (r['std_angle'], zahl(r['std_delta'], 2)))
                if r.get("warnung"):
                    st.error("\u26a0\ufe0f " + r["warnung"])
                if st.button("\u27a1\ufe0f An S\u00e4ge", key="btn_rf_saw"):
                    _an_saege(r['cut_length'])
                st.pyplot(Visualizer.plot_rolling_offset_3d_room(
                    r['seite'], r['run'], r['hoehe']), width="stretch")


def passstueck(calc: PipeCalculator, df: pd.DataFrame):
    """Passstück 3D – zwei Punkte im Raum."""
    st.markdown("##### Passstück 3D – aus zwei vermessenen Anschlusspunkten")
    render_tool_help("geo_passstueck")
    c_in, c_out = st.columns([1, 1.4])
    with c_in:
        with st.container(border=True):
            st.markdown("**Achsversatz Anschluss 1 → Anschluss 2 (mm)**")
            # Eigene Namen: "sp_*" gehoert der Rohrfolge-Skizze. Diese
            # Felder hiessen frueher genauso wie X/Y/Z Startpunkt dort.
            # Streamlit fuehrt Eingaben unter ihrem Namen in **einem**
            # Speicher - es waren also dieselben Felder: was man hier
            # eintippte, stand danach als Startkoordinate in der
            # Nahtliste der Skizze, und umgekehrt.
            dx = st.number_input("Länge ΔX (entlang Rohrachse 1)", value=800.0, step=10.0, key="pass_dx")
            dy = st.number_input("Seite ΔY", value=300.0, step=10.0, key="pass_dy")
            dz = st.number_input("Höhe ΔZ", value=400.0, step=10.0, key="pass_dz")
            elb = st.number_input("Bogenwinkel (°)", value=45.0, min_value=1.0, max_value=89.0,
                                  step=0.5, key="pass_winkel")
            # Ohne Nennweite gab es hier keine Saegelaenge, nur den
            # Rohrweg Mitte-Mitte. Den Vorbau musste man sich von einer
            # anderen Seite holen und zweimal von Hand abziehen - an der
            # Saege, auf dem Handy. Das ist genau die Rechnung, bei der
            # ein Rohr zu lang wird.
            dn_pass = st.selectbox("Nennweite", df['DN'], index=5,
                                   key="pass_dn")
    sp = calc.calculate_spool_3d(dx, dy, dz, elb)
    with c_out:
        if "error" in sp:
            st.warning(sp["error"])
        else:
            with st.container(border=True):
                st.markdown("**Ergebnis**")
                m1, m2 = st.columns(2)
                m1.metric("Wahrer Achsversatz", f"{zahl(sp['true_offset'], 1)} mm")
                m2.metric("Raumdiagonale", f"{zahl(sp['space_diag'], 1)} mm")
                if sp.get("straight"):
                    st.success("Anschlüsse fluchten – gerades Passstück genügt.")
                else:
                    m3, m4 = st.columns(2)
                    m3.metric("Rohrweg Mitte-Mitte", f"{zahl(sp['travel'], 1)} mm")
                    m4.metric("Verdrehung (Roll)", f"{zahl(sp['roll_angle'], 1)}°")
                    st.caption(f"Baulänge in Laufrichtung {zahl(sp['run'], 1)} mm; "
                               f"verbleibende gerade Länge auf ΔX ≈ {zahl(_glatt(sp['run_vs_dx']), 1)} mm. "
                               f"Zwei Bögen à {zahl(sp['elbow_deg'], 0)}°.")
                    if sp['run_vs_dx'] < -MASS_TOLERANZ:
                        st.warning("⚠️ Die zwei Bögen brauchen mehr Baulänge, als ΔX hergibt "
                                   "(verbleibende Länge negativ). Steileren Bogenwinkel wählen "
                                   "oder den Versatz anders aufteilen.")
                    elif _glatt(sp['run_vs_dx']) == 0.0:
                        st.success("Geht genau auf – die zwei Bögen füllen ΔX "
                                   "vollständig aus, kein gerades Rohr dazwischen.")

                    # Saegelaenge: Rohrweg minus Vorbau an beiden Enden.
                    vorbau_p = calc.calculate_bend_details(
                        int(dn_pass), elb)["vorbau"]
                    saege_p = sp['travel'] - 2.0 * vorbau_p
                    st.metric("Sägelänge", f"{zahl(saege_p, 1)} mm")
                    st.caption(
                        f"Rohrweg {zahl(sp['travel'], 1)} mm minus 2 × "
                        f"Vorbau {zahl(vorbau_p, 1)} mm (DN {int(dn_pass)}, "
                        f"{zahl(elb, 1)}°). Richtwert – Vorbau am "
                        "gelieferten Bogen nachmessen.")
                    if saege_p < -MASS_TOLERANZ:
                        st.warning("⚠️ Negative Sägelänge – die beiden Bögen "
                                   "stoßen zusammen. Steileren Bogenwinkel "
                                   "wählen oder den Versatz anders aufteilen.")
                    elif _glatt(saege_p) == 0.0:
                        st.info("Die Bögen stoßen direkt aneinander – "
                                "kein Zwischenrohr, nur eine Naht.")
                    elif st.button("➡️ An Säge", key="btn_pass_saw"):
                        _an_saege(saege_p)
            if not sp.get("straight"):
                # **Nicht** dx an die 3D-Ansicht geben, sondern den
                # Bogenlauf: beide Zeichnungen beschriften ihre
                # Diagonale als "Rohrweg". Mit dx stuende dort eine
                # andere Zahl als in der Kennzahl darueber.
                _versprung_ansicht("pass_ansicht", dy, dz, sp["run"],
                                   rohrweg=sp["travel"],
                                   winkel=sp["elbow_deg"])
