"""Vorschläge der Regeln für die Bücher einer Sammlung (BF-129), ohne Datenbank: aus Titel, Autor und Dateiname jedes Buchs
und dem, was die ganze Sammlung zeigt.

- Band und reiner Titel aus Titel oder Dateiname (services/reihenangaben.py), der Autor einheitlich geschrieben.
- Ohne Sprache bekommt ein Buch die Hauptsprache der Sammlung.
- Nicht dazu gehört ein Buch ohne jede Nummer und ohne Band, und eins, dessen Nummer nur im Dateinamen steht (und nicht schon sein Band ist) und dessen Autor sonst kein
  Buch der Sammlung geschrieben hat: so kommen fremde Bücher mit einer Jahreszahl vorn im Dateinamen in eine Reihe.
- Falsch gelesenes UTF-8 in Titel und Autor wird repariert; schon verlorene Zeichen sind ein Zweifel.
- Zwei Bücher mit demselben Band sind ein Zweifel, den der Nutzer selbst ansieht.
- Kennt eine Quelle den Band (das Wiki der Reihe, sammlungspflege/wikiabgleich.py), gilt ihr Autor, und ihr Titel gilt, wenn er
  dem des Buchs ähnelt (Schreibweise); ein ganz anderer Titel ist ein Zweifel: vielleicht steckt ein anderes Heft in der Datei.
- Sonst gilt ein Titel, den die KI geglättet hat (sammlungspflege/kititel.py), solange das Buch noch den Titel trägt, den sie sah."""

from __future__ import annotations

from collections import Counter
from difflib import SequenceMatcher

from backend.app.luecken.sprachen import hauptsprache
from backend.app.quellen.sprache import kuerzel
from backend.app.sammlungspflege.modelle import Aenderung, Buchstand, Buchvorschlag
from backend.app.services import reihenangaben
from backend.app.services.autorennamen import zerlegen
from backend.app.services.data_cleaner import VERLOREN, zeichen_reparieren
from backend.app.services.sammlungsfinder import autor_schluessel


def _schluessel(autor: str) -> set[str]:
    return {autor_schluessel(n) for n in zerlegen(reihenangaben.autor_einheitlich(autor))}


SCHREIBWEISE_AB = 0.6               # so ähnlich muss der Titel der Quelle dem des Buchs sein, damit er ihn ersetzt
QUELLE = "laut Wiki der Reihe"


def _aehnlich(a: str, b: str) -> float:
    return SequenceMatcher(None, a.casefold(), b.casefold()).ratio()


def vorschlaege(reihe: str, buecher: list[Buchstand], quelle: dict[int, tuple[str, str]] | None = None,
                ki: dict[int, str] | None = None) -> list[Buchvorschlag]:
    """Je Buch die Änderungen der Regeln und der Quelle (Nummer -> Titel, Autor); Bücher ohne Änderung und ohne Zweifel fehlen."""
    quelle, ki = quelle or {}, ki or {}
    gelesen = {b.id: reihenangaben.lesen(b.titel, b.autor, b.dateiname, reihe) for b in buecher}
    haupt = hauptsprache(b.sprache for b in buecher)
    # gehört sicher dazu: die Nummer steht im Titel, oder der Band stimmt schon mit ihr überein (nach einer Pflege steht sie nur noch dort)
    bestaetigt = {b.id for b in buecher if gelesen[b.id].band and gelesen[b.id].band == b.band}
    sicher = [b for b in buecher if gelesen[b.id].quelle == "titel" or b.id in bestaetigt]
    autoren_der_reihe = set().union(*(_schluessel(b.autor) for b in sicher)) if sicher else set()
    heraus: dict[int, str] = {}
    for b in buecher:
        e = gelesen[b.id]
        if not e.band and not b.band:
            heraus[b.id] = "Weder Titel noch Dateiname nennen eine Nummer, und es hat keinen Band"
        elif e.quelle == "dateiname" and b.id not in bestaetigt and autoren_der_reihe and (eigene := _schluessel(b.autor)) and not eigene & autoren_der_reihe:
            heraus[b.id] = f"Die Nummer {e.band} steht nur im Dateinamen, und der Autor schreibt sonst kein Buch dieser Sammlung"
    belegt = Counter(gelesen[b.id].band for b in buecher if b.id not in heraus)
    ergebnis = []
    for b in buecher:
        if b.id in heraus:
            ergebnis.append(Buchvorschlag(buch_id=b.id, titel=b.titel, dateiname=b.dateiname, heraus=heraus[b.id]))
            continue
        e = gelesen[b.id]
        wo = "im Titel" if e.quelle == "titel" else "im Dateinamen"
        titel = zeichen_reparieren(e.titel or b.titel)
        titelgrund = " und ".join(g for g, ja in (("ohne Reihe und Nummer", (e.titel or b.titel) != b.titel), ("Zeichen repariert", titel != (e.titel or b.titel))) if ja)
        neu = {"band": (e.band, f"Nummer {wo}", "regel"), "titel": (titel, titelgrund, "regel"),
               "autor": (reihenangaben.autor_einheitlich(zeichen_reparieren(b.autor), e.titel), "einheitlich geschrieben", "regel"),
               "sprache": (kuerzel(b.sprache) or haupt, "Hauptsprache der Sammlung", "regel")}
        zweifel = [e.zweifel] if e.zweifel else []
        nummer = e.band or b.band
        if nummer.isdigit() and int(nummer) in quelle:
            q_titel, q_autor = quelle[int(nummer)]
            if q_autor:
                neu["autor"] = (reihenangaben.autor_einheitlich(q_autor), QUELLE, "quelle")
            if q_titel and q_titel != titel:
                if _aehnlich(q_titel, titel) >= SCHREIBWEISE_AB:
                    neu["titel"] = (q_titel, f"Schreibweise {QUELLE}", "quelle")
                else:
                    zweifel.append(f'Laut Wiki der Reihe heißt Band {nummer} "{q_titel}"')
        if neu["titel"][2] == "regel" and (k := ki.get(b.id)) and k != titel:
            neu["titel"] = (k, "geglättet von der KI", "ki")          # ein Titel laut Wiki geht vor
        alt = {"band": b.band, "titel": b.titel, "autor": b.autor, "sprache": b.sprache}
        aenderungen = [Aenderung(feld=f, alt=alt[f], neu=wert, herkunft=herkunft, grund=grund)
                       for f, (wert, grund, herkunft) in neu.items() if (wert or f == "autor") and wert != alt[f]]   # ein Platzhalter als Autor wird leer
        if VERLOREN in b.titel + b.autor:
            zweifel.append("Im Titel oder Autor fehlen Zeichen, die schon beim Lesen der Datei verloren gingen")
        if not e.band:
            zweifel.append(f"Weder Titel noch Dateiname nennen eine Nummer, der Band {b.band} stammt von woanders")
        if belegt[e.band] > 1:
            zweifel.append(f"Band {e.band} gibt es {belegt[e.band]} mal")
        if aenderungen or zweifel:
            ergebnis.append(Buchvorschlag(buch_id=b.id, titel=b.titel, dateiname=b.dateiname, aenderungen=aenderungen, zweifel=zweifel))
    return ergebnis
