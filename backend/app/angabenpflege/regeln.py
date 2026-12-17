"""Regeln für Titel und Autor, ohne Datenbank:

- Zusätze der Händler fallen weg: "(German Edition)", "(Deutsche Ausgabe)", ": Roman" am Ende.
- Umlaute in Ersatzschreibung ("Gefaehrliche") werden echte, wenn der Text des Buchs das Wort so schreibt; ohne Beleg im Text
  bleibt es, denn "Michael", "Israel" oder "Feuer" sind richtig.
- Platzhalter statt Autor ("authors_sort", "Unbekannt") fallen weg; "Beispiel, Nina" wird "Nina Beispiel".
- Ein Name trägt die Schreibweise, die die meisten Bücher tragen ("Mustre" wird "Mustré", "K.H.Muster" wird "K. H. Muster"),
  eine bloße Initiale den vollen Vornamen, wenn genau ein bekannter Autor passt (BF-146).
- Fußnotenzeichen aus PDF-Angaben fallen weg ("Anna Muster1", "Erika Probe*2"); was danach kein Name ist (Programme wie
  "Scanner2", Mailadressen, Versionsangaben), fällt ganz weg.
- Titel und Autor vertauscht ("Probe Paul" als Titel): der Titel ist ein bekannter Autor, der Autor nicht.
- Auszüge aus einem Wiki (BF-133) erkennt `wikiauszug` am Text: freie Lizenz am Ende und dazu die Quellen- und
  Bearbeiterliste, der Seitenkopf der Buchfunktion (Titel, Seite 1, Titel) oder Wikibooks am Ende; ein Buch, das Wikibooks
  nur als Quelle nennt, trägt keine freie Lizenz. Ihr Titel ist die erste Zeile, wenn das Buch keinen hat."""

from __future__ import annotations

import re
from itertools import product

from pydantic import BaseModel, Field

from backend.app.services.sammlungsfinder import normiert

_ZUSATZ = re.compile(r"\s*[\(\[]\s*(?:German|Deutsche|English|Englische|Kindle)\s+(?:Edition|Ausgabe)\s*[\)\]]", re.I)
_GATTUNG = re.compile(r"(?:\s*:|\s+-)\s*(?:Ein\s+)?(?:Roman|Thriller|Kriminalroman|Krimi|Psychothriller|Liebesroman|Fantasyroman|"
                      r"Science-Fiction-Roman|Erzählung|Erzählungen|Novelle)\s*$", re.I)
PLATZHALTER = frozenset({"authors_sort", "author_sort", "unbekannt", "unknown", "anonymous", "anonym", "none", "null", "n a", "various",
                         "unbekannter autor", "any", "user", "admin", "administrator", "standard", "mitarbeiter",
                         "contractor", "benutzer", "owner"})                      # auch Benutzerkonten aus PDF-Angaben
_FUSSNOTE = re.compile(r"(?<=[^\W\d_])[\d*\u2020\u2021]+(?=\s|$)")     # "Muster1", "Probe*2", "Name\u2020"
_REST = re.compile(r"^\W*(?:=\d+=|and\s+|und\s+)|\(\d+\)|(?:\s+\d{1,2})+$|[\\\s]+$")   # "=1=", "and ", "(001)", " 1 3", "\\"
_KEIN_NAME = re.compile(r"[@$:/\\]|https?|www\.|\w\.(?:com|de|net|org|edu|io|html?)\b|\d|\b(?:Inc|GmbH|Verlag|Build|Revision|Systems?)\b", re.I)
KUERZESTER_NAME = 4                         # so viele Zeichen hat ein Name mindestens, der allein steht
_ERSATZ = {"ae": "ä", "oe": "ö", "ue": "ü", "Ae": "Ä", "Oe": "Ö", "Ue": "Ü"}
_ERSATZ_STELLE = re.compile(r"[AaOoUu]e")
_WORT = re.compile(r"[^\W\d_]+")
REGELSTAND = 11                             # höher zählen, wenn sich die Regeln ändern: dann sieht der Lauf jedes Buch neu
HOECHSTENS_STELLEN = 4                     # so viele Ersatzstellen je Wort werden durchprobiert (2^n Schreibweisen)


_WIKI_QUELLEN = ("Quelle(n) und Bearbeiter des/der Artikel", "Article Sources and Contributors")
WIKI_ENDE = 30000                           # so viele Zeichen am Ende des Texts tragen Quellen und Lizenz
TITEL_PLATZHALTER = frozenset({"anonymous", "unbekannt", "unknown", "untitled", "ohne titel"})


def _seitenkopf(volltext: str) -> bool:
    """Die Buchfunktion des Wikis beginnt mit Artikelname, Seitenzahl 1 und wieder dem Artikelnamen."""
    z = [s.strip() for s in volltext[:2000].splitlines() if s.strip()][:3]
    return len(z) == 3 and z[1] == "1" and z[0] == z[2]


def wikiauszug(volltext: str) -> bool:
    ende = volltext[-WIKI_ENDE:]
    if not ("GNU Free Documentation License" in ende or "Creative Commons" in ende):
        return False
    return any(q in ende for q in _WIKI_QUELLEN) or _seitenkopf(volltext) or "wikibooks" in ende.lower()


def wikititel(titel: str, volltext: str) -> str:
    """Der Titel; fehlt er oder ist ein Platzhalter, die erste Zeile des Texts (der Artikelname)."""
    if titel.strip() and normiert(titel) not in {normiert(p) for p in TITEL_PLATZHALTER}:
        return titel
    erste = next((z.strip() for z in volltext.splitlines() if z.strip()), "")
    return erste[:200] or titel


_NUMMER_VORN = re.compile(r"\s*(\d{1,4})\s*[.\-:_ ]")
ANFANG = 3000                               # so viele Zeichen am Anfang des Texts nennen eine Reihe (Titelei)


class Sammlungsbild(BaseModel):
    """Was eine Sammlung ausmacht, für das Erkennen von Ausreißern (BF-135)."""
    id: int
    name: str
    autoren: set[str]                       # normiert
    art: str = "reihe"                      # nur in eine Reihe findet ein Buch über Text und Nummer; Hefte erkennt zeitschrift/
    baende: dict[str, str] = Field(default_factory=dict)   # Titel eines bekannten Bands (bandtitel) und seine Nummer


def bandtitel(titel: str) -> str:
    """Der Titel ohne Untertitel und Zusatz ("Blau wie der Morgen : Roman" wie "Blau wie der Morgen - Roman"), normiert."""
    return normiert(re.split(r"\s+[:/]\s+|\s+-\s+|:\s", titel or "")[0])


class Zugehoerigkeit(BaseModel):
    sammlung: int
    merkmale: list[str]
    band: str = ""


def zugehoerigkeit(titel: str, autor: str, datei: str, volltext: str, bilder: list[Sammlungsbild]) -> Zugehoerigkeit | None:
    """Die Sammlung, zu der ein Buch ohne Sammlung gehört: ihr Name im Anfang des Texts oder im Dateinamen, und dazu ein Autor
    der Sammlung oder eine Nummer vorn im Titel; oder der Titel eines bekannten Bands der Reihe und ihr Autor (BF-147). Ein
    Merkmal allein reicht nie. Nur Reihen: ein Heft erkennt allein seine Kennung (zeitschrift/erkennen.py), sonst landet ein
    Roman, der mit "die Woche" beginnt, in DIE WOCHE (BF-150)."""
    anfang, datei = volltext[:ANFANG].casefold(), (datei or "").casefold()
    namen = {normiert(x) for x in (autor or "").split(",") if normiert(x)}
    nummer = _NUMMER_VORN.match(titel or "")
    gesucht = bandtitel(titel)
    bilder = [s for s in bilder if s.art == "reihe"]
    for s in bilder:
        if gesucht and (band := s.baende.get(gesucht)) and namen & s.autoren:
            return Zugehoerigkeit(sammlung=s.id, merkmale=["Bandtitel", "Autor"], band=band)
    for s in bilder:
        n = s.name.casefold()
        merkmale = [m for m, ja in (("Text", n in anfang), ("Datei", n in datei), ("Autor", bool(namen & s.autoren)),
                                     ("Nummer", bool(nummer))) if ja]
        if len(merkmale) >= 2 and ("Text" in merkmale or "Datei" in merkmale):
            return Zugehoerigkeit(sammlung=s.id, merkmale=merkmale, band=str(int(nummer.group(1))) if nummer else "")
    return None


class Geglaettet(BaseModel):
    titel: str
    autor: str
    gruende: list[str] = []
    wiki: bool = False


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
    a = (autor or "").strip().replace("_ ", ", ").replace("_", " ")   # "Muster_ Erika": ein Komma aus einem Dateinamen
    if normiert(a) in {normiert(p) for p in PLATZHALTER}:
        return ""
    teile = [t.strip() for t in re.split(r"\s*;\s*|\s+&\s+|\s*/\s*|\s+and\s+|\s*\u00b7\s*", a) if t.strip()]
    if len(teile) == 1 and (m := re.fullmatch(r"([^,]+),\s*([^,]+)", a)) and " " not in m.group(1).strip() and len(m.group(2).split()) <= 3:
        return f"{m.group(2).strip()} {m.group(1).strip()}"          # "Beispiel, Nina": ein Name, umgestellt
    if len(teile) > 1:
        return ", ".join(n for t in teile if (n := autor_glatt(t)))
    return ein_name(a)


def ein_name(name: str) -> str:
    """Ein Name ohne Fußnotenzeichen; leer, wenn er danach keiner ist."""
    if len(name.split()) == 1 and re.search(r"\d", name):
        return ""                                                     # "Scanner2": ein Programm, keine Fußnote
    n = _REST.sub("", _FUSSNOTE.sub("", re.sub(r"\s*\([^()]*\)\s*$", "", name))).strip(" ,;")   # "(Firma)" am Ende
    n = " ".join(_REST.sub(" ", n).split())
    if not n or _KEIN_NAME.search(n) or (len(n.split()) == 1 and len(n) < KUERZESTER_NAME) or len(n.split()) > 5:
        return ""
    if n.lower() != n.upper() and not any(w[0].isupper() for w in n.split()):
        return ""                                                     # "jemand", "e mat": ein Benutzername, kein Name
    if normiert(n) in {normiert(p) for p in PLATZHALTER}:
        return ""
    return n


Bekannte = dict[str, int]                   # Autorennamen (normiert) und wie viele Bücher sie tragen
Schreibweisen = dict[str, str]              # je Autorenname (normiert) die Schreibweise, die die meisten Bücher tragen


def schreibweise(name: str, bekannte: Bekannte, schreibweisen: Schreibweisen) -> str:
    """Die Schreibweise, unter der die Bibliothek den Namen führt; eine Initiale ("E Muster") wird der volle Vorname, wenn
    genau ein bekannter Autor mit diesem Nachnamen so anfängt. Mehrere Namen (durch Komma getrennt) je für sich."""
    if "," in name:
        return ", ".join(schreibweise(t.strip(), bekannte, schreibweisen) for t in name.split(","))
    k = normiert(name)
    w = k.split()
    if len(w) == 2 and len(w[0]) == 1:
        passend = [b for b in bekannte if len(b.split()) == 2 and b.split()[1] == w[1] and len(b.split()[0]) > 1 and b[0] == w[0]]
        if len(passend) == 1:
            k = passend[0]
    elif len(w) == 1:                                                 # nur der Nachname ("Mustré"): der eine Autor dieses Namens
        passend = [b for b in schreibweisen if len(b.split()) > 1 and b.split()[-1] == k]
        if len(passend) == 1:
            k = passend[0]
    return schreibweisen.get(k, name)


def namensfolge(name: str, bekannte: Bekannte) -> str:
    """Ein Name in der Folge, in der ihn die Bibliothek meist führt: "Muster Erika" wird "Erika Muster", wenn mehr Bücher
    diese Form tragen. Mehrere Namen (durch Komma getrennt) je für sich."""
    if "," in name:
        return ", ".join(namensfolge(t.strip(), bekannte) for t in name.split(","))
    w = name.split()
    if len(w) not in (2, 3):
        return name
    hier = bekannte.get(normiert(name), 0)
    for anders in (" ".join(w[1:] + w[:1]), " ".join(reversed(w))):       # "Muster Erika Maria" und "Muster Erika"
        dort = bekannte.get(normiert(anders), 0)
        if dort > hier or (dort and dort == hier and _vorname(anders, bekannte) > _vorname(name, bekannte)):
            return anders
    return name


def _vorname(name: str, bekannte: Bekannte) -> int:
    """Wie oft das erste Wort bei anderen bekannten Namen vorn steht: bei Gleichstand der Bücher der Hinweis auf die Folge."""
    erstes = normiert(name).split()[0]
    return sum(1 for b in bekannte if len(b.split()) > 1 and b.split()[0] == erstes)


def _bekannt(name: str, bekannte: Bekannte) -> bool:
    w = normiert(name).split()
    return bool(w) and any(" ".join(f) in bekannte for f in (w, w[::-1], w[1:] + w[:1])) or normiert(autor_glatt(name)) in bekannte


def vertauscht(titel: str, autor: str, bekannte: Bekannte) -> bool:
    """Steht ein bekannter Autor als Titel und der Autor ist keiner: Titel und Autor sind vertauscht."""
    return bool(titel and autor) and len(normiert(titel).split()) in (2, 3) and _bekannt(titel, bekannte) and not _bekannt(autor, bekannte)


def autor_vorn_im_titel(titel: str, autor: str, bekannte: Bekannte) -> str:
    """ "Muster, Erika - Reihe 3" als Titel und der Autor ist keiner: der Name vorn ist der Autor, das Autorenfeld der Titel.
    Liefert den Namen oder ""."""
    vorn, _, rest = titel.partition(" - ")
    if rest and autor and _bekannt(vorn, bekannte) and not _bekannt(autor, bekannte) and len(normiert(vorn).split()) in (2, 3):
        return vorn.strip()
    return ""


def glaetten(titel: str, autor: str, volltext: str = "", bekannte: Bekannte | None = None,
             schreibweisen: Schreibweisen | None = None) -> Geglaettet:
    gruende = []
    t, a = titel or "", autor or ""
    if bekannte is not None and vertauscht(t, a, bekannte):
        t, a = a, namensfolge(t, bekannte)
        gruende.append("Titel und Autor getauscht")
    elif bekannte is not None and (vorn := autor_vorn_im_titel(t, a, bekannte)):
        t, a = a, vorn
        gruende.append("Titel und Autor getauscht")
    neu = titel_ohne_zusatz(t)
    if neu != t:
        gruende.append("Zusatz entfernt")
        t = neu
    wiki = bool(volltext) and wikiauszug(volltext)
    if wiki and (neu := wikititel(t, volltext)) != t:
        t = neu
        gruende.append("Titel aus dem Wiki")
    if volltext:
        im_text = woerter(volltext)
        for feld in ("t", "a"):
            alt = t if feld == "t" else a
            neu = umlaute(alt, im_text)
            if neu != alt:
                gruende.append("Umlaute")
                t, a = (neu, a) if feld == "t" else (t, neu)
    neu = autor_glatt(a)
    if bekannte and neu:
        neu = namensfolge(neu, bekannte)
        if schreibweisen:
            neu = schreibweise(neu, bekannte, schreibweisen)
    if neu != a:
        gruende.append("Autor vereinheitlicht" if neu else "Platzhalter als Autor entfernt")
        a = neu
    return Geglaettet(titel=t, autor=a, gruende=list(dict.fromkeys(gruende)), wiki=wiki)
