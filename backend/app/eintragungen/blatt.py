"""Das Blatt einer Buchseite: eine `.handschrift.svg` von Klartext mit der Angabe `buch` im Kopf.

Klartext schreibt die Tinte als gefüllte Umrisse (`<path d>`), Formen als SVG-Formen, dazu je Strich seine Rohdaten. Hier entsteht
nur das leere Blatt; sonst wird gelesen: der Kopf, die Zahl der Striche und die Tinte als schlichte Ebene ohne Rohdaten. Die Ebene
wird aus einer festen Liste von Elementen und Angaben neu gebaut, nichts anderes aus der Datei kommt in den Leser."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from xml.etree import ElementTree
from xml.sax.saxutils import escape, quoteattr

from pydantic import ValidationError

from backend.app.eintragungen.modelle import BREITE, Buchangabe, Kachel, Rahmen

SVG = "http://www.w3.org/2000/svg"
KT = "urn:klartext:handschrift"
ENDUNG = ".handschrift.svg"
KANAELE = {"reihe": "X Y T F OA OE", "stufen": {"X": 0.01, "Y": 0.01, "T": 0.1, "F": 0.001, "OA": 0.001, "OE": 0.001}}
PAPIER = {"art": "blanko", "zeilenhoehe": 32, "vorlage": "blanko", "sorte": "weiss"}
KARO = 18                                       # Kästchen eines Zettels in Blattpixeln
ZETTELGRUND, ZETTELLINIE = "#fffdf2", "#c9dbe6"

# Was die Ebene zeigt: Formen und Striche, mit diesen Angaben
_FORMEN = {"path", "line", "rect", "ellipse", "circle", "polygon", "polyline"}
_ANGABEN = {"d", "points", "x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "rx", "ry", "width", "height", "transform", "fill", "fill-opacity",
            "fill-rule", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-opacity", "opacity"}
_WERT = re.compile(r"[\w\s#.,()%+-]*\Z")         # Zahlen, Farben, Pfade; keine Verweise, keine Funktionen mit Adresse
_VERWEIS = re.compile(r"url|href|script|data", re.IGNORECASE)


class BlattFehler(ValueError):
    """Das ist kein Blatt einer Buchseite, in Klartext."""


@dataclass
class Element:
    """Ein Strich oder eine Form der Ebene, mit dem Zettel, auf dem sie steht (Kennung der Kachel), sonst auf der Seite."""
    svg: str
    zettel: str = ""


@dataclass
class Blatt:
    buch: Buchangabe
    breite: float
    hoehe: float
    elemente: list[Element] = field(default_factory=list)

    def _auf(self, zettel: str) -> list[Element]:
        return [e for e in self.elemente if e.zettel == zettel]

    @property
    def seite(self) -> Rahmen:
        return Rahmen(x=0, y=0, w=self.breite, h=self.buch.hoehe)

    def auf(self, zettel: str = "") -> int:
        """So viele Striche und Formen stehen auf der Seite (ohne Angabe) oder auf dem Zettel dieser Kachel."""
        return len(self._auf(zettel))

    def ebene(self) -> str:
        """Die Tinte der Seite als eigenständige, durchsichtige SVG. Was auf Zetteln steht, fehlt."""
        return self._svg(self.seite, "".join(e.svg for e in self._auf("")))

    def zettel(self, kachel: Kachel) -> str:
        """Der Zettel einer Kachel mit Karo und seiner Tinte."""
        assert kachel.zettel is not None
        return self._svg(kachel.zettel, _karo(kachel.zettel) + "".join(e.svg for e in self._auf(kachel.id)))

    @staticmethod
    def _svg(r: Rahmen, inhalt: str) -> str:
        return (f'<svg xmlns="{SVG}" viewBox="{_z(r.x)} {_z(r.y)} {_z(r.w)} {_z(r.h)}" width="{_z(r.w)}" height="{_z(r.h)}">{inhalt}</svg>')


def _z(x: float) -> str:
    return f"{round(x, 2):g}" if abs(x) < 1e5 else str(round(x, 2))


def _karo(r: Rahmen) -> str:
    senkrecht = "".join(f"M{_z(r.x + i * KARO)} {_z(r.y)}V{_z(r.y + r.h)}" for i in range(1, int(r.w // KARO) + 1))
    waagrecht = "".join(f"M{_z(r.x)} {_z(r.y + i * KARO)}H{_z(r.x + r.w)}" for i in range(1, int(r.h // KARO) + 1))
    return (f'<rect x="{_z(r.x)}" y="{_z(r.y)}" width="{_z(r.w)}" height="{_z(r.h)}" fill="{ZETTELGRUND}"/>'
            f'<path d="{senkrecht}{waagrecht}" fill="none" stroke="{ZETTELLINIE}" stroke-width="0.8"/>')


def leer(angabe: Buchangabe) -> str:
    """Ein neues Blatt für die Seite, so wie Klartext es schreibt: ohne Papier (das ist die Buchseite) und ohne Tinte."""
    kopf = {"fassung": 1, "breite": BREITE, "hoehe": angabe.hoehe, "fest": True, "papier": PAPIER, "kanaele": KANAELE,
            "buch": angabe.model_dump(exclude_none=True)}
    b, h = _z(BREITE), _z(angabe.hoehe)
    return "\n".join([
        f'<svg xmlns="{SVG}" xmlns:kt="{KT}" viewBox="0 0 {b} {h}" width="{b}" height="{h}" kt:fassung="1">',
        "<title>Handschrift</title>",
        f"<metadata><kt:kopf>{escape(json.dumps(kopf, ensure_ascii=False, separators=(',', ':')))}</kt:kopf></metadata>",
        '<g id="tinte" fill-rule="nonzero">', "</g>", "</svg>", ""])


def _name(el: ElementTree.Element) -> str:
    return el.tag.rpartition("}")[2] if isinstance(el.tag, str) else ""


def _schlicht(el: ElementTree.Element) -> str:
    angaben = [(k, v) for k, v in el.attrib.items() if k in _ANGABEN and _WERT.match(v) and not _VERWEIS.search(v)]
    return f"<{_name(el)} " + " ".join(f"{k}={quoteattr(v)}" for k, v in angaben) + "/>"


def lesen(text: str) -> Blatt:
    """Kopf und Tinte eines Blatts; BlattFehler, wenn es keins zu einer Buchseite ist."""
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise BlattFehler("Das Blatt trägt eine Dokumentart; so schreibt Klartext nicht")
    try:
        wurzel = ElementTree.fromstring(text)
    except ElementTree.ParseError as f:
        raise BlattFehler("Das Blatt ist keine lesbare SVG") from f
    kopf = wurzel.find(f".//{{{KT}}}kopf")
    try:
        angaben = json.loads(kopf.text or "") if kopf is not None else {}
        buch = Buchangabe.model_validate(angaben["buch"])
        breite, hoehe = float(angaben["breite"]), float(angaben["hoehe"])
    except (KeyError, TypeError, ValueError, ValidationError) as f:
        raise BlattFehler("Dem Blatt fehlt die Angabe zu seiner Buchseite") from f
    aus = Blatt(buch=buch, breite=breite, hoehe=hoehe)
    for gruppe in wurzel:
        if _name(gruppe) == "g" and gruppe.get("id") in ("formen", "tinte"):
            for el in gruppe:
                if _name(el) in _FORMEN:
                    aus.elemente.append(Element(_schlicht(el), el.get(f"{{{KT}}}zettel", "")))
    return aus
