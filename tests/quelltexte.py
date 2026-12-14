# -*- coding: utf-8 -*-
"""Wo die Oberflaeche der App steht - fuer Tests, die im Quelltext suchen.

Mehrere Tests lesen den Quelltext und pruefen Gewohnheiten, die kein
Durchlauf aufdeckt: dass jede Zahl mit Komma geschrieben wird, dass kein
Widget-Schluessel doppelt vergeben ist, dass die Saege-Knoepfe alle
denselben Helfer rufen.

Solange alles in streamlit_app.py lag, war das eine Datei. Seit die
Geometrie-Werkzeuge in modules/geo/ liegen, sind es mehrere - und ein
Test, der nur die alte Datei liest, haette ploetzlich dreizehn Rechner
nicht mehr gesehen und trotzdem gruen gemeldet. Ein gruener Test, der
nichts mehr prueft, ist schlimmer als gar keiner.

Darum steht die Liste genau hier, an einer Stelle.
"""
import io
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent


def ui_dateien():
    """Alle Dateien, die Bedienoberflaeche enthalten."""
    dateien = [WURZEL / "streamlit_app.py", WURZEL / "modules" / "ui_helfer.py"]
    dateien += sorted((WURZEL / "modules" / "geo").glob("*.py"))
    fehlt = [d for d in dateien if not d.exists()]
    assert not fehlt, "Datei verschwunden: %s" % fehlt
    return dateien


def ui_quelltext():
    """Der gesamte Oberflaechen-Quelltext als ein Text."""
    return "\n".join(io.open(d, encoding="utf-8").read() for d in ui_dateien())
