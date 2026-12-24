"""Kacheln vorschlagen: je Aufgabe einer Schulbuchseite ein Rahmen (HELF-609).

1. Zeilen der Seite aus der Textschicht, bei einem Scan aus seiner Erkennung.
2. Anfänge von Aufgaben: eine Zeile, die mit einer Nummer beginnt. Es gilt die längste Reihe aufeinander folgender Nummern; so
   fallen Seitenzahlen, Jahreszahlen und Zahlen im Text heraus.
3. Ein Rahmen reicht vom Anfang bis zur nächsten Aufgabe darunter und bis zur nächsten Spalte rechts; so ist auch der freie Platz
   zum Antworten dabei.
4. Ohne Nummern (oder ohne Text) teilen die waagerechten Lücken im Seitenbild die Seite in Streifen.
5. Zu breite Rahmen werden links und rechts geteilt, zu hohe von oben nach unten, je mit Überlappung.

Ein Vorschlag, kein Urteil: In Klartext lassen sich die Rahmen verschieben, löschen und neu ziehen."""

from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass

import fitz

from backend.app.eintragungen.modelle import BREITE, Kachel
from backend.app.services import pdfseite
from backend.app.texterkennung.modelle import Seitenerkennung
from backend.app.texterkennung.textschicht import schicht, sichere_woerter

# Maße in Blattpixeln (Seite 800 breit)
RAND = 10                       # Luft um eine Aufgabe
SPALTE_AB = 170                 # so weit liegen die Anfänge zweier Spalten mindestens auseinander
FLUCHT = 16                     # so genau stehen Nummern einer Spalte untereinander
KOPFZONE, FUSSZONE = 0.05, 0.95  # Anteil der Höhe: darüber und darunter stehen Seitenzahl und Kapitel
GETEILT_AB_BREITE, GETEILT_AB_HOEHE = 480, 560
UEBERLAPPUNG = 52
MINDESTBREITE, MINDESTHOEHE = 60, 44
STREIFEN_HOEHE = 170            # so hoch ist ein Streifen ohne Aufgabennummern mindestens
LUECKE = 9                      # so hoch ist eine Lücke, an der ein Streifen enden darf
WORT = r"(?:Aufgabe|Übung|Üben|Aufg\.|Nr\.)"
NUR_EINE = re.compile(rf"^{WORT}", re.IGNORECASE)
TEXT = re.compile(r"[^\W\d_]{3}")            # drei Buchstaben: hier steht etwas zu lesen, keine Rechnung und keine Achse
NUMMER = re.compile(rf"^(?:{WORT}\s*)?(\d{{1,3}})(?:\s*[.):]|\s*[a-h]\)|(?=\s)|$)(?!\s*[,%€=+*/:]|[.,]?\d)", re.IGNORECASE)


@dataclass
class Zeile:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    fett: bool = False


@dataclass
class Anfang:
    nummer: int
    zeile: Zeile
    rechts: float = 0
    unten: float = 0


def _zeilen_pdf(seite: fitz.Page, m: float) -> list[Zeile]:
    aus = []
    for block in seite.get_text("dict", flags=pdfseite.TEXTART)["blocks"]:
        for z in block.get("lines", []):
            spannen = [s for s in z["spans"] if s["text"].strip()]
            if not spannen or abs(z["dir"][1]) > 0.1:                 # senkrechter Text am Rand
                continue
            fett = bool(spannen[0]["flags"] & fitz.TEXT_FONT_BOLD) or "bold" in spannen[0]["font"].lower()
            aus.append(Zeile("".join(s["text"] for s in z["spans"]).strip(), *(w * m for w in fitz.Rect(z["bbox"])), fett))
    return _zusammen(aus)


def _zeilen_erkannt(e: Seitenerkennung, m: float) -> list[Zeile]:
    aus = []
    for z in e.zeilen:
        if woerter := sichere_woerter(z):
            aus.append(Zeile(" ".join(w.text for w in woerter), min(w.lage[0] for w in woerter) * m, min(w.lage[1] for w in woerter) * m,
                             max(w.lage[2] for w in woerter) * m, max(w.lage[3] for w in woerter) * m))
    return _zusammen(aus)


def _zusammen(zeilen: list[Zeile]) -> list[Zeile]:
    """Eine Nummer steht oft als eigenes Stück vor ihrem Text: beide werden eine Zeile."""
    fertig: list[Zeile] = []
    for z in sorted(zeilen, key=lambda z: z.x0):
        hoehe = z.y1 - z.y0
        davor = next((a for a in fertig if (re.fullmatch(r"\D{0,8}\d{1,3}\s*[.):]?", a.text) or re.fullmatch(WORT, a.text, re.IGNORECASE)) and -4 <= z.x0 - a.x1 <= 45
                      and min(a.y1, z.y1) - max(a.y0, z.y0) > 0.4 * min(hoehe, a.y1 - a.y0)), None)
        if davor:
            davor.text, davor.x1 = f"{davor.text} {z.text}", z.x1
            davor.y0, davor.y1 = min(davor.y0, z.y0), max(davor.y1, z.y1)
        else:
            fertig.append(z)
    return fertig


def _kette(kandidaten: list[Anfang]) -> list[Anfang]:
    """Die längste Reihe, in der jede Nummer auf die vorige folgt, in der gegebenen Reihenfolge; bei Gleichstand die mit mehr
    fett gesetzten Nummern."""
    beste: list[list[Anfang]] = []
    for i, k in enumerate(kandidaten):
        davor = [beste[j] for j in range(i) if kandidaten[j].nummer + 1 == k.nummer and _flucht(kandidaten[j].zeile.x0, k.zeile.x0)]
        beste.append([*max(davor, key=_wert, default=[]), k])
    return max(beste, key=_wert, default=[])


def _flucht(a: float, b: float) -> bool:
    """Stehen zwei Nummern untereinander oder in verschiedenen Spalten? Zahlen in Formeln tun weder das eine noch das andere."""
    return abs(a - b) <= FLUCHT or abs(a - b) >= SPALTE_AB


def _links_frei(z: Zeile, zeilen: list[Zeile]) -> bool:
    """Eine Aufgabe beginnt am Rand ihrer Spalte: Dicht links daneben steht in ihrer Höhe nichts."""
    return not any(t is not z and z.x0 - 1.3 * (z.y1 - z.y0) < t.x1 <= z.x0 + 2 and min(t.y1, z.y1) - max(t.y0, z.y0) > 2 for t in zeilen)


def _hat_text(z: Zeile, nach: int, zeilen: list[Zeile]) -> bool:
    """Hinter der Nummer oder gleich darunter steht etwas zu lesen; Registerzahlen am Rand und Zahlen an einer Achse stehen allein."""
    h = z.y1 - z.y0
    return bool(TEXT.search(z.text[nach:])) or any(t is not z and 0 < t.y0 - z.y0 < 2.2 * h and z.x0 - 4 <= t.x0 <= z.x0 + 80 and TEXT.search(t.text) for t in zeilen)


def _wert(kette: list[Anfang]) -> tuple[int, int]:
    """Die Länge der Reihe; eine Nummer hinter "Aufgabe" oder "Übung" zählt dreifach, eine Aufzählung im Merkkasten kommt dagegen nicht an."""
    return len(kette) + 2 * sum(bool(NUR_EINE.match(a.zeile.text)) for a in kette), sum(a.zeile.fett for a in kette)


def _anfaenge(zeilen: list[Zeile], hoehe: float) -> list[Anfang]:
    kandidaten = []
    for z in zeilen:
        treffer = NUMMER.match(z.text)
        if treffer and KOPFZONE * hoehe < z.y0 < FUSSZONE * hoehe and int(treffer.group(1)) > 0 and _links_frei(z, zeilen) \
                and _hat_text(z, treffer.end(), zeilen):
            kandidaten.append(Anfang(int(treffer.group(1)), z))
    zeilenweise = sorted(kandidaten, key=lambda a: (round(a.zeile.y0 / 12), a.zeile.x0))
    spaltenweise = sorted(kandidaten, key=lambda a: (a.zeile.x0 > BREITE / 2, a.zeile.y0))
    kette = max(_kette(zeilenweise), _kette(spaltenweise), key=_wert)
    if len(kette) == 1:                                     # eine einzige Nummer zählt nur, wenn sie wie eine Aufgabe aussieht
        z = kette[0].zeile
        return kette if z.fett or NUR_EINE.match(z.text) else []
    return kette


def _spalten(anfaenge: list[Anfang]) -> list[float]:
    """Die linken Kanten der Spalten."""
    kanten: list[float] = []
    for x in sorted(a.zeile.x0 for a in anfaenge):
        if not kanten or x - kanten[-1] >= SPALTE_AB:
            kanten.append(x)
    return kanten


def _rahmen(anfaenge: list[Anfang], zeilen: list[Zeile], inhalt: list[fitz.Rect], hoehe: float) -> None:
    kanten = _spalten(anfaenge)
    # Bis zum Satzrand, der rechts so breit ist wie links: Kurze Zeilen lassen dort Platz zum Schreiben und für das Namensschild
    satzrand = BREITE - kanten[0]
    rand_rechts = min(BREITE - RAND, max([satzrand] + [z.x1 for z in zeilen] + [r.x1 for r in inhalt]) + RAND)
    for a in anfaenge:
        z = a.zeile
        naechste = min((b.zeile.y0 for b in anfaenge if b.zeile.y0 > z.y0 + FLUCHT), default=hoehe * FUSSZONE)
        rechts = next((k for k in kanten if k > z.x0 + SPALTE_AB / 2), None)
        breit = rechts is None or any(t.x0 < rechts - FLUCHT and t.x1 > rechts + FLUCHT and z.y0 - 2 <= t.y0 < naechste for t in zeilen)
        a.rechts = rand_rechts if breit else rechts - RAND
    for a in anfaenge:
        z = a.zeile
        darunter = [b.zeile.y0 for b in anfaenge if b.zeile.y0 > z.y0 + FLUCHT
                    and min(a.rechts, b.rechts) - max(z.x0, b.zeile.x0) > FLUCHT]
        if darunter:
            a.unten = min(darunter) - RAND
        else:                                               # die letzte: bis zum Ende ihres Inhalts, mit etwas Platz zum Schreiben
            ende = max([t.y1 for t in zeilen if t.y0 >= z.y0 - 2 and t.y1 < FUSSZONE * hoehe and t.x0 < a.rechts and t.x1 > z.x0]
                       + [r.y1 for r in inhalt if r.y0 >= z.y0 - 2 and r.y1 < FUSSZONE * hoehe and r.x0 < a.rechts and r.x1 > z.x0] + [z.y1])
            a.unten = min(FUSSZONE * hoehe, max(ende + 4 * RAND, z.y0 + 2 * MINDESTHOEHE))


def _kanten(seite: fitz.Page, m: float) -> tuple[float, float]:
    """Linke und rechte Kante des Inhalts, soweit die Seite sie als Text, Bild oder Zeichnung kennt; sonst die ganze Breite."""
    kaesten = [fitz.Rect(b[:4]) for b in seite.get_text("blocks")] + [fitz.Rect(z["rect"]) for z in pdfseite.sichtbare_zeichnungen(seite)]
    kaesten += [fitz.Rect(b["bbox"]) for b in seite.get_image_info()]
    if not kaesten:
        return RAND, BREITE - RAND
    return max(RAND, min(k.x0 for k in kaesten) * m - 2 * RAND), min(BREITE - RAND, max(k.x1 for k in kaesten) * m + 2 * RAND)


def _streifen(seite: fitz.Page, m: float, hoehe: float) -> list[tuple[str, float, float, float, float]]:
    """Ohne Nummern: Streifen zwischen waagerechten Lücken des Seitenbilds, mit Buchstaben benannt."""
    bild = seite.get_pixmap(matrix=fitz.Matrix(m, m), colorspace=fitz.csGRAY, alpha=False)
    daten, b, h = bild.samples, bild.width, bild.height
    links, rechts = int(b * 0.03), int(b * 0.97)
    kante_l, kante_r = _kanten(seite, m)
    hell = max(daten[:: max(1, len(daten) // 20000)], default=255)       # Papierton; ein Scan ist selten ganz weiß
    dunkel = [min(daten[y * bild.stride + links:y * bild.stride + rechts], default=255) < hell - 70 for y in range(h)]
    oben, unten = int(h * KOPFZONE), int(h * FUSSZONE)
    beginn = next((y for y in range(oben, unten) if dunkel[y]), None)
    if beginn is None:
        return [("A", kante_l, oben, kante_r, unten)]
    schluss = max(y for y in range(oben, unten) if dunkel[y]) + 1
    schnitte, leer = [beginn], 0
    for y in range(beginn, schluss):
        leer = 0 if dunkel[y] else leer + 1
        if leer == LUECKE and y - schnitte[-1] >= STREIFEN_HOEHE:
            schnitte.append(y - LUECKE // 2)
    if len(schnitte) > 1 and schluss - schnitte[-1] < STREIFEN_HOEHE / 2:
        schnitte.pop()
    enden = [*schnitte[1:], schluss]
    return [(chr(65 + i % 26), kante_l, max(0, o - RAND / 2), kante_r, min(hoehe, u + RAND / 2))
            for i, (o, u) in enumerate(zip(schnitte, enden))]


def _stuecke(von: float, bis: float, grenze: float) -> list[tuple[float, float]]:
    """Eine Strecke in gleiche Stücke mit Überlappung, keines länger als die Grenze."""
    n = max(1, math.ceil((bis - von - UEBERLAPPUNG) / (grenze - UEBERLAPPUNG))) if bis - von > grenze else 1
    schritt, halb = (bis - von) / n, UEBERLAPPUNG / 2
    return [(max(von, von + i * schritt - halb), min(bis, von + (i + 1) * schritt + halb)) for i in range(n)]


def _teilen(name: str, x0: float, y0: float, x1: float, y1: float) -> list[Kachel]:
    """Eine Kachel, oder mehrere mit Überlappung, wenn sie zum Schreiben zu breit oder zu hoch ist."""
    spalten = _stuecke(x0, x1, max(GETEILT_AB_BREITE, (x1 - x0) / 2 + UEBERLAPPUNG))
    zeilen = _stuecke(y0, y1, GETEILT_AB_HOEHE)
    aus = []
    for i, (o, u) in enumerate(zeilen):
        for j, (a, r) in enumerate(spalten):
            hoch = "" if len(zeilen) == 1 else (" ob", " un")[i] if len(zeilen) == 2 else f" {'abcdefgh'[min(i, 7)]}"
            quer = "" if len(spalten) == 1 else (" li", " re")[j]
            aus.append(Kachel(id=str(uuid.uuid4()), name=f"{name}{hoch}{quer}", x=round(a, 1), y=round(o, 1), w=round(r - a, 1), h=round(u - o, 1)))
    return aus


def kacheln(seite: fitz.Page, erkennung: Seitenerkennung | None = None) -> list[Kachel]:
    """Die vorgeschlagenen Kacheln einer Seite, in der Reihenfolge der Aufgaben, sonst von oben nach unten."""
    if seite.rotation:                                      # sonst messen Text und Zeichnungen in ungedrehten Maßen
        seite.remove_rotation()
    m = BREITE / seite.rect.width
    hoehe = seite.rect.height * m
    art = schicht(seite, erkennung)
    zeilen = _zeilen_pdf(seite, m) if art.art == "pdf" else _zeilen_erkannt(art.erkennung, m) if art.erkennung else []
    anfaenge = _anfaenge(zeilen, hoehe)
    if not anfaenge:
        return [k for s in _streifen(seite, m, hoehe) for k in _teilen(*s)]
    inhalt = [fitz.Rect(b["bbox"]) * m for b in seite.get_image_info()]
    inhalt += [fitz.Rect(z["rect"]) * m for z in pdfseite.sichtbare_zeichnungen(seite)]
    _rahmen(anfaenge, zeilen, inhalt, hoehe)
    aus = []
    for a in anfaenge:
        x0, y0 = max(0, a.zeile.x0 - RAND), max(0, a.zeile.y0 - RAND)
        x1, y1 = min(BREITE, max(a.rechts, x0 + MINDESTBREITE)), min(hoehe, max(a.unten, y0 + MINDESTHOEHE))
        aus += _teilen(str(a.nummer), x0, y0, x1, y1)
    return aus
