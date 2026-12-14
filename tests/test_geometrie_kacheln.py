# -*- coding: utf-8 -*-
"""Die Geometrie-Seite ist ein Bildergitter - jede Kachel muss ankommen.

Vorher waren es neun Reiter. Wer einen Reiter umbenannte, sah sofort, dass
etwas nicht stimmte. Beim Gitter haengen drei Dinge lose zusammen:

  1. der Eintrag in GEO_FAELLE,
  2. das Strichbild in `modules/piktogramme`,
  3. der Rechner in `modules/geo/` und sein Eintrag in WERKZEUGE.

Faellt eins davon aus dem Tritt, sieht man auf dem Bildschirm eine Kachel,
die beim Antippen eine **leere Seite** zeigt - und zwar nur bei genau dem
einen Fall, den man gerade nicht ausprobiert. Darum werden die drei hier
gegeneinander geprueft, nicht einzeln.
"""
import inspect
import io
import json
import re
import unittest
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import pandas as pd

import streamlit_app as app
from modules.geo import WERKZEUGE
from modules.ui_helfer import MASS_TOLERANZ, _glatt
from modules.calculations import PipeCalculator
from modules.piktogramme import kachel_png

WURZEL = Path(__file__).resolve().parent.parent
QUELLE = io.open(WURZEL / "streamlit_app.py", encoding="utf-8").read()
DATA = WURZEL / "data" / "pipe_dimensions.json"


def _kacheln():
    return [(k, bild, name, unter)
            for _gruppe, liste in app.GEO_FAELLE
            for k, bild, name, unter in liste]


def _rechner_schluessel():
    """Frueher musste das aus dem Quelltext gefischt werden: die Rechner
    waren fuenfzehn "if fall == ..." in einer einzigen Funktion, und ein
    Test konnte nur nach dem Text suchen. Jetzt gibt es ein richtiges
    Verzeichnis - das laesst sich direkt fragen, und es kann nicht mehr
    daran scheitern, dass jemand die Schreibweise aendert."""
    return set(WERKZEUGE)


class TestKachelgitter(unittest.TestCase):

    def test_jede_kachel_fuehrt_zu_einem_rechner(self):
        """Sonst tippt man drauf und es kommt eine leere Seite."""
        ohne = sorted(k for k, *_ in _kacheln()
                      if k not in _rechner_schluessel())
        self.assertEqual(ohne, [],
                         "diese Kacheln haben keinen Rechner: %s" % ohne)

    def test_kein_rechner_ohne_kachel(self):
        """Ein Rechner ohne Kachel ist nicht mehr erreichbar - die
        Reiterleiste, ueber die man frueher hinkam, gibt es nicht mehr."""
        kachel_keys = {k for k, *_ in _kacheln()}
        verwaist = sorted(_rechner_schluessel() - kachel_keys)
        self.assertEqual(verwaist, [],
                         "diese Rechner erreicht niemand mehr: %s" % verwaist)

    def test_schluessel_kommen_nur_einmal_vor(self):
        keys = [k for k, *_ in _kacheln()]
        doppelt = sorted({k for k in keys if keys.count(k) > 1})
        self.assertEqual(doppelt, [], "doppelte Schluessel: %s" % doppelt)

    def test_jede_kachel_hat_beschriftung_und_untertitel(self):
        for k, _bild, name, unter in _kacheln():
            self.assertTrue(name.strip(), "%s: Beschriftung fehlt" % k)
            self.assertTrue(unter.strip(), "%s: Untertitel fehlt" % k)

    def test_jedes_bild_ist_ein_eigenes_bild(self):
        """`kachel_png` malt bei einem unbekannten Namen ein Fragezeichen.
        Ein vertippter Bildname faellt sonst nie auf - die Kachel sieht nur
        komisch aus, und das merkt man erst auf der Baustelle."""
        platzhalter = kachel_png("gibt-es-nicht")
        for k, bild, _name, _unter in _kacheln():
            png = kachel_png(bild)
            self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n",
                             "%s: kein PNG" % k)
            self.assertNotEqual(png, platzhalter,
                                "%s: Bild '%s' gibt es nicht, es kommt nur "
                                "ein Fragezeichen" % (k, bild))

    def test_jede_kachel_hat_eine_hilfe(self):
        """Jeder Rechner ruft `render_tool_help`. Dass der Schluessel
        existiert, prueft test_hilfe - hier geht es darum, dass ueberhaupt
        einer gerufen wird.

        Frueher wurde dafuer der Quelltext an den Stellen 'if fall == ...'
        zerschnitten. Das ging nur, solange alles in einer Funktion stand,
        und haette bei jeder Umformatierung reissen koennen. Jetzt wird die
        Funktion selbst gelesen - sauberer und genauer.
        """
        for k, *_ in _kacheln():
            quelle = inspect.getsource(WERKZEUGE[k])
            self.assertIn("render_tool_help(", quelle,
                          "%s: ruft keine Hilfe auf" % k)

    def test_jeder_rechner_ist_eine_eigene_funktion(self):
        """Kein Rechner darf heimlich wieder in einen anderen wandern.

        Der Sinn der Aufteilung ist, dass man seinen Fall in einer Datei
        findet, ohne an fremden Rechnern vorbeizuscrollen. Zwei Rechner in
        einer Funktion waeren der erste Schritt zurueck.
        """
        gesehen = {}
        for k in _kacheln():
            f = WERKZEUGE[k[0]]
            self.assertEqual(f.__name__, k[0],
                             "%s heisst in der Datei anders: %s"
                             % (k[0], f.__name__))
            voll = "%s.%s" % (f.__module__, f.__name__)
            self.assertNotIn(voll, gesehen,
                             "%s und %s sind dieselbe Funktion"
                             % (k[0], gesehen.get(voll)))
            gesehen[voll] = k[0]

    def test_die_hauptfunktion_rechnet_nicht_mehr_selbst(self):
        """render_geometry_tools verteilt nur noch - 813 Zeilen waren es."""
        quelle = inspect.getsource(app.render_geometry_tools)
        zeilen = len(quelle.splitlines())
        self.assertLess(zeilen, 40,
                        "die Verteilerfunktion waechst wieder zu: %d Zeilen"
                        % zeilen)
        self.assertNotIn('if fall == "', quelle,
                         "hier steht wieder ein Rechner statt eines "
                         "Eintrags in WERKZEUGE")


class TestNeueRechnungen(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with io.open(DATA, encoding="utf-8") as f:
            cls.calc = PipeCalculator(pd.DataFrame(json.load(f)))

    def test_festes_einbaumass_ist_die_umkehrung_der_etage(self):
        """Winkel aus Versatz und Laenge - und derselbe Winkel vorne rein
        muss wieder dieselbe Saegelaenge ergeben. Sonst rechnen die beiden
        Kacheln aneinander vorbei und man traut keiner von beiden."""
        hin = self.calc.calculate_2d_offset_fixed(300, 800.0, 800.0)
        self.assertAlmostEqual(hin["angle"], 45.0, places=9)
        zurueck = self.calc.calculate_2d_offset(300, 800.0, hin["angle"])
        self.assertAlmostEqual(hin["cut_length"], zurueck["cut_length"],
                               places=6)
        self.assertAlmostEqual(hin["hypotenuse"], zurueck["hypotenuse"],
                               places=6)

    def test_festes_einbaumass_nennt_den_lauf_fuer_den_standardwinkel(self):
        """Die Zahl, mit der man zum Planer geht: 'gib mir X mm Laenge,
        dann passt ein 45er aus dem Regal'."""
        r = self.calc.calculate_2d_offset_fixed(300, 800.0, 1200.0)
        self.assertLess(r["angle"], 45.0)
        self.assertEqual(r["std_angle"], 30.0)
        probe = self.calc.calculate_2d_offset_fixed(300, 800.0,
                                                    r["run_fuer_std"])
        self.assertAlmostEqual(probe["angle"], 30.0, places=6)

    def test_festes_einbaumass_warnt_wenn_die_boegen_stossen(self):
        r = self.calc.calculate_2d_offset_fixed(400, 100.0, 50.0)
        self.assertIn("warnung", r)
        self.assertLessEqual(r["cut_length"], 0.0)

    def test_vollversatz_braucht_zweimal_den_radius(self):
        """Bei 90 Grad ist tan(45) = 1, das Z-Mass ist also der Radius
        selbst. Unter 2 x Radius stossen die Boegen zusammen."""
        radius = float(self.calc.get_row(400)["Radius_BA3"])
        r = self.calc.calculate_full_offset_90(400, 2000.0)
        self.assertAlmostEqual(r["z_mass_single"], radius, places=9)
        self.assertAlmostEqual(r["minimum"], 2 * radius, places=9)
        self.assertAlmostEqual(r["cut_length"], 2000.0 - 2 * radius,
                               places=9)
        self.assertNotIn("warnung", r)

    def test_vollversatz_sagt_bescheid_statt_minus_zu_liefern(self):
        r = self.calc.calculate_full_offset_90(400, 1000.0)
        self.assertIn("warnung", r)
        self.assertIn("1220", r["warnung"])

    def test_verdrehte_etage_mit_festmass_passt_zum_passstueck(self):
        """Dieselbe Geometrie wie `calculate_spool_3d`, nur andersherum
        gerechnet. Verdrehung und wahrer Versatz muessen uebereinstimmen."""
        r = self.calc.calculate_rolling_offset_fixed(300, 600.0, 400.0,
                                                     1500.0)
        sp = PipeCalculator.calculate_spool_3d(1500.0, 400.0, 600.0,
                                               r["angle"])
        self.assertAlmostEqual(r["true_offset"], sp["true_offset"], places=6)
        self.assertAlmostEqual(r["roll_angle"], sp["roll_angle"], places=6)
        # Rohrweg Mitte-Mitte: beide Wege muessen dieselbe Zahl liefern.
        self.assertAlmostEqual(r["hypotenuse"], sp["travel"], places=6)

    def test_bogen_schneiden_trifft_die_zahlen_von_der_baustelle(self):
        """DN 400, 90er auf 52 Grad - die Werte, die im September am
        Rohr gebraucht wurden."""
        r = self.calc.calculate_bend_cut(400, 52.0)
        self.assertAlmostEqual(r["weg_winkel"], 38.0, places=9)
        self.assertAlmostEqual(r["ab_ruecken"], 539.3, places=1)
        self.assertAlmostEqual(r["ab_bauch"], 269.8, places=1)
        self.assertAlmostEqual(r["z_neu"], 297.5, places=1)

    def test_abtrag_und_rest_ergeben_den_ganzen_bogen(self):
        """Was weggeht plus was bleibt, muss der ganze 90er sein - an
        allen drei Linien. Faellt sonst keinem auf, bis einer zweimal
        misst."""
        r = self.calc.calculate_bend_cut(500, 37.0, 90.0)
        voll = self.calc.calculate_bend_details(500, 90.0)
        self.assertAlmostEqual(r["ab_ruecken"] + r["rest_ruecken"],
                               voll["bogen_aussen"], places=6)
        self.assertAlmostEqual(r["ab_mitte"] + r["rest_mitte"],
                               voll["bogen_mitte"], places=6)
        self.assertAlmostEqual(r["ab_bauch"] + r["rest_bauch"],
                               voll["bogen_innen"], places=6)

    def test_bogen_schneiden_weist_unsinn_zurueck(self):
        self.assertIn("error", self.calc.calculate_bend_cut(400, 90.0, 90.0))
        self.assertIn("error", self.calc.calculate_bend_cut(400, 120.0, 90.0))
        self.assertIn("error", self.calc.calculate_bend_cut(400, 0.0, 90.0))


if __name__ == "__main__":
    unittest.main()


class TestRundungsreste(unittest.TestCase):
    """Ein Hauch unter null ist nicht negativ.

    Anlass von der Baustelle: Passstueck mit Laenge 500, Seite 500,
    Hoehe 0 bei 45 Grad geht **genau** auf. Die App warnte trotzdem
    "Die zwei Boegen brauchen mehr Baulaenge, als dX hergibt" - und
    zeigte in derselben Zeile "-0.0 mm" an. Grund: tan(45 Grad) wird
    im Binaersystem nicht exakt 1, also kam 500,00000000000006 heraus
    und die Differenz war -0,00000000000006 mm.
    """

    @classmethod
    def setUpClass(cls):
        with io.open(DATA, encoding="utf-8") as f:
            cls.calc = PipeCalculator(pd.DataFrame(json.load(f)))

    def test_passstueck_das_genau_aufgeht_meldet_keinen_fehler(self):
        sp = self.calc.calculate_spool_3d(500, 500, 0, 45)
        self.assertLess(
            abs(sp["run_vs_dx"]), MASS_TOLERANZ,
            "sollte als 'geht auf' durchgehen, ist aber %r" % sp["run_vs_dx"])
        self.assertEqual(
            _glatt(sp["run_vs_dx"]), 0.0,
            "wird als %r angezeigt - '-0.0 mm' sieht nach Fehler aus"
            % _glatt(sp["run_vs_dx"]))

    def test_echter_platzmangel_wird_weiter_gemeldet(self):
        """Die Toleranz darf den echten Fall nicht verschlucken."""
        sp = self.calc.calculate_spool_3d(300, 500, 0, 45)
        self.assertLess(
            sp["run_vs_dx"], -MASS_TOLERANZ,
            "500 mm Versatz brauchen 500 mm Laenge, da sind nur 300 - "
            "das muss eine Warnung geben (ist: %r)" % sp["run_vs_dx"])

    def test_toleranz_bleibt_unter_dem_messbaren(self):
        """0,05 mm misst am Rohr niemand. Waere die Toleranz grob,
        wuerde sie echte Fehlmasse verschlucken."""
        self.assertTrue(0 < MASS_TOLERANZ <= 0.1)
