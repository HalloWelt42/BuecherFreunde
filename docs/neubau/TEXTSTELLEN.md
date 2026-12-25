# Textstellen in Klartext

Eine Stelle aus einem Buch kommt als Zitat in eine Seite von Klartext, auf zwei Wegen (HELF-685):

- **Beim Lesen**: Stelle auswählen, im Menü "Klartext", dann eine Seite antippen. Das Zitat steht danach unten auf der Seite, man
  liest weiter. Dieselbe Taste sitzt an jeder Markierung im Feld rechts. Zuletzt benutzte Seiten stehen oben, "Neue Seite" legt
  eine an, benannt nach dem Suchwort oder dem Buch, im zuletzt benutzten Bereich.
- **Beim Schreiben**: In Klartext "/" und "Textstelle" sucht in allen Markierungen und fügt die angekreuzten ein.

In der Seite steht ein gewöhnliches Zitat, darunter Buch und Ort als Link zurück zur Stelle:

```markdown
> Ein Deich ist nur so stark wie die Grasnarbe, die ihn zusammenhält.
>
> [Wolken über dem Deich, Seite 47](https://buecher.example.org/book/12/read?page=47)
```

Es bleibt, auch wenn Markierung oder Buch gelöscht werden. Zeilenumbrüche des Satzes und Trennstriche am Zeilenende fallen weg.

| Stelle | Ort im Link |
|---|---|
| PDF, auch Rechteck auf einer gescannten Seite | "Seite 47" |
| Text, Markdown | "62 %" |
| EPUB, aus der Auswahl | "62 %" |
| EPUB, aus einer gespeicherten Markierung | nur der Buchtitel; der Link führt trotzdem genau zur Stelle |

## Aufbau

| Datei | Aufgabe |
|---|---|
| `textstellen/zitat.py` | Ort, Weg im Leser, Wortlaut und Markdown des Zitats |
| `textstellen/klartext.py` | Seiten lesen, anhängen und anlegen über Klartexts Schnittstelle für Programme |
| `textstellen/uebernehmen.py` | Auswahl der Seite, zuletzt benutzte je Profil (Tabelle `klartext_ziel`) |
| `textstellen/suche.py` | Suche in den Markierungen für Klartext |

Angehängt wird nur auf die eben gelesene Fassung der Seite. Schreibt dort gerade jemand, liest BücherFreunde neu und versucht es
noch einmal, bis zu viermal; so geht nichts verloren.

## Schnittstellen

| Weg | Wirkung |
|---|---|
| `GET /api/textstellen/stand` | `{bereit}`: kann dieses Profil übernehmen |
| `GET /api/books/{id}/textstellen/seiten?q=` | Seiten zur Auswahl (höchstens 30) und was "Neue Seite" anlegt |
| `POST /api/books/{id}/textstellen` | `{text, stelle, prozent, bereich, pfad}` anhängen; ohne `pfad` mit `titel` eine neue Seite. 404: Seite gibt es nicht mehr, 503: Klartext antwortet nicht |
| `GET /api/v1/schreiben/textstellen?q=&anzahl=` | für Klartext: Markierungen, in denen jedes Wort vorkommt, die jüngste zuerst |

## Einrichten

| Einstellung | Bedeutung |
|---|---|
| `KLARTEXT_URL` | Adresse von Klartext, wie zum Ausfüllen |
| `KLARTEXT_SCHLUESSEL_DATEI` | Datei mit einem Schlüssel aus Klartext, Modus 0600, etwa `zugang/klartext.schluessel` |
| `SCHREIB_APPS` | Apps, die in den Markierungen suchen dürfen (Vorgabe `Klartext`) |

Den Schlüssel legt man in Klartext unter "Zugang für andere Programme" an, mit den Rechten Lesen und Schreiben. Er öffnet die
Notizen des Kontos; darum sieht nur das erste Profil der Verwaltung die Taste. Ohne Schlüssel fehlt die Taste, das Einfügen in
Klartext geht trotzdem. Unter den Verbindungen zeigt "Textstellen in Klartext", ob Klartext den Schlüssel annimmt.
