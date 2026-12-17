"""Ordnung der Bücherliste und das Zusammenfassen großer Sammlungen zu einem Eintrag (GET /api/books, BF-66).

Sortiert wird nach einem Schlüssel aus einem oder mehreren Teilen (`SORTIERUNGEN`), danach immer nach Titel und Nummer.
Die Bandfolge ist natürlich: Nummern der Zahl nach, Bände ohne Zahl dahinter, ohne Band immer zuletzt.

Zusammenfassen: die Bücher einer Sammlung, von der unter dem Filter mindestens `ab` Bücher dabei sind, erscheinen als ein
Eintrag. Er sortiert nach Titel unter dem Namen der Sammlung, nach Datum unter ihrem neuesten Buch, nach Autor unter ihrem
häufigsten Autor, sonst unter ihrem ersten Buch in der gewählten Ordnung. Die Bedingung `where` kommt fertig aus der
Schnittstelle und spricht die Bücher als `b` an; sie enthält schon die Sichtbarkeit des Profils (BF-78). Die Bewertung ist die des
Profils, nach dem sortiert wird (`Ordnung.profil_id`)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from backend.app.core.database import db
from backend.app.models.book import BESONDERES, Werkart
from backend.app.services.sammlungsname import KATEGORIE_TRENNER

STAPEL = 3                                      # so viele Umschläge zeigt ein Sammlungseintrag


def nach_art(art: Werkart, spalte: str = "b.typ") -> tuple[str, tuple]:
    """Bedingung für Bücher (Art leer) oder Besonderes (alles, was kein Buch ist, BF-77)."""
    if art == "buch":
        return f"COALESCE({spalte}, '') = ''", ()
    return f"{spalte} IN ({','.join('?' * len(BESONDERES))})", BESONDERES


@dataclass(frozen=True)
class Teil:
    """Ein Teil des Sortierschlüssels: ein SQL-Ausdruck über `b` (books) und `ud_sort` (Bewertung)."""

    ausdruck: str
    text: bool = False                          # Groß und Klein gelten gleich
    fest: str = ""                              # feste Richtung, gleich welche gewählt ist


def bandfolge(spalte: str) -> tuple[Teil, ...]:
    """Die natürliche Folge der Bände in `spalte`."""
    return (Teil(f"(COALESCE({spalte}, '') = '')", fest="ASC"),     # ohne Band zuletzt
            Teil(f"({spalte} NOT GLOB '[0-9]*')", fest="ASC"),      # Nummern vor Bänden ohne Zahl
            Teil(f"CAST({spalte} AS REAL)"),
            Teil(spalte, text=True))


# Hefte einer Zeitschrift (BF-131) nach Jahrgang, die Folge vor den Sonderheften, dann nach Nummer; Bände einer Reihe haben
# keinen Jahrgang, für sie gilt allein die Bandfolge.
AUSGABENFOLGE = (Teil("b.ausgabe_jahr"), Teil("b.sonderheft", fest="ASC"), Teil("(b.ausgabe_nr IS NULL)", fest="ASC"), Teil("b.ausgabe_nr"))
BANDFOLGE = AUSGABENFOLGE + bandfolge("b.band_nummer")

# Nach Sammlung (BF-147): je Kategorie ihre Sammlungen nebeneinander, nach Namen, darin in Bandfolge, die Bücher ohne Sammlung
# dahinter. Die Kategorie steht im Namen vor KATEGORIE_TRENNER ("Nina Beispiel | Insel-Saga"), sonst gilt der Autor; ein Buch
# ohne Sammlung gehört zur Kategorie seines Autors (services/sammlungsname.py). Eine reine Ansicht, die Teile vor der
# Bandfolge gelten auch für einen Sammlungseintrag (_schluessel_der_sammlung).


def kategorie(name: str, sonst: str) -> str:
    """SQL: der Teil von `name` vor dem Trenner, ohne Trenner `sonst`."""
    stelle = f"instr({name}, '{KATEGORIE_TRENNER}')"
    return f"CASE WHEN {stelle} > 0 THEN substr({name}, 1, {stelle} - 1) ELSE {sonst} END"


BUCHKATEGORIE = f"COALESCE((SELECT {kategorie('c.name', 'NULL')} FROM collections c WHERE c.id = b.sammlung_id), b.author)"
SAMMLUNGSNAME = "COALESCE((SELECT c.name FROM collections c WHERE c.id = b.sammlung_id), '')"
SAMMLUNGSFOLGE = (Teil(BUCHKATEGORIE, text=True), Teil("(b.sammlung_id IS NULL)", fest="ASC"), Teil(SAMMLUNGSNAME, text=True), *BANDFOLGE)

SORTIERUNGEN: dict[str, tuple[Teil, ...]] = {
    "titel": (Teil("b.title", text=True),),
    "autor": (Teil("b.author", text=True),),
    "datum": (Teil("b.created_at"),),
    "groesse": (Teil("b.file_size"),),
    "jahr": (Teil("b.year"),),
    "verlag": (Teil("b.publisher", text=True),),
    "bewertung": (Teil("COALESCE(ud_sort.rating, 0)"),),
    "band": BANDFOLGE,
    "sammlung": SAMMLUNGSFOLGE,
}
VORGABE = "titel"


@dataclass(frozen=True)
class Ordnung:
    name: str
    teile: tuple[Teil, ...]
    richtung: Literal["ASC", "DESC"]
    profil_id: str = ""                         # wessen Bewertung zählt

    @property
    def verbindung(self) -> str:
        """Was der Schlüssel an Tabellen dazu braucht (nur die Bewertung des Profils); ihre Werte in `werte`."""
        return "LEFT JOIN user_book_data ud_sort ON ud_sort.book_id = b.id AND ud_sort.profil_id = ?" if self.name == "bewertung" else ""

    @property
    def werte(self) -> tuple:
        return (self.profil_id,) if self.name == "bewertung" else ()

    def nach(self, spalten: list[str] | None = None) -> str:
        """Die Teile für ORDER BY, je mit Sortierfolge und Richtung; `spalten` statt der Ausdrücke, wenn schon berechnet."""
        ausdruecke = spalten or [t.ausdruck for t in self.teile]
        return ", ".join(f"{a}{' COLLATE NOCASE' if t.text else ''} {t.fest or self.richtung}"
                         for a, t in zip(ausdruecke, self.teile, strict=True))

    def sql(self) -> str:
        """ORDER BY für Bücher (`b`), mit Titel und Nummer am Schluss."""
        return f"{self.nach()}, b.title COLLATE NOCASE, b.id"


def ordnung(sortierung: str, richtung: str, profil_id: str = "") -> Ordnung:
    """Die Ordnung zu den Angaben der Anfrage; eine unbekannte Sortierung gilt als Titel."""
    name = sortierung if sortierung in SORTIERUNGEN else VORGABE
    return Ordnung(name, SORTIERUNGEN[name], "DESC" if richtung.lower() == "desc" else "ASC", profil_id)


BANDORDNUNG = Ordnung("band", BANDFOLGE, "ASC")


def gruppe(buendeln: bool) -> str:
    """SQL: wozu ein Buch (`b`) in der zusammengefassten Liste gehört; NULL ohne Sammlung. Gebündelt (BF-152) steht eine
    Kategorie mit mehreren Sammlungen ("Nina Beispiel | ...") als ein Eintrag da ('k:Nina Beispiel'), sonst jede Sammlung
    für sich ('c:13'). Ohne Bündeln, etwa im Filter einer Kategorie, ist jede Sammlung ein Eintrag."""
    einzeln = "'c:' || b.sammlung_id"
    if not buendeln:
        return f"CASE WHEN b.sammlung_id IS NULL THEN NULL ELSE {einzeln} END"
    kat, kat2 = kategorie("c.name", "''"), kategorie("c2.name", "''")
    return f"""(CASE WHEN b.sammlung_id IS NULL THEN NULL ELSE COALESCE(
                  (SELECT 'k:' || {kat} FROM collections c WHERE c.id = b.sammlung_id AND {kat} <> ''
                     AND (SELECT COUNT(*) FROM collections c2 WHERE {kat2} = {kat}) >= 2), {einzeln}) END)"""


class Eintrag(BaseModel):
    """Ein Eintrag der zusammengefassten Liste: ein Buch, eine Sammlung oder eine Kategorie mehrerer Sammlungen."""

    art: Literal["buch", "sammlung"]
    nr: int                                     # Buch oder Sammlung (bei einer Kategorie die ihres ersten Buchs)
    kategorie: str = ""                         # gebündelte Kategorie (BF-152), sonst leer
    sammlungen: int = 0                         # Sammlungen darin unter dem Filter
    name: str = ""                              # Sammlung: ihr Name, Kategorie: ihr Name
    anzahl: int = 0                             # Sammlung: ihre Bücher unter dem Filter
    autor: str = ""                             # Sammlung: ihr häufigster Autor unter dem Filter


class Zahlen(BaseModel):
    buecher: int                                # alle Bücher unter dem Filter
    sammlungen: int                             # davon zusammengefasste Sammlungen
    in_sammlungen: int                          # Bücher in diesen Sammlungen

    @property
    def eintraege(self) -> int:
        return self.buecher - self.in_sammlungen + self.sammlungen


def _vorab(where: str, o: Ordnung, buendeln: bool) -> str:
    """Die gefilterten Bücher mit Gruppe und Sortierschlüssel (k0, k1, ...) und die Gruppen, die zusammengefasst werden."""
    schluessel = ", ".join(f"{t.ausdruck} AS k{i}" for i, t in enumerate(o.teile))
    return f"""gefiltert AS (SELECT b.id, b.sammlung_id, {gruppe(buendeln)} AS gruppe, b.title, b.author, b.created_at, {schluessel}
                             FROM books b {o.verbindung} WHERE {where}),
               gruppen AS (SELECT gruppe, COUNT(*) AS n, COUNT(DISTINCT sammlung_id) AS s FROM gefiltert WHERE gruppe IS NOT NULL
                           GROUP BY gruppe HAVING COUNT(*) >= ?)"""


# der häufigste Autor einer Gruppe unter dem Filter; ein leerer Autor nur, wenn keiner dasteht
HAEUFIGSTER_AUTOR = """(SELECT x.author FROM gefiltert x WHERE x.gruppe = e.gruppe GROUP BY x.author
                        ORDER BY x.author = '', COUNT(*) DESC, x.author COLLATE NOCASE LIMIT 1)"""
# der Name des Eintrags: eine Kategorie heißt wie sie, eine Sammlung wie sie
EINTRAGSNAME = "CASE WHEN e.gruppe LIKE 'k:%' THEN substr(e.gruppe, 3) ELSE c.name END"


def _schluessel_der_sammlung(o: Ordnung) -> list[str]:
    """Der Sortierschlüssel eines Sammlungseintrags, je Teil; `e` ist ihr erstes Buch in der Ordnung."""
    if o.name == "titel":
        return [EINTRAGSNAME]
    if o.name == "datum":
        return ["(SELECT MAX(x.created_at) FROM gefiltert x WHERE x.gruppe = e.gruppe)"]
    if o.name == "autor":
        return [HAEUFIGSTER_AUTOR]
    if o.name == "sammlung":
        return [kategorie("c.name", HAEUFIGSTER_AUTOR), "0", EINTRAGSNAME, *[f"e.k{i}" for i in range(3, len(o.teile))]]
    return [f"e.k{i}" for i in range(len(o.teile))]


async def zahlen(where: str, werte: tuple, ab: int, buendeln: bool) -> Zahlen:
    z = await db.fetch_one(f"""WITH {_vorab(where, ordnung(VORGABE, 'asc'), buendeln)}
                               SELECT (SELECT COUNT(*) FROM gefiltert) AS buecher, (SELECT COUNT(*) FROM gruppen) AS sammlungen,
                                      (SELECT COALESCE(SUM(n), 0) FROM gruppen) AS in_sammlungen""", (*werte, ab))
    return Zahlen(**z) if z else Zahlen(buecher=0, sammlungen=0, in_sammlungen=0)


async def eintraege(where: str, werte: tuple, o: Ordnung, ab: int, anzahl: int, versatz: int, buendeln: bool) -> list[Eintrag]:
    """Eine Seite der zusammengefassten Liste in Anzeigereihenfolge."""
    k = [f"k{i}" for i in range(len(o.teile))]
    buch_schluessel = ", ".join(f"g.{s}" for s in k)
    sql = f"""WITH {_vorab(where, o, buendeln)},
              erste AS (SELECT * FROM (SELECT g.*, ROW_NUMBER() OVER (PARTITION BY g.gruppe
                                                     ORDER BY {o.nach([f'g.{s}' for s in k])}, g.title COLLATE NOCASE, g.id) AS rang
                                       FROM gefiltert g WHERE g.gruppe IN (SELECT gruppe FROM gruppen)) WHERE rang = 1),
              eintraege AS (
                  SELECT 'buch' AS art, g.id AS nr, '' AS kategorie, 0 AS sammlungen, g.title AS name, 0 AS anzahl, '' AS autor,
                         {buch_schluessel} FROM gefiltert g
                  WHERE g.gruppe IS NULL OR g.gruppe NOT IN (SELECT gruppe FROM gruppen)
                  UNION ALL
                  SELECT 'sammlung', c.id, CASE WHEN e.gruppe LIKE 'k:%' THEN substr(e.gruppe, 3) ELSE '' END,
                         (SELECT s FROM gruppen WHERE gruppe = e.gruppe), {EINTRAGSNAME},
                         (SELECT n FROM gruppen WHERE gruppe = e.gruppe), {HAEUFIGSTER_AUTOR},
                         {', '.join(f'{a} AS {s}' for a, s in zip(_schluessel_der_sammlung(o), k, strict=True))}
                  FROM erste e JOIN collections c ON c.id = e.sammlung_id)
              SELECT art, nr, kategorie, sammlungen, name, anzahl, COALESCE(autor, '') AS autor FROM eintraege
              ORDER BY {o.nach(k)}, name COLLATE NOCASE, art, nr LIMIT ? OFFSET ?"""
    return [Eintrag(**z) for z in await db.fetch_all(sql, (*o.werte, *werte, ab, anzahl, versatz))]


def schluessel(e: Eintrag) -> str:
    """Die Gruppe eines Sammlungseintrags, wie gruppe() sie bildet."""
    return f"k:{e.kategorie}" if e.kategorie else f"c:{e.nr}"


async def stapel(where: str, werte: tuple, eintraege: list[Eintrag], spalten: str, buendeln: bool) -> dict[str, list[dict]]:
    """Je Sammlungseintrag (nach schluessel()) seine ersten Bücher nach Band unter dem Filter, für die Umschläge."""
    if not eintraege:
        return {}
    gruppen = [schluessel(e) for e in eintraege]
    ph = ",".join("?" * len(gruppen))
    zeilen = await db.fetch_all(f"""SELECT * FROM (SELECT {spalten}, {gruppe(buendeln)} AS gruppe_, ROW_NUMBER() OVER (
                                                       PARTITION BY {gruppe(buendeln)} ORDER BY {BANDORDNUNG.sql()}) AS rang
                                                   FROM books b WHERE ({where}) AND {gruppe(buendeln)} IN ({ph}))
                                    WHERE rang <= ? ORDER BY gruppe_, rang""", (*werte, *gruppen, STAPEL))
    je: dict[str, list[dict]] = {}
    for z in zeilen:
        z.pop("rang")
        je.setdefault(z.pop("gruppe_"), []).append(z)
    return je
