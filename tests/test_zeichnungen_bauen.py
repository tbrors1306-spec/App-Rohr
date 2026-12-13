# -*- coding: utf-8 -*-
"""Bauen die Zeichnungen ueberhaupt?

Anlass: die 3D-Ansicht beim Passstueck ist beim Antippen mit
`dict() got multiple values for keyword argument 'title'`
abgestuerzt - waehrend 184 Tests gruen waren. Kein einziger Test hat
jemals eine Zeichnung **gebaut**; geprueft wurde nur, was gerechnet
wird.

Diese Tests rechnen nichts nach. Sie rufen jede Zeichenfunktion einmal
auf und schauen, ob etwas herauskommt. Das faengt genau die Sorte
Fehler, die man sonst erst auf der Baustelle sieht: falscher
Parametername, vertauschte Argumente, Tippfehler im Aufruf.
"""
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.figure
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.utils import Visualizer, PLOTLY_AVAILABLE   # noqa: E402


# Laenge, Versatz, Rohrweg, Winkel - vom steilen bis zum flachen Fall,
# dazu die Grenzfaelle: ohne Laenge (senkrecht) und ohne Versatz (gerade).
VERSPRUENGE = [
    (500.0, 500.0, 707.1, 45.0),
    (1386.0, 800.0, 1600.0, 30.0),
    (800.0, 800.0, 1131.0, 45.0),
    (4022.0, 800.0, 4101.0, 11.25),
    (0.0, 600.0, 600.0, 90.0),
    (900.0, 0.0, 900.0, None),
]


@pytest.mark.parametrize("lauf,versatz,rohrweg,winkel", VERSPRUENGE)
def test_flache_skizze_entsteht(lauf, versatz, rohrweg, winkel):
    fig = Visualizer.plot_2d_offset(lauf, versatz, rohrweg=rohrweg,
                                    winkel=winkel)
    assert isinstance(fig, matplotlib.figure.Figure)
    assert fig.axes, "Skizze ohne Zeichenflaeche"


@pytest.mark.parametrize("lauf,versatz,rohrweg,winkel", VERSPRUENGE)
def test_masslinien_liegen_im_bild(lauf, versatz, rohrweg, winkel):
    """Die Masslinien liegen weiter aussen als das Rohr.

    Genau daran ist es schon einmal gescheitert: beim flachen
    Versprung stand "Laenge 1386 mm" ohne Pfeil da, weil der Pfeil
    ausserhalb des Bildrands lag und abgeschnitten wurde.
    """
    ax = Visualizer.plot_2d_offset(lauf, versatz, rohrweg=rohrweg,
                                   winkel=winkel).axes[0]
    (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
    for t in ax.texts:
        x, y = t.get_position()
        assert x0 <= x <= x1 and y0 <= y <= y1, (
            "Beschriftung %r liegt ausserhalb des Bildes" % t.get_text())


def test_flache_skizze_nennt_die_zahlen():
    txt = " ".join(t.get_text() for t in
                   Visualizer.plot_2d_offset(800.0, 800.0, rohrweg=1131.0,
                                             winkel=45.0).axes[0].texts)
    for erwartet in ("Länge 800", "Versatz 800", "Rohrweg 1131", "45"):
        assert erwartet in txt, "%r fehlt in der Skizze (da steht: %s)" % (
            erwartet, txt)


@pytest.mark.skipif(not PLOTLY_AVAILABLE, reason="Plotly nicht installiert")
@pytest.mark.parametrize("seite,hoehe,lauf", [
    (300.0, 400.0, 500.0),
    (600.0, 400.0, 1500.0),
    (0.0, 500.0, 900.0),        # reiner Hoehenversatz
    (500.0, 0.0, 900.0),        # reiner Seitenversatz
])
def test_raumansicht_entsteht(seite, hoehe, lauf):
    fig = Visualizer.plot_rolling_offset_interactive(seite, hoehe, lauf)
    assert fig is not None and len(fig.data) >= 2


@pytest.mark.skipif(not PLOTLY_AVAILABLE, reason="Plotly nicht installiert")
def test_raumansicht_ist_massstabstreu():
    """Vorher stand hier aspectmode='cube' und auf allen drei Achsen
    derselbe Bereich - Seite 300, Laenge 500 und Hoehe 400 wurden gleich
    lang gezeichnet. Ein Bild, das die Form falsch zeigt, ist
    schlimmer als gar keins."""
    fig = Visualizer.plot_rolling_offset_interactive(300.0, 400.0, 500.0)
    assert fig.layout.scene.aspectmode == "data"


@pytest.mark.skipif(not PLOTLY_AVAILABLE, reason="Plotly nicht installiert")
def test_raumansicht_zeigt_den_richtigen_rohrweg():
    """Die Diagonale muss mit der Kennzahl ueber der Zeichnung
    uebereinstimmen. Stand dort die volle Achsstrecke statt des
    Bogenlaufs, zeigte die Zeichnung 943 und die Kennzahl 707 - zwei
    Zahlen unter demselben Namen auf einer Seite."""
    seite, hoehe, lauf = 300.0, 400.0, 500.0
    soll = math.sqrt(seite ** 2 + hoehe ** 2 + lauf ** 2)
    txt = " ".join(
        " ".join(s.text or [])
        for s in Visualizer.plot_rolling_offset_interactive(seite, hoehe, lauf).data
        if getattr(s, "text", None))
    assert "Rohrweg %.0f" % soll in txt, "steht nicht drin: %s" % txt


def test_bogenschnitt_zeichnung_entsteht():
    fig = Visualizer.plot_bend_cut(610.0, 406.4, 90.0, 52.0,
                                   {"ab_ruecken": 539.3, "ab_mitte": 404.6,
                                    "ab_bauch": 269.8})
    assert isinstance(fig, matplotlib.figure.Figure)
