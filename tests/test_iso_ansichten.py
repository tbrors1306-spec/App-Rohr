# -*- coding: utf-8 -*-
"""Was in welcher Ansicht auf dem Blatt steht.

Von der Baustelle: "kann ich Schweissnr und Masse auch gleichzeitig
anzeigen lassen?" Konnte man nicht - die Masse hingen am Modus
(`z_mass = masse and z_nummer`), waren in "Schweissen" also zwangsweise
weg. Wer beides wollte, musste "Alles" nehmen, samt Montageballons.

Der Vorrichter braucht aber genau beides: er richtet die Naht und
braucht ihr Mass. Diese Kopplung war durch **keinen einzigen Test**
abgesichert - darum diese Datei.
"""
import io
import json
import unittest
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import pandas as pd

import streamlit_app as app
from modules.calculations import PipeCalculator, NAHT_KENNUNG
from modules.utils import Visualizer

WURZEL = Path(__file__).resolve().parent.parent
DATA = WURZEL / "data" / "pipe_dimensions.json"


def _texte(fig):
    return [t.get_text() for ax in fig.axes for t in ax.texts]


class TestAnsichten(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with io.open(DATA, encoding="utf-8") as f:
            calc = PipeCalculator(pd.DataFrame(json.load(f)))
        parts, _ = app._parts_in_mm(app._spool_demo())
        cls.sp = calc.build_spool(
            parts, 300, "PN16", dir_start="O",
            branches=app._branch_demo().to_dict("records"))

    def _bild(self, modus, masse=True, ballons=True):
        return _texte(Visualizer.plot_spool(
            self.sp, "", naht_nr=True, ballons=ballons, modus=modus,
            masse=masse))

    def test_schweissen_zeigt_nahtnummern_und_masse(self):
        """Der Fall, nach dem gefragt wurde."""
        t = self._bild("Schweissen")
        self.assertTrue(any(x.startswith(NAHT_KENNUNG) for x in t),
                        "keine Nahtnummern in der Schweiss-Ansicht")
        self.assertIn("1800", t, "keine Masse in der Schweiss-Ansicht")

    def test_masse_stehen_in_jeder_ansicht(self):
        for modus in Visualizer.MODI:
            with self.subTest(modus=modus):
                self.assertIn("1800", self._bild(modus),
                              "Ansicht '%s' verschluckt die Masse" % modus)

    def test_der_schalter_nimmt_sie_in_jeder_ansicht_raus(self):
        """'Masse ausblenden' ist der einzige Schalter dafuer - er muss
        dann aber auch ueberall greifen."""
        for modus in Visualizer.MODI:
            with self.subTest(modus=modus):
                self.assertNotIn("1800", self._bild(modus, masse=False))

    def test_nahtnummern_nur_wo_sie_hingehoeren(self):
        self.assertFalse(any(x.startswith(NAHT_KENNUNG)
                             for x in self._bild("Aufmass & Saegen")),
                         "Nahtnummern gehoeren nicht auf den Saegezettel")
        self.assertTrue(any(x.startswith(NAHT_KENNUNG) for x in self._bild("Alles")))

    def test_ohne_masse_bleiben_die_bauteilnummern_stehen(self):
        """Sonst steht auf dem Blatt nichts mehr, woran man ein Teil
        festmachen kann."""
        self.assertIn("13", self._bild("Aufmass & Saegen", masse=False))


class TestVersprungOhneMasse(unittest.TestCase):
    """Die Schraffur zeigt, wohin der Versprung springt - und bleibt.

    Von der Baustelle: "ich will auch wenn ich Masse ausblende, dass der
    Versprung trotzdem schraffiert bleibt, damit man sieht wo er hin
    springt." Vorher hing die ganze Figur am Mass-Schalter: ohne Masse
    war ein Versprung auf dem Blatt nur ein Knick wie jeder andere, und
    man sah nicht mehr, dass das Rohr zur Seite UND nach oben geht.
    """

    @classmethod
    def setUpClass(cls):
        with io.open(DATA, encoding="utf-8") as f:
            calc = PipeCalculator(pd.DataFrame(json.load(f)))
        teile = [{"Bauteil": "Rohr", "Mass (mm)": 2500, "Einheit": "mm"},
                 {"Bauteil": "Versprung", "Mass (mm)": 800, "Seite (mm)": 600,
                  "Winkel": 45, "Richtung": "Hoch", "Einheit": "mm"},
                 {"Bauteil": "Rohr", "Mass (mm)": 2000, "Einheit": "mm"}]
        cls.sp = calc.build_spool(teile, 300, "PN16", dir_start="O")

    def _bild(self, masse):
        return Visualizer.plot_spool(self.sp, "", modus="Aufmass & Saegen",
                                     masse=masse)

    @staticmethod
    def _schraffur(fig):
        return sum(1 for l in fig.axes[0].lines if l.get_color() == "#7c8da3")

    def test_schraffur_bleibt_ohne_masse(self):
        self.assertGreater(self._schraffur(self._bild(False)), 0,
                           "ohne Masse ist der Versprung nur noch ein Knick")

    def test_beide_flaechen_bleiben(self):
        """Nicht nur das senkrechte Dreieck - auch das liegende Rechteck.
        Erst beide zusammen zeigen, dass es zur Seite UND nach oben geht."""
        import math as _m
        winkel = set()
        for l in self._bild(False).axes[0].lines:
            if l.get_color() != "#7c8da3":
                continue
            x, y = l.get_xdata(), l.get_ydata()
            if len(x) == 2:
                winkel.add(round(_m.degrees(
                    _m.atan2(y[1] - y[0], x[1] - x[0])) % 180.0, 1))
        self.assertGreaterEqual(len(winkel), 2,
                                "nur eine Schraffurrichtung - eine der "
                                "beiden Flaechen fehlt")

    def test_die_zahlen_sind_trotzdem_weg(self):
        """Sonst waere der Schalter wirkungslos."""
        txt = _texte(self._bild(False))
        self.assertFalse([t for t in txt if "Rohrweg" in t])
        self.assertNotIn("800", txt)

    def test_mit_masse_stehen_sie_wieder_da(self):
        txt = _texte(self._bild(True))
        self.assertTrue([t for t in txt if "Rohrweg" in t])


if __name__ == "__main__":
    unittest.main()
