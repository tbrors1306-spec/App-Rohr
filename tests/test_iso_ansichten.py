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
from modules.calculations import PipeCalculator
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
        self.assertTrue(any(x.startswith("GW") for x in t),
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
        self.assertFalse(any(x.startswith("GW")
                             for x in self._bild("Aufmass & Saegen")),
                         "Nahtnummern gehoeren nicht auf den Saegezettel")
        self.assertTrue(any(x.startswith("GW") for x in self._bild("Alles")))

    def test_ohne_masse_bleiben_die_bauteilnummern_stehen(self):
        """Sonst steht auf dem Blatt nichts mehr, woran man ein Teil
        festmachen kann."""
        self.assertIn("13", self._bild("Aufmass & Saegen", masse=False))


if __name__ == "__main__":
    unittest.main()
