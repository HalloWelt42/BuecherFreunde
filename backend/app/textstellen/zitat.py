"""Eine Textstelle als Zitat: wie der Ort heißt, wohin der Link führt, wie sie im Markdown einer Seite steht (HELF-685). Reine
Funktionen. Die Adresse im Leser baut die Oberfläche ebenso (frontend/src/lib/lesestand.ts, `stellenAdresse`)."""

from __future__ import annotations

import re
from urllib.parse import quote, urlencode

_SEITE = re.compile(r"^page:(\d+)")
_PROZENT = re.compile(r"^percent:([\d.]+)")
_ABSATZ = re.compile(r"\n\s*\n")
_GETRENNT = re.compile(r"(?<=[^\W\d_])[-\u2010]\s*\n\s*(?=[a-zäöüß])(?!(?:und|oder|bzw)\b)")
_WEICH = "\u00ad"
# Zeichen, die Markdown oder Klartexts Zusätze irgendwo im Text lesen; und Anfänge einer Zeile (Überschrift, Liste)
_MITTEN = re.compile(r"([\\`*_\[\]<>$|]|==|~~|\^|(?<=\{)\{|(?<=!)!)")
_VORN = re.compile(r"^(#{1,6}(?=\s)|[-+](?=\s)|:::?|-{3,}|={3,})")
_ZAHL_VORN = re.compile(r"^(\d{1,9})([.)])(?=\s)")


def ort(stelle: str, prozent: int | None = None) -> str:
    if m := _SEITE.match(stelle):
        return f"Seite {m.group(1)}"
    if m := _PROZENT.match(stelle):
        return f"{round(float(m.group(1)))} %"
    return f"{prozent} %" if prozent is not None else ""


def weg(buch: int, stelle: str) -> str:
    """Der Pfad des Lesers an dieser Stelle; Klammern einer EPUB-Stelle kodiert, sonst endete der Link im Markdown dort."""
    if m := _SEITE.match(stelle):
        ziel = {"page": m.group(1)}
    elif m := _PROZENT.match(stelle):
        ziel = {"percent": m.group(1)}
    else:
        ziel = {"cfi": stelle} if stelle.startswith("epubcfi") else {}
    return f"/book/{buch}/read" + (f"?{urlencode(ziel, quote_via=quote)}" if ziel else "")


def fliessend(text: str) -> str:
    """Der Wortlaut ohne die Zeilenumbrüche des Satzes: getrennte Wörter zusammen, Absätze durch eine Leerzeile."""
    text = text.replace("\r\n", "\n").replace(_WEICH, "")
    absaetze = (" ".join(_GETRENNT.sub("", a).split()) for a in _ABSATZ.split(text))
    return "\n\n".join(a for a in absaetze if a)


def _geschuetzt(absatz: str) -> str:
    aus = _MITTEN.sub(lambda m: "".join(f"\\{z}" for z in m.group(1)), absatz)
    aus = _VORN.sub(lambda m: f"\\{m.group(1)}", aus)
    return _ZAHL_VORN.sub(r"\1\\\2", aus)


def markdown(text: str, titel: str, ort_: str, adresse: str) -> str:
    """Das Zitat, wie Klartext es selbst schreibt: der Wortlaut, darunter Buch und Ort als Link zur Stelle."""
    quelle = _geschuetzt(", ".join(t for t in (" ".join(titel.split()), ort_) if t)) or "Buch"
    absaetze = [*(_geschuetzt(a) for a in fliessend(text).split("\n\n")), f"[{quelle}]({adresse})"]
    return "\n>\n".join(f"> {a}" for a in absaetze)


def angehaengt(seite: str, zitat: str) -> str:
    """Die Seite mit dem Zitat am Ende, durch eine Leerzeile getrennt."""
    vorher = seite.rstrip()
    return f"{vorher}\n\n{zitat}\n" if vorher else f"{zitat}\n"
