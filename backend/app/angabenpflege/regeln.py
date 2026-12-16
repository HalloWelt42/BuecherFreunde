"""Regeln für Titel und Autor, ohne Datenbank:

- Zusätze der Händler fallen weg: "(German Edition)", "(Deutsche Ausgabe)", ": Roman" am Ende.
- Umlaute in Ersatzschreibung ("Gefaehrliche") werden echte, wenn der Text des Buchs das Wort so schreibt; ohne Beleg im Text
  bleibt es, denn "Michael", "Israel" oder "Feuer" sind richtig.
- Platzhalter statt Autor ("authors_sort", "Unbekannt") fallen weg; "Beispiel, Nina" wird "Nina Beispiel".
- Titel und Autor vertauscht ("Probe Paul" als Titel): der Titel ist ein bekannter Autor, der Autor nicht."""

from __future__ import annotations

import re
from itertools import product

from pydantic import BaseModel

from backend.app.services.sammlungsfinder import normiert

_ZUSATZ = re.compile(r"\s*[\(\[]\s*(?:German|Deutsche|English|Englische|Kindle)\s+(?:Edition|Ausgabe)\s*[\)\]]", re.I)
_GATTUNG = re.compile(r"(?:\s*:|\s+-)\s*(?:Ein\s+)?(?:Roman|Thriller|Kriminalroman|Krimi|Psychothriller|Liebesroman|Fantasyroman|"
                      r"Science-Fiction-Roman|Erzählung|Erzählungen|Novelle)\s*$", re.I)
PLATZHALTER = frozenset({"authors_sort", "author_sort", "unbekannt", "unknown", "anonymous", "anonym", "none", "null", "n a", "various"})
_ERSATZ = {"ae": "ä", "oe": "ö", "ue": "ü", "Ae": "Ä", "Oe": "Ö", "Ue": "Ü"}
_ERSATZ_STELLE = re.compile(r"[AaOoUu]e")
_WORT = re.compile(r"[^\W\d_]+")
REGELSTAND = 2                             # höher zählen, wenn sich die Regeln ändern: dann sieht der Lauf jedes Buch neu
HOECHSTENS_STELLEN = 4                     # so viele Ersatzstellen je Wort werden durchprobiert (2^n Schreibweisen)


class Geglaettet(BaseModel):
    titel: str
    autor: str
    gruende: list[str] = []


def titel_ohne_zusatz(titel: str) -> str:
    t = _ZUSATZ.sub("", titel).strip()
    ohne = _GATTUNG.sub("", t).strip()
    return ohne if len(ohne) >= 2 else t


def _schreibweisen(wort: str) -> list[str]:
    stellen = list(_ERSATZ_STELLE.finditer(wort))[:HOECHSTENS_STELLEN]
    aus = []
    for wahl in product((False, True), repeat=len(stellen)):
        if not any(wahl):
            continue
        teile, ab = [], 0
        for s, ja in zip(stellen, wahl, strict=True):
            teile.append(wort[ab:s.start()] + (_ERSATZ[s.group()] if ja else s.group()))
            ab = s.end()
        aus.append("".join(teile) + wort[ab:])
    return aus


def woerter(volltext: str) -> dict[str, int]:
    """Wie oft jedes Wort (klein) im Text steht."""
    zahl: dict[str, int] = {}
    for w in _WORT.findall(volltext.casefold()):
        zahl[w] = zahl.get(w, 0) + 1
    return zahl


def umlaute(text: str, im_text: dict[str, int]) -> str:
    """Ersatzschreibungen, die der Text des Buchs öfter mit Umlaut schreibt als ohne, mit Umlaut."""
    def ersetze(m: re.Match) -> str:
        wort = m.group()
        if not _ERSATZ_STELLE.search(wort):
            return wort
        so = im_text.get(wort.casefold(), 0)
        beste = max(_schreibweisen(wort), key=lambda v: im_text.get(v.casefold(), 0), default=wort)
        return beste if im_text.get(beste.casefold(), 0) > so else wort
    return _WORT.sub(ersetze, text)


def autor_glatt(autor: str) -> str:
    """Ohne Platzhalter, jeder Name "Vorname Nachname"; mehrere bleiben durch Komma getrennt."""
    a = (autor or "").strip()
    if normiert(a) in {normiert(p) for p in PLATZHALTER}:
        return ""
    teile = [t.strip() for t in re.split(r"\s*;\s*|\s+&\s+", a) if t.strip()]
    if len(teile) == 1 and (m := re.fullmatch(r"([^,]+),\s*([^,]+)", a)) and " " not in m.group(1).strip() and len(m.group(2).split()) <= 3:
        return f"{m.group(2).strip()} {m.group(1).strip()}"          # "Beispiel, Nina": ein Name, umgestellt
    if len(teile) > 1:
        return ", ".join(autor_glatt(t) or t for t in teile)
    return a


def vertauscht(titel: str, autor: str, bekannte: set[str]) -> bool:
    """Steht ein bekannter Autor als Titel und der Autor ist keiner: Titel und Autor sind vertauscht."""
    def bekannt(name: str) -> bool:
        w = normiert(name).split()
        return bool(w) and (" ".join(w) in bekannte or " ".join(reversed(w)) in bekannte or normiert(autor_glatt(name)) in bekannte)
    return bool(titel and autor) and len(normiert(titel).split()) in (2, 3) and bekannt(titel) and not bekannt(autor)


def glaetten(titel: str, autor: str, volltext: str = "", bekannte: set[str] | None = None) -> Geglaettet:
    gruende = []
    t, a = titel or "", autor or ""
    if bekannte is not None and vertauscht(t, a, bekannte):
        t, a = a, t
        gruende.append("Titel und Autor getauscht")
    neu = titel_ohne_zusatz(t)
    if neu != t:
        gruende.append("Zusatz entfernt")
        t = neu
    if volltext:
        im_text = woerter(volltext)
        for feld in ("t", "a"):
            alt = t if feld == "t" else a
            neu = umlaute(alt, im_text)
            if neu != alt:
                gruende.append("Umlaute")
                t, a = (neu, a) if feld == "t" else (t, neu)
    neu = autor_glatt(a)
    if neu != a:
        gruende.append("Autor vereinheitlicht" if neu else "Platzhalter als Autor entfernt")
        a = neu
    return Geglaettet(titel=t, autor=a, gruende=list(dict.fromkeys(gruende)))
