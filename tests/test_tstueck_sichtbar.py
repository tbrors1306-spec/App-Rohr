# -*- coding: utf-8 -*-
"""Ein T-Stueck in der Kette muss man auf der Zeichnung SEHEN.

Vorher wurde ein T-Stueck ohne Abzweig-Zeile als glatte Linie gezeichnet:
kein Zeichen, kein Hinweis, nichts. Die Legende versprach ein rotes Quadrat,
das Blatt zeigte ein durchgehendes Rohr. So ging der Zettel zur Saege.

Der gefaehrliche Fall ist nicht "haesslich", sondern "sieht vollstaendig
aus": wer die Zeichnung prueft, hat keine Chance zu merken, dass der halbe
Abzweig fehlt. Darum pruefen die Tests beides - die Warnung im Rechner und
das Zeichen auf dem Blatt.
"""
import io
import json
import unittest
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import pandas as pd

from modules.calculations import PipeCalculator
from modules.utils import Visualizer

WURZEL = Path(__file__).resolve().parent.parent
DATA = WURZEL / "data" / "pipe_dimensions.json"


def _z(teil, mass=None):
    return {"Bauteil": teil, "Mass (mm)": mass, "Einheit": "mm"}


def _abzweig(nr, **k):
    d = {"An Bauteil": nr, "Art": "Fertig-T", "Richtung": "Runter",
         "DN": 80, "Abstand (mm)": None, "Rohrlaenge (mm)": 800.0,
         "Ende": "offenes Ende"}
    d.update(k)
    return d


class TStueckBasis(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with io.open(DATA, encoding="utf-8") as f:
            cls.calc = PipeCalculator(pd.DataFrame(json.load(f)))

    def _bau(self, kette, branches=None):
        return self.calc.build_spool(kette, 300, "PN16", dir_start="O",
                                     branches=branches)

    @staticmethod
    def _gestrichelt(fig):
        """Graue gestrichelte Linien in der Zeichnung zaehlen."""
        ax = fig.axes[0]
        n = 0
        for ln in ax.lines:
            if ln.get_linestyle() in ('-', 'None'):
                continue
            if str(ln.get_color()).lower() == '#94a3b8':
                n += 1
        return n

    @staticmethod
    def _fragezeichen(fig):
        return [t for t in fig.axes[0].texts if t.get_text() == "?"]

    @staticmethod
    def _quadrate(fig):
        return [ln for ln in fig.axes[0].lines
                if ln.get_marker() == 's'
                and str(ln.get_markeredgecolor()).lower() == '#b91c1c']


class TestWarnung(TStueckBasis):
    """Der Rechner sagt, dass etwas fehlt - nicht erst die Zeichnung."""

    def test_t_ohne_abzweig_zeile_warnt(self):
        sp = self._bau([_z("Rohr", 2000), _z("T-Stueck"), _z("Rohr", 1500)])
        treffer = [w for w in sp["warnings"] if "T-Stueck ohne Abzweig-Zeile" in w]
        self.assertEqual(len(treffer), 1,
                         "keine oder mehrfache Warnung: %r" % sp["warnings"])
        self.assertIn("Bauteil 2", treffer[0],
                      "Warnung nennt die falsche Bauteilnummer")

    def test_t_mit_abzweig_zeile_warnt_nicht(self):
        sp = self._bau([_z("Rohr", 2000), _z("T-Stueck"), _z("Rohr", 1500)],
                       branches=[_abzweig(2)])
        self.assertEqual(
            [w for w in sp["warnings"] if "ohne Abzweig-Zeile" in w], [],
            "warnt, obwohl der Abzweig vollstaendig eingetragen ist")

    def test_zwei_ts_eines_versorgt(self):
        """Nur das unversorgte T wird genannt, nicht beide."""
        kette = [_z("Rohr", 2000), _z("T-Stueck"), _z("Rohr", 1500),
                 _z("T-Stueck"), _z("Rohr", 1000)]
        sp = self._bau(kette, branches=[_abzweig(2)])
        treffer = [w for w in sp["warnings"] if "ohne Abzweig-Zeile" in w]
        self.assertEqual(len(treffer), 1, "erwartet genau eine Warnung")
        self.assertIn("Bauteil 4", treffer[0])

    def test_kette_ohne_t_warnt_nicht(self):
        sp = self._bau([_z("Rohr", 2000), _z("Bogen 90"), _z("Rohr", 1500)])
        self.assertEqual(
            [w for w in sp["warnings"] if "ohne Abzweig-Zeile" in w], [])


class TestZeichnung(TStueckBasis):
    """Und auf dem Blatt steht es auch."""

    def test_zeichen_steht_auf_dem_blatt(self):
        sp = self._bau([_z("Rohr", 2000), _z("T-Stueck"), _z("Rohr", 1500)])
        fig = Visualizer.plot_spool(sp)
        try:
            self.assertEqual(len(self._quadrate(fig)), 1,
                             "rotes Quadrat fehlt - genau das versprach die "
                             "Legende schon vorher")
            self.assertEqual(len(self._fragezeichen(fig)), 1,
                             "das '?' am offenen Abgang fehlt")
            self.assertGreaterEqual(self._gestrichelt(fig), 1,
                                    "der gestrichelte Stummel fehlt")
        finally:
            matplotlib.pyplot.close(fig)

    def test_versorgtes_t_bekommt_keinen_stummel(self):
        """Mit Abzweig-Zeile ist die Richtung bekannt - dann kein '?'."""
        sp = self._bau([_z("Rohr", 2000), _z("T-Stueck"), _z("Rohr", 1500)],
                       branches=[_abzweig(2)])
        fig = Visualizer.plot_spool(sp)
        try:
            self.assertEqual(self._fragezeichen(fig), [],
                             "fragt nach der Richtung, obwohl sie eingetragen ist")
            self.assertEqual(len(self._quadrate(fig)), 1,
                             "das Quadrat soll genau einmal stehen, nicht "
                             "doppelt aus Abzweig- und Bauteilschleife")
        finally:
            matplotlib.pyplot.close(fig)

    def test_rohr_ohne_t_bleibt_sauber(self):
        sp = self._bau([_z("Rohr", 2000), _z("Bogen 90"), _z("Rohr", 1500)])
        fig = Visualizer.plot_spool(sp)
        try:
            self.assertEqual(self._fragezeichen(fig), [])
            self.assertEqual(self._quadrate(fig), [])
        finally:
            matplotlib.pyplot.close(fig)

    def test_stummel_weicht_den_massen_aus(self):
        """Die Seite wird gesucht, nicht geraten.

        Der Stummel soll dort liegen, wo weniger steht. Geprueft wird das
        ueber die Flaeche, die er mit allem Gesetzten teilt: sie muss auf
        der gewaehlten Seite kleiner-gleich der anderen sein.
        """
        sp = self._bau([_z("Rohr", 2000), _z("T-Stueck"), _z("Rohr", 1500)])
        fig = Visualizer.plot_spool(sp)
        try:
            frage = self._fragezeichen(fig)[0]
            qx, qy = frage.get_position()
            quad = self._quadrate(fig)[0]
            mx, my = quad.get_xdata()[0], quad.get_ydata()[0]
            # Gespiegelte Lage auf der anderen Seite
            sx, sy = 2.0 * mx - qx, 2.0 * my - qy
            texte = [t for t in fig.axes[0].texts if t.get_text() != "?"]
            def naehe(px, py):
                return sum(1 for t in texte
                           if abs(t.get_position()[0] - px) < abs(qx - mx)
                           and abs(t.get_position()[1] - py) < abs(qy - my))
            self.assertLessEqual(naehe(qx, qy), naehe(sx, sy),
                                 "die gewaehlte Seite ist die vollere")
        finally:
            matplotlib.pyplot.close(fig)


if __name__ == "__main__":
    unittest.main()
