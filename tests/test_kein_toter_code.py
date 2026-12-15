# -*- coding: utf-8 -*-
"""Nichts im Code, das niemand ruft.

Toter Code ist nicht nur Ballast. Er sieht beim Lesen aus wie etwas, das
benutzt wird: man passt ihn mit an, man sucht in ihm nach Fehlern, man
traut sich nicht, daran zu ruehren. Beim Aufteilen der Geometrie-Werkzeuge
waere ich fast ueber einen PDF-Knopf gestolpert, den seit Monaten niemand
mehr zu Gesicht bekommen hat - er stand nur noch da.

Beim Aufraeumen sind rund 330 Zeilen gegangen: ein ganzes Modul fuer
Projektverwaltung (sqlite, Logbuch, Archiv), ein Materialauszug, eine
Drehanzeige, die PDF-Ausgabe mitsamt der Abhaengigkeit fpdf2.

Dieser Test haelt den Zustand. Er sucht Namen, die im ganzen Projekt -
Tests eingeschlossen - genau einmal vorkommen: naemlich dort, wo sie
geschrieben stehen. Wer etwas anlegt und nirgends benutzt, merkt es hier,
nicht erst in einem halben Jahr.
"""
import ast
import io
import re
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent

# Was absichtlich dasteht, ohne gerufen zu werden - jedes mit Grund.
ERLAUBT = {
    # Einstiegspunkt der App. Streamlit fuehrt die Datei aus, der Aufruf
    # steht unten in ihr selbst.
    "main",
}


def _dateien():
    ja = [WURZEL / "streamlit_app.py"]
    ja += sorted((WURZEL / "modules").rglob("*.py"))
    ja += sorted((WURZEL / "tests").glob("*.py"))
    return ja


def _ganzer_text():
    return "\n".join(io.open(p, encoding="utf-8").read() for p in _dateien())


def _wie_oft(name, text):
    return len(re.findall(r"\b%s\b" % re.escape(name), text))


class TestKeinToterCode(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.text = _ganzer_text()

    def _pruefe(self, art, namen_mit_ort):
        tot = sorted("%s (%s)" % (n, o) for n, o in namen_mit_ort
                     if n not in ERLAUBT and _wie_oft(n, self.text) <= 1)
        self.assertEqual(tot, [],
                         "%s, die niemand ruft: %s - entweder benutzen oder "
                         "loeschen. Die Git-Historie hebt es auf."
                         % (art, ", ".join(tot)))

    def test_keine_funktion_liegt_brach(self):
        gefunden = []
        for p in _dateien():
            if p.parent.name == "tests":
                continue
            baum = ast.parse(io.open(p, encoding="utf-8").read())
            for n in ast.walk(baum):
                if isinstance(n, ast.FunctionDef) and not n.name.startswith("__"):
                    gefunden.append((n.name, p.name))
        self.assertGreater(len(gefunden), 50, "der Scanner findet nichts mehr")
        self._pruefe("Funktionen", gefunden)

    def test_keine_klasse_liegt_brach(self):
        gefunden = []
        for p in _dateien():
            if p.parent.name == "tests":
                continue
            for n in ast.parse(io.open(p, encoding="utf-8").read()).body:
                if isinstance(n, ast.ClassDef):
                    gefunden.append((n.name, p.name))
        self._pruefe("Klassen", gefunden)

    def test_keine_konstante_liegt_brach(self):
        gefunden = []
        for p in _dateien():
            if p.parent.name == "tests":
                continue
            for n in ast.parse(io.open(p, encoding="utf-8").read()).body:
                if isinstance(n, ast.Assign):
                    for z in n.targets:
                        if isinstance(z, ast.Name) and not z.id.startswith("__"):
                            gefunden.append((z.id, p.name))
        self._pruefe("Konstanten", gefunden)

    def test_kein_import_bleibt_ungenutzt(self):
        """Ein Import, den niemand braucht, holt eine Bibliothek ins Haus."""
        uebrig = []
        for p in _dateien():
            if p.parent.name == "tests":
                continue
            quelle = io.open(p, encoding="utf-8").read()
            baum = ast.parse(quelle)
            namen, zeilen = {}, set()
            for n in ast.walk(baum):
                if isinstance(n, (ast.Import, ast.ImportFrom)):
                    for a in n.names:
                        namen[a.asname or a.name.split(".")[0]] = True
                    for z in range(n.lineno, (n.end_lineno or n.lineno) + 1):
                        zeilen.add(z)
            benutzt = {x.id for x in ast.walk(baum)
                       if isinstance(x, ast.Name) and x.lineno not in zeilen}
            benutzt |= {x.value.id for x in ast.walk(baum)
                        if isinstance(x, ast.Attribute)
                        and isinstance(x.value, ast.Name)
                        and x.lineno not in zeilen}
            for k in sorted(namen):
                if k not in benutzt:
                    uebrig.append("%s in %s" % (k, p.name))
        self.assertEqual(uebrig, [],
                         "ungenutzte Importe: %s" % ", ".join(uebrig))


class TestAbhaengigkeiten(unittest.TestCase):

    def test_jede_bibliothek_wird_auch_benutzt(self):
        """requirements.txt soll sagen, was die App wirklich braucht.

        fpdf2 stand monatelang drin, obwohl die PDF-Ausgabe schon lange
        niemand mehr aufrief. Jede Zeile hier bedeutet Bauzeit beim
        Neustart in der Cloud und eine Stelle, an der etwas brechen kann.
        """
        text = _ganzer_text()
        # Importname != Paketname, darum die Zuordnung.
        HEISST = {"streamlit-local-storage": "streamlit_local_storage",
                  "fpdf2": "fpdf", "openpyxl": "openpyxl"}
        fehlt = []
        for zeile in io.open(WURZEL / "requirements.txt", encoding="utf-8"):
            zeile = zeile.strip()
            if not zeile or zeile.startswith("#"):
                continue
            paket = re.split(r"[<>=!]", zeile)[0].strip()
            modul = HEISST.get(paket, paket)
            if not re.search(r"\b%s\b" % re.escape(modul), text):
                fehlt.append(paket)
        self.assertEqual(fehlt, [],
                         "steht in requirements.txt, wird aber nirgends "
                         "importiert: %s" % ", ".join(fehlt))


if __name__ == "__main__":
    unittest.main()
