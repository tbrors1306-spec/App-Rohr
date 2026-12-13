# -*- coding: utf-8 -*-
"""Kleine Rohrbilder fuer die Kachel-Uebersicht der Geometrie-Seite.

Warum ueberhaupt Bilder: Die neun Werkzeuge standen vorher in einer Reiter-
leiste. Auf dem Handy ist die breiter als der Bildschirm - man muss sie
seitlich wegschieben und sieht nie alles auf einmal. Mit Handschuhen und
Sonne auf dem Display sucht man so laenger nach dem Fall, als die Rechnung
dauert. Ein Bild erkennt das Auge sofort; einen Namen muss man lesen.

Warum **Rohrkoerper** statt Striche: ein Strich mit spitzer Ecke ist ein
Zickzack, kein Rohr. Ein Vorrichter erkennt den Fall an zwei Dingen - am
Rohrkoerper und am **Bogenradius**. Beides ist hier gezeichnet: die
Mittellinie bekommt an jeder Ecke einen echten Radius, und darueber liegt
ein Band in Rohrbreite mit dunkler Kontur. Auf 95 px breiten Kacheln
traegt das; ein Haarstrich nicht.

Rot ist immer dasselbe: **das, worum es in diesem Fall geht** - der
gesuchte Winkel, der Schnitt, der Spalt, die Naht. Nie Dekoration.

Die Funktion gibt rohe PNG-Bytes zurueck; `streamlit_app` legt sie in den
Cache, damit sie je Sitzung nur einmal gemalt werden. Masse stehen
bewusst **keine** dran: die Kachel sagt *welcher Fall*, die Zahlen stehen
eine Seite weiter an der grossen Skizze.
"""
import io
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np

STAHL = "#334155"          # Kontur
FUELL = "#cfd8e3"          # Rohrkoerper (Grundton, wird aufgehellt)
MARKE = "#dc2626"          # worum es geht
WASSER = "#7dd3fc"
HILF = "#94a3b8"

_BREITE = 0.135            # Rohrdurchmesser in Achsen-Einheiten
_KONTUR = 1.7              # Konturstaerke in Punkt


def _fillet(punkte, r, n=16):
    """Polygonzug mit echten Bogenradien an den Ecken.

    Ohne das sieht jede Etage aus wie ein Blechknick. Mit Radius erkennt
    man auf den ersten Blick, ob da ein Bogen sitzt oder eine Gehrung.
    An jeder Ecke wird um R*tan(Winkel/2) zurueckgegangen - dieselbe
    Rechnung wie das Z-Mass am Rohr.
    """
    p = [np.array(q, dtype=float) for q in punkte]
    if r <= 1e-6:
        return np.array(p)        # Bahn ist schon fertig gebogen
    raus = [p[0]]
    for i in range(1, len(p) - 1):
        a, b, c = p[i - 1], p[i], p[i + 1]
        v1, v2 = a - b, c - b
        l1, l2 = np.linalg.norm(v1), np.linalg.norm(v2)
        if l1 < 1e-9 or l2 < 1e-9:
            continue
        e1, e2 = v1 / l1, v2 / l2
        cos = max(-1.0, min(1.0, float(np.dot(e1, e2))))
        theta = math.acos(cos)                  # Winkel zwischen den Schenkeln
        if theta > math.pi - 1e-6:              # gerade Strecke
            continue
        zurueck = min(r / math.tan(theta / 2.0), l1 * 0.48, l2 * 0.48)
        t1, t2 = b + e1 * zurueck, b + e2 * zurueck
        # Mittelpunkt auf der Winkelhalbierenden
        halb = e1 + e2
        halb = halb / np.linalg.norm(halb)
        m = b + halb * (zurueck / math.cos(theta / 2.0))
        w1 = math.atan2(*(t1 - m)[::-1])
        w2 = math.atan2(*(t2 - m)[::-1])
        d = (w2 - w1 + math.pi) % (2 * math.pi) - math.pi
        for k in range(n + 1):
            w = w1 + d * k / n
            rad = np.linalg.norm(t1 - m)
            raus.append(m + rad * np.array([math.cos(w), math.sin(w)]))
    raus.append(p[-1])
    return np.array(raus)


def _pt(ax, breite):
    """Achsen-Einheiten in Punkt - damit die Rohrbreite unabhaengig von
    der Bildgroesse stimmt."""
    return breite * ax.figure.get_size_inches()[0] * 72.0


def _mischen(a, b, anteil):
    """Zwei Farben mischen - `anteil` 0 gibt a, 1 gibt b."""
    fa = np.array(mcolors.to_rgb(a))
    fb = np.array(mcolors.to_rgb(b))
    return tuple(fa + (fb - fa) * anteil)


def _kuerzen(bahn, ab):
    """Bahn an beiden Enden einkuerzen. Sonst schaut der Glanzstreifen
    vorne aus dem Rohr heraus wie ein abgerutschtes Etikett."""
    if len(bahn) < 2:
        return bahn
    d = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(bahn, axis=0), axis=1))]
    if d[-1] <= 2.2 * ab:
        return bahn
    m = (d >= ab) & (d <= d[-1] - ab)
    return bahn[m] if m.sum() > 1 else bahn


def _rohr(ax, punkte, r=0.12, breite=_BREITE, fuell=FUELL, kontur=STAHL,
          z=3, kappe="round", glanz=True, ecken="round"):
    """Ein Rohr als runde Roehre.

    Vier Striche liegen auf derselben Bahn: aussen die Kontur, dann von
    dunkel nach hell immer schmaler. Darueber ein schmaler, nach oben
    versetzter Glanzstreifen. Das Auge liest daraus eine **Roehre**.

    Vorher war es ein flaches Band mit Rand - das sah aus wie ein
    CAD-Symbol, nicht wie ein Rohr, und auf der Kachel erkannte man den
    Fall erst beim zweiten Hinsehen.

    kappe="butt" gibt ein flaches Ende - fuer abgeschnittene Rohre, wo
    die Stirnflaeche etwas bedeutet (Spalt, Rohrstueck auf der Waage).

    ecken="miter" laesst die Knicke **spitz** stehen. Das braucht der
    Gehrungsbogen: mit runden Ecken verschleifen die Segmente, und man
    sieht nur eine krumme Wurst statt eines Lobster Backs.
    """
    bahn = _fillet(punkte, r) if len(punkte) > 2 else np.array(
        [np.array(q, dtype=float) for q in punkte])
    w = _pt(ax, breite)
    gem = dict(solid_capstyle=kappe, solid_joinstyle=ecken)
    # Der Verlauf wird aus Fuell- und Konturfarbe abgeleitet, damit auch
    # der blass getoente Abfall beim Bogenschneiden rund bleibt und
    # nicht als einziges Teil flach dasteht.
    lagen = ((1.00, kontur),
             (0.93, _mischen(fuell, kontur, 0.55)),
             (0.74, fuell),
             (0.42, _mischen(fuell, "#ffffff", 0.75)))
    for anteil, farbe in lagen:
        ax.plot(bahn[:, 0], bahn[:, 1], color=farbe,
                lw=max(w * anteil, 0.8), zorder=z, **gem)
        z += 1
    if glanz:
        hoch = (_kuerzen(bahn, breite * 0.42)
                + np.array([-0.004, breite * 0.235]))
        ax.plot(hoch[:, 0], hoch[:, 1], color="#ffffff",
                lw=max(w * 0.17, 0.7), alpha=0.95, zorder=z,
                solid_capstyle="round", solid_joinstyle="round")
    return bahn


def _naht(ax, p, richtung, breite=_BREITE, farbe=MARKE, z=20):
    """Rundnaht: ein Strich quer **ueber die ganze** Rohrbreite.

    Vorher war der Strich kuerzer als das Rohr und duenn - das sah aus
    wie ein Kratzer, nicht wie eine Naht. Jetzt geht er von Kante zu
    Kante und steht ueber dem Glanzstreifen.
    """
    d = np.array(richtung, dtype=float)
    d = d / (np.linalg.norm(d) or 1.0)
    q = np.array([-d[1], d[0]]) * breite * 0.52
    ax.plot([p[0] - q[0], p[0] + q[0]], [p[1] - q[1], p[1] + q[1]],
            color=farbe, lw=4.0, zorder=z, solid_capstyle="butt")


def _winkelmass(ax, ecke, richt_a, richt_b, txt, r=0.30, farbe=MARKE):
    """Winkel so bemassen, wie es auf einer Zeichnung steht: graue
    Hilfslinien in beide Richtungen, dazwischen ein roter Bogen mit
    Pfeilspitzen an beiden Enden, und die Beschriftung aussen dran.

    Vorher stand da nur ein roter Strich ohne Bezug - man sah, dass
    etwas markiert ist, aber nicht was.
    """
    ecke = np.array(ecke, dtype=float)
    winkel = []
    for d in (richt_a, richt_b):
        d = np.array(d, dtype=float)
        d = d / np.linalg.norm(d)
        winkel.append(math.atan2(d[1], d[0]))
        a, b = ecke + d * r * 0.55, ecke + d * (r + 0.20)
        ax.plot([a[0], b[0]], [a[1], b[1]], color=HILF, lw=1.7,
                ls=(0, (4, 3)), zorder=18)
    wa, wb = winkel
    th = np.linspace(wa, wb, 60)
    bg = np.column_stack([ecke[0] + r * np.cos(th),
                          ecke[1] + r * np.sin(th)])
    ax.plot(bg[:, 0], bg[:, 1], color=farbe, lw=3.0, zorder=19)
    for i, j in ((0, 3), (-1, -4)):
        ax.annotate("", bg[i], bg[j],
                    arrowprops=dict(arrowstyle="-|>", color=farbe, lw=3.0),
                    zorder=19)
    m = (wa + wb) / 2.0
    ax.text(ecke[0] + (r + 0.23) * math.cos(m),
            ecke[1] + (r + 0.23) * math.sin(m), txt, color=farbe,
            fontsize=22, fontweight="bold", ha="center", va="center",
            zorder=21)


def _mass(ax, a, b, txt=None, farbe=HILF):
    """Schlichte Masslinie mit zwei Pfeilen."""
    ax.annotate("", b, a, arrowprops=dict(arrowstyle="<|-|>", color=farbe,
                                          lw=1.3, shrinkA=0, shrinkB=0),
                zorder=10)
    if txt:
        ax.text((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0 - 0.1, txt,
                color=farbe, fontsize=8.5, ha="center", va="top", zorder=10)


def _drehpfeil(ax, mitte, achse, r=0.21, farbe=MARKE):
    """Pfeilring **um das Rohr herum** - steht fuer 'verdreht'.

    Die hintere Haelfte wird vor dem Rohr gezeichnet (zorder 1), die
    vordere danach (zorder 9). Dadurch verschwindet der Ring hinter dem
    Rohr und kommt vorne wieder raus: man sieht sofort, dass sich etwas
    um die Rohrachse dreht, und nicht, dass da ein Kringel danebenliegt.
    """
    u = np.array(achse, dtype=float)
    u = u / (np.linalg.norm(u) or 1.0)
    v = np.array([-u[1], u[0]])
    mitte = np.array(mitte, dtype=float)

    def bahn(von, bis):
        t = np.linspace(von, bis, 40)
        pk = (mitte[None, :] + np.outer(np.cos(t), v * r)
              + np.outer(np.sin(t), u * r * 0.34))
        return pk

    # Kraeftig genug, damit der Ring auf der Kachel nicht zu einem
    # Haarstrich zusammenfaellt, und mit Spitze an **beiden** Enden -
    # ein Ring ohne Spitzen sieht aus wie eine Schelle, nicht wie eine
    # Drehung.
    hinten = bahn(math.pi * 1.03, 2 * math.pi)   # sin < 0
    ax.plot(hinten[:, 0], hinten[:, 1], color=farbe, lw=2.6, zorder=1)
    vorn = bahn(0.0, math.pi * 0.97)             # sin > 0
    ax.plot(vorn[:, 0], vorn[:, 1], color=farbe, lw=2.6, zorder=9)
    for bg, z in ((vorn, 9), (hinten, 1)):
        ax.annotate("", bg[-1], bg[-4],
                    arrowprops=dict(arrowstyle="-|>", color=farbe, lw=2.6),
                    zorder=z)


# ------------------------------------------------------------------ Faelle --
# Die Mittellinien. Links kommt das Rohr rein, rechts geht es raus - so,
# wie man die Leitung auch auf dem Blatt liest.
_S_SCHLAG = [(0.02, 0.26), (0.34, 0.26), (0.70, 0.70), (1.0, 0.70)]
_VIERTEL = [(0.20, 0.97), (0.20, 0.24), (0.97, 0.24)]
_R_BOGEN = 0.20            # ~1,5 x Aussendurchmesser


def _zeichne(ax, art):
    if art == "etage_2bogen":
        _rohr(ax, _S_SCHLAG)
        _winkelmass(ax, (0.34, 0.26), (1, 0), (0.36, 0.44), "\u03b1")

    elif art == "etage_festmass":
        _rohr(ax, _S_SCHLAG)
        _winkelmass(ax, (0.34, 0.26), (1, 0), (0.36, 0.44), "?")
        _mass(ax, (0.34, 0.05), (0.70, 0.05))

    elif art == "etage_90":
        _rohr(ax, [(0.02, 0.15), (0.52, 0.15), (0.52, 0.85), (1.0, 0.85)],
              r=0.18)
        # Grau, nicht rot: die 90 Grad sind vorgegeben, nicht gesucht.
        for xy in ((0.17, 0.60), (0.84, 0.36)):
            ax.text(xy[0], xy[1], "90\u00b0", color="#475569", fontsize=17,
                    fontweight="bold", ha="center", zorder=20)

    elif art == "etage_rolling":
        _rohr(ax, _S_SCHLAG)
        _drehpfeil(ax, (0.52, 0.48), (0.36, 0.44))

    elif art == "etage_rolling_fest":
        _rohr(ax, _S_SCHLAG)
        _drehpfeil(ax, (0.86, 0.70), (1.0, 0.0), r=0.16)
        _winkelmass(ax, (0.34, 0.26), (1, 0), (0.36, 0.44), "?", r=0.26)

    elif art == "passstueck":
        _rohr(ax, [(0.02, 0.16), (0.30, 0.16), (0.72, 0.74), (1.0, 0.86)],
              r=0.10)
        _naht(ax, (0.19, 0.16), (1, 0))
        _naht(ax, (0.87, 0.80), (0.28, 0.12))

    elif art == "bogen":
        _rohr(ax, _VIERTEL, r=_R_BOGEN)
        # Radius vom Mittelpunkt zur Rohrachse - mit Kreuz, damit man
        # sieht, worauf sich das R bezieht.
        m = (0.20 + _R_BOGEN, 0.24 + _R_BOGEN)
        for dx, dy in ((0.035, 0), (0, 0.035)):
            ax.plot([m[0] - dx, m[0] + dx], [m[1] - dy, m[1] + dy],
                    color=HILF, lw=1.2, zorder=18)
        w = math.radians(135.0)
        ziel = (m[0] + _R_BOGEN * math.cos(w), m[1] + _R_BOGEN * math.sin(w))
        ax.annotate("", ziel, m, arrowprops=dict(arrowstyle="-|>",
                                                 color="#475569", lw=2.4),
                    zorder=18)
        ax.text(m[0] - 0.17, m[1] + 0.20, "R", color="#475569",
                fontsize=21, fontweight="bold", ha="center", va="center",
                zorder=19)

    elif art == "bogen_schneiden":
        # Nur das Formteil, keine langen Schenkel: weggeschnitten wird
        # ein Stueck **Bogen**, nicht ein Rohr.
        m, rb = np.array([0.38, 0.62]), 0.34
        ziel = math.radians(52.0)

        def _bahn(von, bis, n=30):
            t = np.linspace(von, bis, n)
            return [(m[0] + rb * math.cos(x), m[1] + rb * math.sin(x))
                    for x in t]

        a_start, a_ende = math.radians(180.0), math.radians(270.0)
        w = a_ende - ziel
        stirn = (m[0] + rb * math.cos(a_start),
                 m[1] + rb * math.sin(a_start) + 0.30)
        fuss = (m[0] + rb * math.cos(a_ende) + 0.54,
                m[1] + rb * math.sin(a_ende))
        _rohr(ax, [stirn] + _bahn(a_start, a_ende) + [fuss], r=0.0,
              fuell="#fbd5d5", kontur="#e57373", z=1)
        _rohr(ax, _bahn(w, a_ende) + [fuss], r=0.0, z=7)
        innen, aussen = rb - 0.11, rb + 0.11
        ax.plot([m[0] + innen * math.cos(w), m[0] + aussen * math.cos(w)],
                [m[1] + innen * math.sin(w), m[1] + aussen * math.sin(w)],
                color=MARKE, lw=4.2, zorder=20)
        ax.text(0.76, 0.64, "X\u00b0", color=MARKE, fontsize=22,
                fontweight="bold", ha="center", va="center", zorder=21)

    elif art == "segment":
        # Gehrungsbogen: wenige, deutlich gerade Stuecke mit **spitzen**
        # Ecken. Mit runden Ecken verschleifen die Segmente und es sieht
        # aus wie ein krummes Rohr - genau das war der Fehler.
        # Ein Lobster Back erkennt man an den **geraden Stuecken** und
        # den Naehten dazwischen.
        #
        # Wichtig ist, wo die Schenkel ansitzen: am obersten Punkt eines
        # Kreises laeuft die Tangente **waagerecht**. Dort ein
        # senkrechtes Rohr anzusetzen gibt gleich am Anfang einen Knick
        # von 75 Grad, und das Ganze sackt ab wie eine krumme Wurst -
        # genau so sah es vorher aus. Der Viertelkreis laeuft darum von
        # 180 nach 270 Grad: links kommt das Rohr senkrecht herein,
        # unten geht es waagerecht hinaus.
        mitte, r, b = np.array([0.62, 0.74]), 0.42, 0.115
        ecken = [math.radians(g) for g in (180, 210, 240, 270)]
        pts = [(mitte[0] + r * math.cos(t), mitte[1] + r * math.sin(t))
               for t in ecken]
        _rohr(ax, [(pts[0][0], 1.00)] + pts + [(0.99, pts[-1][1])], r=0.0,
              breite=b, ecken="miter")
        for t in ecken:
            p = (mitte[0] + r * math.cos(t), mitte[1] + r * math.sin(t))
            _naht(ax, p, (-math.sin(t), math.cos(t)), breite=b)

    elif art == "knickstoss":
        # Zwei gerade Rohre, EINE Naht, ein leichter Knick. Der Unterschied
        # zum Segment-Bogen daneben: dort viele Stuecke um eine Kurve, hier
        # genau zwei an einem Stoss. Darum spitze Ecke ohne Radius und die
        # Naht als einziges rotes Zeichen - sie ist der ganze Vorgang.
        #
        # Der Knick ist mit rund 24 Grad viel groesser gezeichnet als in
        # Wirklichkeit (dort sind es zwei bis zehn). Bei vier Grad saehe die
        # Kachel aus wie ein gerades Rohr, und das Bild soll zeigen, worum
        # es geht, nicht massstaeblich sein.
        ecke = (0.44, 0.26)
        bahn = [(-0.04, 0.26), ecke, (0.96, 0.26 + 0.46)]
        _rohr(ax, bahn, r=0.0, ecken="miter")
        # Naht in der Winkelhalbierenden - genau so steht der Schnitt auch
        # am Rohr.
        import numpy as _np
        v1 = _np.array(ecke) - _np.array(bahn[0], dtype=float)
        v2 = _np.array(bahn[2], dtype=float) - _np.array(ecke)
        v1, v2 = v1 / _np.linalg.norm(v1), v2 / _np.linalg.norm(v2)
        _naht(ax, ecke, tuple((v1 + v2) / _np.linalg.norm(v1 + v2)),
              breite=_BREITE * 1.12)
        _winkelmass(ax, ecke, (1.0, 0.0), tuple(v2), "\u03b1", r=0.24)

    elif art in ("stutzen", "stutzen_schraeg", "verschneidung"):
        # Der Stutzen wird **unter** dem Hauptrohr gezeichnet und vom
        # Hauptrohr ueberdeckt. Sonst sieht man seine runde Endkappe
        # mitten im Hauptrohr liegen - als steckte ein Stopfen drin.
        #
        # Der Durchmesser ist der Unterschied, nicht der Winkel: ein
        # Stutzen ist duenn auf dick und wird aufgesattelt, eine
        # Verschneidung sind zwei gleich dicke Rohre.
        b_haupt, y_haupt = 0.22, 0.26
        if art == "stutzen":
            ziel, b_st, x0 = (0.50, 0.99), 0.140, 0.50
        elif art == "stutzen_schraeg":
            ziel, b_st, x0 = (0.88, 0.97), 0.125, 0.34
        else:
            ziel, b_st, x0 = (0.90, 0.90), 0.215, 0.38
        fuss = (x0, y_haupt)
        _rohr(ax, [fuss, ziel], breite=b_st, z=1)
        _rohr(ax, [(-0.04, y_haupt), (1.04, y_haupt)], breite=b_haupt, z=8)
        # Sattelnaht genau da, wo der Stutzen oben aus dem Hauptrohr
        # kommt - dick genug, um als Naht durchzugehen.
        d = np.array(ziel, dtype=float) - np.array(fuss, dtype=float)
        d = d / np.linalg.norm(d)
        oben = y_haupt + b_haupt / 2.0
        sitz = np.array(fuss, dtype=float) + d * ((oben - y_haupt) / d[1])
        halb = (b_st / 2.0) / max(d[1], 0.45)
        th = np.linspace(0.0, math.pi, 40)
        ax.plot(sitz[0] - halb * np.cos(th),
                sitz[1] - b_st * 0.32 * np.sin(th),
                color=MARKE, lw=4.0, zorder=20)

    elif art == "spalt":
        links = [(-0.06, 0.52), (0.45, 0.52)]
        rechts = [(0.60, 0.62), (1.06, 0.45)]
        for bahn in (links, rechts):
            _rohr(ax, bahn, breite=0.23, kappe="butt")
            # ueber den Glanzstreifen, sonst verschwindet sie darin
            ax.plot([bahn[0][0], bahn[1][0]], [bahn[0][1], bahn[1][1]],
                    color="#64748b", lw=1.1, ls=(0, (7, 3, 1, 3)),
                    zorder=20)
        for a, b in (((0.455, 0.590), (0.592, 0.590)),
                     ((0.455, 0.420), (0.622, 0.420))):
            ax.annotate("", b, a, arrowprops=dict(arrowstyle="<|-|>",
                                                  color=MARKE, lw=3.2),
                        zorder=21)

    elif art == "gewicht":
        # Rohr **im Schnitt**: oben und unten die Wand, dazwischen das
        # Wasser.
        mittig, aussen, wand = 0.62, 0.21, 0.075
        ax.fill_between([0.05, 0.95], mittig - aussen + wand,
                        mittig + aussen - wand, color=WASSER, zorder=2)
        for vz in (+1, -1):
            _rohr(ax, [(0.05, mittig + vz * (aussen - wand / 2)),
                       (0.95, mittig + vz * (aussen - wand / 2))],
                  breite=wand, kappe="butt", z=4)
        for x in (0.05, 0.95):
            ax.plot([x, x], [mittig - aussen, mittig + aussen],
                    color=STAHL, lw=1.6, zorder=12)
        ax.text(0.5, 0.01, "kg \u00b7 l", color=STAHL, fontsize=19,
                fontweight="bold", ha="center", va="bottom", zorder=12)

    else:
        # Lieber ein sichtbares Fragezeichen als eine leere Kachel: dann
        # faellt beim Hinsehen auf, dass ein Bild fehlt.
        ax.text(0.5, 0.45, "?", color=MARKE, fontsize=30, ha="center",
                va="center", fontweight="bold")


def kachel_png(art: str, px: int = 320) -> bytes:
    """Ein Rohrbild als PNG-Bytes. `art` ist einer der Schluessel oben."""
    zoll = 3.2
    fig = plt.figure(figsize=(zoll, zoll * 0.60), dpi=px / zoll)
    fig.patch.set_alpha(0.0)                     # traegt den Seitenhintergrund
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    # Etwas Luft am Rand, damit die Rohrbreite nicht angeschnitten wird.
    ax.set_xlim(-0.06, 1.06)
    ax.set_ylim(-0.04, 1.10)
    _zeichne(ax, art)
    puffer = io.BytesIO()
    fig.savefig(puffer, format="png", transparent=True)
    plt.close(fig)
    return puffer.getvalue()
