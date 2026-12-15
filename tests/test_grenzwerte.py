# -*- coding: utf-8 -*-
"""Kein Rechner darf Unsinn ausgeben, der aussieht wie ein Maß.

Der Anlass: Wer beim Bogen-Rechner 180 Grad eingab - ein U-Bogen, ein
ganz normales Formteil -, bekam als Vorbau

    2.482.348.381.685.696,0 mm

hingeschrieben, in derselben Schrift wie jedes richtige Maß, ohne ein
Wort dazu. Die Formel ist r * tan(Winkel/2), und bei 180 Grad ist das
tan(90 Grad). Mathematisch unendlich - im Rechner aber nur eine sehr
große Zahl, rund 1,6 * 10^16. Also kommt eine Zahl heraus, und die App
hat sie gezeigt.

Genau das ist die gefährliche Sorte: nicht der Absturz, sondern das
falsche Maß, das wie ein richtiges aussieht. Ein Absturz faellt auf.

Dieser Test fuettert jeden Rechner mit den Werten, bei denen Formeln
umkippen - null, negativ, genau an der Grenze - und verlangt eine von
zwei Antworten: entweder ein klares "geht nicht" oder eine Zahl, die man
am Rohr wiederfinden koennte. Dazwischen gibt es nichts.
"""
import io
import json
import math
import unittest
from pathlib import Path

import pandas as pd

from modules.calculations import HandbookCalculator, PipeCalculator

WURZEL = Path(__file__).resolve().parent.parent

# Was am Rohr noch vorstellbar ist. Die laengste Stange misst 18 m, die
# groesste Nennweite hier gut einen halben Meter. Ein Mass von ueber
# hundert Metern ist am Graben kein Mass mehr, sondern ein Rechenfehler.
OBERGRENZE_MM = 100_000.0


class Basis(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with io.open(WURZEL / "data" / "pipe_dimensions.json",
                     encoding="utf-8") as f:
            cls.calc = PipeCalculator(pd.DataFrame(json.load(f)))

    def pruefe(self, name, res):
        """Entweder abgelehnt - oder jede Zahl darin ist brauchbar."""
        if not isinstance(res, dict):
            return
        if "error" in res:
            self.assertTrue(str(res["error"]).strip(),
                            "%s: leere Fehlermeldung" % name)
            return
        if res.get("warnung"):
            # Die Rechnung sagt selbst, dass das Ergebnis nicht baubar ist.
            # Genau das ist erlaubt: die Zahl bleibt richtig, sie bekommt
            # ein Wort dazu. Was sie nicht darf, ist stumm bleiben.
            self.assertTrue(str(res["warnung"]).strip(),
                            "%s: leere Warnung" % name)
            return
        for k, v in res.items():
            if not isinstance(v, float):
                continue
            with self.subTest(feld=k):
                self.assertFalse(v != v, "%s: %s ist NaN" % (name, k))
                self.assertNotIn(v, (float("inf"), float("-inf")),
                                 "%s: %s ist unendlich" % (name, k))
                if k.endswith(("_deg", "angle", "winkel")) or "grad" in k:
                    continue
                self.assertLess(
                    abs(v), OBERGRENZE_MM,
                    "%s: %s = %.1f - das ist am Rohr kein Mass mehr, und es "
                    "steht da wie eins" % (name, k, v))


class TestBogen(Basis):

    def test_u_bogen_liefert_keine_fantasiezahl(self):
        """Der Fall, der den Test ausgeloest hat."""
        r = self.calc.calculate_bend_details(100, 180.0)
        self.assertIn("error", r)
        self.assertIn("180", r["error"])
        self.assertIn("Mittenmass", r["error"].replace("ß", "ss"))

    def test_winkel_null_wird_abgelehnt(self):
        self.assertIn("error", self.calc.calculate_bend_details(100, 0.0))

    def test_knapp_unter_180_geht_noch_durch(self):
        """Nicht uebertreiben: 179 Grad ist rechenbar und bleibt erlaubt.

        Die Zahl ist gross (gut 17 m bei DN 100), aber richtig - und die
        Oberflaeche warnt dort, statt sie zu verbieten.
        """
        r = self.calc.calculate_bend_details(100, 179.0)
        self.assertNotIn("error", r)
        self.assertGreater(r["vorbau"], 10_000.0)
        self.assertIn("warnung", r, "17 m Vorbau, und kein Wort dazu")

    def test_normale_winkel_unveraendert(self):
        """Die Grenze darf den Alltag nicht stoeren."""
        for w, soll in ((90.0, 152.0), (45.0, 152.0 * math.tan(math.pi / 8))):
            with self.subTest(winkel=w):
                r = self.calc.calculate_bend_details(100, w)
                self.assertAlmostEqual(r["vorbau"], soll, places=6)


class TestEtage2D(Basis):

    def test_versprung_null_oder_negativ_wird_abgelehnt(self):
        for off in (0.0, -500.0):
            with self.subTest(versprung=off):
                self.assertIn("error", self.calc.calculate_2d_offset(150, off, 45.0))

    def test_sehr_flacher_winkel_wird_angesagt(self):
        r = self.calc.calculate_2d_offset(150, 500.0, 0.5)
        self.assertNotIn("error", r)
        self.assertIn("warnung", r, "57 m Etage fuer 50 cm Versprung, "
                                    "und kein Wort dazu")

    def test_boegen_stossen_zusammen(self):
        """Kleiner Versprung, steiler Winkel: es bleibt kein Rohr uebrig."""
        r = self.calc.calculate_2d_offset(600, 50.0, 45.0)
        self.assertLessEqual(r["cut_length"], 0.0)
        self.assertIn("warnung", r)

    def test_normalfall_unveraendert(self):
        r = self.calc.calculate_2d_offset(150, 500.0, 45.0)
        self.assertNotIn("warnung", r)
        self.assertAlmostEqual(r["hypotenuse"], 500.0 * math.sqrt(2), places=6)


class TestAlleRechnerMitGrenzwerten(Basis):
    """Breit gestreut - der Test, der den naechsten Fall finden soll."""

    def test_reihum(self):
        c = self.calc
        faelle = [
            ("Bogen 0", lambda: c.calculate_bend_details(150, 0.0)),
            ("Bogen 180", lambda: c.calculate_bend_details(150, 180.0)),
            ("Bogen 179,9", lambda: c.calculate_bend_details(150, 179.9)),
            ("2D Versprung 0", lambda: c.calculate_2d_offset(150, 0.0, 45.0)),
            ("2D Winkel 0,1", lambda: c.calculate_2d_offset(150, 500.0, 0.1)),
            ("2D Winkel 90", lambda: c.calculate_2d_offset(150, 500.0, 90.0)),
            ("2D fest Lauf 0", lambda: c.calculate_2d_offset_fixed(150, 500.0, 0.0)),
            ("2D fest Lauf 1", lambda: c.calculate_2d_offset_fixed(150, 500.0, 1.0)),
            ("Vollversatz 0", lambda: c.calculate_full_offset_90(150, 0.0, 0.0)),
            ("Vollversatz Luft -50", lambda: c.calculate_full_offset_90(150, 500.0, -50.0)),
            ("Verdreht fest 0/0/0", lambda: c.calculate_rolling_offset_fixed(150, 0, 0, 0)),
            ("Verdreht fest Lauf 1", lambda: c.calculate_rolling_offset_fixed(150, 300, 300, 1)),
            ("Passstueck 0/0/0", lambda: c.calculate_spool_3d(0, 0, 0, 45)),
            ("Passstueck Bogen 1", lambda: c.calculate_spool_3d(500, 300, 400, 1)),
            ("Passstueck Bogen 89", lambda: c.calculate_spool_3d(500, 300, 400, 89)),
            ("Bogen schneiden 1 Grad", lambda: c.calculate_bend_cut(150, 1.0, 90.0)),
            ("Bogen schneiden 89,9", lambda: c.calculate_bend_cut(150, 89.9, 90.0)),
            ("Segment 2 Teile", lambda: c.calculate_segment_bend(150, 1000.0, 2, 90.0)),
            ("Segment Radius 0", lambda: c.calculate_segment_bend(150, 0.0, 4, 90.0)),
            ("Segment 179 Grad", lambda: c.calculate_segment_bend(150, 1000.0, 4, 179.0)),
            ("Knickstoss 0,1", lambda: c.calculate_miter_joint(150, 0.1)),
            ("Knickstoss 44,9", lambda: c.calculate_miter_joint(150, 44.9)),
            ("Stutzen gleich gross", lambda: c.calculate_branch_development(150, 150, 24)),
            ("Stutzen beta 89", lambda: c.calculate_branch_development(300, 150, 24, 89.0)),
            ("Verschneidung 2 Grad", lambda: c.calculate_equal_pipe_miter(150, 2.0, 24)),
            ("Verschneidung 178", lambda: c.calculate_equal_pipe_miter(150, 178.0, 24)),
            ("Verschneidung 178 Y", lambda: c.calculate_equal_pipe_miter(150, 178.0, 24, "Y symmetrisch")),
            ("Gewicht Wand 0", lambda: HandbookCalculator.calculate_weight(168.3, 0.0, 1000)),
            ("Gewicht Wand = Radius", lambda: HandbookCalculator.calculate_weight(168.3, 84.15, 1000)),
        ]
        for name, f in faelle:
            with self.subTest(fall=name):
                try:
                    res = f()
                except Exception as e:                      # noqa: BLE001
                    self.fail("%s: Absturz %s: %s" % (name, type(e).__name__, e))
                self.pruefe(name, res)


if __name__ == "__main__":
    unittest.main()
