"""Die Bauteiltabelle darf nichts verschlucken.

Streamlit haelt die Zeilen, die man frisch eintippt, nur im Zustand des
Tabellen-Widgets - nicht in `sp_base`. `sp_base` ist der zuletzt *geladene*
Bestand. Aus diesem Auseinanderfallen kamen zwei gemeldete Fehler:

* **"Leeren" fragte nicht nach.** Der Knopf stand ueber der Tabelle und lief
  damit, bevor die Tabelle ueberhaupt gezeichnet war. Er sah nur `sp_base`,
  hielt eine frisch getippte Route fuer leer - und warf sie kommentarlos weg.

* **"Alle Spalten zeigen" loeschte die Zeilen.** Bei `num_rows="dynamic"` baut
  Streamlit die Kennung des Widgets unter anderem aus der Spaltenreihenfolge
  (die stabile Kennung ueber eine Datensignatur gibt es nur bei
  `num_rows="fixed"`). Anderer Spaltensatz = andere Tabelle = leerer Zustand.

Beide Male war das Ergebnis dasselbe: Arbeit weg, ohne Meldung. Diese Tests
halten die Gegenmassnahmen fest.
"""
import unittest

import matplotlib
matplotlib.use("Agg")

import pandas as pd

import streamlit_app as app


class TestSpaltensatz(unittest.TestCase):
    """Welche Spalten eine Route braucht."""

    def _df(self, *bauteile, **spalten):
        d = app._spool_leer()
        zeilen = [{"Bauteil": b} for b in bauteile] or [{}]
        for k, v in spalten.items():
            zeilen[0][k] = v
        return pd.concat([d, pd.DataFrame(zeilen)], ignore_index=True)

    def test_schmal_wenn_nichts_besonderes_drin_ist(self):
        """Auf dem Handy zaehlt jede Spalte."""
        self.assertEqual(app._spalten_fuer(self._df("Bogen 90")),
                         ["Bauteil", "Mass (mm)", "Richtung"])

    def test_rohr_bringt_die_einheit_mit(self):
        sp = app._spalten_fuer(self._df("Rohr"))
        self.assertEqual(sp, ["Bauteil", "Mass (mm)", "Einheit", "Richtung"])

    def test_einheit_steht_neben_dem_mass(self):
        """Sonst sucht man auf dem Handyschirm daneben."""
        sp = app._spalten_fuer(self._df("Rohr"))
        self.assertEqual(sp.index("Einheit"), sp.index("Mass (mm)") + 1)

    def test_versprung_bringt_seite_und_winkel(self):
        sp = app._spalten_fuer(self._df("Versprung"))
        self.assertIn("Seite (mm)", sp)
        self.assertIn("Winkel", sp)

    def test_eingetragener_bogenwinkel_haelt_die_spalte_sichtbar(self):
        """Ein Wert, der die Saegelaenge veraendert, darf nicht aus dem Blick
        verschwinden."""
        self.assertIn("Winkel", app._spalten_fuer(self._df("Bogen 90",
                                                           Winkel=66)))

    def test_reduzierung_bringt_dn(self):
        self.assertIn("DN", app._spalten_fuer(self._df("Reduzierung")))

    def test_schalter_zeigt_wirklich_alles(self):
        sp = app._spalten_fuer(self._df("Rohr"), alle=True)
        for name in ("Bauteil", "Mass (mm)", "Einheit", "Massart",
                     "Seite (mm)", "Winkel", "Richtung", "DN"):
            self.assertIn(name, sp)

    def test_alte_route_ohne_einheitsspalte_stuerzt_nicht_ab(self):
        """Eine Datei aus einer aelteren Fassung kennt die Spalte nicht."""
        alt = pd.DataFrame([{"Bauteil": "Rohr", "Mass (mm)": 800}])
        self.assertNotIn("Einheit", app._spalten_fuer(alt))


class TestUebernehmen(unittest.TestCase):
    """Vor jedem Spaltenwechsel muss das Getippte gesichert werden."""

    def setUp(self):
        self.echt = app.st
        app.st = _FakeSt()

    def tearDown(self):
        app.st = self.echt

    def test_getipptes_wandert_in_den_bestand(self):
        getippt = pd.DataFrame([{"Bauteil": "Rohr", "Mass (mm)": 1234}])
        app.st.session_state.sp_aktuell = getippt
        app.st.session_state.sp_base = app._spool_leer()
        app.st.session_state.sp_nonce = 3
        app._tabelle_uebernehmen()
        self.assertEqual(len(app.st.session_state.sp_base), 1)
        self.assertEqual(app.st.session_state.sp_base["Mass (mm)"].iloc[0], 1234)

    def test_die_tabelle_wird_neu_aufgebaut(self):
        """Ohne neuen Schluessel haelt Streamlit alte Aenderungen fest und
        wendet sie ein zweites Mal an - dann steht alles doppelt da."""
        app.st.session_state.sp_aktuell = app._spool_leer()
        app.st.session_state.sp_base = app._spool_leer()
        app.st.session_state.sp_nonce = 3
        app._tabelle_uebernehmen()
        self.assertEqual(app.st.session_state.sp_nonce, 4)

    def test_ohne_getipptes_bleibt_der_bestand_stehen(self):
        vorher = app._spool_demo()
        app.st.session_state.sp_base = vorher
        app.st.session_state.sp_nonce = 0
        app._tabelle_uebernehmen()
        self.assertIs(app.st.session_state.sp_base, vorher)


class TestLeerenFragtNach(unittest.TestCase):
    """Der gemeldete Fehler: Leeren loeschte ohne zu fragen."""

    def setUp(self):
        self.echt = app.st
        app.st = _FakeSt()
        app.st.session_state.sp_base = app._spool_leer()
        app.st.session_state.sp_bbase = app._branch_leer()
        app.st.session_state.sp_nonce = 0

    def tearDown(self):
        app.st = self.echt

    def _leeren_druecken(self, bauteile, abzweige=None):
        app.st.gedrueckt = {"sp_clear"}
        try:
            app._route_knoepfe(bauteile, abzweige if abzweige is not None
                               else app._branch_leer())
        except _Neuladen:
            pass

    def test_frisch_getippte_route_wird_nicht_einfach_weggeworfen(self):
        """Der Kern des Fehlers: die Zeilen stehen nur im Widget, `sp_base` ist
        noch leer. Frueher hiess das 'nichts zu verlieren' - und weg war es."""
        getippt = pd.concat(
            [app._spool_leer(),
             pd.DataFrame([{"Bauteil": "Rohr", "Mass (mm)": 2500}])],
            ignore_index=True)
        self._leeren_druecken(getippt)
        self.assertTrue(app.st.session_state.get("sp_leeren_frage"),
                        "es haette nachgefragt werden muessen")
        self.assertEqual(len(app.st.session_state.sp_base), 0,
                         "vor der Antwort darf nichts geloescht werden")

    def test_auch_ein_blosser_abzweig_zaehlt_als_arbeit(self):
        zweige = pd.concat(
            [app._branch_leer(),
             pd.DataFrame([{"An Bauteil": 1, "Art": "Fertig-T"}])],
            ignore_index=True)
        self._leeren_druecken(app._spool_leer(), zweige)
        self.assertTrue(app.st.session_state.get("sp_leeren_frage"))

    def test_bei_wirklich_leerer_tabelle_wird_nicht_gefragt(self):
        """Eine Rueckfrage, bei der es nichts zu verlieren gibt, ist nur im
        Weg."""
        self._leeren_druecken(app._spool_leer())
        self.assertFalse(app.st.session_state.get("sp_leeren_frage"))

    def test_erst_das_ja_loescht_wirklich(self):
        getippt = pd.concat(
            [app._spool_leer(),
             pd.DataFrame([{"Bauteil": "Rohr", "Mass (mm)": 2500}])],
            ignore_index=True)
        app.st.session_state.sp_base = getippt
        app.st.session_state.sp_leeren_frage = True
        app.st.gedrueckt = {"sp_clear_ja"}
        try:
            app._route_knoepfe(getippt, app._branch_leer())
        except _Neuladen:
            pass
        self.assertEqual(len(app.st.session_state.sp_base), 0)
        self.assertIsNone(app.st.session_state.get("sp_leeren_frage"))

    def test_abbrechen_laesst_alles_stehen(self):
        getippt = app._spool_demo()
        app.st.session_state.sp_base = getippt
        app.st.session_state.sp_leeren_frage = True
        app.st.gedrueckt = {"sp_clear_nein"}
        try:
            app._route_knoepfe(getippt, app._branch_leer())
        except _Neuladen:
            pass
        self.assertEqual(len(app.st.session_state.sp_base), len(getippt))
        self.assertIsNone(app.st.session_state.get("sp_leeren_frage"))


# --------------------------------------------------------------------------
# So viel Streamlit, wie die beiden Funktionen anfassen.
# --------------------------------------------------------------------------
class _Neuladen(Exception):
    """st.rerun() bricht den Durchlauf ab - hier genauso."""


class _Zustand(dict):
    __getattr__ = dict.get

    def __setattr__(self, k, v):
        self[k] = v


class _Spalte:
    def __init__(self, st):
        self._st = st

    def button(self, label, key=None, **kw):
        return key in self._st.gedrueckt


class _FakeSt:
    def __init__(self):
        self.session_state = _Zustand()
        self.gedrueckt = set()
        self.warnungen = []

    def columns(self, n, **kw):
        anzahl = n if isinstance(n, int) else len(n)
        return [_Spalte(self) for _ in range(anzahl)]

    def button(self, label, key=None, **kw):
        return key in self.gedrueckt

    def warning(self, text):
        self.warnungen.append(text)

    def rerun(self):
        raise _Neuladen()


if __name__ == "__main__":
    unittest.main()
