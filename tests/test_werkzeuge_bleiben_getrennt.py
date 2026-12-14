# -*- coding: utf-8 -*-
"""Die Geometrie-Werkzeuge liegen getrennt - und sollen es bleiben.

Vorher war alles eine Funktion mit 813 Zeilen. Man fand seinen Fall nur
durch Scrollen, und wer dort etwas anfasste, hatte vierzehn fremde Rechner
in Reichweite. Genau so entstehen die Fehler, die niemand sieht: ein
Einrueckungsfehler, und ploetzlich gehoert ein Stueck Stutzen-Rechner zum
Knickstoss.

Dieser Test haelt den aufgeraeumten Zustand fest. Er prueft keine Zahl -
er prueft, dass man die Zahlen noch findet.
"""
import ast
import inspect
import io
import unittest
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import streamlit_app as app
from modules.geo import WERKZEUGE

WURZEL = Path(__file__).resolve().parent.parent
GEO = WURZEL / "modules" / "geo"

# So lang darf eine einzelne Funktion werden, bevor sie wieder unuebersicht-
# lich wird. Der groesste Rechner liegt heute bei gut 60 Zeilen; die Grenze
# laesst Luft, schlaegt aber an, lange bevor daraus wieder ein Block von
# mehreren hundert Zeilen wird.
GRENZE_FUNKTION = 120
GRENZE_DATEI = 600


class TestAufteilung(unittest.TestCase):

    def test_jedes_werkzeug_bleibt_ueberschaubar(self):
        for name, f in sorted(WERKZEUGE.items()):
            with self.subTest(werkzeug=name):
                lang = len(inspect.getsource(f).splitlines())
                self.assertLess(lang, GRENZE_FUNKTION,
                                "%s ist auf %d Zeilen gewachsen - Zeit, ihn "
                                "zu teilen" % (name, lang))

    def test_keine_datei_laeuft_davon(self):
        for p in sorted(GEO.glob("*.py")):
            with self.subTest(datei=p.name):
                lang = len(io.open(p, encoding="utf-8").read().splitlines())
                self.assertLess(lang, GRENZE_DATEI,
                                "%s hat %d Zeilen - eine Gruppe mehr waere "
                                "faellig" % (p.name, lang))

    def test_jedes_werkzeug_sagt_in_der_ersten_zeile_was_es_rechnet(self):
        """Damit man beim Ueberfliegen der Datei nicht lesen muss."""
        for name, f in sorted(WERKZEUGE.items()):
            with self.subTest(werkzeug=name):
                doc = inspect.getdoc(f)
                self.assertTrue(doc, "%s hat keine Beschreibung" % name)
                self.assertIn("\u2013", doc.splitlines()[0],
                              "%s: erwartet 'Name - was es tut'" % name)

    def test_kein_werkzeug_rechnet_am_rechenkern_vorbei(self):
        """Die Formeln gehoeren nach modules/calculations.py.

        Steht eine Winkelfunktion in der Oberflaeche, gibt es sie nur dort -
        kein Test kommt daran, und beim naechsten Umbau faellt sie heraus.
        """
        for p in sorted(GEO.glob("*.py")):
            quelle = io.open(p, encoding="utf-8").read()
            baum = ast.parse(quelle)
            treffer = [n.lineno for n in ast.walk(baum)
                       if isinstance(n, ast.Attribute)
                       and isinstance(n.value, ast.Name)
                       and n.value.id == "math"
                       and n.attr in ("sin", "cos", "tan", "atan", "atan2",
                                      "asin", "acos")]
            self.assertEqual(treffer, [],
                             "%s rechnet selbst, Zeile %s - gehoert in "
                             "modules/calculations.py" % (p.name, treffer))

    def test_die_hauptdatei_ist_kleiner_geworden(self):
        """Der Zweck der Uebung, in einer Zahl."""
        lang = len(io.open(WURZEL / "streamlit_app.py",
                           encoding="utf-8").read().splitlines())
        self.assertLess(lang, 2100,
                        "streamlit_app.py hat wieder %d Zeilen" % lang)


class TestVerdrahtung(unittest.TestCase):

    def test_jeder_eintrag_zeigt_auf_eine_echte_funktion(self):
        for name, f in sorted(WERKZEUGE.items()):
            with self.subTest(werkzeug=name):
                self.assertTrue(callable(f))
                self.assertTrue(f.__module__.startswith("modules.geo."),
                                "%s kommt aus %s" % (name, f.__module__))

    def test_jede_funktion_nimmt_rechner_und_tabelle(self):
        """Alle 15 haben dieselbe Form - sonst waere die Verteilung in
        render_geometry_tools eine Kette von Sonderfaellen."""
        for name, f in sorted(WERKZEUGE.items()):
            with self.subTest(werkzeug=name):
                args = list(inspect.signature(f).parameters)
                self.assertEqual(args, ["calc", "df"])

    def test_die_verteilung_kennt_jede_kachel(self):
        kacheln = {k for _g, liste in app.GEO_FAELLE for k, *_ in liste}
        self.assertEqual(kacheln, set(WERKZEUGE))


if __name__ == "__main__":
    unittest.main()
