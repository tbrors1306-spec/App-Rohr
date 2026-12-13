"""Zentrale Kurz-Erklärungen für jede Funktion der App.

Konvention (bitte für neue Tools beibehalten):
  * Jedes Werkzeug bekommt einen Eintrag in HELP mit einem eindeutigen Schlüssel.
  * Direkt unter der Überschrift des Tools wird `render_tool_help("<key>")` aufgerufen.
  * "what"   – 1–3 Sätze: Was rechnet das Tool, wofür braucht man es (laienverständlich).
  * "fields" – dict {Feldname: Erklärung} für jedes Eingabefeld.
  * "result" – optional: Was bedeuten die Ergebniswerte.
"""

import streamlit as st

HELP = {
    # ----------------------------------------------------------------- Säge --
    "saege": {
        "title": "Smarte Säge",
        "what": (
            "Rechnet aus dem gewünschten Fertigmaß einer Rohrverbindung (Anschluss zu "
            "Anschluss bzw. Mitte zu Mitte) die reine Sägelänge des geraden Rohrstücks "
            "aus. Dazu werden alle Bauteile, Schweißspalte und Dichtungen abgezogen. "
            "Schnitte lassen sich in einer Liste sammeln und auf Stangenlängen "
            "optimieren."
        ),
        "fields": {
            "Bezeichnung / Spool": "Freier Name für den Schnitt (z. B. \"Strang A - 01\"). Nur zur Wiedererkennung in der Liste.",
            "Schnittmaß (Roh)": "Das gewünschte Fertigmaß der Verbindung in mm, bevor Bauteile abgezogen werden.",
            "Spalt (mm)": "Luftspalt pro Schweißnaht (Wurzelspalt), der beim Heften frei bleibt. Wird je Bauteil einmal abgezogen.",
            "Dichtungen": "Anzahl der Flanschdichtungen in dieser Verbindung.",
            "Dicke": "Dicke einer einzelnen Dichtung in mm.",
            "Typ / DN / Anzahl / Winkel": "Bauteil, das mitgerechnet wird (Bogen, Flansch, T-Stück, Reduzierung). DN = Größe, Anzahl = Stückzahl, Winkel nur beim Bogen (90° = Standard-BA3). \"Bauteil dazu\" nimmt es in die Abzugsliste auf.",
        },
        "result": (
            "Sägelänge = das Maß, auf das das gerade Rohr gesägt wird. "
            "\"Negativmaß\" bedeutet: die Bauteile sind länger als das Sollmaß – so nicht "
            "baubar. Optional lassen sich Schweißnaht-Schrumpfung kompensieren und der "
            "Verschnitt auf Stangenlängen minimieren."
        ),
    },
    "spool": {
        "title": "Rohrfolge-Skizze",
        "what": (
            "Die Leitung wird als **Bauteilkette** eingegeben – eine Zeile je Bauteil, "
            "in Einbaureihenfolge, so wie du den Spool zusammenbaust. Daraus entstehen "
            "eine isometrische Skizze, die Stückliste und die Sägeliste. "
            "**Näherung für Aufmaß und Bestellung – keine Fertigungsisometrie.**"
        ),
        "fields": {
            "Start-Nennweite / Start-Richtung": "Womit die Kette beginnt.",
            "Stangenlänge / Anschlüsse": "Stangenlänge zählt zusätzliche "
                "Rundnähte bei langen Rohrstücken. Der Haken zählt die zwei "
                "freien Kettenenden mit.",
            "Bauteil": "Rohr, Bogen 90, Versprung, Vorschweißflansch, Blindflansch, "
                       "Armatur (geschweißt oder mit Flanschen), **Klappe**, "
                       "**Demontagestück**, T-Stück, Reduzierung, Montagestoß. "
                       "Die **Klappe** ist die Zwischenflanschbauform: sie wird "
                       "zwischen zwei Vorschweißflansche gespannt, braucht also "
                       "zwei Dichtungen, aber nur **einen** Satz durchgehender "
                       "(längerer) Schrauben – die Stückliste weist ihn getrennt "
                       "aus. Das **Demontagestück** (Einbaustück) hat Flansche an "
                       "beiden Enden; die Baulänge trägst du bei *Maß* ein, sie "
                       "steht im Herstellerkatalog.",
            "Mass (mm)": "Nur bei **Rohr** und **Armatur** (Baulänge nach EN 558) "
                         "nötig. Bögen, Flansche, T-Stücke und Reduzierungen kommen "
                         "aus der DN-Tabelle.",
            "Maßart (leer = Achsmaß)": "**Leer = Achsmaß** – so misst man am Bau: "
                "von Bezugspunkt zu Bezugspunkt der Nachbarn (Bogen = Eckpunkt, "
                "Flansch = Dichtfläche, Armatur = Außenfläche, T-Stück = "
                "Rohrmitte). Die App zieht die Formteile ab und zeigt den "
                "Abzug in der Sägeliste. Zwei Rohre stumpf aneinander ziehen "
                "nichts ab. **Rohrlänge** wählst du nur, wenn das Maß schon "
                "die fertige Sägelänge ist.",
            "Ansicht": "Eine Zeichnung kann nicht alles gleichzeitig zeigen, "
                "ohne unleserlich zu werden. **Aufmaß & Sägen** bringt "
                "Bauteilnummern und Maße. **Schweißen** die "
                "Nahtzeichen und Nahtnummern. **Montage** die Positionsballons "
                "**Alles** legt alles übereinander – gut "
                "für den Überblick, schlecht zum Ablesen. Der A3-Feldzettel "
                "wird in der gewählten Ansicht gedruckt.",
            "Versprung: Maß / Seite / Winkel": "Rohrversatz in einem Zug: "
                "**Maß** = Höhenversprung, **Seite** = Seitenversatz quer dazu "
                "(leer = reiner Höhenversatz), **Winkel** = Bogenwinkel 45/30/60/"
                "22,5/11,25 Grad. Die App rechnet Versatz, Rohrweg, Verdrehung "
                "und die fertige Sägelänge des Schrägrohrs – wie die Etage im "
                "Geometrie-Bereich, nur als Bauteil in der Kette. In der Skizze "
                "spannt die **schraffierte Fläche** die Versatzebene auf; die "
                "drei Werte stehen als Block daneben – **H** Höhe, **S** Seite, "
                "**L** Länge – waagerecht und beieinander, nicht schräg an den "
                "einzelnen Schenkeln.",
            "Werkstoff / Schedule": "Stehen in der Stückliste und im Titelblock. "
                "Die Wanddicke kommt aus ASME B36.10M und gilt nur für Rohr, "
                "Schweißformteile und den Vorschweißflansch.",
            "Titelblock-Felder": "Zeichnungs- und Leitungsnummer, Projekt, "
                "Auslegungsdruck, -temperatur und Isolierung landen im Titelblock "
                "des A3-Feldzettels. Leere Felder bleiben leer.",
            "Anlagenkoordinaten": "X = Ost, Y = Nord, Z = Höhe. Nur für die "
                "Nahtliste. Ohne Anlagenraster alles auf 0 "
                "lassen – dann sind es Relativmaße ab dem ersten Bauteil.",
            "Richtung": "Beim **Bogen** die neue Laufrichtung dahinter. Beim "
                "**Versprung** die Richtung des Versatzes: *Hoch/Runter* legt "
                "die Höhenrichtung fest, *N/O/S/W* die Seitenrichtung – die "
                "jeweils andere Achse bleibt, wie sie war. Leer = Höhe nach dem "
                "Vorzeichen von *Maß*, Seite nach links zur Laufrichtung. Zeigt "
                "die Richtung in die Laufrichtung, gäbe es keinen Versatz; das "
                "wird gemeldet statt still ignoriert.",
            "DN": "Nur bei einer **Reduzierung** – die Nennweite ab dieser Stelle.",
            "Abzweige": "An Bauteil Nr., Art (Fertig-T sitzt auf einem T-Stück, "
                        "Anschweißstutzen auf einem Rohr), eigene DN, Rohrlänge und Ende. "
                        "**Stutzen bei (mm)** = Abstand ab Rohranfang, wo der "
                        "Anschweißstutzen aufgeschweißt wird (leer = Rohrmitte); das "
                        "Maß steht auch in der Sägeliste beim betroffenen Rohr.",
        },
        "result": (
            "**Bemaßung der Zeichnung**: jedes Rohr bekommt sein eigenes Maß, "
            "und ein **angeschweißter Flansch gehört dazu** – das Maß läuft bis "
            "zur Flanschfläche, damit am Ende nichts Ungemessenes stehen bleibt. "
            "Darüber die **Gesamtmaße** – je gerader Lauf "
            "eines, von Eckpunkt zu Eckpunkt, in Bahnen außerhalb der Leitung, "
            "und nur so weit draußen, wie es die Zeichnung an der Stelle "
            "verlangt. Nicht jeder Flansch und jeder Bogen bekommt ein Maß; die "
            "Bauteile tragen nur ihre Nummer, alles Weitere steht in den Listen. "
            "Der **Abzweig** wird direkt neben sich bemaßt, von der Rohrachse "
            "bis zu seinem Ende – das ist das Maß, das man am Rohr abgreift. "
            "**Beschriftungen weichen einander aus – es überschneidet sich "
            "nichts.** "
            "**Saegeliste**: die Rohr-Zeilen, standardmaessig als Achsmass - "
            "Boegen, Flansche, T-Stuecke und Reduzierungen werden also **sofort "
            "abgezogen**, ohne dass man etwas umstellen muss. Die Spalte "
            "*Abzug* zeigt, was abgezogen wurde. "
            "**Feldzettel A3**: Skizze, Stueckliste, Nahtliste, "
            "Legende und Titelblock auf einem Blatt im Rahmen mit Rasterbezuegen "
            "(1-8 / A-F) - als PDF oder PNG zum Ausdrucken. Was nicht aufs Blatt "
            "passt, steht rot darunter; vollstaendig sind die Listen im Excel. "
            "**Positionsnummern**: jede Bauteilart-DN-Kombination bekommt eine "
            "Nummer, die als Ballon an jedem Vorkommen in der Skizze haengt. "
            "**Nahtliste**: jede Naht bekommt eine Nummer WF1, WF2 ... mit Art, DN, "
            "Ort und den Koordinaten der Nahtmitte. **Werkstatt oder Baustelle**: "
            "am Montagestoss und an den freien Kettenenden wird auf der Baustelle "
            "geschweisst, alles andere gilt als Werkstattnaht. In der Skizze: "
            "schwarzer Punkt = Werkstatt, roter Kreis mit Kreuz = Baustelle. "
            "**Sägeliste = die Rohr-Zeilen** mit Eingabe, Maßart, Abzug und "
            "fertiger Sägelänge – dazu die Anrissmaße der Stutzen. Nähte und "
            "Flanschverbindungen entstehen aus den **Stößen** zwischen benachbarten "
            "Bauteilen: Schweißende+Schweißende = 1 Rundnaht, Flansch+Flansch = "
            "1 Dichtung + 1 Schraubensatz. Trifft ein Schweißende auf ein Flanschende, "
            "meldet die App, dass dort ein Vorschweißflansch fehlt. "
            "Bauteile dürfen direkt aneinander stoßen – dafür braucht es kein Rohr. "
            "Die Skizze ist bewusst **nicht maßstäblich** (wie eine echte Iso), die "
            "Maße an den Maßlinien stimmen trotzdem."
        ),
    },

    # ------------------------------------------------------------- Geometrie --
    "geo_2d": {
        "title": "2D-Etage (S-Schlag)",
        "what": (
            "Zwei Bögen versetzen die Leitung parallel in einer Ebene (Etage / "
            "Doppelbogen). Berechnet die schräge Verbindungslänge und den Rohr-Zuschnitt "
            "zwischen den Bögen."
        ),
        "fields": {
            "Nennweite": "Rohrgröße (DN). Bestimmt den Bogenradius, der vom Zuschnitt abgezogen wird.",
            "Versprung (H)": "Wie weit die Leitung seitlich versetzt wird (mm), gemessen senkrecht zur ursprünglichen Richtung.",
            "Fittings (°)": "Winkel der beiden Bögen, üblich 45°.",
        },
        "result": (
            "Sägelänge = das Maß, auf das das Passstück zwischen den Bögen "
            "gesägt wird. "
            "Etagenlänge = schräges Achsmaß Bogenmitte–Bogenmitte. "
            "Benötigter Platz = Baulänge in Laufrichtung. \"An Säge\" übernimmt die "
            "Sägelänge in die Smarte Säge."
        ),
    },
    "geo_3d": {
        "title": "3D-Raum-Etage (Rolling Offset)",
        "what": (
            "Wie die 2D-Etage, aber der Versatz geht gleichzeitig zur Seite und in die "
            "Höhe (räumlich). Berechnet Zuschnitt, Rohrweg und die nötige Lage der Bögen."
        ),
        "fields": {
            "Nennweite": "Rohrgröße (DN), für den Bogen-Abzug.",
            "Roll (Seite)": "Seitlicher Versatz in mm.",
            "Set (Höhe)": "Höhenversatz in mm.",
            "Fitting Typ (°)": "Winkel der verwendeten Bögen (z. B. 45°).",
        },
        "result": (
            "Sägelänge = das Maß, auf das das schräge Passstück gesägt wird. "
            "Rohrweg (Mitte) = Achsmaß der Schräge. "
            "Benötigte Baulänge (Run) = Länge in Laufrichtung. "
            "Verdrehung (Roll) = um welchen Winkel die Bögen aus der Senkrechten "
            "gedreht eingebaut werden. Die 3D-Vorschau zeigt die Lage im Raum."
        ),
    },
    "geo_bogen": {
        "title": "Standard-Bogen",
        "what": (
            "Die klassischen Maße eines Rohrbogens: der Vorbau (Abzugsmaß fürs Sägen) "
            "und die Abwicklungslängen außen / Mitte / innen zum Anreißen."
        ),
        "fields": {
            "Nennweite": "Rohrgröße (DN). Legt Bogenradius und Rohr-Außendurchmesser fest.",
            "Winkel (°)": "Bogenwinkel, z. B. 90° oder 45°.",
        },
        "result": (
            "Vorbau (Z-Maß) = so viel wird pro Bogenseite von der Rohrlänge abgezogen. "
            "Rücken / Mitte / Bauch = Länge der Außen-, Mittel- und Innenkontur über den "
            "Bogen – zum Anzeichnen von Falten- oder Segmentschnitten."
        ),
    },
    "geo_segment": {
        "title": "Segment-Bogen (Lobster Back)",
        "what": (
            "Ein Bogen, aus mehreren geraden Rohrstücken mit schrägen (Gehrungs-)Schnitten "
            "zusammengeschweißt – wenn kein fertiger Bogen verfügbar ist. Die Zeichnung "
            "zeigt den fertigen Bogen mit allen Nähten, darunter stehen die Anreißmaße."
        ),
        "fields": {
            "Nennweite": "Rohrgröße (DN) – bestimmt den Außendurchmesser.",
            "Bogenradius R": "Radius von der Bogenmitte bis zur Rohrachse (mm).",
            "Anzahl Segmente": "Wie viele gerade Stücke der Bogen hat. Mehr = glatter, aber mehr Nähte. Die 2 Endstücke sind halbe Segmente, damit die Anschlüsse gerade sind.",
            "Gesamtwinkel (°)": "Winkel, den der ganze Bogen macht (z. B. 90°).",
        },
        "result": (
            "**Sägeblatt-Neigung** = so schräg wird das Sägeblatt für jede Schnittfläche "
            "gestellt. **Knick je Naht** = wie stark die Rohrachse an jeder Schweißnaht "
            "abknickt (doppelte Sägeblatt-Neigung). **Rücken / Achse / Bauch** = "
            "Abwicklungslängen an der Außen-, Mittel- und Innenseite zum Anreißen der "
            "Schnitte am Rohr."
        ),
    },
    "geo_knickstoss": {
        "title": "Knickstoß (zwei Rohre gegehrt)",
        "what": (
            "Ein Richtungswechsel **ohne Formteil**: beide Rohre bekommen dieselbe "
            "Gehrung und werden stumpf zusammengeschweißt. Zwei Grad je Rohr ergeben "
            "vier Grad Knick. Das ist der Weg, eine Trasse einem flachen Bogen folgen "
            "zu lassen, wenn weder Biegemaschine noch Formteil da ist.\n\n"
            "Der Unterschied zum Segment-Bogen: dort viele Stücke um eine Kurve mit "
            "festem Radius, hier genau zwei Rohre an einer Naht. Bei gleichem "
            "Durchmesser ist der Schnitt eine **ebene** Gehrung – kein Sattel."
        ),
        "fields": {
            "Nennweite": "Rohrgröße (DN) beider Rohre – sie müssen gleich sein.",
            "Was gibst du vor?": "An der Säge denkt man in der Gehrung je Rohr, an der Trasse im Knick an der Naht. Beides geht; der Rechner setzt den Faktor 2 selbst.",
            "Gehrung je Rohr / Knick gesamt": "Üblich sind 1° bis 5° je Rohr. Je größer, desto mehr Material geht weg und desto schwerer wird die Naht.",
            "Stangenlänge": "Nur für die Frage, wie weit der Knick trägt – Vorgabe 12 m.",
        },
        "result": (
            "**Sägeblatt-Neigung** = der Winkel, den du an der Säge einstellst, an "
            "beiden Rohren gleich. **Knick an der Naht** = das Doppelte davon. "
            "**Abtrag Ferse→Zunge** = der Höhenunterschied des Schnitts über den "
            "Durchmesser; danach wird angerissen. Ohne Schablone geht es über "
            "Rücken und Bauch: am Rücken so viel länger, am Bauch so viel kürzer "
            "als das Achsmaß. **Versatz auf 12 m** sagt, wie weit ein einzelner "
            "Stoß die Leitung seitlich bringt, **Stöße für 90°**, wie viele du für "
            "einen Viertelkreis brauchst.\n\n"
            "Alle Werte sind Richtwerte. Ob ein Knickstoß an dieser Stelle "
            "überhaupt zulässig ist, steht in der Projektspezifikation – "
            "viele Regelwerke begrenzen den Knick je Naht."
        ),
    },
    "geo_stutzen": {
        "title": "Stutzen-Abwicklung (Sattelschnitt)",
        "what": (
            "Erzeugt eine 1:1-Schablone, um ein Abzweigrohr (Stutzen) passend auf ein "
            "größeres Hauptrohr zu schneiden, sowie die Ausschnittkurve für das "
            "Hauptrohr. Gilt für rechtwinklig und mittig aufgesetzte Stutzen (Set-on)."
        ),
        "fields": {
            "Hauptrohr DN": "Größe des durchgehenden Rohrs.",
            "Stutzen DN": "Größe des Abzweigs (muss kleiner/gleich Hauptrohr sein).",
            "Stationen (Umfangsteilung)": "In wie viele Punkte der Stutzenumfang für die Anreißtabelle unterteilt wird – mehr = feiner.",
        },
        "result": (
            "Stutzen-Umfang = Maßband-Länge rundum. Größter Abtrag h = tiefste Stelle, "
            "die weggeschnitten wird. Linke Kurve/Tabelle = Schablone für den Stutzen "
            "(Umfangsmaß s ↔ Abtrag h). Rechte Kurve = Ausschnitt fürs Hauptrohr."
        ),
    },
    "geo_spalt": {
        "title": "Spalt-Ausgleich (Keilspalt)",
        "what": (
            "Wenn zwei Rohrenden nicht plan-parallel zusammenpassen – der Spalt ist "
            "oben/unten oder links/rechts unterschiedlich – berechnet dieses Tool den "
            "Korrekturschnitt, um die Enden wieder parallel zu bekommen."
        ),
        "fields": {
            "Nennweite": "Rohrgröße (DN); der Außendurchmesser bestimmt den Umfang.",
            "12 / 3 / 6 / 9 Uhr": "Gemessener Spalt an den vier Uhrzeit-Positionen in mm (z. B. mit Fühlerlehre).",
        },
        "result": (
            "Klaffen = Kippwinkel der Stoßfläche. Max. Spalt = größte Differenz. "
            "Ausrichtung = wo der Spalt am größten ist. Die Anreißtabelle "
            "(Maßband / Abtrag) wird um den Umfang angezeichnet und die Abtragstiefe "
            "übertragen, dann nachschneiden."
        ),
    },

    # ----------------------------------------------------- Geometrie Phase 3 --
    "geo_stutzen_schraeg": {
        "title": "Stutzen schräg / außermittig",
        "what": (
            "Wie die Stutzen-Abwicklung, aber der Stutzen darf schräg angestellt "
            "(Anstellwinkel β) und/oder seitlich versetzt (e) sein. Der Sattelschnitt "
            "wird dadurch unsymmetrisch."
        ),
        "fields": {
            "Hauptrohr DN / Stutzen DN": "Rohrgrößen (Außendurchmesser).",
            "Anstellwinkel β": "Neigung der Stutzenachse aus der Senkrechten, 0–70°.",
            "Seitlicher Versatz e": "Abstand der Stutzenachse von der Hauptrohrachse (mm).",
            "Stationen": "Feinheit der Anreißtabelle.",
        },
        "result": "Schablonenkurve (Umfangsmaß s ↔ Abtrag h) und Hauptrohr-Ausschnitt, jetzt seitenabhängig – Schablone lagerichtig auflegen.",
    },
    "geo_verschneidung": {
        "title": "Rohr-Verschneidung (gleicher Ø)",
        "what": (
            "Zwei Rohre mit gleichem Durchmesser, die sich unter einem Winkel treffen "
            "(T-Stück, Lateral, Y). Bei gleichem Ø ist der Schnitt eine ebene Gehrung – "
            "beide Rohre werden gleich geschnitten."
        ),
        "fields": {
            "Nennweite": "Größe beider Rohre.",
            "Fall": "Abzweig/Lateral (ein Rohr eingeschweißt) oder Y symmetrisch (beide Rohre gleich zur Mittelachse).",
            "Winkel zwischen den Rohrachsen": "90° = rechtwinkliger Abzweig, < 90° = Lateral/Y.",
            "Stationen": "Feinheit der Schablone.",
        },
        "result": "Gehrungswinkel je Rohr, Abtrag von der Ferse (0) zur Zunge (max) und die Anreißtabelle.",
    },
    "geo_passstueck": {
        "title": "Passstück 3D",
        "what": (
            "Aus dem im Raum vermessenen Achsversatz zwischen zwei Anschlüssen das "
            "Verbindungsstück ermitteln: gerade, wenn die Achsen fluchten, sonst mit "
            "zwei gleichen Bögen (Rolling Offset)."
        ),
        "fields": {
            "Länge ΔX": "Abstand in Richtung der ersten Rohrachse.",
            "Seite ΔY / Höhe ΔZ": "Seitlicher und höhenmäßiger Versatz des zweiten Anschlusses.",
            "Bogenwinkel": "Winkel der verwendeten Bögen (z. B. 45°).",
            "Nennweite": "Rohrgröße (DN). Bestimmt den Bogenradius und damit den Vorbau, der von der Sägelänge abgeht.",
        },
        "result": (
            "Wahrer Achsversatz, Raumdiagonale, Rohrweg Mitte-Mitte, Verdrehung "
            "(Roll) und die verbleibende gerade Länge. **Sägelänge** = Rohrweg "
            "minus der Vorbau an beiden Enden – das Maß, auf das gesägt wird. "
            "Der Vorbau ist ein Richtwert aus der Tabelle; am gelieferten Bogen "
            "nachmessen."
        ),
    },

    "geo_etage_fest": {
        "title": "Etage mit festem Einbaumaß",
        "what": (
            "Die Umkehrung der 2D-Etage: Versatz **und** Länge stehen fest, gesucht "
            "ist der Winkel. Auf der Baustelle der häufigere Fall – der Anschluss "
            "sitzt, wo er sitzt, und der Platz dazwischen ist auch vorgegeben. Die "
            "Rechnung sagt, welcher Bogen das trifft und ob ein Formteil aus dem "
            "Regal passt oder geschnitten werden muss."
        ),
        "fields": {
            "Nennweite": "Rohrgröße (DN). Bestimmt den Bogenradius und damit das Z-Maß.",
            "Versatz": "Sprung quer zur Laufrichtung, Bogenecke bis Bogenecke (mm).",
            "Lauf": "Abstand in Laufrichtung, Bogenecke bis Bogenecke (mm).",
        },
        "result": (
            "Nötiger Bogenwinkel, Rohrweg (Ecke bis Ecke), Z-Maß je Bogen und "
            "die Sägelänge des Schrägrohrs. Dazu der nächstliegende Standard"
            "winkel und welche Länge dafür nötig wäre – die Zahl, mit der man "
            "zum Planer geht."
        ),
    },

    "geo_etage_90": {
        "title": "Vollversatz mit zwei 90°-Bögen",
        "what": (
            "Der Grenzfall der Etage: der Sprung wird mit zwei 90ern überbrückt, "
            "die Leitung läuft danach parallel weiter. Kostet keinen Platz in "
            "Laufrichtung, frisst dafür zweimal den vollen Bogenradius. Wichtigste "
            "Zahl ist der Mindestversatz – darunter stoßen die beiden Bögen "
            "zusammen und es hilft kein Rechnen mehr."
        ),
        "fields": {
            "Nennweite": "Rohrgröße (DN). Der Radius ist hier zugleich das Z-Maß, weil tan(45°) = 1.",
            "Versatz": "Sprung quer zur Laufrichtung, Bogenecke bis Bogenecke (mm).",
            "Luft": "Zugabe für den Wurzelspalt bzw. ein kurzes Zwischenstück (mm). 0 lässt die Bögen direkt aneinanderstoßen.",
        },
        "result": (
            "Sägelänge des Zwischenrohrs und der Mindestversatz für diese "
            "Nennweite. Wird der Versatz unterschritten, sagt es das deutlich, "
            "statt eine negative Länge auszugeben."
        ),
    },

    "geo_rolling_fest": {
        "title": "Verdrehte Etage mit festem Einbaumaß",
        "what": (
            "Wie die Etage mit festem Einbaumaß, nur im Raum: Höhe, Seite und "
            "Länge stehen fest, gesucht sind Bogenwinkel und Verdrehung. Der wahre "
            "Versatz ist die Diagonale aus Höhe und Seite – erst die geht in den "
            "Winkel ein, nicht die beiden Einzelmaße."
        ),
        "fields": {
            "Nennweite": "Rohrgröße (DN). Bestimmt den Bogenradius und damit das Z-Maß.",
            "Höhe": "Höhenversatz zwischen den beiden Bogenecken (mm).",
            "Seite": "Seitenversatz zwischen den beiden Bogenecken (mm).",
            "Lauf": "Abstand in Laufrichtung, Bogenecke bis Bogenecke (mm).",
        },
        "result": (
            "Nötiger Bogenwinkel, Verdrehwinkel (0° = rein nach oben, 90° = rein "
            "zur Seite), wahrer Versatz, Raumdiagonale, Z-Maß je Bogen und "
            "Sägelänge."
        ),
    },

    "geo_bogen_schneiden": {
        "title": "Bogen schneiden (90° → X°)",
        "what": (
            "Gebraucht wird ein 52er, im Container liegen nur 90er. Diese Rechnung "
            "sagt, wo der 90er abgeschnitten wird: der Abtrag ab der vorhandenen "
            "Stirnfläche, gemessen an Rücken, Mitte und Bauch. Die drei Maße "
            "zusammen legen die Schnittebene fest – es ist ein gerader Schnitt "
            "quer durchs Rohr."
        ),
        "fields": {
            "Nennweite": "Rohrgröße (DN). Bestimmt Radius und Außendurchmesser.",
            "Ausgangsbogen": "Winkel des vorhandenen Formteils, meist 90°.",
            "Zielwinkel": "Winkel, den der Bogen nachher haben soll.",
        },
        "result": (
            "Abtrag an Rücken / Mitte / Bauch zum Anreißen, was vom Bogen "
            "stehen bleibt, und das **neue Z-Maß**. Letzteres nicht übersehen: "
            "mit dem Winkel ändert sich der Abzug an der Ecke – wer den alten "
            "stehen lässt, sägt das Nachbarrohr zu lang."
        ),
    },

    "geo_gewicht": {
        "title": "Gewicht & Inhalt",
        "what": (
            "Was wägt das Stück am Haken und was passt rein. Gerechnet mit "
            "7850 kg/m³ für Stahl und 1000 kg/m³ für Wasser – für Kran, "
            "Böcke und Druckprobe gedacht, nicht als Wiegeschein."
        ),
        "fields": {
            "Nennweite": "Rohrgröße (DN). Liefert den Außendurchmesser aus der Tabelle.",
            "Wandstärke": "Wanddicke in mm. Steht nicht in der DN-Tabelle, darum von Hand – am Rohr ablesen oder aus der Spezifikation.",
            "Länge": "Länge des Stücks in mm.",
        },
        "result": "Gewicht je Meter, Gesamtgewicht leer, Gesamtgewicht wassergefüllt und der Inhalt in Litern.",
    },

    # ---------------------------------------------------- Smart Data Phase 4 --
    "sd_schedule": {
        "title": "Rohrmaße / Schedule",
        "what": (
            "Nachschlagetabelle nach ASME B36.10M: zu einer Nennweite der "
            "Außendurchmesser und je Schedule (Sch10, STD, XS, Sch160, XXS) die "
            "Wandstärke und der daraus folgende Innendurchmesser."
        ),
        "fields": {
            "Nennweite (NPS)": "Zollgröße; DN und Außen-Ø werden dazu angezeigt.",
        },
        "result": "Tabelle Schedule → Wand (mm) → Innen-Ø (mm). Grundlage für Gewicht, Volumen und Druck.",
    },
    "sd_fittings": {
        "title": "Fitting-Einbaumaße",
        "what": (
            "Sammeltabelle der Einbau- und Abzugsmaße aller Formteile über alle DN – "
            "genau die Zahlen, die die Smarte Säge pro Bauteil abzieht, hier zum "
            "Durchblättern und Ausdrucken. Die Flansch-Spalte richtet sich nach der "
            "in der Seitenleiste gewählten Druckstufe."
        ),
        "fields": {
            "Bogenwinkel": "Stellt die Vorbau-Spalte auf einen beliebigen Bogenwinkel "
                           "(Vorbau = R·tan(Winkel/2)); 90° = Bogenradius.",
        },
        "result": (
            "Je DN: Ø außen, Bogenradius, Vorbau (Z-Maß) für den gewählten Winkel, "
            "Baulänge Vorschweißflansch (Typ 11), T-Stück-Einbaumaß und Baulänge einer "
            "konzentrischen Reduzierung. Vorbau = Abzug pro Bogenseite, "
            "Flansch Baul. = Abzug pro Flansch."
        ),
    },

    # ------------------------------------------------------------- Smart Data --
    "smartdata": {
        "title": "Smart Data (Nachschlagewerte)",
        "what": (
            "Nachschlage-Werte zur eingestellten Rohrgröße und Druckstufe (oben in der "
            "Seitenleiste unter \"Einstellungen\" wählbar): Flanschmaße, Dichtung, "
            "Schrauben und Drehmomente (EN 1092-1)."
        ),
        "fields": {
            "Wandstärke (mm)": "Rohrwanddicke – nur für die Dichtungs-Innendurchmesser-Abschätzung.",
            "Typ / Stiftschraube / U-Scheibe / Geschmiert / Dichtung": "Flanschverbindungsart (Fest-Fest, Fest-Los, Fest-Blind), Sechskantschraube (1 Mutter) oder Stiftschraube (2 Muttern), ob Unterlegscheiben verwendet werden, ob geschmiert (MoS2) und die Dichtungsdicke – daraus ergeben sich Schraubenlänge und Anzugsmoment.",
        },
        "result": (
            "Flansch-Baulänge, Blattdicke C und Lochkreis, Bohrungsanzahl, sowie "
            "Schraubenlänge (C + C + 2·Dichtleiste + Dichtung + [je Mutter] "
            "Mutternhöhe ≈ 0,85·d + 2 Gewindegänge, auf 5 mm aufgerundet → real "
            "~2–3½ Gänge Überstand), Schlüsselweite und Drehmoment (trocken / "
            "geschmiert). Alles Richtwert."
        ),
    },
    # ------------------------------------------------------- Feld-Rechner --
    "fc_tri": {
        "title": "Trigonometrie",
        "what": (
            "Rechnet fehlende Seiten und Winkel eines Dreiecks aus. Im Feld "
            "braucht man das staendig: Diagonale ausmessen, Schraege anreissen, "
            "einen Winkel pruefen, ohne Winkelmesser hinzukommen. Zwei Werte "
            "reichen, den Rest rechnet die App."
        ),
        "fields": {
            "Dreieckstyp": "**Rechtwinklig** fuer alles mit einer 90-Grad-Ecke (der Normalfall am Bau). **Schraeg** rechnet mit dem Kosinussatz, wenn keine Ecke rechtwinklig ist.",
            "a / b / c": "Die drei Seiten in mm. a = Ankathete zu Alpha, b = Gegenkathete zu Alpha, c = Hypotenuse (die lange, dem rechten Winkel gegenueber). Haken setzen bei den Werten, die du **hast**.",
            "Alpha": "Winkel in Grad, falls du ihn kennst - dann reicht eine Seite dazu.",
        },
        "result": (
            "Die fehlenden Seiten und Winkel. Beim rechtwinkligen Dreieck "
            "brauchst du zwei Angaben, beim schraegen drei. Passen die Werte "
            "nicht zusammen (etwa Hypotenuse kuerzer als eine Kathete), sagt "
            "die App das statt zu rechnen."
        ),
    },
    "fc_circle": {
        "title": "Kreisteiler",
        "what": (
            "Teilt einen Kreis in gleiche Teile - fuer Lochbilder an Flanschen, "
            "fuer Anrisse am Rohrumfang, fuer Segmentschnitte. Gibt die Masse "
            "aus, die man am Werkstueck wirklich abgreift, nicht nur den Winkel."
        ),
        "fields": {
            "Vorgabe": "**Durchmesser**, wenn du den Teil- oder Lochkreis kennst. **Umfang**, wenn du mit dem Bandmass um das Rohr gegangen bist - dann rechnet die App den Durchmesser selbst.",
            "Teil-/Lochkreis-Durchmesser": "Der Durchmesser, auf dem die Punkte liegen - bei einem Flansch der Lochkreis, nicht der Aussendurchmesser.",
            "Anzahl Teile / Loecher": "In wie viele gleiche Teile geteilt wird.",
        },
        "result": (
            "**Winkelschritt** = Grad von Punkt zu Punkt. **Bogenmass** = "
            "Abstand am Umfang entlang gemessen (mit dem Bandmass). **Sehne** = "
            "gerader Abstand von Punkt zu Punkt (mit dem Zollstock). Dazu das "
            "Mass ueber Eck bzw. gegenueber und die Koordinaten zum Anreissen "
            "auf einer Platte."
        ),
    },
}


def render_tool_help(key: str, expanded: bool = False):
    """Klappbare Kurz-Erklärung für ein Tool. Direkt unter dessen Überschrift aufrufen."""
    h = HELP.get(key)
    if not h:
        # Frueher wurde hier still ausgestiegen. Genau deshalb ist monatelang
        # niemandem aufgefallen, dass drei Werkzeuge gar keine Erklaerung
        # hatten: der Aufruf stand da, es erschien nur nichts. Jetzt sagt es
        # jemand.
        st.caption("⚠️ Fuer dieses Werkzeug fehlt noch die Erklaerung "
                   "(Schluessel \"%s\")." % key)
        return
    with st.expander(f"ℹ️ {h['title']} – kurz erklärt", expanded=expanded):
        st.markdown(h["what"])
        if h.get("fields"):
            st.markdown("**Eingabefelder:**")
            for name, desc in h["fields"].items():
                st.markdown(f"- **{name}** — {desc}")
        if h.get("result"):
            st.markdown(f"**Ergebnis:** {h['result']}")
