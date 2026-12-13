# -*- coding: utf-8 -*-
"""Knickstoß und Rohr-Verschneidung: die Schnittform muss stimmen.

Zwei Rohre, beide gegehrt, stumpf zusammengeschweißt — der Richtungswechsel
ohne Formteil. Dieselbe Zeichnung kann zwei ganz verschiedene Schnitte
meinen, und die App hat sie lange verwechselt:

* **stumpf gegeneinander** (Knickstoß, "Y symmetrisch"): der Schnitt liegt
  in der Winkelhalbierenden und ist wirklich EBEN — eine Gehrung über den
  ganzen Durchmesser.
* **aufgesetzt** (Lateral): der Schnitt ist ein SATTEL aus zwei
  Ebenenstücken mit einem Knick bei 90° Umfang. Der Hub ist nur ein
  Radius, nicht ein Durchmesser.

Vorher rechnete die App in beiden Fällen dieselbe glatte Kosinuslinie.
Bei DN 300 und 120° Achswinkel wies sie 561 mm Abtrag aus, wo 280,5 mm
richtig sind — wer danach angerissen hat, hat doppelt so viel
weggeschnitten.

Die Tests rechnen die Geometrie unabhängig nach (Schnitt zweier Zylinder)
und prüfen zusätzlich gegen die Stutzen-Abwicklung, die es in der App
schon lange gibt: bei 90° und gleichem Durchmesser muss dasselbe
herauskommen.
"""
import io
import json
import math
import unittest
from pathlib import Path

import pandas as pd

from modules.calculations import PipeCalculator

WURZEL = Path(__file__).resolve().parent.parent
DATA = WURZEL / "data" / "pipe_dimensions.json"


class Basis(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with io.open(DATA, encoding="utf-8") as f:
            cls.calc = PipeCalculator(pd.DataFrame(json.load(f)))

    def radius(self, dn):
        return float(self.calc.get_row(dn)["D_Aussen"]) / 2.0


class TestKnickstoss(Basis):
    """Das neue Werkzeug - zwei Rohre, eine Naht."""

    def test_knick_ist_doppelte_gehrung(self):
        """Der Faktor zwei ist die Stelle, an der man sich vertut."""
        r = self.calc.calculate_miter_joint(300, 2.0)
        self.assertAlmostEqual(r["gehrung"], 2.0)
        self.assertAlmostEqual(r["knick"], 4.0)

    def test_abtrag_ist_durchmesser_mal_tangens(self):
        for dn, g in ((100, 1.0), (300, 2.0), (600, 5.0)):
            with self.subTest(dn=dn, gehrung=g):
                r = self.calc.calculate_miter_joint(dn, g)
                soll = 2.0 * self.radius(dn) * math.tan(math.radians(g))
                self.assertAlmostEqual(r["abtrag"], soll, places=9)

    def test_ruecken_und_bauch_sind_die_haelfte(self):
        """Ab Achsmaß: Rücken so viel länger, Bauch so viel kürzer."""
        r = self.calc.calculate_miter_joint(300, 2.0)
        self.assertAlmostEqual(r["halb"] * 2.0, r["abtrag"], places=9)

    def test_versatz_auf_der_stange(self):
        """Die Zahl, nach der an der Trasse entschieden wird."""
        r = self.calc.calculate_miter_joint(300, 2.0, 12000.0)
        self.assertAlmostEqual(r["versatz"],
                               12000.0 * math.tan(math.radians(4.0)), places=6)
        self.assertAlmostEqual(r["versatz"], 839.1, places=1)

    def test_stoesse_fuer_einen_viertelkreis(self):
        self.assertEqual(self.calc.calculate_miter_joint(300, 2.0)["stoesse_90"],
                         23)       # 4 Grad je Stoss -> aufgerundet 23
        self.assertEqual(self.calc.calculate_miter_joint(300, 5.0)["stoesse_90"],
                         9)        # 10 Grad je Stoss

    def test_schablone_faengt_bei_null_an_und_endet_wieder_dort(self):
        """Rundum: Ferse 0, Zunge Maximum, zurück auf 0."""
        r = self.calc.calculate_miter_joint(300, 2.0, num_stations=24)
        h = r["dev_h"]
        self.assertAlmostEqual(h[0], 0.0, places=9)
        self.assertAlmostEqual(h[-1], 0.0, places=9)
        self.assertAlmostEqual(max(h), r["abtrag"], places=9)
        self.assertAlmostEqual(h[12], r["abtrag"], places=9)   # halber Umfang

    def test_umfangsmass_laeuft_einmal_herum(self):
        r = self.calc.calculate_miter_joint(300, 2.0, num_stations=24)
        self.assertAlmostEqual(r["dev_s"][-1], r["circ"], places=6)

    def test_unsinnige_gehrung_wird_abgelehnt(self):
        for g in (0.0, -2.0, 45.0, 90.0):
            with self.subTest(gehrung=g):
                self.assertIn("error", self.calc.calculate_miter_joint(300, g))

    def test_gegen_den_segmentbogen(self):
        """Ein Lobster-Back-Stoß IST ein Knickstoß - die Zahlen müssen passen.

        Bei einem Segmentbogen ist die Sägeblatt-Neigung je Schnittfläche
        halb so groß wie der Knick je Naht. Genau dieselbe Beziehung.
        """
        seg = self.calc.calculate_segment_bend(300, 1000.0, 4, 90.0)
        kn = self.calc.calculate_miter_joint(300, seg["miter_angle"])
        self.assertAlmostEqual(kn["knick"], seg["turn_per_weld"], places=9)


class TestVerschneidungEben(Basis):
    """Y symmetrisch = stumpf gegeneinander: ebene Gehrung."""

    def test_gehrung_passt_zum_abtrag(self):
        """Die angezeigte Zahl muss zur gelieferten Schablone gehören.

        Früher stand dort das Gegenstück: bei 176° Achswinkel wurde "88°"
        gemeldet, während die Schablone zu 2° gehörte.
        """
        for a in (30.0, 90.0, 120.0, 176.0):
            with self.subTest(achswinkel=a):
                v = self.calc.calculate_equal_pipe_miter(300, a, 24,
                                                         "Y symmetrisch")
                soll = 2.0 * self.radius(300) * math.tan(
                    math.radians(v["miter_angle"]))
                self.assertAlmostEqual(v["h_peak"], soll, places=9)
                self.assertAlmostEqual(v["miter_angle"], (180.0 - a) / 2.0,
                                       places=9)

    def test_deckt_sich_mit_dem_knickstoss_rechner(self):
        """Zwei Wege zum selben Schnitt müssen dasselbe liefern."""
        v = self.calc.calculate_equal_pipe_miter(300, 176.0, 24, "Y symmetrisch")
        k = self.calc.calculate_miter_joint(300, 2.0, num_stations=24)
        self.assertAlmostEqual(v["h_peak"], k["abtrag"], places=9)
        for i, (a, b) in enumerate(zip(v["dev_h"], k["dev_h"])):
            self.assertAlmostEqual(a, b, places=9, msg="Station %d" % i)


class TestVerschneidungSattel(Basis):
    """Abzweig / Lateral = aufgesetzt: Sattel aus zwei Ebenen."""

    @staticmethod
    def _hoehe_direkt(r, a_deg, phi):
        """Schnitt zweier Zylinder, unabhaengig von der App gerechnet.

        |P|^2 - (P.d)^2 = r^2 loest sich zu zwei Ebenen; es gilt je
        Umfangswinkel die weiter innen liegende.
        """
        a = math.radians(a_deg)
        cf = math.cos(phi)
        return max(r * cf / math.tan(a / 2.0), -r * cf * math.tan(a / 2.0))

    def test_sattel_stimmt_station_fuer_station(self):
        r = self.radius(300)
        for a in (45.0, 90.0, 120.0, 150.0):
            with self.subTest(achswinkel=a):
                v = self.calc.calculate_equal_pipe_miter(300, a, 36,
                                                         "Abzweig / Lateral")
                hoch = max(self._hoehe_direkt(r, a, 2 * math.pi * i / 3600)
                           for i in range(3601))
                for i, h in enumerate(v["dev_h"]):
                    soll = hoch - self._hoehe_direkt(r, a, 2 * math.pi * i / 36)
                    self.assertAlmostEqual(h, soll, places=9,
                                           msg="Station %d" % i)

    def test_der_knick_bei_90_grad_umfang_ist_da(self):
        """Eine glatte Kosinuslinie hat ihn nicht - genau das war der Fehler.

        Bei 90 Grad Umfang wechselt die Schnittkurve von der einen Ebene auf
        die andere. Die Steigung springt dort, und zwar um genau das
        Verhaeltnis der beiden Ebenen: tan(a/2)^2. Bei 120 Grad ist das 3.
        Eine einzelne Kosinuslinie haette an dieser Stelle gar keinen
        Sprung - daran laesst sich der Fehler von frueher festnageln.
        """
        a = 120.0
        v = self.calc.calculate_equal_pipe_miter(300, a, 36,
                                                 "Abzweig / Lateral")
        h = v["dev_h"]
        links = abs(h[9] - h[8])            # kurz vor 90 Grad Umfang
        rechts = abs(h[10] - h[9])          # kurz danach
        self.assertAlmostEqual(rechts / links,
                               math.tan(math.radians(a / 2.0)) ** 2,
                               places=2,
                               msg="die Kurve knickt bei 90 Grad nicht - "
                                   "dann ist es wieder die glatte Linie")

    def test_bei_90_grad_achswinkel_ist_die_kurve_glatt(self):
        """Gegenprobe: dort fallen beide Ebenen zusammen, kein Sprung."""
        v = self.calc.calculate_equal_pipe_miter(300, 90.0, 36,
                                                 "Abzweig / Lateral")
        h = v["dev_h"]
        self.assertAlmostEqual(abs(h[10] - h[9]) / abs(h[9] - h[8]), 1.0,
                               places=1)

    def test_bei_90_grad_wie_die_stutzen_abwicklung(self):
        """Stärkste Gegenprobe: dasselbe Teil, zwei Rechenwege.

        Ein rechtwinklig aufgesetztes Rohr gleichen Durchmessers ist genau
        der Fall, den der Stutzen-Rechner seit jeher abdeckt.
        """
        for dn in (100, 300, 600):
            with self.subTest(dn=dn):
                v = self.calc.calculate_equal_pipe_miter(dn, 90.0, 36,
                                                         "Abzweig / Lateral")
                s = self.calc.calculate_branch_development(dn, dn, 36)
                for i, (a, b) in enumerate(zip(v["dev_h"], s["dev_h"])):
                    self.assertAlmostEqual(a, b, places=9,
                                           msg="Station %d" % i)
                self.assertAlmostEqual(v["h_peak"], s["h_max"], places=9)

    def test_sattel_meldet_keine_gehrung(self):
        """Ein Sattel hat keinen Sägeblattwinkel - die App darf keinen nennen."""
        v = self.calc.calculate_equal_pipe_miter(300, 120.0, 24,
                                                 "Abzweig / Lateral")
        self.assertIsNone(v["miter_angle"])
        self.assertFalse(v["eben"])

    def test_hub_ist_nur_ein_radius_bei_90_grad(self):
        v = self.calc.calculate_equal_pipe_miter(300, 90.0, 24,
                                                 "Abzweig / Lateral")
        self.assertAlmostEqual(v["h_peak"], self.radius(300), places=9)


if __name__ == "__main__":
    unittest.main()
