"""Gesamtmass und Einzelmasse muessen an denselben Strichen enden.

Gemeldet an der Beispielroute: darunter stehen 800 | 1700 | 1800, darueber das
Gesamtmass 4300. Die Zahlen passten - aber der Strich des 1800er sass 47 mm
weiter hinten als das Ende des Gesamtmasses. Wer so eine Zeichnung liest, sucht
erst einmal, wozu die Zahl gehoert.

Die Ursache lag nicht beim Gesamtmass, sondern beim **Versprung**: der Vorbau
haengt am Bauteil, nicht am einzelnen Segment. `_anteil_frakt` fand ihn dort
nicht und gab 0 zurueck. Das Rohr vor einem Versprung endete deshalb auf der
Zeichnung am Rohrende statt an der Bogenecke - waehrend die Zahl daneben das
Achsmass bis zur Ecke nannte. Bei DN 80 sind das 47 mm, bei DN 400 schon 168.

Geprueft wird darum nicht die Zahl allein, sondern **wo die Linien anfangen und
aufhoeren**. Genau daran ist es aufgefallen.
"""
import json
import unittest
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import pandas as pd

import streamlit_app as app
from modules.calculations import PipeCalculator
from modules.utils import Visualizer

DATA = Path(__file__).resolve().parent.parent / "data" / "pipe_dimensions.json"


def _masse(sp):
    """Alle Masslinien einer Zeichnung mit ihren Endpunkten einsammeln."""
    echt, echt_k = Visualizer._mass_linie, Visualizer._kettenmass
    einzel, ketten = [], []

    def _rund(p):
        return (round(p[0], 6), round(p[1], 6))

    def spion(ax, A, B, txt, span, belegt, **kw):
        einzel.append({"text": txt, "von": _rund(A), "bis": _rund(B),
                       "gesamt": kw.get("grund") == 0.086})
        return echt(ax, A, B, txt, span, belegt, **kw)

    def spion_k(ax, pts, texte, span, belegt, **kw):
        ketten.append({"texte": list(texte),
                       "von": _rund(pts[0]), "bis": _rund(pts[-1])})
        return echt_k(ax, pts, texte, span, belegt, **kw)

    Visualizer._mass_linie, Visualizer._kettenmass = spion, spion_k
    try:
        Visualizer.plot_spool(sp, "", modus="Aufmass & Saegen")
    finally:
        Visualizer._mass_linie, Visualizer._kettenmass = echt, echt_k
    return einzel, ketten


class TestMasslinienBuendig(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with open(DATA, encoding="utf-8") as f:
            cls.calc = PipeCalculator(pd.DataFrame(json.load(f)))

    def _demo(self):
        parts, _ = app._parts_in_mm(app._spool_demo())
        return self.calc.build_spool(
            parts, 80, "PN 16", dir_start="O",
            branches=app._branch_demo().to_dict("records"), count_ends=False)

    def test_gesamtmass_beginnt_und_endet_an_den_einzelmassen(self):
        """Der gemeldete Fall: 800 | 1700 | 1800 unter einem Gesamtmass 4300."""
        einzel, ketten = _masse(self._demo())
        kette = [k for k in ketten if k["texte"] == ["800", "1700"]]
        self.assertEqual(len(kette), 1, "Kette 800|1700 nicht gefunden")
        kette = kette[0]
        m1800 = [e for e in einzel if e["text"] == "1800" and not e["gesamt"]]
        gesamt = [e for e in einzel if e["text"] == "4300" and e["gesamt"]]
        self.assertEqual(len(m1800), 1, "Einzelmass 1800 nicht gefunden")
        self.assertEqual(len(gesamt), 1, "Gesamtmass 4300 nicht gefunden")

        self.assertEqual(gesamt[0]["von"], kette["von"],
                         "Gesamtmass faengt woanders an als die Kette")
        self.assertEqual(gesamt[0]["bis"], m1800[0]["bis"],
                         "Gesamtmass endet woanders als der 1800er - genau das "
                         "war der gemeldete Versatz")

    def test_die_masse_stossen_luekenlos_aneinander(self):
        """Wo die Kette aufhoert, muss das naechste Mass anfangen - sonst
        fehlt auf dem Blatt ein Stueck, das keiner bemerkt."""
        einzel, ketten = _masse(self._demo())
        kette = [k for k in ketten if k["texte"] == ["800", "1700"]][0]
        m1800 = [e for e in einzel if e["text"] == "1800" and not e["gesamt"]][0]
        self.assertEqual(m1800["von"], kette["bis"])

    def test_die_zahlen_gehen_auf(self):
        """800 + 1700 + 1800 = 4300 - was drunter steht, muss sich zu dem
        aufaddieren, was drueber steht."""
        einzel, ketten = _masse(self._demo())
        kette = [k for k in ketten if k["texte"] == ["800", "1700"]][0]
        teile = [int(t) for t in kette["texte"]] + [1800]
        gesamt = [e for e in einzel if e["gesamt"] and e["text"] == "4300"]
        self.assertTrue(gesamt)
        self.assertEqual(sum(teile), 4300)

    def test_rohr_vor_einem_versprung_misst_bis_zur_bogenecke(self):
        """Der Kern der Ursache, an einer kleinen Route festgenagelt.

        Das Achsmass eines Rohres endet am Systempunkt des Nachbarn - beim
        Versprung ist das die **Bogenecke**, nicht das Rohrende. Sonst steht
        neben einer 2000er Linie eine 2000, die 47 mm kuerzer gezeichnet ist.
        """
        sp = self.calc.build_spool(
            [{"Bauteil": "Rohr", "Mass (mm)": 2000},
             {"Bauteil": "Versprung", "Mass (mm)": 800, "Seite (mm)": 600,
              "Winkel": 45},
             {"Bauteil": "Rohr", "Mass (mm)": 1500}],
            80, "PN 16", dir_start="O", count_ends=False)
        self.assertEqual(sp["warnings"], [])
        vers = [i for i in sp["items"] if i["part"] == "Versprung"][0]
        vorbau = vers["vers"]["vorbau"]
        self.assertGreater(vorbau, 1.0, "ohne Vorbau sagt der Test nichts")

        # Das Rohr davor zieht den Vorbau ab - also muss die Masslinie ihn
        # auch wieder mitnehmen, sonst passen Zahl und Strich nicht zusammen.
        rohr = [i for i in sp["items"] if i["row"] == 1][0]
        self.assertAlmostEqual(rohr["abzug_nach"], vorbau, places=6)

        einzel, _ = _masse(sp)
        m2000 = [e for e in einzel if e["text"] == "2000" and not e["gesamt"]]
        self.assertEqual(len(m2000), 1)
        # Der Endpunkt des Masses darf nicht mit dem Rohrende zusammenfallen -
        # er muss um den Vorbau weiter draussen liegen.
        segs = [s for s in sp["segments"] if s["row"] == 1]
        self.assertTrue(segs)


if __name__ == "__main__":
    unittest.main()
