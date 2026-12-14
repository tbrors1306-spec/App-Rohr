# -*- coding: utf-8 -*-
"""Kleine Helfer, die mehrere Seiten der App gemeinsam benutzen.

Sie standen frueher mitten in streamlit_app.py. Dort waren sie nicht
erreichbar, als die Geometrie-Werkzeuge in eigene Dateien gezogen sind -
und ein Helfer, den man nur an einer Stelle anfassen kann, wird irgendwann
ein zweites Mal geschrieben. Hier liegen sie fuer alle.
"""
import math

import pandas as pd
import streamlit as st

from modules.calculations import zahl
from modules.utils import Visualizer, PLOTLY_AVAILABLE


# --------------------------------------------------------------------
# Unterhalb dieser Grenze gibt es am Rohr keinen Unterschied.
#
# Anlass: Passstueck mit Laenge 500, Seite 500, Hoehe 0, 45 Grad. Das
# geht **genau** auf - 500 mm Versatz bei 45 Grad brauchen genau 500 mm
# Laenge. Der Rechner kommt aber auf 500,00000000000006, weil tan(45
# Grad) im Binaersystem nicht exakt 1 wird (45 Grad muessen erst ins
# Bogenmass, und das geht nie glatt auf - wie 1 geteilt durch 3).
# Die verbleibende Laenge war damit -0,00000000000006 mm, die Pruefung
# "kleiner als null" schlug an, und die App warnte vor einem Problem,
# das es nicht gab.
#
# Also nicht "kleiner als null" fragen, sondern "nennenswert kleiner".
MASS_TOLERANZ = 0.05        # mm


def _glatt(wert):
    """Winzige Rundungsreste zu echter Null machen.

    Sonst steht auf dem Schirm "-0.0 mm", und das sieht nach einem
    Fehler aus, obwohl es genau aufgeht.
    """
    return 0.0 if abs(float(wert)) < MASS_TOLERANZ else float(wert)


# Der Name der Saege-Seite steht an einer Stelle. Er kam frueher an sieben
# Stellen als Text vor - einmal sogar mit anderem Emoji-Schreibweg.
TAB_SAEGE = "\U0001FA9A Smarte S\u00e4ge"


def _an_saege(laenge):
    """Zur Smarten Saege wechseln und die Saegelaenge mitnehmen.

    Die Bereichsleiste oben ist ein st.pills mit dem Schluessel "nav_pills".
    Ein Widget mit Schluessel merkt sich seinen Wert SELBST; "default" gilt
    nur beim allerersten Durchlauf. Wer also nur active_tab umsetzt, wird
    beim naechsten Durchlauf von den Pills wieder ueberstimmt: der Knopf tat
    scheinbar nichts, und das Mass kam nie an der Saege an.

    Die Pills hier direkt umzustellen geht nicht - Streamlit verbietet das,
    sobald das Widget im laufenden Durchlauf schon gezeichnet wurde
    ("cannot be modified after the widget ... is instantiated"), und die
    Leiste steht ganz oben. Darum nur ein Zettel: main() liest ihn beim
    naechsten Durchlauf, bevor die Leiste gebaut wird.
    """
    st.session_state.springe_zu = TAB_SAEGE
    st.session_state.transfer_cut_length = float(laenge)
    st.rerun()


def _anreiss_tabelle(daten, key, hoehe=260):
    """Anreisstabelle zeigen - im Scroll-Fenster oder ganz zum Ausdrucken.

    st.dataframe baut nur die Zeilen auf, die gerade sichtbar sind. Was man
    wegscrollt, steht gar nicht auf der Seite - der Browser kann es beim
    Drucken also nicht mitnehmen. Bei 36 Stationen fehlt dann der groesste
    Teil, ohne dass es auffaellt. st.table schreibt alle Zeilen fest ins
    Blatt, dafuer wird es auf dem Handy lang. Darum der Haken statt einer
    festen Entscheidung.
    """
    ganz = st.checkbox(
        "🖨️ Zum Ausdrucken (ganze Tabelle)", key=key,
        help="Zeigt alle Stationen untereinander statt im Scroll-Fenster. "
             "Nur so kommt die vollstaendige Tabelle mit, wenn du die Seite "
             "ueber den Browser druckst oder als PDF sicherst.")
    if not ganz:
        st.dataframe(daten, hide_index=True, width="stretch", height=hoehe)
        return
    d = daten.copy()
    for sp in d.columns:
        # Als Text, nicht gerundet: st.table zeigt Kommazahlen sonst mit vier
        # Stellen an - "267.7000 mm" liest am Massband niemand ab. Ganze
        # Zahlen (Stationsnummer) bleiben, wie sie sind.
        if pd.api.types.is_float_dtype(d[sp]):
            d[sp] = d[sp].map(lambda v: "" if pd.isna(v) else zahl(v, 1))
    d.index = [""] * len(d)          # st.table kennt kein hide_index
    st.table(d)
    st.caption("Alle %d Stationen stehen auf dem Blatt. Drucken: Teilen "
               "→ Drucken bzw. „Als PDF sichern“." % len(d))


def _versprung_ansicht(key, seite, hoehe, lauf, rohrweg=None, winkel=None):
    """Unter dem Ergebnis: derselbe Versprung flach **oder** im Raum.

    Flach ist die Vorgabe - das ist die Skizze, die man aufs Blatt
    macht und am Rohr nachmisst. Im Raum sieht man, wohin es zusaetzlich
    seitlich geht; das ist zum Begreifen gut, zum Abmessen nicht.

    Vorher hatte jedes Werkzeug nur eine der beiden Ansichten, und
    welche, war Zufall: das Passstueck nur flach, die verdrehte Etage
    nur im Raum.
    """
    wahl = st.radio("Ansicht", ["\U0001F4D0 2D-Skizze", "\U0001F9CA 3D im Raum"],
                    horizontal=True, key=key, label_visibility="collapsed")
    if wahl.endswith("3D im Raum"):
        fig = (Visualizer.plot_rolling_offset_interactive(seite, hoehe, lauf)
               if PLOTLY_AVAILABLE else None)
        if fig is not None:
            st.plotly_chart(fig, width="stretch")
            st.caption("Mit dem Finger drehen. Massstabstreu \u2013 was l\u00e4nger "
                       "ist, ist auch l\u00e4nger gezeichnet.")
            return
        st.caption("3D ist hier nicht verf\u00fcgbar \u2013 daf\u00fcr die flache Skizze.")
    st.pyplot(Visualizer.plot_2d_offset(
        lauf, math.hypot(float(seite), float(hoehe)),
        rohrweg=rohrweg, winkel=winkel), width="stretch")
