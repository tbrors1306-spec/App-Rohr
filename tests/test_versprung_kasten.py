# -*- coding: utf-8 -*-
"""Versprung-Masse wandern in den Detailkasten, wenn kein Platz ist.

Von der Baustelle, mit Bild: "alle Masse sich auch mega im Weg". Zwei
Verspruenge dicht hintereinander bringen zehn Zahlen auf einen
Fingerbreit. Die Platzsuche der Masslinie gibt nie auf - findet sie
nichts Freies, zeichnet sie an der am wenigsten schlimmen Stelle, also
mitten in die Nachbarzahl. Eine Zahl war ganz verschwunden.

Zwei Dinge muessen stimmen, und das zweite ist das wichtigere:

  1. Bei Gedraenge wandern die Masse in den Kasten.
  2. Bei Platz bleiben sie an der Figur. Ein Kasten, der immer kommt,
     waere keine Loesung, sondern nur eine andere Zumutung - man muss
     dann bei jedem Mass zwischen Zeichnung und Kasten hin und her.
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
KASTEN_TITEL = "Versprünge"


def _z(teil, mass=None, seite=None, winkel=None, richtung=None):
    return {"Bauteil": teil, "Mass (mm)": mass, "Einheit": "mm",
            "Massart": None, "Seite (mm)": seite, "Winkel": winkel,
            "Richtung": richtung, "DN": None}


class TestVersprungKasten(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with io.open(DATA, encoding="utf-8") as f:
            cls.calc = PipeCalculator(pd.DataFrame(json.load(f)))

    def _texte(self, teile):
        sp = self.calc.build_spool(teile, 300, "PN16", dir_start="O")
        self.assertNotIn("error", sp, sp.get("error"))
        fig = Visualizer.plot_spool(sp, "", modus="Aufmass & Saegen",
                                    masse=True)
        return [t.get_text() for t in fig.axes[0].texts]

    # Zwei Verspruenge unmittelbar hintereinander, der zweite winzig -
    # genau der Fall vom Bild.
    ENG = [_z("Rohr", 12000),
           _z("Versprung", 2000, seite=1500, winkel=45, richtung="S"),
           _z("Versprung", 400, seite=400, winkel=53, richtung="Runter"),
           _z("Rohr", 1500)]
    # Ein einzelner Versprung mit Luft ringsum.
    WEIT = [_z("Rohr", 2500),
            _z("Versprung", 800, seite=600, winkel=45, richtung="Hoch"),
            _z("Rohr", 2000)]

    def test_bei_gedraenge_kommt_der_kasten(self):
        self.assertIn(KASTEN_TITEL, self._texte(self.ENG))

    def test_bei_platz_kommt_kein_kasten(self):
        """Sonst muesste man bei jedem Mass hin und her springen."""
        self.assertNotIn(KASTEN_TITEL, self._texte(self.WEIT))

    def test_bei_platz_stehen_die_masse_an_der_figur(self):
        txt = self._texte(self.WEIT)
        self.assertTrue([t for t in txt if t.startswith("Rohrweg")],
                        "Rohrweg fehlt an der Figur")
        self.assertTrue([t for t in txt if t.startswith("H")])

    def test_im_kasten_steht_der_rohrweg_der_nicht_passte(self):
        """Im Vorher-Bild war genau diese Zahl spurlos verschwunden."""
        zeilen = [t for t in self._texte(self.ENG) if "Versprung 53" in t]
        self.assertTrue(zeilen, "kein Eintrag fuer den engen Versprung")
        self.assertTrue(any("Rohrweg" in z for z in zeilen),
                        "Rohrweg fehlt auch im Kasten: %r" % zeilen)

    def test_was_in_den_kasten_wandert_steht_nicht_doppelt(self):
        """Sonst waere der Kasten nur zusaetzliche Zahlen im Gedraenge."""
        txt = self._texte(self.ENG)
        kasten = [t for t in txt if "Versprung 53" in t and "Rohrweg" in t]
        self.assertEqual(len(kasten), 1)
        # Die 426 (Laenge des engen Versprungs) steht im Kasten - und
        # darf nicht zusaetzlich frei auf dem Blatt herumliegen.
        frei = [t for t in txt if t.strip().endswith("426")
                and "Versprung" not in t]
        self.assertEqual(frei, [], "Mass steht doppelt: %r" % frei)

    def test_die_figur_behaelt_ihre_nummer(self):
        """Ohne Nummer wuesste man nicht, welcher Kasteneintrag wohin
        gehoert - dann waere die Auslagerung wertlos."""
        self.assertTrue([t for t in self._texte(self.ENG)
                         if t.startswith("3") and "Versprung" in t])


if __name__ == "__main__":
    unittest.main()
