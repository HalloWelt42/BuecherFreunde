"""Ein Wiki zu einer Reihe als Quelle (BF-129): je Band eine Seite, darauf eine Vorlage mit Feldern wie Titel und Autor.

Gelesen wird jede Seite als Rohtext (`?action=raw`, das kann jedes Wiki dieser Bauart), eine Weiterleitung ("#REDIRECT [[Titel]]")
wird einmal verfolgt. Aus der ersten Vorlage der Seite zählen nur ihre benannten Felder; was dort an Verweisen, Hervorhebungen und
Anmerkungen steht, wird zu schlichtem Text. Welche Seite zu einem Band gehört und wie die Felder heißen, sagt die Einstellung der
Sammlung (sammlungspflege/wikiabgleich.py); hier ist nichts auf ein bestimmtes Wiki zugeschnitten.

Wie bei jeder Quelle geht der Abruf durch den gemeinsamen Takt (quellen/abruf.py): zwischen zwei Anfragen an dasselbe Wiki liegen
mindestens `REIHENWIKI_ABSTAND_S` Sekunden, mehr, wenn die robots.txt des Wikis einen größeren Abstand (Crawl-delay) verlangt.
Antworten bleiben im Vorrat, ein zweiter Abgleich fragt also nur, was neu ist."""

from __future__ import annotations

import html
import math
import re
from urllib.parse import quote, urlsplit

from pydantic import BaseModel

from backend.app.core.config import settings
from backend.app.quellen.abruf import Frage, hole
from backend.app.quellen.regeln import Regel

PLATZHALTER = "{band}"
WEITERLEITUNG = re.compile(r"^\s*#(?:REDIRECT|WEITERLEITUNG)\s*\[\[([^\]|#]+)", re.I)
_VERWEIS = re.compile(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]")              # [[Ziel|Text]] und [[Ziel]] -> Text
_AUSSEN = re.compile(r"\[(?:https?:)?//\S+\s*([^\]]*)\]")             # [https://... Text] -> Text
_ANMERKUNG = re.compile(r"<ref[^>/]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->", re.S)
_AUTOREN_TRENNER = re.compile(r"\s*(?:<br\s*/?>|;|\bund\b|\band\b|&)\s*", re.I)
_SEITE_HOECHSTENS = 20000                                              # vom Kopf einer Seite steht die Vorlage immer vorn


class Wikiangaben(BaseModel):
    seite: str                        # die gelesene Seite, nach einer Weiterleitung die Zielseite
    titel: str = ""
    autoren: list[str] = []


def regel(adresse: str, abstand_s: float) -> Regel:
    """Die Regel für genau dieses Wiki: nur sein Rechner, sein Abstand."""
    rechner = urlsplit(adresse).hostname or ""
    return Regel(kennung="reihenwiki", name="Reihen-Wiki", anbieter=rechner, schalter="reihenwiki_enabled", art="bestand",
                 adresse=adresse, rechner=frozenset({rechner}), abstand_s=abstand_s, je_minute=max(1, math.floor(60 / abstand_s)),
                 zeit_s=30, treffer_tage=180, leer_tage=30)


def seitenname(muster: str, nummer: int) -> str:
    return muster.replace(PLATZHALTER, str(nummer))


def seitenadresse(adresse: str, seite: str) -> str:
    """Wiki-Adresse und Seitenname zusammen; Leerzeichen werden wie im Wiki zu Unterstrichen."""
    return adresse.rstrip("/") + "/" + quote(seite.strip().replace(" ", "_"), safe=":/()',!")


# -- Lesen ---------------------------------------------------------------------------------------------------------------------

def _kopf(text: str) -> str:
    """Nur was zählt: die Weiterleitung oder die erste Vorlage; der Rest der Seite (Handlung, Bilder) bleibt draußen."""
    if WEITERLEITUNG.match(text):
        return text.splitlines()[0]
    anfang = text.find("{{")
    if anfang < 0:
        return ""
    tiefe, i = 0, anfang
    while i < min(len(text), anfang + _SEITE_HOECHSTENS):
        if text.startswith("{{", i):
            tiefe, i = tiefe + 1, i + 2
        elif text.startswith("}}", i):
            tiefe, i = tiefe - 1, i + 2
            if tiefe == 0:
                return text[anfang:i]
        else:
            i += 1
    return text[anfang:i]


def felder(vorlage: str) -> dict[str, str]:
    """Die benannten Felder der äußersten Vorlage; Teile in inneren Vorlagen und Verweisen trennen nichts."""
    innen = vorlage[2:-2] if vorlage.startswith("{{") and vorlage.endswith("}}") else vorlage
    teile, tiefe, start = [], 0, 0
    i = 0
    while i < len(innen):
        zwei = innen[i:i + 2]
        if zwei in ("{{", "[["):
            tiefe, i = tiefe + 1, i + 2
            continue
        if zwei in ("}}", "]]"):
            tiefe, i = max(0, tiefe - 1), i + 2
            continue
        if innen[i] == "|" and tiefe == 0:
            teile.append(innen[start:i])
            start = i + 1
        i += 1
    teile.append(innen[start:])
    aus: dict[str, str] = {}
    for teil in teile[1:]:
        name, gleich, wert = teil.partition("=")
        if gleich:
            aus[name.strip().casefold()] = wert.strip()
    return aus


def _zeichen(wert: str) -> str:
    """Benannte Zeichen ("&nbsp;", "&shy;") zu echten, vor allem anderen: sonst trennt ihr "&" Autoren. Weiche Trennstellen fallen weg."""
    return html.unescape(wert).replace("\u00ad", "").replace("\u00a0", " ")


def zielseite(kopf: str) -> str:
    """Wohin eine Weiterleitung führt, sonst leer. Benannte Zeichen zuerst: "M&nbsp;19" ist die Seite "M 19"; wörtlich gefragt gibt
    es sie nicht, und ein Wiki kann das mit 403 beantworten (BF-160)."""
    m = WEITERLEITUNG.match(_zeichen(kopf))
    return re.sub(r"\s+", " ", m[1]).strip() if m else ""


def klartext(wert: str) -> str:
    """Wiki-Auszeichnung zu schlichtem Text: Verweise zu ihrem Text, Anmerkungen und innere Vorlagen weg, Leerzeichen wie gewohnt."""
    text = _ANMERKUNG.sub("", _zeichen(wert))
    text = _VERWEIS.sub(r"\1", text)
    text = _AUSSEN.sub(r"\1", text)
    while (neu := re.sub(r"\{\{[^{}]*\}\}", "", text)) != text:
        text = neu
    text = re.sub(r"'{2,}", "", text)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip(" ,;")


def autoren(wert: str) -> list[str]:
    """Mehrere Autoren eines Felds, je einer; was in Klammern dahinter steht (Mitarbeit, Pseudonym), gehört nicht zum Namen."""
    ohne = _ANMERKUNG.sub("", _zeichen(wert))
    ohne = re.sub(r"''\(.*?\)''|\([^)]*\)", "", ohne)
    namen = [klartext(n) for n in _AUTOREN_TRENNER.split(_VERWEIS.sub(r"\1", ohne))]
    return [n for n in namen if n and n not in ("-", "–", "?")]


def angaben(seite: str, vorlage: str, titel_feld: str, autor_feld: str) -> Wikiangaben | None:
    werte = felder(vorlage)
    titel, autor = werte.get(titel_feld.casefold(), ""), werte.get(autor_feld.casefold(), "")
    if not (titel or autor):
        return None
    return Wikiangaben(seite=seite, titel=klartext(titel), autoren=autoren(autor))


# -- Abruf ---------------------------------------------------------------------------------------------------------------------

def _frage(adresse: str, seite: str) -> Frage:
    return Frage(adresse=seitenadresse(adresse, seite), felder=(("action", "raw"),), leer_bei=frozenset({404}),
                 lies=lambda roh: roh.decode("utf-8", "replace"), ist_leer=lambda t: not t.strip(), verdichte=_kopf)


async def abstand(adresse: str) -> float:
    """Der Abstand zwischen zwei Anfragen: der eingestellte, oder der größere, den die robots.txt des Wikis verlangt."""
    teile = urlsplit(adresse)
    frage = Frage(adresse=f"{teile.scheme}://{teile.netloc}/robots.txt", leer_bei=frozenset({404, 403}),
                  lies=lambda roh: roh.decode("utf-8", "replace"))
    text = await hole(regel(adresse, settings.reihenwiki_abstand_s), frage) or ""
    return max(settings.reihenwiki_abstand_s, crawl_delay(text))


def crawl_delay(robots: str) -> float:
    """Crawl-delay für alle (User-agent: *); 0 ohne Angabe."""
    fuer_alle, wert = False, 0.0
    for zeile in robots.splitlines():
        name, _, inhalt = zeile.split("#", 1)[0].partition(":")
        name, inhalt = name.strip().casefold(), inhalt.strip()
        if name == "user-agent":
            fuer_alle = inhalt == "*"
        elif name == "crawl-delay" and fuer_alle:
            try:
                wert = max(wert, float(inhalt))
            except ValueError:
                pass
    return wert


async def band(adresse: str, muster: str, nummer: int, titel_feld: str, autor_feld: str, abstand_s: float) -> Wikiangaben | None:
    """Was das Wiki zu einem Band weiß; None, wenn es die Seite nicht gibt oder sie keins der Felder trägt."""
    r = regel(adresse, abstand_s)
    seite = seitenname(muster, nummer)
    kopf = await hole(r, _frage(adresse, seite))
    if kopf and (ziel := zielseite(kopf)):
        seite = ziel
        kopf = await hole(r, _frage(adresse, seite))
    return angaben(seite, kopf, titel_feld, autor_feld) if kopf else None
