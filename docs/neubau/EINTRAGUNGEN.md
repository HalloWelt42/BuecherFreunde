# Buchseiten ausfüllen

Seiten eines PDF lassen sich mit dem Stift ausfüllen, etwa in einem Übungsheft. Geschrieben wird in Klartext, der App für
Handschrift: BücherFreunde öffnet dort die Seite, und was man schreibt, liegt danach über der Seite im Buch. Die Datei des
Buchs ändert sich nie.

## Bedienung

- **Ausfüllen** (oben rechts im Leser, bei PDF im Original, nicht am Telefon) öffnet die Seite in Klartext. Steht schon etwas
  darauf, heißt die Taste **Weiter**.
- Je Aufgabe gibt es dort einen Rahmen, den ein Tipp bildschirmfüllend zeigt. Die Rahmen schlägt BücherFreunde vor; sie lassen
  sich verschieben, ändern und neu ziehen.
- Reicht der Platz im Buch nicht, bekommt eine Aufgabe einen Zettel. Im Buch zeigt ihn eine gelbe Marke am Rand, ein Tipp klappt
  ihn auf.
- Der Pfeil neben der Taste öffnet das Menü: Eintragungen zeigen oder ausblenden (je Gerät gemerkt), frühere Durchgänge, ein
  neuer Durchgang zum erneuten Üben, die Seite mit Eintragungen als PDF.
- Eintragungen gehören zum Profil. Ein früherer Durchgang bleibt, bis man ihn in Klartext in den Papierkorb legt.

## Wer was besitzt

```
Leser (Ausfuelltaste, Eintragungsebene)
  -> /api/books/{id}/eintragungen          Durchgänge, Tinte und Zettel als Bild, Seite als PDF
Klartext
  -> /api/v1/schreiben                     Blätter lesen und schreiben, Bild der Buchseite
        backend/app/eintragungen           Aufgaben erkennen, Blatt, Ausgabe; Tabelle buch_eintragung
```

BücherFreunde besitzt Buch, Seite, Durchgang und Tinte. Ein Durchgang ist ein Blatt im Format der Handschrift von Klartext
(`.handschrift.svg`, 800 breit) mit der Angabe `buch` im Kopf: Buch, Seite, Durchgang, Höhe und die Kacheln mit ihren Rahmen und
Zetteln. Striche auf einem Zettel tragen die Kennung ihrer Kachel (`kt:zettel`).

| Datei | Aufgabe |
|---|---|
| `aufgaben.py` | Rahmen je Aufgabe aus Nummern und Lücken der Seite; breite Aufgaben in zwei Hälften mit Überlappung |
| `blatt.py` | Blatt lesen und prüfen, leeres Blatt, Ebene und Zettel als SVG |
| `ausgabe.py` | Seite mit Eintragungen als PDF, Zettel auf einer eigenen Seite dahinter |
| `seitenbild.py` | Bild der Seite in festen Breiten, zwischengespeichert |
| `dienst.py` | Durchgänge anlegen, schreiben nur auf die erwartete Fassung, Papierkorb |
| `begleiter.py` | Durchgänge im eigenen Begleiter `eintragungen` je Buch, damit ein Neuaufbau sie wiederfindet |

## Einstellungen

| Einstellung | Bedeutung |
|---|---|
| `KLARTEXT_URL` | Adresse von Klartext; leer: keine Taste, vorhandene Eintragungen bleiben zu sehen |
| `SCHREIB_APPS` | Apps, die Blätter lesen und schreiben dürfen (Vorgabe `Klartext`), angemeldet mit ihrem App-Schlüssel der Kellerwolke |
| `EINTRAGUNG_BIS_MB` | so groß darf ein Blatt werden (Vorgabe 40) |

In Klartext muss umgekehrt die Adresse von BücherFreunde stehen (`KLARTEXT_BUECHERFREUNDE_ADRESSE`). Das Schreiben geht über
Klartext an das erste Profil der Verwaltung; andere Profile sehen die Taste nicht.
