import math
import pandas as pd
from typing import Dict, Any

def zahl(wert, stellen=1, einheit=""):
    """Eine Zahl so schreiben, wie sie auf dem Zettel steht: mit Komma.

    Die Kennzahlen zeigten bisher "707.1 mm" mit Punkt, waehrend Zeichnung
    und Stueckliste daneben "707,1" schreiben. Auf einem deutschen Bauzettel
    ist der Punkt der TAUSENDERTRENNER - "1.131" liest sich als elfhundert,
    nicht als eins Komma eins. Zwei Schreibweisen auf einem Blatt sind keine
    Schoenheitsfrage, sondern eine Fehlerquelle beim Anreissen.

    Einen Tausendertrenner setzt diese Funktion mit Absicht NICHT: genau der
    waere die Zweideutigkeit, die hier vermieden werden soll. 12000 bleibt
    "12000", so wie es auch an der Masslinie steht.

    Nachkommanullen bleiben stehen ("707,0"): sie sagen, auf welche Stelle
    gerechnet wurde, und eine Spalte untereinander liest sich leichter.
    Eine Zahl, die nur durch Runden negativ ist ("-0,0"), wird zu "0,0" -
    ein Minus vor einem Mass laesst am Rohr an einen Fehler denken.
    """
    try:
        w = float(wert)
    except (TypeError, ValueError):
        return str(wert)
    if w != w or w in (float("inf"), float("-inf")):
        return str(wert)
    t = "%.*f" % (int(stellen), w)
    if t.lstrip("-").strip("0.") == "":
        t = t.lstrip("-")                 # "-0.0" ist am Rohr eine Null
    t = t.replace(".", ",")
    return t + (" " + einheit if einheit else "")

# Kennung vor der Nahtnummer. Steht hier an einer Stelle, weil das von Firma
# zu Firma anders heisst - frueher "WF", dann "GW", bei uns "SN".
# Dieselbe Kennung wie im Rohrbuch: die Nahtnummer auf der Iso und die
# Zeile in der Schweissnahtliste muessen gleich heissen, sonst ordnet
# sie beim Abhaken niemand einander zu.
NAHT_KENNUNG = "SN"


class PipeCalculator:
    PN_MAP = {
        "PN 16": "_16",
        "PN 10": "_10",
        "PN 6": "_10",
        "PN 25": "_16", 
        "PN 40": "_16" 
    }

    def __init__(self, df: pd.DataFrame): self.df = df
    
    def get_row(self, dn: int) -> pd.Series:
        row = self.df[self.df['DN'] == dn]
        return row.iloc[0] if not row.empty else self.df.iloc[0]
        
    def get_deduction(self, f_type: str, dn: int, pn: str, angle: float = 90.0) -> float:
        row = self.get_row(dn)
        suffix = self.PN_MAP.get(pn, "_10")
        
        if "Bogen 90°" in f_type: return float(row['Radius_BA3'])
        if "Bogen" in f_type or "Zuschnitt" in f_type:
            return float(row['Radius_BA3']) * math.tan(math.radians(angle / 2))
        if "Flansch" in f_type: return float(row[f'Flansch_b{suffix}'])
        if "T-Stück" in f_type: return float(row['T_Stueck_H'])
        if "Reduzierung" in f_type: return float(row['Red_Laenge_L'])
        return 0.0
        
    def calculate_bend_details(self, dn: int, angle: float) -> Dict[str, float]:
        """Vorbau und Abwicklung eines Bogens.

        Der Vorbau ist der Weg von der Schnittkante bis dahin, wo sich die
        beiden Rohrachsen treffen: r * tan(Winkel/2).

        Bei 180 Grad treffen sie sich nie - die Achsen laufen parallel.
        Die Formel kennt das nicht und liefert trotzdem eine Zahl, weil
        tan(90 Grad) im Rechner nicht unendlich wird, sondern rund
        1,6 * 10^16. Die App hat daraus bei DN 100 einen Vorbau von
        2.482.348.381.685.696.000,0 mm gemacht und ihn hingeschrieben wie
        ein Mass. Darum hier eine Grenze: lieber eine klare Auskunft als
        eine Zahl, die aussieht wie eine Antwort.
        """
        a = float(angle)
        if not 0.0 < a < 180.0:
            return {"error": "Bogenwinkel zwischen 0 und 180 Grad. Bei genau "
                             "180 Grad (U-Bogen) laufen die Achsen parallel - "
                             "dort gibt es keinen Vorbau, sondern das "
                             "Mittenmass 2 x Radius."}
        row = self.get_row(dn)
        r = float(row['Radius_BA3'])
        da = float(row['D_Aussen'])
        rad = math.radians(a)
        vorbau = r * math.tan(rad / 2)
        out = {"vorbau": vorbau,
               "bogen_aussen": (r + da / 2) * rad,
               "bogen_mitte": r * rad,
               "bogen_innen": (r - da / 2) * rad}
        if vorbau > 5.0 * r:
            # Ab rund 159 Grad. Gerechnet stimmt es, gebaut wird so nichts.
            # Die Warnung gehoert hierher und nicht in die Oberflaeche: so
            # bekommt sie jeder, der rechnet, und ein Test kommt daran.
            out["warnung"] = ("Der Vorbau ist das %s-fache des Bogenradius "
                              "(%s mm). Gerechnet stimmt das, aber als "
                              "Formteil gibt es so einen Bogen nicht - pruef "
                              "den Winkel."
                              % (zahl(vorbau / r, 0), zahl(vorbau, 0)))
        return out
        
    def calculate_branch_development(self, dn_haupt: int, dn_stutzen: int,
                                    num_stations: int = 24,
                                    beta_deg: float = 0.0,
                                    offset_e: float = 0.0) -> Dict[str, Any]:
        """Abwicklung (Sattelschnitt) für einen aufgesetzten Stutzen (Set-on) —
        Maße auf Basis der Außendurchmesser.

        Standardfall (beta_deg = 0, offset_e = 0): rechtwinklig und mittig.
        beta_deg : Anstellwinkel der Stutzenachse aus der Senkrechten (0..70°).
        offset_e : seitlicher Versatz der Stutzenachse zur Hauptrohrachse (mm).

        phi = 0 ist der Punkt am Rohrscheitel (in Richtung der Hauptrohrachse).
        Bedingung "Punkt liegt auf dem Hauptrohrmantel":
          (e + r*sin(phi))^2 + (zeta*cos(b) - r*cos(phi)*sin(b))^2 = R^2
          -> zeta(phi) = ( r*cos(phi)*sin(b)
                           + sqrt(R^2 - (e + r*sin(phi))^2) ) / cos(b)
        Fuer b = 0, e = 0:  zeta(phi) = sqrt(R^2 - (r*sin(phi))^2)   (Standardfall)

        Stutzen-Schablone (Massband um den Stutzen):
          Umfangsmass  s(phi) = r*phi                     (0 .. 2*pi*r)
          Abtrag       h(phi) = zeta_max - zeta(phi)      (ab Anreisslinie im
                                                           tiefsten Punkt / Scheitel)
        Ausschnitt Hauptrohr:
          Umfangsmass  u(phi) = R*asin((e + r*sin(phi)) / R)   (ab Rohrscheitel)
          Achsmass     a(phi) = r*cos(phi)
        """
        R = float(self.get_row(dn_haupt)['D_Aussen']) / 2.0
        r = float(self.get_row(dn_stutzen)['D_Aussen']) / 2.0
        e = float(offset_e)
        b = math.radians(max(0.0, min(70.0, beta_deg)))
        if abs(e) + r > R:
            return {"error": "Stutzen (+ Versatz) größer als Hauptrohr – kein Sattelschnitt möglich."}

        n = max(8, int(num_stations))
        branch_circ = 2 * math.pi * r
        cb = math.cos(b)

        def zeta(phi):
            disc = R ** 2 - (e + r * math.sin(phi)) ** 2
            if disc < 0:
                return None
            return (r * math.cos(phi) * math.sin(b) + math.sqrt(disc)) / cb

        # zeta_max über eine feine Abtastung
        zmax = max(v for v in (zeta(2 * math.pi * k / 360) for k in range(360)) if v is not None)

        dev_s, dev_h, hole_u, hole_a, stations = [], [], [], [], []
        for i in range(n + 1):                     # inkl. Schlusspunkt (= Start)
            phi = 2 * math.pi * i / n
            zt = zeta(phi)
            if zt is None:
                zt = 0.0
            s = r * phi
            h = zmax - zt
            y = e + r * math.sin(phi)
            u = R * math.asin(max(-1.0, min(1.0, y / R)))
            a = r * math.cos(phi)
            dev_s.append(s); dev_h.append(h)
            hole_u.append(u); hole_a.append(a)
            if i < n:
                stations.append({
                    "Nr": i,
                    "Winkel": f"{zahl(math.degrees(phi), 0)}°",
                    "Umfangsmaß s (mm)": round(s, 1),
                    "Abtrag h (mm)": round(h, 2),
                })

        h_max = max(dev_h)
        return {
            "R": R, "r": r, "branch_circ": branch_circ, "h_max": h_max,
            "beta_deg": math.degrees(b), "offset_e": e,
            "num_stations": n, "stations": stations,
            "dev_s": dev_s, "dev_h": dev_h, "hole_u": hole_u, "hole_a": hole_a,
        }

    # ---------------------------------------------- Rohr-Verschneidung -------
    def calculate_equal_pipe_miter(self, dn: int, axis_angle_deg: float,
                                   num_stations: int = 24,
                                   mode: str = "Abzweig / Lateral") -> Dict[str, Any]:
        """Verschneidung zweier Rohre mit GLEICHEM Durchmesser.

        axis_angle_deg : Winkel zwischen den Rohrachsen (90° = rechtwinkliger
                         Abzweig).

        Die beiden Faelle sind geometrisch NICHT dasselbe, auch wenn das
        frueher hier so gerechnet wurde:

        'Y symmetrisch' - die zwei Rohre stossen stumpf gegeneinander. Der
          Schnitt liegt in der Winkelhalbierenden-Ebene und ist damit wirklich
          EBEN: eine Gehrung, Neigung (180-a)/2 zur Querschnittsebene.
          (Frueher wurde hier a/2 angezeigt - also das Gegenstueck. Die
          Schablone stimmte, die Zahl daneben nicht.)

        'Abzweig / Lateral' - ein Rohr wird auf das durchgehende aufgesetzt.
          Hier ist der Schnitt KEINE Gehrung, sondern ein SATTEL aus zwei
          Ebenenstuecken. Nachgerechnet aus der Zylinderbedingung
          |P|^2 - (P·d)^2 = r^2: es gibt zwei Loesungsebenen,
              z = + r cos(phi) · cot(a/2)   und   z = - r cos(phi) · tan(a/2),
          und das Rohr wird von beiden so weit gekuerzt, wie noetig - also
          gilt je Umfangswinkel die weiter innen liegende. Dadurch hat die
          Kurve bei 90 Grad Umfang einen Knick, den eine einzelne Kosinuslinie
          nicht hat. Frueher lief hier eine glatte Linie durch, die bei
          DN 300 und 120 Grad den doppelten Abtrag auswies (561 statt 280 mm) -
          wer danach angerissen hat, hat zu viel weggeschnitten. Nur bei genau
          90 Grad fallen beide Ebenen zusammen, dort stimmte es.
        """
        r = float(self.get_row(dn)['D_Aussen']) / 2.0
        a = float(axis_angle_deg)
        if not 1.0 < a < 179.0:
            return {"error": "Achswinkel muss zwischen 1° und 179° liegen."}

        circ = 2 * math.pi * r
        n = max(8, int(num_stations))
        eben = bool(mode.startswith("Y"))

        if eben:
            miter = (180.0 - a) / 2.0           # Saegeblatt-Neigung je Rohr
            amp = r * math.tan(math.radians(miter))
            # phi = 0 an der Ferse: dort wird nichts weggenommen.
            def _h(phi):
                return amp * (1.0 - math.cos(phi))
            h_peak = 2.0 * amp
            null_punkt = "Ferse"
        else:
            miter = None                        # ein Sattel hat keine Gehrung
            c = r / math.tan(math.radians(a / 2.0))
            d = r * math.tan(math.radians(a / 2.0))
            # Dieselbe Zaehlweise wie bei der Stutzen-Abwicklung nebenan:
            # h = 0 dort, wo am MEISTEN weggenommen wird (Ferse, phi = 0,
            # in Richtung der Hauptrohrachse), und h waechst zur Zunge hin.
            # Angerissen wird mit einer Linie rundum, von der aus h Richtung
            # Rohrende abgetragen wird - unter der Kurve bleibt das Rohr
            # stehen. Bei 90 Grad und gleichem Durchmesser muss dabei genau
            # dasselbe herauskommen wie beim Stutzen-Rechner; das prueft ein
            # Test Station fuer Station nach.
            hoch = max(c, d)

            def _h(phi):
                cf = math.cos(phi)
                return hoch - max(c * cf, -d * cf)
            h_peak = hoch
            null_punkt = "Ferse"

        dev_s, dev_h, stations = [], [], []
        for i in range(n + 1):
            phi = 2 * math.pi * i / n
            s = r * phi
            h = _h(phi)
            dev_s.append(s); dev_h.append(h)
            if i < n:
                stations.append({
                    "Nr": i, "Winkel": f"{zahl(math.degrees(phi), 0)}°",
                    "Umfangsmaß s (mm)": round(s, 1), "Abtrag h (mm)": round(h, 2),
                })
        return {"r": r, "circ": circ, "miter_angle": miter,
                "eben": eben, "null_punkt": null_punkt,
                "h_peak": h_peak, "num_stations": n,
                "dev_s": dev_s, "dev_h": dev_h, "stations": stations, "mode": mode}

    # ---------------------------------------------- Passstück 3D ------------
    @staticmethod
    def calculate_spool_3d(dx: float, dy: float, dz: float,
                           elbow_deg: float = 45.0) -> Dict[str, Any]:
        """Passstück zwischen zwei im Raum vermessenen Anschlusspunkten.
        dx = Laenge (entlang der ersten Rohrachse), dy = Seite, dz = Höhe.

        Reiner Achsversatz (dy, dz) wird mit zwei gleichen Bögen (elbow_deg)
        überbrückt.  true_offset = sqrt(dy^2 + dz^2)
        """
        true_offset = math.sqrt(dy ** 2 + dz ** 2)
        space_diag = math.sqrt(dx ** 2 + dy ** 2 + dz ** 2)
        roll = math.degrees(math.atan2(dy, dz)) if true_offset > 1e-9 else 0.0
        g = math.radians(elbow_deg)
        out = {"true_offset": true_offset, "space_diag": space_diag,
               "roll_angle": roll, "elbow_deg": elbow_deg}
        if true_offset < 1e-6:
            out["travel"] = dx
            out["run"] = dx
            out["straight"] = True
            return out
        if elbow_deg <= 0 or elbow_deg >= 90:
            out["error"] = "Bogenwinkel zwischen 1° und 89°."
            return out
        travel = true_offset / math.sin(g)          # Mitte-Mitte der zwei Bögen
        run = true_offset / math.tan(g)             # Baulänge in Laufrichtung
        out.update({"travel": travel, "run": run, "straight": False,
                    "run_vs_dx": dx - run})         # verbleibende gerade Länge auf der dx-Achse
        return out

    def calculate_2d_offset(self, dn: int, offset: float, angle: float) -> Dict[str, float]:
        """Etage aus zwei Boegen, Winkel vorgegeben.

        Die Schwester calculate_2d_offset_fixed prueft ihre Eingaben seit
        jeher; hier fehlte das. Ein negativer Versprung lieferte lauter
        negative Masse, und eine Saegelaenge unter null stand da wie ein
        Mass - beides ohne ein Wort.
        """
        if offset <= 0:
            return {"error": "Versprung muss groesser als 0 sein."}
        if not 0.0 < angle < 90.000001:
            return {"error": "Fittingwinkel zwischen 0 und 90 Grad."}
        row = self.get_row(dn)
        r = float(row['Radius_BA3'])
        rad = math.radians(angle)
        hypotenuse = offset / math.sin(rad)
        run = offset / math.tan(rad)
        z_mass = r * math.tan(rad / 2)
        cut = hypotenuse - 2 * z_mass
        out = {"hypotenuse": hypotenuse, "run": run, "z_mass_single": z_mass,
               "cut_length": cut, "offset": offset, "angle": angle}
        if cut <= 0:
            out["warnung"] = ("Die beiden Boegen stossen zusammen - bei "
                              "diesem Versprung und Winkel bleibt kein Rohr "
                              "dazwischen. Flacheren Winkel waehlen oder "
                              "groesseren Versprung.")
        elif hypotenuse > 10.0 * offset:
            # Unter rund 5,7 Grad wird die Etage zehnmal so lang wie der
            # Versprung hoch ist. Gerechnet stimmt das, nur liegt dafuer kein
            # Formteil im Regal und selten so viel Platz in der Trasse.
            out["warnung"] = ("Bei %s Grad wird die Etage %s mal so lang wie "
                              "der Versprung hoch ist (%s mm fuer %s mm). "
                              "Pruef den Winkel."
                              % (zahl(angle, 1), zahl(hypotenuse / offset, 0),
                                 zahl(hypotenuse, 0), zahl(offset, 0)))
        return out
        
    # Standardwinkel, die als Formteil im Regal liegen. Wird ein Winkel
    # gerechnet, der knapp daneben liegt, ist der Hinweis darauf mehr wert
    # als die dritte Nachkommastelle: ein 44,8-Grad-Bogen muss geschnitten
    # werden, ein 45er nicht.
    STD_WINKEL = (11.25, 15.0, 22.5, 30.0, 45.0, 60.0, 90.0)

    def _naechster_std(self, winkel: float):
        """Naechstliegender Standardwinkel und der Abstand dorthin."""
        best = min(self.STD_WINKEL, key=lambda w: abs(w - winkel))
        return best, abs(best - winkel)

    def calculate_2d_offset_fixed(self, dn: int, offset: float,
                                  run: float) -> Dict[str, Any]:
        """Etage mit festem Einbaumass: Versatz **und** Laenge stehen fest,
        gesucht ist der Winkel.

        Die Umkehrung von `calculate_2d_offset`. Auf der Baustelle der
        haeufigere Fall: der Anschluss sitzt, wo er sitzt, und der Platz
        dazwischen ist auch vorgegeben - man kann sich den Winkel nicht
        aussuchen. Dann will man wissen, ob ein Formteil aus dem Regal
        passt oder ob geschnitten werden muss.

        offset = Versatz quer zur Laufrichtung (Ecke zu Ecke)
        run    = Lauf in Laufrichtung (Ecke zu Ecke)
        """
        row = self.get_row(dn)
        r = float(row['Radius_BA3'])
        if offset <= 0:
            return {"error": "Versatz muss groesser als 0 sein."}
        if run <= 0:
            return {"error": "Laenge muss groesser als 0 sein - fuer Laenge 0 "
                             "ist es ein Vollversatz mit zwei 90ern."}
        winkel = math.degrees(math.atan2(offset, run))
        rad = math.radians(winkel)
        hypotenuse = math.hypot(offset, run)
        z_mass = r * math.tan(rad / 2)
        cut = hypotenuse - 2 * z_mass
        std, abstand = self._naechster_std(winkel)
        out = {"angle": winkel, "hypotenuse": hypotenuse, "run": run,
               "offset": offset, "z_mass_single": z_mass, "cut_length": cut,
               "std_angle": std, "std_delta": abstand,
               # Welche Laenge braeuchte es, damit der Standardwinkel passt?
               # Das ist die Zahl, mit der man zum Planer geht.
               "run_fuer_std": offset / math.tan(math.radians(std))
                               if std < 90.0 else 0.0}
        if cut <= 0:
            out["warnung"] = ("Die beiden Boegen stossen zusammen - bei "
                              "DN %d und %s Grad braucht es mindestens "
                              "%.0f mm Rohrweg, vorhanden sind %.0f mm."
                              % (dn, zahl(winkel, 1), 2 * z_mass, hypotenuse))
        return out

    def calculate_full_offset_90(self, dn: int, offset: float,
                                 luft: float = 0.0) -> Dict[str, Any]:
        """Vollversatz: der Sprung wird mit **zwei 90-Grad-Boegen**
        ueberbrueckt, die Leitung laeuft danach parallel weiter.

        Der Grenzfall der Etage - 90 Grad statt eines schraegen Winkels.
        Lauf null, also gar kein Platz in Laufrichtung noetig; dafuer
        frisst der Versatz zweimal den vollen Bogenradius.

        Praktisch ist vor allem die Mindestangabe: unter 2 x R plus Luft
        stossen die beiden Boegen zusammen, da hilft kein Rechnen mehr.
        """
        row = self.get_row(dn)
        r = float(row['Radius_BA3'])
        # tan(45 Grad) = 1, darum ist das Z-Mass hier genau der Radius.
        z_mass = r
        minimum = 2 * z_mass + luft
        cut = offset - 2 * z_mass
        out = {"offset": offset, "angle": 90.0, "hypotenuse": offset,
               "run": 0.0, "z_mass_single": z_mass, "cut_length": cut,
               "minimum": minimum, "luft": luft}
        if offset < minimum:
            out["warnung"] = ("Versatz zu klein: bei DN %d stossen zwei "
                              "90er unter %.0f mm zusammen (2 x Radius "
                              "%.0f mm%s)."
                              % (dn, minimum, r,
                                 " plus %.0f mm Luft" % luft if luft else ""))
        return out

    def calculate_rolling_offset_fixed(self, dn: int, hoehe: float,
                                       seite: float,
                                       lauf: float) -> Dict[str, Any]:
        """Verdrehte Etage mit festem Einbaumass: Hoehe, Seite und Laenge
        stehen fest, gesucht sind Bogenwinkel und Verdrehung.

        Dieselbe Umkehrung wie bei der flachen Etage, nur im Raum. Der
        wahre Versatz ist die Diagonale aus Hoehe und Seite - erst der
        geht in den Winkel ein, nicht die beiden Einzelmasse.
        """
        row = self.get_row(dn)
        r = float(row['Radius_BA3'])
        versatz = math.hypot(hoehe, seite)
        if versatz <= 0:
            return {"error": "Hoehe und Seite sind beide null - das ist "
                             "ein gerades Rohr, keine Etage."}
        if lauf <= 0:
            return {"error": "Laenge muss groesser als 0 sein - fuer Laenge 0 "
                             "ist es ein Vollversatz mit zwei 90ern."}
        winkel = math.degrees(math.atan2(versatz, lauf))
        rad = math.radians(winkel)
        raumdiagonale = math.hypot(versatz, lauf)
        z_mass = r * math.tan(rad / 2)
        cut = raumdiagonale - 2 * z_mass
        # Dieselbe Zaehlweise wie in calculate_spool_3d: 0 Grad = rein
        # nach oben, 90 Grad = rein zur Seite.
        verdrehung = math.degrees(math.atan2(seite, hoehe))
        std, abstand = self._naechster_std(winkel)
        out = {"angle": winkel, "roll_angle": verdrehung,
               "true_offset": versatz, "hypotenuse": raumdiagonale,
               "run": lauf, "hoehe": hoehe, "seite": seite,
               "z_mass_single": z_mass, "cut_length": cut,
               "std_angle": std, "std_delta": abstand}
        if cut <= 0:
            out["warnung"] = ("Die beiden Boegen stossen zusammen - noetig "
                              "waeren mindestens %.0f mm Rohrweg, "
                              "vorhanden sind %.0f mm."
                              % (2 * z_mass, raumdiagonale))
        return out

    def calculate_bend_cut(self, dn: int, ziel_winkel: float,
                           ausgang_winkel: float = 90.0) -> Dict[str, Any]:
        """Einen fertigen Bogen auf einen kleineren Winkel schneiden.

        Der Fall, der auf der Baustelle dauernd vorkommt: gebraucht wird
        ein 52er, im Container liegen nur 90er. Dann wird vom 90er der
        Ueberschuss abgeschnitten.

        Gerechnet wird der **Abtrag am Bogen selbst**, gemessen von der
        vorhandenen Stirnflaeche aus an Ruecken, Mitte und Bauch - also
        genau die drei Zahlen, die man zum Anreissen am Rohr braucht. Der
        Schnitt ist ein gerader Schnitt quer durchs Rohr; die drei Masse
        zusammen legen die Schnittebene fest.

        Mitgegeben wird ausserdem das neue Z-Mass, weil sich mit dem
        Winkel auch der Abzug an der Ecke aendert - wer den alten Abzug
        stehen laesst, saegt das Rohr daneben zu lang.
        """
        row = self.get_row(dn)
        r = float(row['Radius_BA3'])
        da = float(row['D_Aussen'])
        if not 0.0 < ziel_winkel < ausgang_winkel:
            return {"error": "Zielwinkel muss zwischen 0 und %g Grad "
                             "liegen." % ausgang_winkel}
        weg = ausgang_winkel - ziel_winkel
        wrad = math.radians(weg)
        zrad = math.radians(ziel_winkel)
        arad = math.radians(ausgang_winkel)
        return {
            "dn": dn, "radius": r, "od": da,
            "ausgang_winkel": ausgang_winkel, "ziel_winkel": ziel_winkel,
            "weg_winkel": weg,
            # Abtrag ab der vorhandenen Stirnflaeche
            "ab_ruecken": (r + da / 2.0) * wrad,
            "ab_mitte": r * wrad,
            "ab_bauch": (r - da / 2.0) * wrad,
            # Was vom Bogen stehen bleibt
            "rest_ruecken": (r + da / 2.0) * zrad,
            "rest_mitte": r * zrad,
            "rest_bauch": (r - da / 2.0) * zrad,
            # Abzug an der Ecke, vorher und nachher
            "z_alt": r * math.tan(arad / 2.0),
            "z_neu": r * math.tan(zrad / 2.0),
        }

    def calculate_segment_bend(self, dn: int, radius: float, num_segments: int, total_angle: float = 90.0) -> Dict[str, float]:
        """Segment-Bogen (Lobster Back).

        num_segments = Anzahl gerader Rohrstuecke im Bogen.
          -> Naehte        = num_segments - 1
          -> Knick je Naht = total_angle / (num_segments - 1)          (turn_per_weld)
          -> Saegeblatt-Neigung je Schnittflaeche = Knick / 2          (miter_angle)

        Ein Vollsegment (beidseitig geschnitten) ueberstreicht 'turn_per_weld',
        ein Endstueck (nur eine Seite geschnitten, andere gerade) die Haelfte davon.
        Alle Laengen sind Abwicklungsmasse an der Rohrkontur.
        """
        row = self.get_row(dn)
        od = float(row['D_Aussen'])
        if num_segments < 2:
            return {"error": "Mindestens 2 Segmente."}
        welds = num_segments - 1
        turn_per_weld = total_angle / welds
        miter_angle = turn_per_weld / 2.0
        t = math.tan(math.radians(miter_angle))
        return {
            "miter_angle": miter_angle, "turn_per_weld": turn_per_weld,
            "num_segments": int(num_segments), "num_welds": welds,
            "od": od, "radius": radius, "total_angle": total_angle,
            "mid_back": 2 * (radius + od / 2) * t,
            "mid_center": 2 * radius * t,
            "mid_belly": 2 * (radius - od / 2) * t,
            "end_back": (radius + od / 2) * t,
            "end_center": radius * t,
            "end_belly": (radius - od / 2) * t,
        }

    def calculate_miter_joint(self, dn: int, gehrung_deg: float,
                              stange_mm: float = 12000.0,
                              num_stations: int = 24) -> Dict[str, Any]:
        """Knickstoss: zwei gleiche Rohre, beide gegehrt, stumpf verschweisst.

        Der Richtungswechsel ohne Formteil - das, was sonst ein Bogen oder
        eine Biegemaschine macht. Jedes Rohr bekommt dieselbe Gehrung, dann
        werden sie zusammengeschweisst; der Knick ist die Summe beider.

        gehrung_deg : Neigung der Schnittflaeche zur Rohr-Querschnittsebene,
                      also der Winkel, den das Saegeblatt bekommt. Zwei Grad
                      je Rohr ergeben vier Grad Knick.

        Bei GLEICHEM Durchmesser ist dieser Schnitt wirklich EBEN - eine
        Gehrung, kein Sattel. Nachgerechnet aus dem Schnitt zweier Zylinder:
        die Schnittkurve liegt in der Winkelhalbierenden-Ebene. Darum laesst
        sich der Abtrag mit einer einzigen Kosinuslinie beschreiben.

        Der Zettel braucht drei Dinge:
          * den Abtrag von der Ferse (0) bis zur Zunge (Maximum),
          * Ruecken- und Bauchmass zum Achsmass - danach wird an der Saege
            angerissen, ohne Schablone,
          * was der Knick auf einer Stangenlaenge an Versatz bringt. Das ist
            die Zahl, nach der an der Trasse entschieden wird.
        """
        r = float(self.get_row(dn)['D_Aussen']) / 2.0
        g = float(gehrung_deg)
        if not 0.0 < g < 45.0:
            return {"error": "Gehrung je Rohr muss zwischen 0\u00b0 und 45\u00b0 "
                             "liegen (ueblich sind 1\u00b0 bis 5\u00b0)."}
        t = math.tan(math.radians(g))
        knick = 2.0 * g
        # Ab 45 Grad Knick biegt die Stange staerker ab, als sie lang ist -
        # "Versatz auf Stangenlaenge" sagt dann nichts mehr aus. Gedeckelt
        # wird nicht: die Zahl bleibt richtig, sie bekommt nur ein Wort dazu.
        versatz = float(stange_mm) * math.tan(math.radians(knick))
        warnung = None
        if knick >= 45.0:
            warnung = ("Bei %s Grad Knick an der Naht ist das kein flacher "
                       "Richtungswechsel mehr - der Versatz auf die Stange "
                       "wird groesser als die Stange lang ist. Fuer so einen "
                       "Winkel nimmt man einen Bogen oder einen Segmentbogen."
                       % zahl(knick, 1))
        n = max(8, int(num_stations))

        dev_s, dev_h, stations = [], [], []
        for i in range(n + 1):
            phi = 2 * math.pi * i / n
            s = r * phi
            h = r * t * (1.0 - math.cos(phi))   # 0 an der Ferse, 2rt an der Zunge
            dev_s.append(s)
            dev_h.append(h)
            if i < n:
                stations.append({
                    "Nr": i, "Winkel": f"{zahl(math.degrees(phi), 0)}\u00b0",
                    "Umfangsma\u00df s (mm)": round(s, 1),
                    "Abtrag h (mm)": round(h, 2),
                })
        return {
            "dn": int(dn), "r": r, "od": 2.0 * r, "circ": 2 * math.pi * r,
            "gehrung": g, "knick": knick,
            "abtrag": 2.0 * r * t,              # Ferse bis Zunge
            "halb": r * t,                      # Ruecken/Bauch zum Achsmass
            "stange": float(stange_mm),
            "versatz": versatz,
            "versatz_je_m": 1000.0 * math.tan(math.radians(knick)),
            "stoesse_90": math.ceil(90.0 / knick) if knick > 0 else 0,
            "num_stations": n, "dev_s": dev_s, "dev_h": dev_h,
            "stations": stations,
            **({"warnung": warnung} if warnung else {}),
        }

    @staticmethod
    def apply_tolerance_stack(cut_length: float, num_welds: int, shrinkage_per_weld: float = 2.0) -> dict:
        """
        Adjusts cut length to compensate for weld shrinkage.
        """
        total_compensation = num_welds * shrinkage_per_weld
        adjusted_length = cut_length + total_compensation
        
        return {
            "original": cut_length,
            "adjusted": adjusted_length,
            "compensation": total_compensation,
            "num_welds": num_welds,
            "shrinkage_per_weld": shrinkage_per_weld
        }


    def calculate_wedge_gap(self, dn: int, gaps: Dict[str, float]) -> Dict[str, Any]:
        """
        Calculates angular misalignment (wedge gap) and cutback values.
        gaps: {'12': float, '3': float, '6': float, '9': float}
        """
        row = self.get_row(dn)
        od = float(row['D_Aussen'])
        
        g12, g3, g6, g9 = gaps.get('12', 0), gaps.get('3', 0), gaps.get('6', 0), gaps.get('9', 0)
        
        # Calculate Vectors
        delta_v = g12 - g6  # Positive if 12 is larger (gap opens top)
        delta_h = g3 - g9   # Positive if 3 is larger (gap opens right)
        
        # Max Gap and Orientation
        max_diff = math.sqrt(delta_v**2 + delta_h**2)
        
        if max_diff == 0:
            return {"angle": 0.0, "max_gap": 0.0, "orientation": "N/A", "cut_data": []}

        # Angle of the pipe face tilt
        # tan(alpha) = max_diff / OD
        # alpha = arctan(max_diff / OD)
        angle_rad = math.atan(max_diff / od)
        angle_deg = math.degrees(angle_rad)
        
        # Orientation of the largest gap (High point of the cut needed)
        # We want to identify WHERE the gap is widest.
        # Atan2(y, x) -> (delta_h, delta_v) relative to standard math coordinates (0 at 3 o'clock)?
        # Let's map clock to degrees: 12=90, 3=0, 6=-90, 9=180
        # Wait, let's stick to Clock Face: 12 is Top.
        # Vector D = (delta_h, delta_v). 
        # Angle from 12 o'clock (Y-axis): atan2(x, y) = atan2(delta_h, delta_v)
        orientation_rad = math.atan2(delta_h, delta_v)
        orientation_deg = math.degrees(orientation_rad)
        if orientation_deg < 0: orientation_deg += 360
        
        # Convert degrees to Clock position roughly
        # 0 -> 12:00, 90 -> 3:00, 180 -> 6:00, 270 -> 9:00
        hrs = (orientation_deg / 30) 
        if hrs == 0: hrs = 12
        orientation_str = f"{int(hrs)}:{int((hrs%1)*60):02d} Uhr ({int(orientation_deg)}°)"
        
        # Calculate Cut Data for 8 points (every 45 degrees / 1.5 hours)
        # Point 0 is 12 o'clock. 
        # Gap at angle theta: G(theta) ~ Avg + (MaxDiff/2) * cos(theta - theta_max)
        # Cut needed C(theta) = G(theta) - G_min
        # This simplifies to: C(theta) = (MaxDiff/OD) * R * (1 - cos(theta - theta_max)) ?
        # Actually simpler: The cut Plane is tilted.
        # Height to remove h = tan(alpha) * distance_from_hinge
        # Hinge is at (orientation + 180).
        
        cut_data = []
        clock_labels = ["12:00", "01:30", "03:00", "04:30", "06:00", "07:30", "09:00", "10:30"]
        radius = od / 2
        
        # theta_max is the angle where measurement is largest (orientation_rad)
        # We start at 12:00 (angle = 0 relative to measuring vertical)
        # Let's use standard math: 12=90deg, 3=0deg.
        # orientation_rad was calc using atan2(dx, dy), so 0 is up (12), positive is CW (3).
        # wait, atan2(dx, dy):
        # if dx=0, dy=1 (12 larger): atan2(0, 1) = 0. Correct.
        # if dx=1, dy=0 (3 larger): atan2(1, 0) = 1.57 (90 deg). Correct.
        
        for i, label in enumerate(clock_labels):
            # angle of this point from 12:00 CW
            phi = math.radians(i * 45) 
            
            # The 'height' of the gap at this point relative to the center
            # Project vector (sin(phi), cos(phi)) onto gap vector direction?
            # Or simply:
            # Cut amount is proportional to distance from the "touching point" (gap min).
            # Gap min is at orientation + 180.
            
            # Distance from min-gap point along the axis of measuring:
            # It follows a cosine curve.
            # Max cut at orientation. Min cut (0) at orientation + 180.
            # cut = MaxDiff/2 * (1 + cos(phi - orientation)) ?
            # Let's check: at phi = orientation, cos(0)=1 -> MaxDiff. Correct.
            # at phi = orientation+180, cos(180)=-1 -> 0. Correct.
            
            cut_val = (max_diff / 2) * (1 + math.cos(phi - orientation_rad))
            
            # BUT: We derived MaxDiff from max_diff = sqrt(dV^2 + dH^2). 
            # This MaxDiff is the difference between Measuring Points (Diameter), not Radius.
            # If we cut the FULL face, the amplitude is MaxDiff * (Radius/Diameter) ? No.
            # If gap at 12 is 10 and 6 is 0. Delta V = 10. MaxDiff = 10.
            # Cut at 12 should be 10. Cut at 6 should be 0.
            # Formula: (10/2) * (1 + cos(0)) = 5 * 2 = 10. Correct.
            
            # Arc Length (Maßband) from 12:00 (Point 0)
            # Circumference = OD * pi
            # Arc = (Angle / 360) * Circumference
            arc_len = (od * math.pi) * (i * 45 / 360)
            
            cut_data.append({
                "Pos": label,
                "Maßband (mm)": round(arc_len, 0),
                "Abtrag (mm)": round(cut_val, 1)
            })
            
        return {
            "angle": round(angle_deg, 2),
            "max_gap": round(max_diff, 1),
            "orientation": orientation_str,
            "cut_data": cut_data,
            "od": od
        }

    # ------------------------------------------- Spool / Bauteilkette ------
    ROUTE_DIRS = {
        "N": (0.0, 1.0, 0.0), "S": (0.0, -1.0, 0.0),
        "O": (1.0, 0.0, 0.0), "W": (-1.0, 0.0, 0.0),
        "Hoch": (0.0, 0.0, 1.0), "Runter": (0.0, 0.0, -1.0),
    }

    # Enden je Bauteil: "S" = Schweissende, "F" = Flanschende,
    # "X" = geschlossen (nur als letztes Bauteil zulaessig).
    #   input : Laenge muss eingegeben werden (sonst aus der DN-Tabelle)
    #   turn  : aendert die Laufrichtung (Bogen)
    PART_SPEC = {
        "Rohr":                  {"ends": ("S", "S"), "input": True,  "turn": False},
        "Bogen 90":              {"ends": ("S", "S"), "input": False, "turn": True},
        # Versprung/Versatz: zwei gleiche Boegen + schraeges Rohr dazwischen.
        # Die Laufrichtung bleibt danach dieselbe, die Achse ist nur versetzt.
        "Versprung":             {"ends": ("S", "S"), "input": False, "turn": False},
        "Vorschweissflansch":    {"ends": ("S", "F"), "input": False, "turn": False},
        "Blindflansch":          {"ends": ("F", "X"), "input": False, "turn": False},
        "Armatur geschweisst":   {"ends": ("S", "S"), "input": True,  "turn": False},
        "Armatur mit Flanschen": {"ends": ("F", "F"), "input": True,  "turn": False},
        # Klappe in Zwischenflanschbauform: sitzt zwischen zwei Flanschen und
        # wird mit EINEM Satz langer Schrauben durchgespannt - zwei Dichtungen,
        # aber nur ein Schraubensatz.
        "Klappe":                {"ends": ("F", "F"), "input": True,  "turn": False},
        # Demontagestueck / Einbaustueck: laengenverstellbar, Flansche beidseitig
        "Demontagestueck":       {"ends": ("F", "F"), "input": True,  "turn": False},
        "T-Stueck":              {"ends": ("S", "S"), "input": False, "turn": False},
        "Reduzierung":           {"ends": ("S", "S"), "input": False, "turn": False},
        "Montagestoss":          {"ends": ("S", "S"), "input": False, "turn": False},
    }
    SPOOL_PARTS = list(PART_SPEC.keys())
    # Zwischenflansch-Bauform: wird zwischen zwei Flanschen eingespannt. Beide
    # Stoesse brauchen eine Dichtung, aber nur einen (laengeren) Schraubensatz.
    ZWISCHENFLANSCH = ("Klappe",)
    # Wie das eingetragene Mass zu lesen ist (nur bei Rohr sinnvoll):
    #   Rohrlaenge = fertige Saegelaenge, nichts wird abgezogen
    #   Achsmass   = Bezugspunkt zu Bezugspunkt der Nachbarn, Formteile werden
    #                abgezogen (Bogen = Eckpunkt, Flansch = Dichtflaeche,
    #                Armatur = Aussenflaeche, T-Stueck = Rohrmitte)
    # Achsmass zuerst: wer auf der Baustelle misst, misst von Mitte zu Mitte.
    # "Rohrlaenge" ist der bewusste Gegenfall - fertige Saegelaenge, kein Abzug.
    MASSARTEN = ["Achsmass", "Rohrlaenge"]
    # Bogenwinkel fuer den Versprung (zwei Boegen dieses Winkels)
    VERSPRUNG_WINKEL = [45, 30, 60, 22.5, 11.25]
    # Ein Bogen ohne Winkelangabe ist ein 90er - der Normalfall.
    BOGEN_WINKEL_STD = 90.0
    BRANCH_ARTEN = ["Fertig-T", "Anschweissstutzen"]
    BRANCH_ENDS = ["offenes Ende", "Vorschweissflansch", "Blindflansch",
                   "Anschluss geschweisst"]
    _BRANCH_END_SPEC = {                       # (Ende zur Rohrseite, Laenge-Art)
        "offenes Ende": ("-", None),
        "Vorschweissflansch": ("S", "flansch"),
        "Blindflansch": ("S", None),           # Blindflansch braucht Gegenflansch
        "Anschluss geschweisst": ("S", None),
    }

    # ---- Hilfsmasse je Bauteil und DN --------------------------------------
    def part_length(self, part, dn, eingabe=0.0, suffix="_16", winkel=None):
        """Baulaenge eines Bauteils in mm (Bogen: je Schenkel ab Eckpunkt).

        Beim Bogen ist der Schenkel ab Eckpunkt **R * tan(Winkel/2)** - das
        Vorbau- oder Z-Mass. Bei 90 Grad ist tan(45) = 1, darum ist es dort
        genau R; nur deshalb konnte hier frueher der Radius stehen. Bei einem
        flacheren Bogen wird der Schenkel deutlich kuerzer: ein DN 600 mit
        66 Grad hat 594 statt 914 mm. Wer den als 90er eintraegt, saegt sein
        Rohr je Bogenseite um 320 mm zu kurz.
        """
        row = self.get_row(dn)
        R = float(row["Radius_BA3"])
        if part == "Rohr":
            return max(0.0, float(eingabe or 0.0))
        if part == "Bogen 90":
            w = self.BOGEN_WINKEL_STD if winkel is None else float(winkel)
            return R * math.tan(math.radians(w / 2.0))
        if part == "Versprung":
            return 0.0                     # wird in build_spool gesondert gerechnet
        if part == "Vorschweissflansch":
            return float(row["Flansch_b%s" % suffix])
        if part == "Blindflansch":
            return HandbookCalculator.flange_thickness_c(int(dn))
        if part in ("Armatur geschweisst", "Armatur mit Flanschen",
                    "Klappe", "Demontagestueck"):
            return max(0.0, float(eingabe or 0.0))
        if part == "T-Stueck":
            return 2.0 * float(row["T_Stueck_H"])
        if part == "Reduzierung":
            return float(row["Red_Laenge_L"])
        return 0.0                                     # Montagestoss

    @staticmethod
    def _kreuz(a, b):
        return (a[1] * b[2] - a[2] * b[1],
                a[2] * b[0] - a[0] * b[2],
                a[0] * b[1] - a[1] * b[0])

    def _versprung(self, d, hoehe, seite, winkel_grad, dn, richtung=None):
        """Versprung/Versatz aus zwei gleichen Boegen und schraegem Rohr dazwischen.

        d        : aktuelle Laufrichtung (Einheitsvektor)
        hoehe    : Hoehenversprung in mm (+ = nach oben)
        seite    : Seitenversatz in mm (+ = nach links zur Laufrichtung)
        richtung : optional - wohin der Versatz geht. Senkrecht (Hoch/Runter)
                   legt die Hoehenrichtung fest, waagerecht (N/O/S/W) die
                   Seitenrichtung. Ohne Angabe gilt die alte Konvention.

        Liefert Rohrweg, Baulaenge in Laufrichtung, Verdrehung, Vorbau je Bogen,
        Saegelaenge des schraegen Rohrs und dessen Richtung.
        """
        if abs(d[2]) > 0.5:                          # senkrechter Lauf
            e_seite, e_hoehe = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)
        else:                                        # waagerechter Lauf
            e_seite = (-d[1], d[0], 0.0)             # z x d  -> nach links
            e_hoehe = (0.0, 0.0, 1.0)
        if richtung is not None:
            # Die gewaehlte Richtung setzt **nur ihre eigene** Achse. Sonst
            # kippt mit der Seite auch das Oben, und bei "Runter" hebt sich das
            # Vorzeichen doppelt auf (Achse zeigt runter und Wert negativ).
            if abs(richtung[2]) > 0.5:               # Hoch / Runter
                e_hoehe = richtung
                hoehe = abs(hoehe)                   # Richtung steckt in e_hoehe
            else:                                    # N / O / S / W
                e_seite = richtung
                seite = abs(seite)
                if abs(d[2]) > 0.5:
                    # Senkrechter Lauf: es gibt kein natuerliches Oben - die
                    # zweite Achse aus Laufrichtung und Seite ableiten.
                    e_hoehe = self._kreuz(d, e_seite)
        off = tuple(seite * e_seite[k] + hoehe * e_hoehe[k] for k in range(3))
        versatz = math.sqrt(sum(v * v for v in off))
        if versatz < 1e-6:
            return None
        g = math.radians(winkel_grad)
        travel = versatz / math.sin(g)               # Rohrweg Mitte-Mitte
        run = versatz / math.tan(g)                  # Baulaenge in Laufrichtung
        ou = tuple(v / versatz for v in off)
        d_diag = tuple(d[k] * math.cos(g) + ou[k] * math.sin(g) for k in range(3))
        R = float(self.get_row(dn)["Radius_BA3"])
        vorbau = R * math.tan(g / 2.0)
        return {"versatz": versatz, "travel": travel, "run": run,
                "roll": math.degrees(math.atan2(seite, hoehe)),
                "winkel": winkel_grad, "vorbau": vorbau,
                "saege": travel - 2.0 * vorbau, "d_diag": d_diag,
                "hoehe": hoehe, "seite": seite,
                # Die beiden Querachsen mitgeben: die Zeichnung braucht sie,
                # um den Versatz in Lauf, Seite und Hoehe zu zerlegen. Sie
                # hier abzuleiten geht nur bei waagerechtem Lauf gut - laeuft
                # das Rohr senkrecht, faellt die Zerlegung zusammen und die
                # Konstruktionsfigur hat keinen Lauf mehr.
                "e_hoehe": e_hoehe, "e_seite": e_seite}

    def build_spool(self, parts, dn_start, pn="PN 16", dir_start="O",
                    el_start=0.0, stock_len=6000.0, olet_h=30.0, branches=None,
                    count_ends=True, x_start=0.0, y_start=0.0,
                    werkstoff="P235GH", schedule="STD"):
        """Bauteilkette -> Geometrie, Stueckliste, Saegeliste, Pruefungen.

        parts : [{"Bauteil", "Mass (mm)", "Richtung", "DN"}]
                 - Mass  nur bei Rohr / Armatur noetig, sonst aus der DN-Tabelle
                 - Richtung nur bei Bogen (neue Laufrichtung)
                 - DN nur bei Reduzierung (neue Nennweite ab hier)
        branches : [{"An Bauteil", "Art", "DN", "Rohrlaenge (mm)", "Ende"}]

        Naehte und Flanschverbindungen ergeben sich aus den Stoessen zwischen
        benachbarten Bauteilen - nicht aus Annahmen je Bauteil.
        """
        warnings = []
        suffix = self.PN_MAP.get(pn, "_16")
        stock = float(stock_len) if stock_len and stock_len > 0 else 0.0

        def _stoss(cut):
            return max(0, math.ceil(cut / stock) - 1) if stock and cut > 0 else 0

        d_cur = self.ROUTE_DIRS.get(str(dir_start).strip(), (1.0, 0.0, 0.0))
        dn_cur = int(dn_start)

        items = []          # ausgewertete Bauteilzeilen
        for i, p in enumerate((parts or [])[:60]):
            part = p.get("Bauteil")
            part = str(part).strip() if not pd.isna(part) else ""
            if part not in self.PART_SPEC:
                continue
            spec = self.PART_SPEC[part]
            raw = p.get("Mass (mm)")
            raw = 0.0 if pd.isna(raw) else float(raw)

            # DN-Wechsel (Reduzierung)
            dn_new = p.get("DN")
            dn_new = None if pd.isna(dn_new) else int(dn_new)
            dn_for_part = dn_cur
            if part == "Reduzierung":
                if dn_new is None:
                    warnings.append(
                        "Zeile %d: Reduzierung ohne Ziel-DN - DN bleibt %d."
                        % (i + 1, dn_cur))
                elif dn_new == dn_cur:
                    warnings.append("Zeile %d: Reduzierung auf dieselbe DN." % (i + 1))
            elif dn_new is not None and dn_new != dn_cur:
                warnings.append(
                    "Zeile %d: DN wird nur bei einer Reduzierung ausgewertet." % (i + 1))

            if spec["input"] and raw <= 0:
                warnings.append(
                    "Zeile %d (%s): Mass fehlt - Bauteil wird uebersprungen."
                    % (i + 1, part))
                continue

            # Bogenwinkel: leer = 90 Grad. Gezeichnet wird die Ecke trotzdem
            # auf der Isometrie-Achse - ein 66-Grad-Bogen passt auf kein
            # Achsenraster. Auf der Zeichnung steht die echte Zahl, die
            # Richtung im Raum ist auf die Achse gerundet. Genau so wird es
            # auf Isometrien von Hand auch gemacht.
            bogen_w = None
            if part == "Bogen 90":
                bogen_w = p.get("Winkel")
                bogen_w = None if pd.isna(bogen_w) else float(bogen_w)
                if bogen_w is not None and not 1.0 <= bogen_w <= 179.0:
                    warnings.append(
                        "Zeile %d: Bogenwinkel muss zwischen 1 und 179 Grad "
                        "liegen - 90 Grad benutzt." % (i + 1))
                    bogen_w = None

            L = self.part_length(part, dn_for_part, raw, suffix, winkel=bogen_w)

            d_new = None
            if spec["turn"]:
                rn = p.get("Richtung")
                rn = str(rn).strip() if not pd.isna(rn) else ""
                d_new = self.ROUTE_DIRS.get(rn)
                if d_new is None:
                    warnings.append(
                        "Zeile %d (%s): neue Richtung fehlt - Bogen uebersprungen."
                        % (i + 1, part))
                    continue
                if d_new == d_cur:
                    warnings.append(
                        "Zeile %d: Bogen auf dieselbe Richtung - kein Richtungswechsel."
                        % (i + 1))

            # --- Versprung: zwei Boegen + schraeges Rohr ---------------
            vers = None
            if part == "Versprung":
                hoehe = raw                      # Spalte "Mass (mm)" = Hoehe
                seite = p.get("Seite (mm)")
                seite = 0.0 if pd.isna(seite) else float(seite)
                wnk = p.get("Winkel")
                wnk = 45.0 if pd.isna(wnk) else float(wnk)
                if not 5.0 <= wnk <= 85.0:
                    warnings.append("Zeile %d: Versprung-Winkel muss zwischen 5 und "
                                    "85 Grad liegen - 45 Grad benutzt." % (i + 1))
                    wnk = 45.0
                # Richtung sagt, wohin der Versatz geht. Parallel zur
                # Laufrichtung gibt es keinen Versatz - das wird gemeldet,
                # statt die Eingabe stillschweigend zu verschlucken.
                r_vers = self.ROUTE_DIRS.get(str(p.get("Richtung", "")).strip())
                if r_vers is not None and abs(sum(r_vers[k] * d_cur[k]
                                                  for k in range(3))) > 0.9:
                    warnings.append(
                        "Zeile %d: Versprung-Richtung zeigt in die Laufrichtung - "
                        "so entsteht kein Versatz. Angabe ignoriert." % (i + 1))
                    r_vers = None
                vers = self._versprung(d_cur, hoehe, seite, wnk, dn_for_part,
                                       richtung=r_vers)
                if vers is None:
                    warnings.append("Zeile %d: Versprung ohne Hoehe/Seite - "
                                    "uebersprungen." % (i + 1))
                    continue
                L = vers["vorbau"]             # Anteil je Seite bis zum Eckpunkt

            # Leer = Achsmass: das ist das Mass, das man am Bau nimmt. Die
            # Formteile werden dann abgezogen, ohne dass man daran denken muss.
            roh_mart = p.get("Massart")
            roh_mart = "" if pd.isna(roh_mart) else str(roh_mart).strip()
            mart = roh_mart if roh_mart in self.MASSARTEN else "Achsmass"
            if part != "Rohr":
                if roh_mart == "Achsmass":
                    warnings.append(
                        "Zeile %d (%s): 'Achsmass' gilt nur fuer Rohr - die "
                        "Baulaenge wird gerechnet." % (i + 1, part))
                mart = "Rohrlaenge"      # Baulaenge - da gibt es nichts abzuziehen

            items.append({"row": i + 1, "part": part, "len": L, "dn": dn_for_part,
                          "ends": spec["ends"], "turn": spec["turn"],
                          "d_in": d_cur, "d_out": d_new or d_cur,
                          "eingabe": raw, "massart": mart, "abzug": 0.0,
                          "abzug_vor": 0.0, "abzug_nach": 0.0,
                          "winkel": bogen_w, "vers": vers})
            if spec["turn"]:
                d_cur = d_new
            if part == "Reduzierung" and dn_new:
                dn_cur = dn_new

        if not items:
            return {"error": "Noch keine gueltigen Bauteile - Zeile anlegen "
                             "(Bauteil waehlen, bei Rohr/Armatur ein Mass eintragen)."}

        # ---- Achsmass -> Saegelaenge: Nachbar-Formteile abziehen ------------
        # Bezugspunkte: Bogen = Eckpunkt, Flansch = Dichtflaeche,
        # Armatur = Aussenflaeche, T-Stueck = Rohrmitte, Reduzierung = fernes Ende.
        # Was ein Nachbar zwischen seinem Bezugspunkt und dem Rohrende belegt:
        def _anteil(it):
            if it is None:
                return 0.0                       # Kettenende: Mass endet am Rohr
            if it["part"] in ("Rohr", "Montagestoss"):
                return 0.0                       # stumpf angeschweisst - kein Abzug
            if it["part"] == "T-Stueck":
                return it["len"] / 2.0           # Mitte -> Ende des Durchgangs
            if it["part"] == "Versprung":
                return it["vers"]["vorbau"]      # bis zum ersten Eckpunkt
            return it["len"]                     # Bogen R, Flansch M, Armatur FF
        for k, it in enumerate(items):
            if it["massart"] != "Achsmass":
                continue
            vor = items[k - 1] if k > 0 else None
            nach = items[k + 1] if k + 1 < len(items) else None
            # Beide Seiten getrennt merken: fuer die Saegelaenge zaehlt nur die
            # Summe, fuer den Anriss eines Stutzens aber die Vorderseite - der
            # Anriss zaehlt ab dem Achspunkt, angerissen wird auf dem
            # geschnittenen Rohr.
            it["abzug_vor"] = _anteil(vor)
            it["abzug_nach"] = _anteil(nach)
            ab = it["abzug_vor"] + it["abzug_nach"]
            it["abzug"] = ab
            it["len"] = it["eingabe"] - ab
            if it["len"] <= 0:
                warnings.append(
                    "Zeile %d: Achsmass %.0f mm ist kleiner als die Formteil-Abzuege "
                    "(%.0f mm) - so nicht baubar." % (it["row"], it["eingabe"], ab))
                it["len"] = 0.0

        # ---- Bauteile automatisch richtig herum einbauen -------------------
        # Ein Vorschweissflansch hat ein Schweiss- und ein Flanschende; je nach
        # Nachbarn muss er andersherum eingebaut werden. Beide Varianten fuer
        # das erste Bauteil durchrechnen und die mit weniger Fehlstoessen nehmen.
        def _orient(seq):
            fehl = 0
            for k in range(1, len(seq)):
                vor = seq[k - 1]["ends"][1]
                ea, eb = seq[k]["ends"]
                if ea != vor and eb == vor and "X" not in (ea, eb):
                    seq[k]["ends"] = (eb, ea)
                if seq[k]["ends"][0] != vor:
                    fehl += 1
            return fehl

        var_a = [dict(it) for it in items]
        fehl_a = _orient(var_a)
        var_b = [dict(it) for it in items]
        e0 = var_b[0]["ends"]
        if "X" not in e0 and e0[0] != e0[1]:
            var_b[0]["ends"] = (e0[1], e0[0])
        fehl_b = _orient(var_b)
        items = var_a if fehl_a <= fehl_b else var_b

        # ---- Stoesse pruefen und zaehlen ---------------------------------
        joints = []
        for a, b in zip(items, items[1:]):
            ea, eb = a["ends"][1], b["ends"][0]
            if ea == "X":
                warnings.append(
                    "Zeile %d: nach einem Blindflansch kann nichts mehr folgen."
                    % a["row"])
                joints.append(None)
            elif ea == eb == "S":
                joints.append("naht")
            elif ea == eb == "F":
                joints.append("flansch")
            else:
                warnings.append(
                    "Stoss Zeile %d/%d: %s trifft auf %s - dazwischen fehlt ein "
                    "Vorschweissflansch." % (a["row"], b["row"],
                                             "Schweissende" if ea == "S" else "Flanschende",
                                             "Schweissende" if eb == "S" else "Flanschende"))
                joints.append(None)

        # naehte wird weiter unten aus der Nahtliste abgeleitet - die Liste ist
        # die einzige Quelle, damit Summe und Liste nicht auseinanderlaufen.
        naehte = 0
        flanschverb = [(items[i]["dn"]) for i, j in enumerate(joints) if j == "flansch"]

        # freie Enden der Kette
        frei_a, frei_b = items[0]["ends"][0], items[-1]["ends"][1]
        offene = []
        if count_ends:
            if frei_a == "S":
                offene.append(("Anfang", "Anschlussnaht"))
            elif frei_a == "F":
                flanschverb.append(items[0]["dn"]); offene.append(("Anfang", "Flanschanschluss"))
            if frei_b == "S":
                offene.append(("Ende", "Anschlussnaht"))
            elif frei_b == "F":
                flanschverb.append(items[-1]["dn"]); offene.append(("Ende", "Flanschanschluss"))

        # ---- Geometrie: Segmente in Laufrichtung --------------------------
        segments = []
        seg_von, seg_bis = {}, {}          # Bauteil-Nr -> erster/letzter Segmentindex
        for it in items:
            seg_von[it["row"]] = len(segments)
            if it["part"] == "Versprung":
                v = it["vers"]
                for dd, ll in ((it["d_in"], v["vorbau"]),
                               (v["d_diag"], v["travel"]),
                               (it["d_in"], v["vorbau"])):
                    segments.append({"d": dd, "len": ll, "part": it["part"],
                                     "row": it["row"], "dn": it["dn"],
                                     "corner_after": False})
            elif it["turn"]:
                segments.append({"d": it["d_in"], "len": it["len"], "part": it["part"],
                                 "row": it["row"], "dn": it["dn"], "corner_after": True})
                segments.append({"d": it["d_out"], "len": it["len"], "part": it["part"],
                                 "row": it["row"], "dn": it["dn"], "corner_after": False})
            else:
                segments.append({"d": it["d_in"], "len": it["len"], "part": it["part"],
                                 "row": it["row"], "dn": it["dn"], "corner_after": False})
            seg_bis[it["row"]] = len(segments) - 1

        # ---- Wahre Lage im Raum (fuer Koordinaten und Nahtpositionen) -------
        pos = (float(x_start), float(y_start), float(el_start))
        for s in segments:
            s["p0"] = pos
            pos = tuple(pos[k] + s["d"][k] * s["len"] for k in range(3))
            s["p1"] = pos

        # ---- Abzweige ------------------------------------------------------
        by_row = {}
        for si, s in enumerate(segments):
            by_row.setdefault(s["row"], []).append(si)
        branch_out = []
        for b in (branches or [])[:20]:
            try:
                ref = int(b.get("An Bauteil"))
            except (TypeError, ValueError):
                continue
            L = b.get("Rohrlaenge (mm)")
            L = 0.0 if pd.isna(L) else float(L)
            dvn = str(b.get("Richtung", "")).strip()
            dv = self.ROUTE_DIRS.get(dvn)
            if ref not in by_row:
                warnings.append("Abzweig: Bauteil Nr. %s gibt es nicht." % b.get("An Bauteil"))
                continue
            if dv is None:
                warnings.append("Abzweig an Bauteil %d: Richtung fehlt." % ref)
                continue
            if L <= 0:
                warnings.append("Abzweig an Bauteil %d: Rohrlaenge fehlt." % ref)
                continue
            host = next(it for it in items if it["row"] == ref)
            art = str(b.get("Art", "")).strip()
            if art not in self.BRANCH_ARTEN:
                art = "Fertig-T"
            if art == "Fertig-T" and host["part"] != "T-Stueck":
                warnings.append(
                    "Abzweig an Bauteil %d: Fertig-T braucht ein T-Stueck in der Kette "
                    "(dort steht '%s')." % (ref, host["part"]))
            if art == "Anschweissstutzen" and host["part"] != "Rohr":
                warnings.append(
                    "Abzweig an Bauteil %d: Anschweissstutzen sitzt auf einem Rohr "
                    "(dort steht '%s')." % (ref, host["part"]))
            bdn = b.get("DN")
            bdn = host["dn"] if pd.isna(bdn) else int(bdn)
            if bdn > host["dn"]:
                warnings.append("Abzweig an Bauteil %d: DN %d ist groesser als das "
                                "Hauptrohr DN %d." % (ref, bdn, host["dn"]))
            end = str(b.get("Ende", "")).strip()
            if end not in self.BRANCH_ENDS:
                end = "offenes Ende"

            # Arm vom Anschlusspunkt bis zum Rohranfang des Abzweigs
            if art == "Fertig-T":
                arm = float(self.get_row(host["dn"])["T_Stueck_H"])
            else:
                arm = float(self.get_row(host["dn"])["D_Aussen"]) / 2.0 + max(0.0, olet_h)
            end_len = (self.part_length("Vorschweissflansch", bdn, 0.0, suffix)
                       if end == "Vorschweissflansch" else
                       self.part_length("Blindflansch", bdn, 0.0, suffix) if end == "Blindflansch" else 0.0)

            # Die Eingabe ist ein **Achsmass ab Oberkante Hauptrohr** bis zum
            # Bezugspunkt am Ende (Flanschflaeche), genau wie beim Hauptrohr.
            # Frueher war sie die nackte Rohrlaenge; auf der Zeichnung stand
            # dann eine Zahl, die keiner eingegeben hatte - beim DN 400 waren
            # allein 203 mm davon der halbe Rohrdurchmesser.
            ok = float(self.get_row(host["dn"])["D_Aussen"]) / 2.0
            stutzen_h = max(0.0, arm - ok)       # Hoehe ueber der Rohrwand
            mass_ok = L                          # was eingegeben wurde
            L = mass_ok - stutzen_h - end_len    # daraus die Saegelaenge
            if L < 0.0:
                warnings.append(
                    "Abzweig an Bauteil %d: Mass %.0f mm ab OK Rohr ist kleiner "
                    "als Stutzen (%.0f) und Endbauteil (%.0f) zusammen - so "
                    "bleibt kein Rohr uebrig."
                    % (ref, mass_ok, stutzen_h, end_len))
                L = 0.0

            # Anrissmass: wie weit ab Rohranfang wird der Stutzen aufgeschweisst?
            # Nur beim Anschweissstutzen auf einem Rohr sinnvoll - beim Fertig-T
            # steht die Lage schon durch die Stelle in der Kette fest.
            # Das Anrissmass zaehlt ab dem **Achspunkt** des Rohres - also ab
            # Bogenecke bzw. Flanschflaeche, genau wie das Rohrmass daneben.
            # Angerissen wird aber auf dem geschnittenen Rohr: dort liegt der
            # Stutzen um den Abzug der Vorderseite naeher am Ende. Diese
            # zweite Zahl geht in die Saegeliste.
            achs = host["len"] + host.get("abzug", 0.0)
            vorn = host.get("abzug_vor", 0.0)
            abst = b.get("Abstand (mm)")
            abst = None if pd.isna(abst) else float(abst)
            anriss, anriss_saege, t_pos = None, None, 0.5
            if abst is not None:
                if art != "Anschweissstutzen" or host["part"] != "Rohr":
                    warnings.append(
                        "Abzweig an Bauteil %d: 'Abstand' gilt nur fuer einen "
                        "Anschweissstutzen auf einem Rohr - Wert ignoriert." % ref)
                elif host["len"] <= 0:
                    pass
                elif not 0.0 <= abst <= achs:
                    warnings.append(
                        "Abzweig an Bauteil %d: Abstand %.0f mm liegt nicht auf dem "
                        "Rohr (0 - %.0f mm)." % (ref, abst, achs))
                else:
                    anriss = abst
            elif art == "Anschweissstutzen" and host["part"] == "Rohr" and host["len"] > 0:
                anriss = achs / 2.0              # ohne Angabe: Rohrmitte
            if anriss is not None:
                anriss_saege = anriss - vorn
                if anriss_saege < 0.0 or anriss_saege > host["len"]:
                    warnings.append(
                        "Abzweig an Bauteil %d: Anriss %.0f mm liegt im Bereich "
                        "des Nachbar-Formteils, nicht auf dem geschnittenen "
                        "Rohr (%.0f - %.0f mm ab Achspunkt)."
                        % (ref, anriss, vorn, vorn + host["len"]))
                    anriss_saege = min(max(anriss_saege, 0.0), host["len"])
                t_pos = anriss_saege / host["len"] if host["len"] > 0 else 0.5

            branch_out.append({"host_row": ref, "seg": by_row[ref][0], "art": art,
                               "dn": bdn, "d": dv, "dir": dvn, "arm": arm,
                               "ok": ok, "mass_ok": mass_ok,
                               "pipe": L, "end": end, "end_len": end_len,
                               "anriss": anriss,
                               "anriss_saege": anriss_saege, "t": t_pos})

        # T-Stueck in der Kette, zu dem keine Abzweig-Zeile gehoert. Das Teil
        # wird gebaut und bezahlt, aber ohne Richtung und Rohrlaenge weiss die
        # Zeichnung nicht, wohin der Abgang zeigt - sie malt dann nur den
        # Durchgang. Ohne diesen Hinweis sieht der Zettel vollstaendig aus,
        # und am Graben fehlt der halbe Abzweig.
        _t_hosts = {br["host_row"] for br in branch_out}
        for it in items:
            if it["part"] == "T-Stueck" and it["row"] not in _t_hosts:
                warnings.append(
                    "Bauteil %d ist ein T-Stueck ohne Abzweig-Zeile: Richtung "
                    "und Rohrlaenge des Abgangs fehlen - die Zeichnung zeigt "
                    "nur den Durchgang." % it["row"])

        # Flansche der Abzweige (die Naehte kommen aus der Nahtliste)
        for br in branch_out:
            if br["end"] == "Vorschweissflansch":
                flanschverb.append(br["dn"])
            elif br["end"] == "Blindflansch":
                warnings.append("Abzweig an Bauteil %d: Blindflansch braucht einen "
                                "Vorschweissflansch davor." % br["host_row"])

        # ---- Nahtliste: jede Naht mit Nummer, Lage und Art ----------------
        # Werkstatt- oder Baustellennaht: alles am Montagestoss und an den
        # freien Kettenenden gilt als Baustellennaht, der Rest als Werkstatt.
        nahtliste = []

        def _naht(seg_i, tt, art, dnw, feld, was, punkt=None, anker=None):
            """anker sagt der Zeichnung, wo die Naht sitzt:
            ("seg", Segmentindex, Anteil) oder ("br", Abzweigindex, mm ab Wurzel).
            Die Zeichnung ist gestaucht, darum reicht der wahre Punkt nicht."""
            if seg_i is None or not (0 <= seg_i < len(segments)):
                return
            if punkt is None:
                s = segments[seg_i]
                punkt = tuple(s["p0"][k] + (s["p1"][k] - s["p0"][k]) * tt
                              for k in range(3))
            nahtliste.append({"seg": seg_i, "t": tt, "art": art, "dn": dnw,
                              "feld": feld, "was": was, "p": punkt,
                              "anker": anker or ("seg", seg_i, tt)})

        montage_rows = {it["row"] for it in items if it["part"] == "Montagestoss"}
        if count_ends and frei_a in ("S", "F"):
            _naht(seg_von[items[0]["row"]], 0.0,
                  "Flanschverbindung" if frei_a == "F" else "Rundnaht",
                  items[0]["dn"], True, "Anschluss Anfang")
        for k, jt in enumerate(joints):
            if jt is None:
                continue
            a_it, b_it = items[k], items[k + 1]
            feld = a_it["row"] in montage_rows or b_it["row"] in montage_rows
            _naht(seg_bis[a_it["row"]], 1.0,
                  "Flanschverbindung" if jt == "flansch" else "Rundnaht",
                  a_it["dn"], feld, "%s / %s" % (a_it["part"], b_it["part"]))
        for it in items:
            if it["part"] == "Versprung":
                sd = seg_von[it["row"]] + 1          # das schraege Rohr
                _naht(sd, 0.0, "Rundnaht", it["dn"], False, "Bogen / Schraegrohr")
                _naht(sd, 1.0, "Rundnaht", it["dn"], False, "Schraegrohr / Bogen")
                for j in range(1, _stoss(it["vers"]["saege"]) + 1):
                    _naht(sd, j / (_stoss(it["vers"]["saege"]) + 1.0), "Rundnaht",
                          it["dn"], False, "Rohrstoss Schraegrohr")
            elif it["part"] == "Rohr" and stock and it["len"] > stock:
                n_st = _stoss(it["len"])
                for j in range(1, n_st + 1):
                    _naht(seg_von[it["row"]], j / (n_st + 1.0), "Rundnaht",
                          it["dn"], False, "Rohrstoss")
        for bi, br in enumerate(branch_out):
            s = segments[br["seg"]]
            tb = br.get("t", 0.5)
            def _bn(art_, dn_, feld_, was_, punkt_, mm_):
                _naht(br["seg"], tb, art_, dn_, feld_, was_, punkt_,
                      anker=("br", bi, mm_))
            wurzel = tuple(s["p0"][k] + (s["p1"][k] - s["p0"][k]) * tb
                           for k in range(3))
            if br["art"] == "Fertig-T":
                _bn("Rundnaht", s["dn"], False, "Fertig-T Durchgang 1", wurzel, 0.0)
                _bn("Rundnaht", s["dn"], False, "Fertig-T Durchgang 2", wurzel, 0.0)
            else:
                # Sattelnaht laeuft um das Abzweigrohr -> Abzweig-DN
                _bn("Rundnaht", br["dn"], False,
                    "Anschweissstutzen auf DN %s" % s["dn"], wurzel, 0.0)
            # Stutzen/T -> Abzweigrohr
            p_rohr = tuple(wurzel[k] + br["d"][k] * br["arm"] for k in range(3))
            _bn("Rundnaht", br["dn"], False, "Abzweigrohr angeschweisst",
                p_rohr, br["arm"])
            # Rohrstoesse im Abzweigrohr
            n_st = _stoss(br["pipe"])
            for j in range(1, n_st + 1):
                sj = br["arm"] + br["pipe"] * j / (n_st + 1.0)
                pj = tuple(wurzel[k] + br["d"][k] * sj for k in range(3))
                _bn("Rundnaht", br["dn"], False, "Rohrstoss Abzweig", pj, sj)
            s_end = br["arm"] + br["pipe"]
            p_ende = tuple(wurzel[k] + br["d"][k] * s_end for k in range(3))
            if br["end"] == "Vorschweissflansch":
                _bn("Rundnaht", br["dn"], False, "Abzweig / Vorschweissflansch",
                    p_ende, s_end)
                _bn("Flanschverbindung", br["dn"], True, "Abzweig Flanschanschluss",
                    tuple(wurzel[k] + br["d"][k] * (s_end + br["end_len"])
                          for k in range(3)), s_end + br["end_len"])
            elif br["end"] == "Anschluss geschweisst":
                _bn("Rundnaht", br["dn"], True, "Abzweig Anschluss", p_ende, s_end)
        if count_ends and frei_b in ("S", "F"):
            _naht(seg_bis[items[-1]["row"]], 1.0,
                  "Flanschverbindung" if frei_b == "F" else "Rundnaht",
                  items[-1]["dn"], True, "Anschluss Ende")
        # Nummern laufen der Leitung entlang, nicht in der Reihenfolge, in der
        # sie oben eingesammelt wurden. Abzweignaehte haengen sich hinter die
        # Stelle, an der der Abzweig sitzt.
        def _weg(n):
            art, _idx, wert = n["anker"]
            return (n["seg"], n["t"], 0.0 if art == "seg" else 1.0 + float(wert))

        nahtliste.sort(key=_weg)
        for i, n in enumerate(nahtliste, 1):
            n["nr"] = "%s%d" % (NAHT_KENNUNG, i)
        # Zaehlung ausschliesslich aus der Liste - so koennen Liste und Summe
        # nicht mehr auseinanderlaufen.
        naehte = sum(1 for n in nahtliste if n["art"] == "Rundnaht")

        # ---- Saegeliste: nur die Rohre ------------------------------------
        # Anrissmasse der Stutzen dem jeweiligen Rohr zuordnen
        anriss_je_rohr = {}
        for br in branch_out:
            if br["anriss"] is not None and br["art"] == "Anschweissstutzen":
                # In der Saegeliste steht die Zahl, die am **geschnittenen**
                # Rohr abgegriffen wird - nicht das Achsmass von der Zeichnung.
                anriss_je_rohr.setdefault(br["host_row"], []).append(
                    "%.0f (DN%d)" % (br["anriss_saege"], br["dn"]))

        cut_rows = []
        for it in items:
            if it["part"] == "Versprung":
                v = it["vers"]
                ns = _stoss(v["saege"])
                cut_rows.append({
                    "Nr": it["row"], "Herkunft": "Versprung", "DN": it["dn"],
                    "Eingabe (mm)": round(v["versatz"]),
                    "Massart": "Versatz %g Grad" % v["winkel"],
                    "Abzug (mm)": round(2 * v["vorbau"]),
                    "Saegelaenge (mm)": round(v["saege"]),
                    "Stutzen bei (mm)": "", "Rohrstoesse": ns})
                continue
            if it["part"] != "Rohr":
                continue
            ns = _stoss(it["len"])
            cut_rows.append({
                "Nr": it["row"], "Herkunft": "Kette", "DN": it["dn"],
                "Eingabe (mm)": round(it["eingabe"]),
                "Massart": it["massart"],
                "Abzug (mm)": round(it["abzug"]),
                "Saegelaenge (mm)": round(it["len"]),
                "Stutzen bei (mm)": " / ".join(anriss_je_rohr.get(it["row"], [])) or "",
                "Rohrstoesse": ns})
        for br in branch_out:
            ns = _stoss(br["pipe"])
            # Wie bei den Rohren der Kette: eingegeben wird das Achsmass (hier
            # ab Oberkante Hauptrohr), gesaegt wird kuerzer.
            cut_rows.append({
                "Nr": br["host_row"], "Herkunft": "Abzweig", "DN": br["dn"],
                "Eingabe (mm)": round(br["mass_ok"]), "Massart": "ab OK Rohr",
                "Abzug (mm)": round(br["mass_ok"] - br["pipe"]),
                "Saegelaenge (mm)": round(br["pipe"]),
                "Stutzen bei (mm)": "", "Rohrstoesse": ns})

        # ---- Stueckliste ---------------------------------------------------
        rohr_m = {}
        for it in items:
            if it["part"] == "Rohr":
                rohr_m[it["dn"]] = rohr_m.get(it["dn"], 0.0) + it["len"]
            elif it["part"] == "Versprung":
                rohr_m[it["dn"]] = rohr_m.get(it["dn"], 0.0) + it["vers"]["saege"]
        for br in branch_out:
            rohr_m[br["dn"]] = rohr_m.get(br["dn"], 0.0) + br["pipe"]

        stueck = {}
        for it in items:
            if it["part"] in ("Rohr", "Montagestoss"):
                continue
            if it["part"] == "Versprung":
                key = ("Bogen %g Grad" % it["vers"]["winkel"], it["dn"])
                stueck[key] = stueck.get(key, 0) + 2
                continue
            # Ein Bogen mit eigenem Winkel ist ein anderes Teil als ein 90er -
            # er wird aus einem 90er geschnitten, aber auf der Liste muss
            # stehen, was gebraucht wird.
            if it["part"] == "Bogen 90" and it.get("winkel"):
                key = ("Bogen %g Grad" % it["winkel"], it["dn"])
            else:
                key = (it["part"], it["dn"])
            stueck[key] = stueck.get(key, 0) + 1
        for br in branch_out:
            key = ("T-Stueck (Abzweig)" if br["art"] == "Fertig-T" else "Anschweissstutzen",
                   br["dn"] if br["art"] == "Anschweissstutzen" else br["dn"])
            stueck[key] = stueck.get(key, 0) + 1
            if br["end"] in ("Vorschweissflansch", "Blindflansch"):
                k2 = (br["end"], br["dn"])
                stueck[k2] = stueck.get(k2, 0) + 1

        mto = []
        for d in sorted(rohr_m):
            # Komma, nicht Punkt - so steht es auch an der Masslinie und so
            # schreibt man es auf dem Zettel.
            mto.append({"Position": "Rohr DN%d" % d,
                        "Menge": zahl(rohr_m[d] / 1000.0, 2, "m")})
        for (part, d), n in sorted(stueck.items()):
            mto.append({"Position": "%s DN%d" % (part, d), "Menge": "%d St" % n})
        dicht = {}
        for d in flanschverb:
            dicht[d] = dicht.get(d, 0) + 1
        # Eine Klappe in Zwischenflanschbauform wird zwischen zwei Flanschen
        # eingespannt: beide Stoesse brauchen eine Dichtung, aber durchgespannt
        # wird mit EINEM Satz laengerer Schrauben.
        klappen = {}
        for it in items:
            if it["part"] in self.ZWISCHENFLANSCH:
                klappen[it["dn"]] = klappen.get(it["dn"], 0) + 1
        # Die Klappe verbraucht ZWEI Flanschstoesse und ersetzt sie durch
        # EINEN durchgehenden Satz - darum zwei abziehen, nicht einen.
        saetze = {d: max(0, dicht[d] - 2 * klappen.get(d, 0)) for d in dicht}
        for d in sorted(dicht):
            r = self.get_row(d)
            mto.append({"Position": "Flanschdichtung DN%d %s" % (d, pn),
                        "Menge": "%d St" % dicht[d]})
            if saetze[d]:
                mto.append({"Position": "Schraubensatz %s (DN%d)" % (r["Schraube_M%s" % suffix], d),
                            "Menge": "%d St  (%d x %d)" % (saetze[d] * int(r["Lochzahl%s" % suffix]),
                                                           saetze[d], int(r["Lochzahl%s" % suffix]))})
        mto.append({"Position": "Rundnaehte gesamt (Richtwert)", "Menge": "%d St" % naehte})

        # ---- Positionsnummern + erweiterte Stueckliste ---------------------
        # Jede Bauteilart-DN-Kombination bekommt eine Positionsnummer. Die
        # Nummer haengt am Bauteil, damit die Skizze Ballons setzen kann.
        def _wand(d):
            nps = PipeRef.nps_for_dn(int(d))
            if not nps:
                return None
            return PipeRef.SCHEDULE[nps][2].get(schedule)

        NORM = {
            "Rohr": "EN 10216-2",
            "Bogen 90": "EN 10253-2",
            "T-Stueck": "EN 10253-2",
            "T-Stueck (Abzweig)": "EN 10253-2",
            "Reduzierung": "EN 10253-2",
            "Vorschweissflansch": "EN 1092-1 Typ 11",
            "Blindflansch": "EN 1092-1 Typ 05",
            "Anschweissstutzen": "MSS SP-97",
            "Armatur geschweisst": "EN 558",
            "Armatur mit Flanschen": "EN 558",
            "Klappe": "EN 593 / EN 558",
            "Demontagestueck": "Herstellerangabe",
        }
        pos_rows, pos_von_key, nr_ = [], {}, 0

        # Wanddicke nur da, wo sie beim Bestellen wirklich zaehlt: Rohr,
        # Schweissformteile und der Vorschweissflansch (dessen Bohrung muss
        # zur Wand passen). Armatur, Blindflansch, Dichtung und Schrauben
        # haben keine.
        MIT_WAND = ("Rohr", "Bogen", "T-Stueck", "Reduzierung",
                    "Anschweissstutzen", "Vorschweissflansch")

        def _pos(key, benennung, menge, d, norm=None, werk=None):
            nonlocal nr_
            nr_ += 1
            pos_von_key[key] = nr_
            w = _wand(d) if (d and benennung.startswith(MIT_WAND)) else None
            pos_rows.append({
                "Pos": nr_, "Anzahl": menge, "Benennung": benennung,
                "DN": d if d else "",
                "Wand (mm)": zahl(w, 2) if w else "",
                "Werkstoff": werk if werk is not None else werkstoff,
                "Norm": norm if norm is not None else (NORM.get(benennung, "")),
            })

        for d in sorted(rohr_m):
            _pos(("Rohr", d), "Rohr",
                 zahl(rohr_m[d] / 1000.0, 2, "m"), d,
                 norm="EN 10216-2")
        for (part, d), n in sorted(stueck.items()):
            _pos((part, d), part, "%d St" % n, d,
                 norm=NORM.get(part, "EN 10253-2" if part.startswith("Bogen") else ""))
        for d in sorted(dicht):
            r = self.get_row(d)
            _pos(("Dichtung", d), "Flanschdichtung %s" % pn, "%d St" % dicht[d], d,
                 norm="EN 1514-1", werk="nach Spezifikation")
            if saetze[d]:
                _pos(("Schrauben", d),
                     "Schraubensatz %s" % r["Schraube_M%s" % suffix],
                     "%d St" % (saetze[d] * int(r["Lochzahl%s" % suffix])), d,
                     norm="EN 1515-1", werk="nach Spezifikation")
            if klappen.get(d):
                _pos(("Klappenschrauben", d),
                     "Schraubensatz %s durchgehend (Klappe)"
                     % r["Schraube_M%s" % suffix],
                     "%d St" % (klappen[d] * int(r["Lochzahl%s" % suffix])), d,
                     norm="EN 1515-1", werk="nach Spezifikation")

        # Positionsnummer an die Bauteile haengen (fuer die Ballons)
        for it in items:
            if it["part"] == "Versprung":
                it["pos"] = pos_von_key.get(("Bogen %g Grad" % it["vers"]["winkel"],
                                             it["dn"]))
            elif it["part"] == "Montagestoss":
                it["pos"] = None
            elif it["part"] == "Bogen 90" and it.get("winkel"):
                it["pos"] = pos_von_key.get(("Bogen %g Grad" % it["winkel"],
                                             it["dn"]))
            else:
                it["pos"] = pos_von_key.get((it["part"], it["dn"]))
        for br in branch_out:
            br["pos"] = pos_von_key.get(
                ("T-Stueck (Abzweig)" if br["art"] == "Fertig-T"
                 else "Anschweissstutzen", br["dn"]))

        total = sum(s["len"] for s in segments) + sum(b["arm"] + b["pipe"] + b["end_len"]
                                                     for b in branch_out)
        # "Schweisser" bleibt leer: das Kuerzel wird an der Naht eingetragen,
        # nicht vorher am Rechner. Auf dem Feldzettel ist es die Spalte zum
        # Reinschreiben, im Excel die Spalte zum Nachtragen.
        naht_rows = [{"Naht": n["nr"], "Art": n["art"], "DN": n["dn"],
                      "Ort": n["was"], "Schweisser": "",
                      "Werkstatt/Feld": "Baustelle" if n["feld"] else "Werkstatt",
                      "X (mm)": round(n["p"][0]), "Y (mm)": round(n["p"][1]),
                      "Z (mm)": round(n["p"][2])} for n in nahtliste]
        return {"nahtliste": nahtliste, "naht_rows": naht_rows,
                "pos_rows": pos_rows, "werkstoff": werkstoff,
                "schedule": schedule,
                "items": items, "segments": segments, "branches": branch_out,
                "joints": joints, "naehte": naehte,
                "flanschverbindungen": len(flanschverb), "offene_enden": offene,
                "el_start": float(el_start), "dir_start": dir_start,
                "total_axis": total, "mto": mto, "cut_rows": cut_rows,
                "warnings": warnings}

class HandbookCalculator:
    BOLT_DATA = {"M12": [19, 85, 55], "M16": [24, 210, 135], "M20": [30, 410, 265], "M24": [36, 710, 460], "M27": [41, 1050, 680], "M30": [46, 1420, 920], "M33": [50, 1930, 1250], "M36": [55, 2480, 1600], "M39": [60, 3200, 2080], "M45": [70, 5000, 3250], "M52": [80, 7700, 5000]}
    @staticmethod
    def calculate_weight(od, wall, length):
        if wall <= 0: return {"steel": 0, "water": 0, "total": 0}
        id_mm = od - (2*wall)
        vol_s = (math.pi*(od**2 - id_mm**2)/4)/1000000
        vol_w = (math.pi*(id_mm**2)/4)/1000000
        return {"kg_per_m_steel": vol_s*7850, "total_steel": vol_s*7850*(length/1000), "total_filled": (vol_s*7850 + vol_w*1000)*(length/1000), "volume_l": vol_w*(length/1000)*1000}
    # EN 1092-1 Typ 11: Flansch-BLATTDICKE C (mm, ohne Dichtleiste) - Richtwert.
    # PN 10 und PN 16 sind bis DN 150 gleich; darueber PN-16-Werte (leicht konservativ).
    FLANGE_THK_C = {
        15: 16, 20: 18, 25: 18, 32: 18, 40: 18, 50: 20, 65: 20, 80: 20, 100: 20,
        125: 22, 150: 22, 200: 24, 250: 26, 300: 28, 350: 30, 400: 32, 450: 36,
        500: 38, 600: 42, 700: 46, 800: 50, 900: 54, 1000: 58, 1200: 66,
        1400: 74, 1600: 82,
    }

    @classmethod
    def flange_thickness_c(cls, dn: int) -> float:
        """Flansch-Blattdicke C (mm) nach EN 1092-1 Typ 11 - Richtwert.
        Zwischen-/Uebergroessen: naechstkleinerer Tabellenwert."""
        keys = sorted(cls.FLANGE_THK_C)
        if dn in cls.FLANGE_THK_C:
            return float(cls.FLANGE_THK_C[dn])
        below = [k for k in keys if k <= dn]
        return float(cls.FLANGE_THK_C[below[-1] if below else keys[0]])

    # Regelsteigung metrisches ISO-Grobgewinde (mm)
    THREAD_PITCH = {12: 1.75, 16: 2.0, 20: 2.5, 24: 3.0, 27: 3.0, 30: 3.5,
                    33: 3.5, 36: 4.0, 39: 4.0, 45: 4.5, 52: 5.0}

    @classmethod
    def get_bolt_length(cls, t1: float, t2: float, bolt: str, washers: int = 0,
                        gasket: float = 2.0, stud: bool = False,
                        raised_face: float = 2.0, washer_thk: float = 0.0) -> int:
        """Schrauben-/Stiftschraubenlaenge fuer eine EN-1092-1-Flanschverbindung.

        Standard (EN-Praxis): Sechskantschraube + 1 Mutter, Laenge unter Kopf:
          L = C1 + C2 + 2*rf + g + n + s
        Stiftschraube (stud=True): zweite Mutter + zweiter Ueberstand:
          L = C1 + C2 + 2*rf + g + 2*(n + s)
        mit  C  = Flansch-Blattdicke je Seite (t1, t2)
             rf = Dichtleistenhoehe EN 1092-1 Form B1 = 2 mm je Seite
             n  = Mutternhoehe ~ 0,85*d  (DIN EN ISO 4032)
             s  = freies Gewinde je Ende = 2 volle Gaenge (2*Steigung), min. 3 mm
             g  = verpresste Dichtungsdicke
        Aufrundung auf 5 mm (uebliche Laengenstufe). Dadurch stehen real meist
        ~2-4 Gaenge ueber die Mutter (>= ASME PCC-1: 2 volle Gaenge).
        """
        try:
            d = int(str(bolt).replace("M", "").split("x")[0].strip())
        except (AttributeError, ValueError):
            return 0
        pitch = cls.THREAD_PITCH.get(d, max(1.5, d / 8.0))
        n = 0.85 * d                       # Mutternhoehe
        s = max(3.0, 2.0 * pitch)          # 2 volle Gewindegaenge je Ende
        wt = washer_thk if washer_thk > 0 else max(3.0, 0.18 * d)
        ends = 2 if stud else 1
        length = (t1 + t2 + 2.0 * raised_face + gasket
                  + ends * (n + s)
                  + max(0, washers) * wt)
        return int(math.ceil(length / 5.0) * 5)


class FieldCalc:
    """Universelle Feld-Rechner: Trigonometrie, Gefälle, Rollnaht, Einheiten, Kreisteilung."""

    # ------------------------------------------------ Trigonometrie ----------
    @staticmethod
    def right_triangle(a=None, b=None, c=None, alpha=None) -> Dict[str, Any]:
        """Rechtwinkliges Dreieck. a = Ankathete zu alpha, b = Gegenkathete zu alpha,
        c = Hypotenuse, alpha in Grad. Genau zwei Groessen angeben."""
        if sum(v is not None for v in (a, b, c, alpha)) < 2:
            return {"error": "Mindestens zwei Werte angeben."}
        A = math.radians(alpha) if alpha is not None else None
        try:
            if a is not None and b is not None:
                c = math.hypot(a, b); A = math.atan2(b, a)
            elif a is not None and c is not None:
                if c <= a: return {"error": "Hypotenuse muss groesser als Kathete sein."}
                b = math.sqrt(c*c - a*a); A = math.acos(a / c)
            elif b is not None and c is not None:
                if c <= b: return {"error": "Hypotenuse muss groesser als Kathete sein."}
                a = math.sqrt(c*c - b*b); A = math.asin(b / c)
            elif a is not None and A is not None:
                b = a * math.tan(A); c = a / math.cos(A)
            elif b is not None and A is not None:
                a = b / math.tan(A); c = b / math.sin(A)
            elif c is not None and A is not None:
                a = c * math.cos(A); b = c * math.sin(A)
            else:
                return {"error": "Zwei Winkel ohne Seite reichen nicht."}
        except (ValueError, ZeroDivisionError):
            return {"error": "Ungueltige Eingabe."}
        alpha_deg = math.degrees(A)
        return {"a": a, "b": b, "c": c, "alpha": alpha_deg,
                "beta": 90.0 - alpha_deg, "area": 0.5 * a * b}

    @staticmethod
    def oblique_triangle(a=None, b=None, c=None, gamma=None) -> Dict[str, Any]:
        """Schraeges Dreieck (Kosinussatz).
        Fall 1: a, b, gamma (eingeschlossener Winkel) -> c + uebrige Winkel.
        Fall 2: a, b, c -> alle Winkel."""
        try:
            if a and b and gamma is not None:
                G = math.radians(gamma)
                c = math.sqrt(a*a + b*b - 2*a*b*math.cos(G))
            elif a and b and c:
                G = math.acos(max(-1.0, min(1.0, (a*a + b*b - c*c) / (2*a*b))))
            else:
                return {"error": "Entweder (a, b, gamma) oder (a, b, c) angeben."}
            alpha = math.acos(max(-1.0, min(1.0, (b*b + c*c - a*a) / (2*b*c))))
            beta = math.pi - alpha - G
            if beta <= 0:
                return {"error": "Kein gueltiges Dreieck mit diesen Werten."}
            s = (a + b + c) / 2.0
            area = math.sqrt(max(0.0, s*(s-a)*(s-b)*(s-c)))
            return {"a": a, "b": b, "c": c, "alpha": math.degrees(alpha),
                    "beta": math.degrees(beta), "gamma": math.degrees(G),
                    "area": area, "umfang": a + b + c}
        except (ValueError, ZeroDivisionError):
            return {"error": "Kein gueltiges Dreieck mit diesen Werten."}

    # ------------------------------------------------ Kreisteilung ---------
    @staticmethod
    def divide_circle(diameter: float, n: int, by: str = "Durchmesser") -> Dict[str, Any]:
        """Teilt einen Kreis in n gleiche Teile.
        by = 'Durchmesser' (Teil-/Lochkreis) oder 'Umfang' (gemessener Umfang)."""
        if n < 2:
            return {"error": "Mindestens 2 Teile."}
        if by == "Umfang":
            circ = diameter
            D = circ / math.pi
        else:
            D = diameter
            circ = math.pi * D
        R = D / 2.0
        step_deg = 360.0 / n
        chord = 2.0 * R * math.sin(math.pi / n)
        across = D if n % 2 == 0 else 2.0 * R * math.cos(math.pi / (2.0 * n))
        points = []
        for i in range(n):
            ang = math.radians(i * step_deg - 90.0)          # Start am Scheitel
            points.append({
                "Nr": i + 1,
                "Winkel": f"{zahl(i * step_deg, 1)} Grad",
                "X (mm)": round(R + R * math.cos(ang), 2),
                "Y (mm)": round(R + R * math.sin(ang), 2),
                "Sehne ab Nr.1 (mm)": round(2.0 * R * math.sin(math.pi * i / n), 2),
            })
        return {"D": D, "R": R, "circ": circ, "step_deg": step_deg,
                "arc": circ / n, "chord": chord, "across": across, "points": points}


class PipeRef:
    """Nachschlagewerte: Rohrmaße / Schedule (ASME B36.10M).
    Werte sind Richtwerte - im Zweifel gilt die Norm."""

    # ASME B36.10M: OD (mm) und Wanddicke (mm) je Schedule.
    # Spalte "STD" = Sch40 bis NPS 12, danach fest 9,53 mm (Sch40 weicht ab).
    # Spalte "XS"  = Sch80 bis NPS 8,  danach fest 12,7 mm.
    SCHEDULE = {
        # NPS: (DN, OD, {Sch10, STD, XS, Sch160, XXS})
        '1/2"':   (15,  21.34, {"Sch10": 2.11, "STD": 2.77, "XS": 3.73, "Sch160": 4.78,  "XXS": 7.47}),
        '3/4"':   (20,  26.67, {"Sch10": 2.11, "STD": 2.87, "XS": 3.91, "Sch160": 5.56,  "XXS": 7.82}),
        '1"':     (25,  33.40, {"Sch10": 2.77, "STD": 3.38, "XS": 4.55, "Sch160": 6.35,  "XXS": 9.09}),
        '1 1/4"': (32,  42.16, {"Sch10": 2.77, "STD": 3.56, "XS": 4.85, "Sch160": 6.35,  "XXS": 9.70}),
        '1 1/2"': (40,  48.26, {"Sch10": 2.77, "STD": 3.68, "XS": 5.08, "Sch160": 7.14,  "XXS": 10.16}),
        '2"':     (50,  60.33, {"Sch10": 2.77, "STD": 3.91, "XS": 5.54, "Sch160": 8.74,  "XXS": 11.07}),
        '2 1/2"': (65,  73.03, {"Sch10": 3.05, "STD": 5.16, "XS": 7.01, "Sch160": 9.53,  "XXS": 14.02}),
        '3"':     (80,  88.90, {"Sch10": 3.05, "STD": 5.49, "XS": 7.62, "Sch160": 11.13, "XXS": 15.24}),
        '4"':     (100, 114.30, {"Sch10": 3.05, "STD": 6.02, "XS": 8.56, "Sch160": 13.49, "XXS": 17.12}),
        '5"':     (125, 141.30, {"Sch10": 3.40, "STD": 6.55, "XS": 9.53, "Sch160": 15.88, "XXS": 19.05}),
        '6"':     (150, 168.28, {"Sch10": 3.40, "STD": 7.11, "XS": 10.97, "Sch160": 18.26, "XXS": 21.95}),
        '8"':     (200, 219.08, {"Sch10": 3.76, "STD": 8.18, "XS": 12.70, "Sch160": 23.01, "XXS": 22.23}),
        '10"':    (250, 273.05, {"Sch10": 4.19, "STD": 9.27, "XS": 12.70, "Sch160": 28.58, "XXS": 25.40}),
        '12"':    (300, 323.85, {"Sch10": 4.57, "STD": 9.53, "XS": 12.70, "Sch160": 33.32, "XXS": 25.40}),
        '14"':    (350, 355.60, {"Sch10": 6.35, "STD": 9.53, "XS": 12.70, "Sch160": 35.71, "XXS": None}),
        '16"':    (400, 406.40, {"Sch10": 6.35, "STD": 9.53, "XS": 12.70, "Sch160": 40.49, "XXS": None}),
        '18"':    (450, 457.20, {"Sch10": 6.35, "STD": 9.53, "XS": 12.70, "Sch160": 45.24, "XXS": None}),
        '20"':    (500, 508.00, {"Sch10": 6.35, "STD": 9.53, "XS": 12.70, "Sch160": 50.01, "XXS": None}),
        '24"':    (600, 609.60, {"Sch10": 6.35, "STD": 9.53, "XS": 12.70, "Sch160": 59.54, "XXS": None}),
    }

    @staticmethod
    def nps_for_dn(dn: int):
        """DN -> NPS-Schluessel der SCHEDULE-Tabelle (verbindet die beiden Datenquellen)."""
        for nps, (d, _od, _w) in PipeRef.SCHEDULE.items():
            if d == dn:
                return nps
        return None

    @staticmethod
    def schedule_rows(nps: str):
        """Tabelle Schedule -> Wand / Innendurchmesser fuer eine Nennweite."""
        if nps not in PipeRef.SCHEDULE:
            return None
        dn, od, walls = PipeRef.SCHEDULE[nps]
        rows = []
        for name, w in walls.items():
            if w is None:
                rows.append({"Schedule": name, "Wand (mm)": "-", "Innen-Ø (mm)": "-"})
            else:
                rows.append({"Schedule": name, "Wand (mm)": w,
                             "Innen-Ø (mm)": round(od - 2 * w, 1)})
        return {"dn": dn, "od": od, "rows": rows}
