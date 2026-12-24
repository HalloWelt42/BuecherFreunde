"""Buchseiten ausfüllen: Seiten eines PDF mit dem Stift bearbeiten, die Tinte liegt als Ebene über dem Original (HELF-609).

Das Buch, die Seite, der Durchgang und die Tinte gehören hierher. Geschrieben wird in Klartext: Es liest und schreibt die Blätter
über `api/schreiben.py` mit seinem App-Schlüssel. Der Leser zeigt sie als Ebene (`api/eintragungen.py`).

- `modelle.py`: Rahmen, Kachel, Angabe zum Buch im Kopf eines Blatts, Eintragung
- `blatt.py`: das Blatt `.handschrift.svg` anlegen, seinen Kopf lesen, die Tinte als schlichte Ebene herausgeben
- `aufgaben.py`: je Aufgabe einer Seite einen Rahmen vorschlagen
- `seitenbild.py`: eine Seite als Bild
- `dienst.py`: Durchgänge anlegen, lesen, schreiben, weglegen
- `ausgabe.py`: eine Seite mit ihren Eintragungen als PDF
- `kontakt.py`: ob Klartext mitarbeitet, für die Lampe unter den Verbindungen
- `begleiter.py`: die Blätter eines Buchs neben seinem Original in der Kellerwolke"""
