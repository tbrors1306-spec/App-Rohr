# -*- coding: utf-8 -*-
"""Der Knopf "An Säge" muss wirklich zur Säge springen.

Er tat es nicht. Sechs Rechner hatten denselben Knopf, und alle sechs
setzten nur `st.session_state.active_tab`. Die Bereichsleiste oben ist aber
ein `st.pills` mit Schluessel "nav_pills" - ein Widget mit Schluessel merkt
sich seinen Wert selbst und ueberschreibt `active_tab` im naechsten
Durchlauf wieder. Auf dem Schirm passierte: nichts. Das Mass kam nie an.

Die Leiste direkt umzustellen verbietet Streamlit, sobald das Widget
gezeichnet ist ("cannot be modified after the widget ... is instantiated").
Darum legt `_an_saege` nur einen Zettel ab, den `main()` vor dem Bau der
Leiste einloest.

Diese Tests lesen den Quelltext. Das ist grob, haelt aber genau den Fehler
fest, der hier zweimal auftreten koennte: jemand schreibt den naechsten
Rechner und setzt wieder von Hand `active_tab`.
"""
import ast
import io
import re
import unittest
from pathlib import Path

from quelltexte import WURZEL, ui_quelltext

APP = WURZEL / "streamlit_app.py"


def _quelltext():
    """Die ganze Oberflaeche - die Saege-Knoepfe sitzen inzwischen in
    modules/geo/, nicht mehr in streamlit_app.py."""
    return ui_quelltext()


class TestNurUeberDenHelfer(unittest.TestCase):

    def test_kein_rechner_setzt_die_seite_von_hand(self):
        """`active_tab` setzen darf nur `main()` - sonst wird es ueberstimmt."""
        baum = ast.parse(_quelltext())
        sünder = []
        for fn in ast.walk(baum):
            if not isinstance(fn, ast.FunctionDef) or fn.name == "main":
                continue
            for k in ast.walk(fn):
                if not isinstance(k, ast.Assign):
                    continue
                for ziel in k.targets:
                    if (isinstance(ziel, ast.Attribute)
                            and ziel.attr == "active_tab"):
                        sünder.append("%s (Zeile %d)" % (fn.name, k.lineno))
        self.assertEqual(sünder, [], "setzt active_tab selbst statt "
                                     "_an_saege() zu rufen: " + ", ".join(sünder))

    def test_das_mass_wird_nur_im_helfer_uebergeben(self):
        """`transfer_cut_length` schreibt genau eine Stelle."""
        txt = _quelltext()
        schreibt = re.findall(r"session_state\.transfer_cut_length\s*=", txt)
        self.assertEqual(len(schreibt), 1,
                         "erwartet genau eine schreibende Stelle "
                         "(in _an_saege), gefunden: %d" % len(schreibt))

    def test_helfer_legt_den_zettel_ab_statt_die_leiste_anzufassen(self):
        """nav_pills darf im Helfer NICHT vorkommen - das wirft eine Ausnahme."""
        baum = ast.parse(_quelltext())
        fn = next(f for f in ast.walk(baum)
                  if isinstance(f, ast.FunctionDef) and f.name == "_an_saege")
        # Ohne Docstring - der erklaert ja gerade, warum nav_pills tabu ist.
        quelle = "".join(ast.dump(k) for k in fn.body
                         if not (isinstance(k, ast.Expr)
                                 and isinstance(k.value, ast.Constant)))
        self.assertIn("springe_zu", quelle,
                      "_an_saege legt keinen Zettel ab")
        self.assertNotIn("nav_pills", quelle,
                         "_an_saege fasst die Leiste direkt an - Streamlit "
                         "wirft dann StreamlitAPIException")

    def test_main_loest_den_zettel_vor_der_leiste_ein(self):
        """Reihenfolge entscheidet: erst einloesen, dann st.pills bauen."""
        txt = _quelltext()
        zettel = txt.find('pop("springe_zu"')
        leiste = txt.find('key="nav_pills"')
        self.assertNotEqual(zettel, -1, "main() loest den Zettel nicht ein")
        self.assertNotEqual(leiste, -1, "die Leiste wurde umbenannt")
        self.assertLess(zettel, leiste,
                        "der Zettel wird erst NACH dem Bau der Leiste "
                        "eingeloest - dann wirft Streamlit")

    def test_der_name_der_saege_seite_steht_an_einer_stelle(self):
        txt = _quelltext()
        self.assertIn("ALL_TABS = [TAB_SAEGE", txt,
                      "ALL_TABS fuehrt den Namen doppelt")


class TestJederRechnerNutztDenHelfer(unittest.TestCase):
    """Alle sechs "An Saege"-Knoepfe gehen durch dieselbe Tuer."""

    def test_alle_knoepfe_rufen_den_helfer(self):
        txt = _quelltext()
        knoepfe = re.findall(r'key="btn_\w*saw"', txt)
        self.assertGreaterEqual(len(knoepfe), 6,
                                "weniger Saege-Knoepfe als erwartet: %s"
                                % knoepfe)
        self.assertEqual(len(re.findall(r"_an_saege\(", txt)),
                         len(knoepfe) + 1,          # + die Definition
                         "nicht jeder Saege-Knopf ruft _an_saege")


if __name__ == "__main__":
    unittest.main()
