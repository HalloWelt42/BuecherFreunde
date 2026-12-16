"""Angaben eines Buchs, dessen Sammlung feststeht (BF-129): Band und reiner Titel aus Titel und Dateiname, der Autor einheitlich.

Anders als beim Finden von Reihen (services/sammlungsfinder.py) ist die Reihe hier bekannt. Deshalb gilt auch eine Nummer
ohne Reihennamen als Band ("2550 - Die Stadt der 10.000 Lampen"), und Nummern dürfen vierstellig sein wie bei Heftreihen.
Vorn im Text stehen Stücke, getrennt durch " - ": eine Nummer, der Name der Reihe (auch verschrieben oder als Abkürzung wie
"NW") oder beides ("NW 2541"). Was danach kommt, ist der Titel. Der Titel aus den Angaben der Datei geht vor, weil der
Dateiname oft ohne Umlaute und gekürzt ist; nennt er keinen Titel, gilt der aus dem Dateinamen.

Steht im Autorenfeld nur der Titel des Hefts oder ein Platzhalter wie "Unbekannt", ist der Autor leer. Mehrere Autoren stehen
mit "; " getrennt, jeder als "Vorname Nachname"."""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from pydantic import BaseModel

from backend.app.services.autorennamen import zerlegen
from backend.app.services.sammlungsfinder import autor_schluessel, erkennen, erster_autor, normiert, ohne_autor

NUMMER_STELLEN = 5
_TRENNER = re.compile(r"\s+-\s*|\s*-\s+|\s*:\s+")                     # " - ", "2547- Titel", "Reihe: Titel"; nie "Raum-Zeit"
_NUMMER = re.compile(rf"^(?:nr\.?\s*|band\s*|bd\.?\s*|heft\s*|#)?(\d{{1,{NUMMER_STELLEN}}})$", re.I)
_MIT_NUMMER = re.compile(rf"^(?P<reihe>.*?[^\W\d_].*?)\s+(?:nr\.?\s*|band\s*|bd\.?\s*|heft\s*|#)?(?P<band>\d{{1,{NUMMER_STELLEN}}})$", re.I)
KUERZEL_HOECHSTENS = 6
AEHNLICH_AB = 0.8                                                      # "Nortlicht Wanderer" ist noch die Reihe
KEIN_AUTOR = {"unbekannt", "unknown", "anonym", "anonymous", "n a", "na", "autor", "author"}


class Reihenangabe(BaseModel):
    band: str = ""                  # leer: keine Nummer gefunden
    titel: str = ""                 # ohne Reihe und Nummer; leer: kein Titel gefunden
    quelle: str = ""                # "titel" oder "dateiname": woher der Band kommt
    zweifel: str = ""               # Titel und Dateiname nennen verschiedene Bände


def _ist_kuerzel(stueck: str, reihe: str) -> bool:
    """Etwa "SF" für "Sternenfahrer" oder "DdW" für "Die dunkle Welt": kurz, mehrere Großbuchstaben, gleicher Anfang,
    die Buchstaben in dieser Folge im Namen."""
    s, r = stueck.strip(), normiert(reihe).replace(" ", "")
    gross = sum(z.isupper() for z in s)
    if not (2 <= len(s) <= KUERZEL_HOECHSTENS and s.isalpha() and gross >= 2 and s[0].isupper() and r and s[0].lower() == r[0]):
        return False
    rest = iter(r)
    return all(z in rest for z in s.lower())


def _ist_reihe(stueck: str, reihe: str) -> bool:
    s, r = normiert(stueck), normiert(reihe)
    if not s or not r:
        return False
    return s == r or _ist_kuerzel(stueck, reihe) or SequenceMatcher(None, s, r).ratio() >= AEHNLICH_AB


def _zerlegt(text: str, reihe: str) -> tuple[str, str]:
    """Band und Titel eines Texts: erst die Muster der Reihensuche, wenn sie diese Reihe nennen ("Reihe 3. Titel",
    "Titel (Reihe 4)"); sonst stehen vorn Nummer und Reihe, der Rest ist der Titel."""
    if (e := erkennen(text)) and _ist_reihe(e.reihe, reihe):
        return e.band, e.titel
    stuecke = [s for s in _TRENNER.split(" ".join(text.replace("_", " ").split())) if s]
    band = ""
    for i, stueck in enumerate(stuecke):
        if (m := _NUMMER.match(stueck)) and not band:
            band = str(int(m[1]))
        elif (m := _MIT_NUMMER.match(stueck)) and not band and _ist_reihe(m["reihe"], reihe):
            band = str(int(m["band"]))
        elif not _ist_reihe(stueck, reihe):
            return band, " - ".join(stuecke[i:])
    return band, ""


def lesen(titel: str, autor: str, dateiname: str, reihe: str) -> Reihenangabe:
    """Band und reiner Titel eines Buchs der Reihe `reihe` (Name der Sammlung)."""
    stamm = ohne_autor(dateiname, autor_schluessel(erster_autor(autor)))
    band_t, rest_t = _zerlegt(titel or "", reihe)
    band_d, rest_d = _zerlegt(stamm, reihe)
    band, quelle = (band_t, "titel") if band_t else (band_d, "dateiname") if band_d else ("", "")
    zweifel = f"Titel nennt Band {band_t}, Dateiname Band {band_d}" if band_t and band_d and band_t != band_d else ""
    rein = rest_t or rest_d
    if band and not band_t and rein.startswith(f"{band} "):                # "2486 Wispern im All"
        rein = rein[len(band) + 1:].strip()
    return Reihenangabe(band=band, titel=rein, quelle=quelle, zweifel=zweifel)


def autor_einheitlich(autor: str, titel: str = "") -> str:
    """"Muster, Paul A." -> "Paul A. Muster"; mehrere mit "; "; leer bei einem Platzhalter oder wenn nur der Titel dasteht."""
    namen = [n for n in zerlegen(autor) if normiert(n) not in KEIN_AUTOR]
    if titel and len(namen) == 1 and normiert(namen[0]) == normiert(titel):
        return ""
    return "; ".join(dict.fromkeys(namen))
