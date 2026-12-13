# -*- coding: utf-8 -*-
"""Auf dem Blatt darf sich keine Beschriftung ueberschreiben.

Die Legende verspricht woertlich: "Beschriftungen weichen einander aus - es
ueberschneidet sich nichts." Bisher stand das nur da. Dieser Test misst es,
und zwar nicht an der Schaetzung, mit der die Zeichnung selbst plant
(`_txt_rect`), sondern an dem, was matplotlib wirklich aufs Blatt bringt -
die Schaetzung lag schon um 40 Prozent daneben.

Die Szenen sind die, bei denen es frueher eng wurde: viele kurze Teile
dicht hintereinander, mehrere Versprunge nebeneinander, und ein sehr langes
Rohr neben sehr kurzen (dann steht alles Kurze auf einem Fleck).
"""
import io
import itertools
import json
import unittest
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_agg import FigureCanvasAgg

import pandas as pd

from modules.calculations import PipeCalculator
from modules.utils import Visualizer

WURZEL = Path(__file__).resolve().parent.parent
DATA = WURZEL / "data" / "pipe_dimensions.json"


def _z(teil, mass=None, **k):
    d = {"Bauteil": teil, "Mass (mm)": mass, "Einheit": "mm"}
    d.update(k)
    return d


SZENEN = {
    "kurze Teile dicht hintereinander": [
        _z("Rohr", 300), _z("Bogen 90"), _z("Rohr", 250), _z("Bogen 90"),
        _z("Rohr", 300), _z("Vorschweissflansch"), _z("Armatur mit Flanschen"),
        _z("Vorschweissflansch"), _z("Rohr", 280), _z("Bogen 90"),
        _z("Rohr", 260)],
    "lange Kette mit vielen Formteilen": [
        _z("Rohr", 1200), _z("Bogen 90"), _z("Rohr", 900), _z("Reduzierung"),
        _z("Rohr", 800), _z("T-Stueck"), _z("Rohr", 700), _z("Bogen 90"),
        _z("Rohr", 600), _z("Montagestoss"), _z("Rohr", 500), _z("Klappe"),
        _z("Rohr", 450), _z("Blindflansch")],
    "drei Versprunge kurz hintereinander": [
        _z("Rohr", 600), _z("Versprung", 400, Richtung="Hoch"),
        _z("Rohr", 500), _z("Versprung", 350, Richtung="Runter"),
        _z("Rohr", 450), _z("Versprung", 300, Richtung="S"), _z("Rohr", 400)],
    "sehr langes Rohr neben sehr kurzen": [
        _z("Rohr", 24000), _z("Bogen 90"), _z("Rohr", 180), _z("Bogen 90"),
        _z("Rohr", 200), _z("Bogen 90"), _z("Rohr", 15000)],
}


class TestNichtsUeberschreibtSich(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with io.open(DATA, encoding="utf-8") as f:
            cls.calc = PipeCalculator(pd.DataFrame(json.load(f)))

    @staticmethod
    def _ueberlappende_paare(fig):
        """Gerenderte Textkaesten paarweise vergleichen."""
        FigureCanvasAgg(fig).draw()
        r = fig.canvas.get_renderer()
        kaesten = [(t.get_text(), t.get_window_extent(renderer=r))
                   for t in fig.axes[0].texts if t.get_text().strip()]
        return [(a, b) for (a, ba), (b, bb)
                in itertools.combinations(kaesten, 2) if ba.overlaps(bb)]

    def test_keine_ueberschneidung_in_jeder_ansicht(self):
        for name, kette in SZENEN.items():
            sp = self.calc.build_spool(kette, 300, "PN16", dir_start="O")
            for modus in ("Aufmass & Saegen", "Schweissen", "Montage", "Alles"):
                with self.subTest(szene=name, ansicht=modus):
                    fig = Visualizer.plot_spool(sp, naht_nr=True, ballons=True,
                                                modus=modus)
                    try:
                        treffer = self._ueberlappende_paare(fig)
                    finally:
                        plt.close(fig)
                    self.assertEqual(
                        treffer, [],
                        "In '%s' (%s) ueberschreiben sich Beschriftungen: %s"
                        % (name, modus, treffer))

    def test_auch_ohne_masse_bleibt_es_sauber(self):
        """Masse aus heisst: weniger Text, aber die Figuren bleiben."""
        for name, kette in SZENEN.items():
            sp = self.calc.build_spool(kette, 300, "PN16", dir_start="O")
            with self.subTest(szene=name):
                fig = Visualizer.plot_spool(sp, naht_nr=True, masse=False)
                try:
                    treffer = self._ueberlappende_paare(fig)
                finally:
                    plt.close(fig)
                self.assertEqual(treffer, [], "'%s' ohne Masse: %s"
                                 % (name, treffer))


if __name__ == "__main__":
    unittest.main()
