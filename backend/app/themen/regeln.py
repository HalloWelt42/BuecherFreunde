"""Was zu den Themen gefragt wird: die Themenliste aus themen.json, wer Kandidat ist, die Anfrage an die KI und das Lesen
ihrer Antwort. Ein Buch ist nie Kandidat (Wunsch des Nutzers): Bücher erkennt man an der ISBN, auch tief im Text, und am
Aufbau (die Art, services/einordnung.py); ein EPUB ist nie ein Dokument. Wenige Seiten und ein schlichter Umschlag sprechen
für ein Dokument, die KI bekommt beides als Hinweis."""

from __future__ import annotations

import hashlib
import json
from functools import cache
from pathlib import Path

from pydantic import BaseModel

from backend.app.isbnsuche import erkennung
from backend.app.isbnsuche.kandidaten import als_seiten
from backend.app.services import sammlungsname

DATEI = Path(__file__).with_name("themen.json")
KEINS = "keins"
AUSZUG_ZEICHEN = 400


class Thema(BaseModel):
    schluessel: str
    name: str
    beschreibung: str


class Themenliste(BaseModel):
    kategorie: str
    arten: list[str]
    keins: str
    themen: list[Thema]

    @property
    def fassung(self) -> str:
        """Ändert sich die Liste, kommen alle Kandidaten neu dran."""
        return hashlib.sha256(self.model_dump_json().encode()).hexdigest()[:12]

    def thema(self, schluessel: str) -> Thema | None:
        return next((t for t in self.themen if t.schluessel == schluessel), None)

    def sammlungsname(self, t: Thema) -> str:
        return f"{self.kategorie}{sammlungsname.KATEGORIE_TRENNER}{t.name}"


@cache
def themenliste() -> Themenliste:
    return Themenliste(**json.loads(DATEI.read_text(encoding="utf-8")))


def kandidaten_sql(liste: Themenliste) -> tuple[str, tuple]:
    """Werke, die ein Thema bekommen können: eine der Arten, kein EPUB, keine ISBN, in keiner Sammlung."""
    ph = ",".join("?" * len(liste.arten))
    return (f"b.typ IN ({ph}) AND lower(b.file_format) != 'epub' AND COALESCE(b.isbn, '') = '' AND b.sammlung_id IS NULL",
            tuple(liste.arten))


def isbn_im_text(text: str, seiten: int | None) -> str:
    """Die erste gültige ISBN irgendwo im Text, auch weit hinten; leer ohne."""
    funde = erkennung.finde(als_seiten(text, seiten or None))
    return funde[0].isbn13 if funde else ""


class Werk(BaseModel):
    id: int
    title: str = ""
    author: str | None = ""
    file_name: str | None = ""
    page_count: int | None = 0
    umschlag_schlicht: int | None = None


def system(liste: Themenliste) -> str:
    themen = "; ".join(f"{t.schluessel} ({t.name}: {t.beschreibung})" for t in liste.themen)
    return (f"Du ordnest Fachtexte einer privaten Bibliothek nach Thema in die Kategorie {liste.kategorie}. Zu jedem nummerierten "
            "Werk bekommst du Titel, Autor, Dateiname, Seiten, ob der Umschlag schlicht ist, und den Anfang des Textes. "
            f"Wähle das eine Thema, das am besten passt: {themen}. Wähle {KEINS}, wenn es kein Fachtext zu Computern ist "
            f"({liste.keins}). Antworte mit einem Objekt mit dem Feld 'werke': genau ein Eintrag je Werk in derselben Reihenfolge, "
            "je mit 'nummer' und 'thema'.")


def schema(liste: Themenliste, anzahl: int) -> dict:
    werk = {"type": "object", "additionalProperties": False, "required": ["nummer", "thema"],
            "properties": {"nummer": {"type": "integer"}, "thema": {"type": "string", "enum": [*(t.schluessel for t in liste.themen), KEINS]}}}
    return {"type": "object", "additionalProperties": False, "required": ["werke"],
            "properties": {"werke": {"type": "array", "minItems": anzahl, "maxItems": anzahl, "items": werk}}}


def umschlag(w: Werk) -> str:
    return {1: "schlicht", 0: "gestaltet"}.get(w.umschlag_schlicht, "unbekannt")


def anfrage(werke: list[Werk], texte: list[str]) -> str:
    return "\n\n".join(f"{n}. Titel: {w.title} | Autor: {w.author or '-'} | Datei: {w.file_name or '-'} | Seiten: {w.page_count or '?'} | "
                       f"Umschlag: {umschlag(w)}\nAnfang: {' '.join(t[:AUSZUG_ZEICHEN].split())}"
                       for n, (w, t) in enumerate(zip(werke, texte, strict=True), 1))


def antwort_lesen(roh: object, werke: list[Werk], liste: Themenliste) -> dict[int, str]:
    """Je Werk das Thema ('' für keins); unbrauchbare Einträge fallen weg und das Werk kommt später wieder dran."""
    aus: dict[int, str] = {}
    if not isinstance(roh, dict) or not isinstance(roh.get("werke"), list):
        return aus
    for e in roh["werke"]:
        nr = e.get("nummer") if isinstance(e, dict) else None
        if not isinstance(nr, int) or isinstance(nr, bool) or not 1 <= nr <= len(werke):
            continue
        thema = e.get("thema")
        if thema == KEINS:
            aus.setdefault(werke[nr - 1].id, "")
        elif liste.thema(thema or ""):
            aus.setdefault(werke[nr - 1].id, thema)
    return aus
