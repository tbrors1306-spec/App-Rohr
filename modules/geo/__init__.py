# -*- coding: utf-8 -*-
"""Verzeichnis der Geometrie-Werkzeuge.

Hier steht, welcher Kachel-Schluessel welchen Rechner aufruft. Frueher war
das eine Kette aus fuenfzehn "if fall == ..." - eine neue Kachel konnte man
anlegen, ohne dass es dazu einen Rechner gab, und niemandem fiel es auf,
bis jemand draufgetippt hat und ein leeres Blatt bekam.

Jetzt gibt es eine Liste, und ein Test vergleicht sie mit den Kacheln:
jede Kachel braucht einen Rechner, jeder Rechner eine Kachel.
"""
from modules.geo import bogen, etage, sonstiges, stutzen

WERKZEUGE = {
    # Etage - Versatz ueberbruecken
    "etage_2bogen": etage.etage_2bogen,
    "etage_festmass": etage.etage_festmass,
    "etage_90": etage.etage_90,
    "etage_rolling": etage.etage_rolling,
    "etage_rolling_fest": etage.etage_rolling_fest,
    "passstueck": etage.passstueck,
    # Bogen
    "bogen": bogen.bogen,
    "bogen_schneiden": bogen.bogen_schneiden,
    "segment": bogen.segment,
    "knickstoss": bogen.knickstoss,
    # Stutzen & Verschneidung
    "stutzen": stutzen.stutzen,
    "stutzen_schraeg": stutzen.stutzen_schraeg,
    "verschneidung": stutzen.verschneidung,
    # Sonstiges
    "spalt": sonstiges.spalt,
    "gewicht": sonstiges.gewicht,
}
