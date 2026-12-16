"""Ein Heft am Namen erkennen (BF-131): welche Zeitschrift, welcher Jahrgang, welche Nummer, ob Sonderheft. Gelesen werden
Titel und Dateiname in den üblichen Schreibweisen:

    "Testheft (07/2017)"    "Wochenblatt 02_2017"    "Spielheft Technik 09-2010"    "Die Woche Nr. 41/2017 (05.10.2017)"
    "f't Magazin Sonderheft (Basteln) - 02 2025"    "Ft 2007.01"    "Q.R. (022017)"    "DIE WOCHE - Nr. 13, 24.03.2022"
    "(Ebook - German) Linux-Magazin - Ausgabe 05.2003"    "DIE-WOCHE-gesamt-15-2022-07.04.2022"

Ein Name muss vor der Ausgabe stehen und die Nummer zur Zahl der Hefte im Jahr passen; "1996.2 - Titel" oder ein bloßes
Datum sind keine Ausgabe."""

from __future__ import annotations

import re
from datetime import date

from pydantic import BaseModel

from backend.app.zeitschrift.modelle import HEFTE_JE_JAHR_HOECHSTENS, Ausgabe

ERSTES_JAHR = 1900
_SONDER = re.compile(r"\b(Sonderheft|Sonderausgabe|Spezial|Special|Extra)\b", re.I)
_AUSGABE = re.compile(
    r"^(?P<name>.*?\S)\s*(?:[-,]\s*)?"                         # der Name der Zeitschrift
    r"(?:\(\s*(?P<thema>[^()]*)\)\s*(?:-\s*)?)?"                # Sonderheft (Thema) -
    r"\(?\s*(?:(?<![\w'-])(?:Nr\.?|Heft|Ausgabe)\s*)?"     # "Nr. 41", nicht das Ende von "Test-Heft"
    r"(?P<nr>\d{1,3})\s*[/_\-. ]\s*(?P<jahr>(?:19|20)\d\d)\s*\)?"
    r"(?:\s*\(\d{1,2}\.\d{1,2}\.\d{4}\))?\s*$",                 # ein Datum dahinter, wie bei Wochenzeitungen
    re.I)
_JAHR_ZUERST = re.compile(r"^(?P<name>.*?[^\W\d_].*?)\s*[-,]?\s+(?P<jahr>(?:19|20)\d\d)[./_\-](?P<nr>\d{1,3})$")     # "Ft 2007.01"
_ZUSAMMEN = re.compile(r"^(?P<name>.*?\S)\s*\(\s*(?P<nr>\d\d)(?P<jahr>(?:19|20)\d\d)\s*\)$")                    # "Q.R. (022017)"
_NR_DATUM = re.compile(r"^(?P<name>.*?\S)\s*[-,]?\s*(?:Nr\.?|Ausgabe)\s*(?P<nr>\d{1,3})\s*[,/]?\s*"
                       r"\(?\d{1,2}\.\d{1,2}\.(?P<jahr>(?:19|20)\d\d)\)?$", re.I)                                 # "DIE WOCHE - Nr. 13, 24.03.2022"
MUSTER = (_NR_DATUM, _AUSGABE, _JAHR_ZUERST, _ZUSAMMEN)       # das genaueste zuerst
_VORSPANN = re.compile(r"^\s*\((?:e-?book|german|deutsch)[^()]*\)\s*-?\s*", re.I)                  # "(Ebook - German) "
_DATUM_HINTEN = re.compile(r"[-\s]+\d{1,2}\.\d{1,2}\.(?:19|20)\d\d$")                                     # "-07.04.2022" hinter Nr. und Jahr
FUELLWOERTER = frozenset({"gesamt", "komplett", "ebook", "e-book", "german", "deutsch", "pdf"})
_ENDUNG = re.compile(r"\.(pdf|epub|mobi|azw3)$", re.I)
_ANHANG = re.compile(r"\s+-\s+(Unbekannt|[^-]*(GmbH|Verlag|KG|AG)[^-]*)(\s+-.*)?$", re.I)   # "- Verlag" oder "- Unbekannt"


class Heft(BaseModel, frozen=True):
    """Was der Name über ein Heft sagt."""

    zeitschrift: str
    ausgabe: Ausgabe
    thema: str = ""                  # bei einem Sonderheft, wenn der Name es nennt


def _bereinigt(text: str) -> str:
    t = _VORSPANN.sub("", _ENDUNG.sub("", (text or "").strip()))
    t = _ANHANG.sub("", t).replace("_", " ").strip()
    if not _NR_DATUM.match(t):
        t = _DATUM_HINTEN.sub("", t)                                  # ein Datum hinter der Ausgabe sagt nichts Neues
    return t


def _name(roh: str) -> str:
    """Der Name ohne Füllwörter; "DIE-WOCHE-gesamt" wird "DIE WOCHE"."""
    teile = roh.replace("_", " ").split()
    if len(teile) == 1 and roh.count("-") >= 2:
        teile = roh.split("-")                                       # Bindestriche statt Leerzeichen; "Linux-Magazin" bleibt
    teile = [t for t in teile if t.casefold() not in FUELLWOERTER]
    return " ".join(teile).strip(" -,")


def _aus(text: str, heute: date) -> Heft | None:
    t = _bereinigt(text)
    m = next((m for muster in MUSTER if (m := muster.match(t))), None)
    if not m:
        return None
    nr, jahr = int(m["nr"]), int(m["jahr"])
    if not (ERSTES_JAHR <= jahr <= heute.year + 1 and 1 <= nr <= HEFTE_JE_JAHR_HOECHSTENS):
        return None
    name = _name(m["name"])
    sonder = bool(_SONDER.search(name))
    name = " ".join(_SONDER.sub(" ", name).split()).strip(" -,")
    if len(re.findall(r"[^\W\d_]", name)) < 2 or re.search(r"[\d(]$", name):   # ohne Buchstaben, oder "2010-2016": kein Heft
        return None
    return Heft(zeitschrift=name, ausgabe=Ausgabe(jahr=jahr, nr=nr, sonderheft=sonder),
                thema=(m.groupdict().get("thema") or "").strip() if sonder else "")


def heft(titel: str, dateiname: str = "", heute: date | None = None) -> Heft | None:
    """Das Heft, das Titel oder Dateiname nennen; der Titel zuerst. None: kein Heft einer Zeitschrift."""
    heute = heute or date.today()
    return _aus(titel, heute) or _aus(dateiname, heute)
