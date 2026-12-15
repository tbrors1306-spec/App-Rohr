# -*- coding: utf-8 -*-
"""Auf dem Blatt steht ein Komma, kein Punkt.

Die Kennzahlen zeigten "707.1 mm", die Zeichnung daneben "707,1". Auf einem
deutschen Bauzettel ist der Punkt der TAUSENDERTRENNER: "1.131" liest sich
als elfhundertdreissig, nicht als eins Komma eins. Zwei Schreibweisen auf
einem Blatt sind keine Schoenheitsfrage - beim Anreissen ist das eine
Verwechslung mit Folgen.

Der zweite Teil dieser Datei ist ein Waechter: er liest den Quelltext und
faellt um, sobald irgendwo wieder eine Kommazahl mit Punkt ausgegeben wird.
Ohne ihn schleicht sich die alte Schreibweise bei der naechsten Aenderung
wieder ein, Stelle fuer Stelle.
"""
import io
import re
import unittest
from pathlib import Path

from modules.calculations import zahl

WURZEL = Path(__file__).resolve().parent.parent
from quelltexte import ui_dateien

# Die Oberflaeche (streamlit_app.py, modules/geo/, ui_helfer) plus die
# Module, die selbst Text fuer den Schirm bauen.
QUELLEN = tuple(str(d.relative_to(WURZEL)).replace("\\", "/")
                for d in ui_dateien()) + (
    "modules/calculations.py", "modules/utils.py",
    "modules/help_texts.py", "modules/optimization.py")


class TestZahl(unittest.TestCase):

    def test_komma_statt_punkt(self):
        self.assertEqual(zahl(707.14, 1), "707,1")
        self.assertEqual(zahl(8.564, 2), "8,56")

    def test_einheit_haengt_mit_abstand_dran(self):
        self.assertEqual(zahl(707.14, 1, "mm"), "707,1 mm")
        self.assertEqual(zahl(2.5, 1, "kg/m"), "2,5 kg/m")

    def test_kein_tausendertrenner(self):
        """Genau der waere die Zweideutigkeit, um die es hier geht."""
        self.assertEqual(zahl(12000, 1), "12000,0")
        self.assertEqual(zahl(1131.4, 1), "1131,4")
        self.assertEqual(zahl(300000, 0), "300000")

    def test_nachkommanullen_bleiben(self):
        """707,0 sagt: auf das Zehntel gerechnet. 707 sagt das nicht."""
        self.assertEqual(zahl(707.0, 1), "707,0")

    def test_minus_null_wird_null(self):
        """Ein Minus vor einem Mass laesst an einen Fehler denken.

        -0,00000000006 mm ist am Rohr eine Null - und so soll sie auch
        dastehen, nicht als "-0,0".
        """
        self.assertEqual(zahl(-1e-9, 1), "0,0")
        self.assertEqual(zahl(-0.04, 1), "0,0")
        self.assertEqual(zahl(-0.06, 1), "-0,1")   # echte Zahl bleibt negativ

    def test_echte_negative_zahl_behaelt_ihr_minus(self):
        self.assertEqual(zahl(-12.5, 1), "-12,5")

    def test_null_stellen_hat_kein_komma(self):
        self.assertEqual(zahl(707.6, 0), "708")

    def test_text_und_nichts_stuerzen_nicht_ab(self):
        """Am Graben darf ein leeres Feld die Seite nicht abschiessen."""
        self.assertEqual(zahl(None, 1), "None")
        self.assertEqual(zahl("", 1), "")
        self.assertEqual(zahl(float("nan"), 1), "nan")


class TestKeinPunktMehrImQuelltext(unittest.TestCase):
    """Waechter gegen den Rueckfall.

    Erlaubt bleiben zwei Dinge:
      * `format="%.1f"` - das ist ein Streamlit-Eingabefeld bzw. eine
        Tabellenspalte, die Streamlit selbst rendert; darauf hat die App
        keinen Zugriff.
      * die Innereien von `zahl` und `_laengentext` selbst - die bauen den
        Punkt ja erst, um ihn danach zu ersetzen.
    """

    # Zwei Formen: die gewoehnliche {x:.1f} und die geschachtelte
    # {x:.{stellen}f}, bei der die Stellenzahl selbst in Klammern steht.
    # Die zweite fehlte - und genau so ist _fmt_len durchgerutscht und hat
    # jahrelang "168.30 mm" geschrieben.
    FSTRING = re.compile(r"\{[^{}]+?:\.(?:[1-9]|\{[^{}]+?\})f\}")
    PROZENT = re.compile(r"%\.[1-9]f")

    @staticmethod
    def _zeilen(datei):
        with io.open(WURZEL / datei, encoding="utf-8", newline="") as f:
            return f.read().split("\n")

    def test_keine_fstring_kommazahl_mit_punkt(self):
        fund = []
        for datei in QUELLEN:
            for nr, z in enumerate(self._zeilen(datei), 1):
                if self.FSTRING.search(z):
                    fund.append("%s:%d  %s" % (datei, nr, z.strip()))
        self.assertEqual(fund, [], "f-String gibt eine Kommazahl mit Punkt "
                                   "aus - stattdessen zahl(wert, stellen) "
                                   "nehmen:\n" + "\n".join(fund))

    def test_keine_prozent_kommazahl_mit_punkt(self):
        erlaubt_datei_zeile = {
            # zahl() und _laengentext() bauen den Punkt selbst und
            # ersetzen ihn danach - das ist genau ihre Aufgabe.
            ("modules/calculations.py", 't = "%.*f" % (int(stellen), w)'),
        }
        fund = []
        for datei in QUELLEN:
            for nr, z in enumerate(self._zeilen(datei), 1):
                s = z.strip()
                if not self.PROZENT.search(z):
                    continue
                if "format=" in z:
                    continue                      # rendert Streamlit selbst
                if (datei, s) in erlaubt_datei_zeile:
                    continue
                fund.append("%s:%d  %s" % (datei, nr, s))
        self.assertEqual(fund, [], "Prozent-Formatierung gibt eine Kommazahl "
                                   "mit Punkt aus - stattdessen "
                                   "zahl(wert, stellen):\n" + "\n".join(fund))


if __name__ == "__main__":
    unittest.main()
