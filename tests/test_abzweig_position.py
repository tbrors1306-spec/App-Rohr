# -*- coding: utf-8 -*-
"""Die Bauteilnummer eines Abzweigs findet die App selbst.

"An Bauteil Nr." ist die Zeilennummer aus der Bauteilliste. Die musste man
abzaehlen und abtippen - am Graben, auf dem Handy, in einer Liste mit
dreizehn Zeilen. Dabei ist sie meistens eindeutig.

Der gefaehrliche Fehler waere nicht "faellt nichts ein", sondern **falsch
geraten**: ein Abzweig, der still auf dem falschen Bauteil landet, steht
bemasst auf dem Zettel und geht so zur Saege. Darum pruefen die Tests
zuerst die Zaehlung gegen build_spool und erst dann die Bequemlichkeit.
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

WURZEL = Path(__file__).resolve().parent.parent
DATA = WURZEL / "data" / "pipe_dimensions.json"


def _z(teil, mass=None):
    return {"Bauteil": teil, "Mass (mm)": mass, "Einheit": "mm"}


def _abzweig(**k):
    d = {"An Bauteil": None, "Art": "Fertig-T", "Richtung": "Runter",
         "DN": 80, "Abstand (mm)": None, "Rohrlaenge (mm)": 800.0,
         "Ende": "offenes Ende"}
    d.update(k)
    return d


class TestZaehlung(unittest.TestCase):
    """Zaehlt der Helfer wie build_spool? Alles andere haengt daran."""

    @classmethod
    def setUpClass(cls):
        with io.open(DATA, encoding="utf-8") as f:
            cls.calc = PipeCalculator(pd.DataFrame(json.load(f)))

    def test_zaehlung_stimmt_mit_der_zeichnung_ueberein(self):
        """Eine leere Zeile mittendrin darf die Nummern nicht verschieben.

        build_spool nummeriert ueber `enumerate(parts)` - leere Zeilen
        zaehlen mit. Wer hier die leeren ueberspringt, zeigt um eins
        daneben.
        """
        kette = [_z("Rohr", 1000), _z(None), _z("T-Stueck"), _z("Rohr", 1000)]
        sp = self.calc.build_spool(kette, 300, "PN16", dir_start="O")
        t_laut_rechner = [it["row"] for it in sp["items"]
                          if it["part"] == "T-Stueck"]
        raus, _ = app._abzweig_position_ergaenzen([_abzweig()], kette)
        self.assertEqual([int(raus[0]["An Bauteil"])], t_laut_rechner,
                         "Automatik zeigt auf ein anderes Bauteil als die "
                         "Zeichnung nummeriert")

    def test_der_abzweig_wird_danach_wirklich_gezeichnet(self):
        """Ende zu Ende: ohne Nummer eingetippt, trotzdem auf dem Blatt."""
        kette = [_z("Rohr", 2000), _z("T-Stueck"), _z("Rohr", 2000)]
        roh = [_abzweig()]
        self.assertEqual(
            len(self.calc.build_spool(kette, 300, "PN16", dir_start="O",
                                      branches=roh).get("branches", [])), 0,
            "Vorbedingung: ohne Nummer wird nichts gezeichnet")
        fertig, _ = app._abzweig_position_ergaenzen(roh, kette)
        sp = self.calc.build_spool(kette, 300, "PN16", dir_start="O",
                                   branches=fertig)
        self.assertEqual(len(sp.get("branches", [])), 1)


class TestAuswahl(unittest.TestCase):

    KETTE = [_z("Rohr", 1000), _z("T-Stueck"), _z("Rohr", 1000),
             _z("Bogen 90"), _z("T-Stueck")]

    def test_eindeutiger_fall(self):
        kette = [_z("Rohr", 1000), _z("T-Stueck")]
        raus, hin = app._abzweig_position_ergaenzen([_abzweig()], kette)
        self.assertEqual(int(raus[0]["An Bauteil"]), 2)
        self.assertIn("einzige", hin[0])

    def test_zwei_abzweige_landen_auf_zwei_verschiedenen_t_stuecken(self):
        """Sonst sitzen beide auf demselben T - und eines fehlt lautlos."""
        raus, _ = app._abzweig_position_ergaenzen(
            [_abzweig(), _abzweig()], self.KETTE)
        self.assertEqual([int(r["An Bauteil"]) for r in raus], [2, 5])

    def test_handeintrag_wird_nicht_ueberschrieben(self):
        raus, hin = app._abzweig_position_ergaenzen(
            [_abzweig(**{"An Bauteil": 5})], self.KETTE)
        self.assertEqual(int(raus[0]["An Bauteil"]), 5)
        self.assertEqual(hin, [], "ueber eine eigene Eingabe wird nicht geredet")

    def test_handeintrag_blockiert_die_nummer_fuer_den_naechsten(self):
        raus, _ = app._abzweig_position_ergaenzen(
            [_abzweig(), _abzweig(**{"An Bauteil": 2})], self.KETTE)
        self.assertEqual([int(r["An Bauteil"]) for r in raus], [5, 2])

    def test_stutzen_sucht_ein_rohr_kein_t_stueck(self):
        raus, _ = app._abzweig_position_ergaenzen(
            [_abzweig(Art="Anschweissstutzen")], self.KETTE)
        self.assertEqual(int(raus[0]["An Bauteil"]), 1)

    def test_lieber_nichts_als_falsch_geraten(self):
        """Kein passendes Bauteil da - dann bleibt das Feld leer."""
        raus, hin = app._abzweig_position_ergaenzen(
            [_abzweig()], [_z("Rohr", 1000), _z("Bogen 90")])
        self.assertIsNone(raus[0]["An Bauteil"])
        self.assertIn("kein T-Stueck", hin[0])

    def test_mehr_abzweige_als_t_stuecke(self):
        raus, hin = app._abzweig_position_ergaenzen(
            [_abzweig(), _abzweig(), _abzweig()], self.KETTE)
        self.assertIsNone(raus[2]["An Bauteil"])
        self.assertIn("von Hand", hin[-1])

    def test_leere_zeile_bleibt_leer(self):
        """Die Tabelle haengt immer eine freie Zeile an. Die ist keine
        Eingabe - wuerde sie gefuellt, stuende ein Abzweig auf dem Blatt,
        den niemand angelegt hat."""
        leer = {"An Bauteil": None, "Art": None, "Richtung": None, "DN": None,
                "Abstand (mm)": None, "Rohrlaenge (mm)": None, "Ende": None}
        raus, hin = app._abzweig_position_ergaenzen([leer], self.KETTE)
        self.assertIsNone(raus[0]["An Bauteil"])
        self.assertEqual(hin, [])

    def test_was_eingesetzt_wurde_steht_auf_dem_schirm(self):
        """Wer die Zahl nicht sieht, prueft sie nicht."""
        _raus, hin = app._abzweig_position_ergaenzen([_abzweig()], self.KETTE)
        self.assertEqual(len(hin), 1)
        self.assertIn("Bauteil 2", hin[0])


if __name__ == "__main__":
    unittest.main()
