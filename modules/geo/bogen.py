# -*- coding: utf-8 -*-
"""Bogen - Vorbau, kuerzen, Segmente, Knickstoss.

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
from modules.utils import Visualizer


def bogen(calc: PipeCalculator, df: pd.DataFrame):
    """Bogen (Standard) – Vorbau und Abwicklung."""
    st.markdown("##### Standard Bogen-Rechner")
    render_tool_help("geo_bogen")
    c_in, c_out = st.columns([1, 1.6])

    with c_in:
        with st.container(border=True):
            st.markdown("**Eingabe**")
            dn_bend = st.selectbox("Nennweite", df['DN'], index=6, key="bend_dn")
            angle_bend = st.number_input("Winkel (°)", min_value=0.0, max_value=180.0,
                                         value=90.0, step=0.5, key="bend_angle")
            row_b = calc.get_row(dn_bend)
            st.caption(
                f"Bogenradius (BA3): **{zahl(float(row_b['Radius_BA3']), 0)} mm**  ·  "
                f"Ø außen: **{zahl(float(row_b['D_Aussen']), 1)} mm**"
            )

    bend_res = calc.calculate_bend_details(dn_bend, angle_bend)

    with c_out:
        with st.container(border=True):
            st.markdown(f"**Ergebnis — DN {dn_bend} / {zahl(angle_bend, 1)}°**")
            if "error" in bend_res:
                st.warning(bend_res["error"])
                if angle_bend >= 180.0:
                    st.metric("Mittenmaß (2 × Radius)",
                              f"{zahl(2.0 * float(row_b['Radius_BA3']), 1)} mm",
                              help="Abstand der beiden parallelen Rohrachsen "
                                   "beim U-Bogen.")
            else:
                st.metric("Vorbau (Z-Maß)", f"{zahl(bend_res['vorbau'], 1)} mm",
                          help="Achsmaß Rohrende → Achsen-Schnittpunkt = Fitting-Abzug pro Seite.")
                if bend_res.get("warnung"):
                    st.warning(bend_res["warnung"])
                st.divider()
                st.caption("Abwicklungslängen über den Bogen")
                m1, m2, m3 = st.columns(3)
                m1.metric("Rücken (außen)", f"{zahl(bend_res['bogen_aussen'], 1)} mm")
                m2.metric("Mitte (Achse)", f"{zahl(bend_res['bogen_mitte'], 1)} mm")
                m3.metric("Bauch (innen)", f"{zahl(bend_res['bogen_innen'], 1)} mm")

    st.caption(
        "ℹ️ **Vorbau** = Abzug pro Seite bei der Sägelängen-Berechnung.  "
        "**Rücken / Bauch** = Abwicklung außen bzw. innen — zum Anreißen von Falten- oder Segmentschnitten."
    )


def bogen_schneiden(calc: PipeCalculator, df: pd.DataFrame):
    """Bogen schneiden – 90° auf X° kürzen."""
    render_tool_help("geo_bogen_schneiden")
    c1, c2 = st.columns([1, 2])
    with c1:
        with st.container(border=True):
            with st.form(key="geo_bs_form"):
                dn_bs = st.selectbox("Nennweite", df['DN'], index=6,
                                     key="bs_dn")
                aus_bs = st.number_input("Ausgangsbogen [\u00b0]",
                                         value=90.0, min_value=2.0,
                                         max_value=180.0, step=0.5,
                                         key="bs_aus")
                ziel_bs = st.number_input("Zielwinkel [\u00b0]", value=52.0,
                                          min_value=0.5, max_value=179.0,
                                          step=0.5, key="bs_ziel")
                ok_bs = st.form_submit_button("Berechnen \U0001F680",
                                              type="primary",
                                              width="stretch")
            if ok_bs:
                st.session_state.calc_res_bs = \
                    calc.calculate_bend_cut(dn_bs, ziel_bs, aus_bs)
    with c2:
        if 'calc_res_bs' in st.session_state:
            r = st.session_state.calc_res_bs
            if "error" in r:
                st.error(r["error"])
            else:
                st.markdown("**Abtrag ab der vorhandenen Stirnfl\u00e4che "
                            "\u2013 %s\u00b0 kommen weg**"
                            % zahl(r['weg_winkel'], 1))
                m1, m2, m3 = st.columns(3)
                m1.metric("R\u00fccken (au\u00dfen)",
                          "%.0f mm" % r['ab_ruecken'])
                m2.metric("Mitte", "%.0f mm" % r['ab_mitte'])
                m3.metric("Bauch (innen)", "%.0f mm" % r['ab_bauch'])
                st.warning(
                    "Neues Z-Ma\u00df **%.0f mm** statt %.0f mm. Den Abzug "
                    "am Nachbarrohr mit\u00e4ndern \u2013 wer den alten "
                    "stehen l\u00e4sst, s\u00e4gt %.0f mm zu lang."
                    % (r['z_neu'], r['z_alt'], r['z_alt'] - r['z_neu']))
                st.caption("Es bleibt stehen: R\u00fccken %.0f, Mitte %.0f, "
                           "Bauch %.0f mm. Der Schnitt ist ein gerader "
                           "Schnitt quer durchs Rohr \u2013 die drei Ma\u00dfe "
                           "zusammen legen die Ebene fest. Werksfase ist "
                           "danach weg, neu anfasen."
                           % (r['rest_ruecken'], r['rest_mitte'],
                              r['rest_bauch']))
                st.pyplot(Visualizer.plot_bend_cut(
                    r['radius'], r['od'], r['ausgang_winkel'],
                    r['ziel_winkel'], r), width="stretch")


def segment(calc: PipeCalculator, df: pd.DataFrame):
    """Segment-Bogen – Lobster Back."""
    st.markdown("##### 🦞 Segment-Bogen (Lobster Back)")
    st.caption("Ein Bogen, aus geraden Rohrstücken mit Gehrungsschnitten zusammengeschweißt "
               "— wenn kein fertiger Bogen da ist.")
    render_tool_help("geo_segment")
    c_in, c_out = st.columns([1, 1.6])

    with c_in:
        with st.container(border=True):
            st.markdown("**Eingabe**")
            dn_seg = st.selectbox("Nennweite", df['DN'], index=8, key="seg_dn")
            r_seg = st.number_input("Bogenradius R [mm] (Rohrmitte)", min_value=1.0, value=1000.0,
                                    step=10.0, key="seg_r")
            cs1, cs2 = st.columns(2)
            n_seg = cs1.number_input("Anzahl Segmente", min_value=2, value=4, step=1, key="seg_n",
                                     help="Gerade Rohrstücke im Bogen. Mehr Segmente = "
                                          "glatterer Bogen, aber mehr Nähte.")
            tot_ang = cs2.number_input("Gesamtwinkel (°)", min_value=1.0, max_value=180.0,
                                       value=90.0, step=5.0, key="seg_ang")

    res_seg = calc.calculate_segment_bend(dn_seg, r_seg, int(n_seg), tot_ang)

    with c_out:
        if "error" in res_seg:
            st.error(res_seg["error"])
        else:
            with st.container(border=True):
                st.markdown(f"**DN {dn_seg} · {res_seg['num_segments']} Segmente "
                            f"({res_seg['num_segments'] - 2} ganze + 2 halbe) · "
                            f"{res_seg['num_welds']} Nähte**")
                h1, h2, h3 = st.columns(3)
                h1.metric("Sägeblatt-Neigung", f"{zahl(res_seg['miter_angle'], 1)}°",
                          help="So schräg stellst du das Sägeblatt für jede Schnittfläche.")
                h2.metric("Knick je Naht", f"{zahl(res_seg['turn_per_weld'], 1)}°",
                          help="Um so viel ändert sich die Rohrachse an jeder Schweißnaht "
                               "(= 2 × Sägeblatt-Neigung).")
                h3.metric("Ø außen", f"{zahl(res_seg['od'], 1)} mm")

    if "error" not in res_seg:
        st.pyplot(Visualizer.plot_segment_bend(
            r_seg, res_seg['od'], res_seg['num_segments'], tot_ang), width="stretch")

        st.markdown("**Anreißmaße** (Abwicklung an der Rohr-Außenkontur, gemessen am fertigen Stück)")
        r1, r2 = st.columns(2)
        with r1:
            st.markdown("Ganzes Segment · *beide Enden geschnitten*")
            st.metric("Rücken (außen, lang)", f"{zahl(res_seg['mid_back'], 1)} mm")
            st.metric("Achse (Mitte)", f"{zahl(res_seg['mid_center'], 1)} mm")
            st.metric("Bauch (innen, kurz)", f"{zahl(res_seg['mid_belly'], 1)} mm")
        with r2:
            st.markdown("Endstück · *ein Ende geschnitten, ein Ende gerade*")
            st.metric("Rücken", f"{zahl(res_seg['end_back'], 1)} mm")
            st.metric("Achse", f"{zahl(res_seg['end_center'], 1)} mm")
            st.metric("Bauch", f"{zahl(res_seg['end_belly'], 1)} mm")
        with st.expander("📐 Ein Segment flach (Anreißhilfe)", expanded=False):
            st.pyplot(Visualizer.plot_segment_schematic(
                res_seg['mid_back'], res_seg['mid_belly'], res_seg['od'], res_seg['miter_angle']),
                width="stretch")
        st.caption(
            "**So geht's:** Rohr rundum in Rücken- und Bauchlinie teilen. Am Rücken (außen) den "
            "langen Wert abtragen, am Bauch (innen) den kurzen – Punkte mit einem Papierstreifen "
            "zur schrägen Schnittlinie verbinden, sägen, Segmente aneinanderlegen und heften. "
            "Die 2 Endstücke sind halbe Segmente, damit die Anschlüsse gerade sind."
        )


def knickstoss(calc: PipeCalculator, df: pd.DataFrame):
    """Knickstoß – zwei Rohre gegehrt."""
    st.markdown("##### Knickstoß – zwei Rohre gegehrt")
    st.caption("Richtungswechsel ohne Formteil: beide Rohre bekommen dieselbe "
               "Gehrung und werden stumpf zusammengeschweißt. Der Knick ist "
               "die Summe aus beiden.")
    render_tool_help("geo_knickstoss")
    c_in, c_out = st.columns([1, 1.5])
    with c_in:
        with st.container(border=True):
            dn_k = st.selectbox("Nennweite (beide Rohre)", df['DN'],
                                index=8, key="knick_dn")
            # Beides erlauben: an der Säge denkt man in der Gehrung, an
            # der Trasse im Knick. Umrechnen soll der Rechner, nicht der
            # Kopf - Faktor zwei ist genau die Stelle, an der man sich
            # vertut.
            art_k = st.radio("Was gibst du vor?",
                             ["Gehrung je Rohr", "Knick gesamt"],
                             horizontal=True, key="knick_art")
            if art_k.startswith("Gehrung"):
                g_k = st.number_input("Gehrung je Rohr (°)", min_value=0.1,
                                      max_value=44.9, value=2.0, step=0.5,
                                      key="knick_g")
            else:
                kn_k = st.number_input("Knick gesamt (°)", min_value=0.2,
                                       max_value=89.8, value=4.0, step=1.0,
                                       key="knick_k")
                g_k = kn_k / 2.0
            st_k = st.number_input("Stangenlänge (mm)", min_value=100.0,
                                   value=12000.0, step=500.0, key="knick_st",
                                   help="Nur für den Versatz unten - wie weit "
                                        "ein Knick auf einer Stange trägt.")
    rk = calc.calculate_miter_joint(dn_k, g_k, st_k)
    with c_out:
        if "error" in rk:
            st.error(rk["error"])
        else:
            with st.container(border=True):
                st.markdown(f"**Ergebnis — DN {rk['dn']}, Ø außen "
                            f"{zahl(rk['od'], 1)} mm**")
                k1, k2, k3 = st.columns(3)
                k1.metric("Sägeblatt-Neigung", f"{zahl(rk['gehrung'], 2)}°",
                          help="So schräg stellst du das Sägeblatt – an "
                               "jedem der beiden Rohre gleich.")
                k2.metric("Knick an der Naht", f"{zahl(rk['knick'], 2)}°",
                          help="Um so viel ändert die Rohrachse ihre "
                               "Richtung (= 2 × Sägeblatt-Neigung).")
                k3.metric("Abtrag", f"{zahl(rk['abtrag'], 1)} mm",
                          help="Von der Ferse (dort wird nichts "
                               "weggenommen) bis zur Zunge – über den "
                               "Durchmesser gemessen.")
                st.caption(
                    f"Zum Anreißen ohne Schablone: ab dem Achsmaß am Rücken "
                    f"**{zahl(rk['halb'], 1)} mm länger**, am Bauch "
                    f"**{zahl(rk['halb'], 1)} mm kürzer**. Rücken ist die "
                    "Seite, zu der der Knick hin *aufmacht*.")
                if rk.get("warnung"):
                    st.warning(rk["warnung"])
            with st.container(border=True):
                st.markdown("**Was der Knick bringt**")
                v1, v2 = st.columns(2)
                v1.metric(f"Versatz auf {zahl(rk['stange'] / 1000.0, 1)} m",
                          f"{zahl(rk['versatz'], 0)} mm")
                v2.metric("Stöße für 90°", "%d" % rk["stoesse_90"])
                st.caption(
                    f"Das sind {zahl(rk['versatz_je_m'], 1)} mm je Meter. "
                    "Richtwert für die Trasse – gilt gemessen ab der Naht, "
                    "und nur solange die Rohre gerade bleiben.")
    if "error" not in rk:
        st.pyplot(Visualizer.plot_template_curve(
            rk['dev_s'], rk['dev_h'], rk['circ'],
            f"Schablone Knickstoß · Gehrung {zahl(rk['gehrung'], 2)}°"),
            width="stretch")
        _anreiss_tabelle(pd.DataFrame(rk['stations']), "druck_knickstoss", 260)
        st.caption(
            "**Mit Schablone:** Anreißlinie rundum anzeichnen, Station 0 "
            "an die Ferse (die Seite, zu der der Knick *zumacht*). Bei "
            "jedem `s`-Wert `h` von der Anreißlinie **Richtung Rohrende** "
            "abtragen, Punkte verbinden, sägen – unter der Linie bleibt "
            "das Rohr stehen. Dieselbe Zählweise wie beim Stutzen. Das "
            "zweite Rohr genauso; beide Schnitte sind gleich. Beim Heften "
            "die Rücken-Seiten gegeneinander legen, sonst knickt es in die "
            "falsche Richtung. "
            "**Richtwert – die Spaltvorgabe der WPS geht vor.**")
