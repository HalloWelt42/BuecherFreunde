"""Zentrale Konfiguration - alle Werte aus .env oder Umgebungsvariablen."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings


def _project_root() -> Path:
    """Ermittelt das Projektstammverzeichnis (zwei Ebenen über diesem Modul)."""
    return Path(__file__).resolve().parent.parent.parent.parent


def _read_version() -> str:
    """Liest die Version aus der zentralen VERSION-Datei."""
    version_file = _project_root() / "VERSION"
    if version_file.exists():
        return version_file.read_text().strip()
    return "0.0.0"


class Settings(BaseSettings):
    """Anwendungskonfiguration mit Umgebungsvariablen."""

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    external_port: int = 8160

    # Pfade
    storage_dir: Path = _project_root() / "storage"
    external_dir: Path = _project_root() / "external"
    import_dir: Path = _project_root() / "import"
    database_dir: Path = _project_root() / "database"
    # Orte des Neubaus (ablage/orte.py); ohne Angabe liegen sie wie früher beim Speicher und bei der Datenbank
    suche_dir: Path = Path("")
    umschlaege_dir: Path = Path("")
    zwischen_dir: Path = _project_root() / "zwischen"
    zwischen_mb: int = 900             # so viel dürfen Originale im Zwischenspeicher belegen
    # Arbeitsprozesse für schwere Dateien (core/arbeitsprozess.py, BF-120): so viel Adressraum darf einer höchstens belegen;
    # darüber scheitert nur das eine Buch, nie der Rechner (auf dem Pi greift keine Speichergrenze für Container)
    arbeitsprozess_speicher_mb: int = Field(default=3072, ge=256)
    # Zeichnungen einer PDF-Seite liest nur, wer ihren Inhalt bis zu dieser Größe (gepackt) hat (services/pdfseite.py, BF-120):
    # eine Abbildung aus 3,4 Millionen Rechtecken (24 MB) belegte beim Auslesen alle 16 GB
    pdf_zeichnungen_bis_kb: int = Field(default=1024, ge=16)
    ansagen_takt_s: float = Field(default=600, ge=1)   # so oft sieht der Auftrag "Ansagen erstellen" nach, auch ohne Anstoß (BF-78)
    stimmproben_erst_s: float = Field(default=60, ge=0)        # so lange nach dem Start sieht die Wache zum ersten Mal nach (BF-114)
    stimmproben_takt_s: float = Field(default=21600, ge=60)    # danach so oft: fehlen Stimmproben, stößt sie den Auftrag an
    stimmproben_abstand_s: float = Field(default=2, ge=0)      # Pause zwischen zwei Proben, damit die Vertonung fürs Vorlesen frei bleibt
    ablage_ordner: str = "Apps/BücherFreunde"
    # Eingangsordner auf dem Gerät (ohne Kellerwolke): was hier liegt, nimmt die App jede Minute auf und zieht es um
    eingangsordner_dir: Path = _project_root() / "eingangsordner"

    # Fundus (Suche nach Bedeutung); leer: die Fähigkeit fehlt, die App läuft weiter
    fundus_url: str = ""
    fundus_sammlung: str = "Bücher"
    nachschlag_url: str = ""           # Nachschlagen in Lexika und Handbüchern; leer: die Fähigkeit fehlt
    # Vorlesen und feste Ansagen über die Vertonung (BF-14), angemeldet mit dem App-Zugang der Kellerwolke; leer: nur die Stimme des Geräts
    vertonung_url: str = ""
    # Codestellen ausführen (BF-29): Sandbox der Codeschmiede; leer: die Fähigkeit fehlt, die Erkennung läuft trotzdem
    codeschmiede_url: str = ""
    codestellen_je_runde: int = Field(default=3, ge=0)        # so viele Bücher erkennt die Pflege je Runde nach (alle 10 Minuten)
    # Texterkennung gescannter Bücher (BF-109, backend/app/texterkennung, docs/neubau/TEXTERKENNUNG.md): Seiten eines PDF ohne
    # lesbaren Text werden klassisch erkannt; fehlt das Programm, ruht der Auftrag "Texte erkennen" mit Grund, die App läuft weiter
    texterkennung_programm: str = "tesseract"                  # Programm der Erkennung: Name im Suchpfad oder ganzer Pfad
    texterkennung_sprachen: str = Field(default="deu+eng", pattern=r"^[A-Za-z_]+(\+[A-Za-z_]+)*$")   # Sprachdaten, mit + verbunden
    texterkennung_dpi: int = Field(default=300, ge=72, le=600)  # so fein wird eine Seite für die Erkennung gerendert (Graustufen)
    texterkennung_kerne: int = Field(default=1, ge=1)          # so viele Rechenkerne darf eine Erkennung belegen (OMP_THREAD_LIMIT)
    texterkennung_frist_s: float = Field(default=120, gt=0)    # so lange darf eine Seite dauern; danach bleibt sie mit Grund liegen
    texterkennung_mindestzeichen: int = Field(default=20, ge=1)   # weniger Buchstaben und Ziffern: die Seite trägt keinen lesbaren Text
    # so viele der Seiten eines PDF ohne lesbaren Text machen es zum Scan, dessen Seiten erkannt werden; sonst sind solche Seiten
    # Bilder (Umschlag, ganzseitige Abbildung) und bleiben, wie sie sind. 0: jede Seite ohne lesbaren Text wird erkannt
    texterkennung_scan_anteil: float = Field(default=0.5, ge=0, le=1)
    texterkennung_vorrang_seiten: int = Field(default=5, ge=0, le=30)   # so viele Seiten nach der gelesenen erkennt der Vorrang mit
    texterkennung_erst_s: float = Field(default=120, ge=0)     # so lange nach dem Start sieht die Wache zum ersten Mal nach
    texterkennung_takt_s: float = Field(default=1800, ge=60)   # danach so oft: gibt es Arbeit, stößt sie den Auftrag an
    texterkennung_abstand_s: float = Field(default=1.0, ge=0)  # Pause zwischen zwei Stücken, damit das Gerät frei bleibt; Vorrang ohne
    # Nachbesserung erkannter Seiten über die Leitstelle (BF-118): das Modell; kann es Bilder lesen (bild_beschreiben), bekommt es das
    # Seitenbild, sonst den klassisch erkannten Text mit seiner Lage. Vorgabe das Textmodell, das bereitsteht (Nutzer 28.11.2026:
    # "wir nutzen erstmal nur 80b was gerade da ist"; gemessen 8 bis 23 s je Seite). Am genauesten las das Bildmodell
    # qwen/qwen3.8-27b (60 bis 112 s); so viele Seiten ab der gelesenen, so groß das Seitenbild
    texterkennung_ki_modell: str = "qwen/qwen3-next-80b"
    texterkennung_ki_seiten: int = Field(default=3, ge=1, le=10)
    texterkennung_ki_kante: int = Field(default=1600, ge=600, le=4000)   # längste Kante des Seitenbilds in Bildpunkten
    texterkennung_ki_token: int = Field(default=6000, ge=500)  # so viel darf die Antwort je Seite höchstens lang sein
    # so lange darf eine Seite dauern, Laden des Modells eingeschlossen (gemessen: 60 bis 112 s je Seite, Laden etwa 330 s); danach
    # bleibt sie mit Grund liegen und lässt sich erneut versuchen
    texterkennung_ki_frist_s: float = Field(default=900, gt=0)
    vorpruefung_abstand_s: float = Field(default=5.0, ge=0)   # Pause zwischen zwei Vorprüfungen, damit die Sandbox frei bleibt
    # Leitstelle: der eine Weg zur KI (Vorprüfung, Einordnen); leer: ohne KI, eingeordnet wird von Hand
    leitstelle_adresse: str = ""
    leitstelle_schluessel_datei: str = ""                     # Schlüssel der Anwendung (Datei, Modus 0600)
    ki_modell: str = "qwen/qwen3-next-80b"                    # Modellwahl der App; die Leitstelle wählt nie eins
    # Bücher übersetzen (BF-71): Englisch nach Deutsch über die Leitstelle, je Buch auf Wunsch
    uebersetzen_s_je_seite: float = Field(default=30, gt=0)         # Schätzung vor dem ersten fertigen Lauf, mit Prüfung
    uebersetzen_woerter_je_seite: int = Field(default=400, ge=50)   # so viele Wörter Text gelten als eine Seite
    uebersetzen_tempo_laeufe: int = Field(default=5, ge=1)          # danach das Mittel der letzten so vielen fertigen Läufe
    uebersetzen_portion_zeichen: int = Field(default=2500, ge=200)  # so viel Text je Anfrage, immer an Blockgrenzen
    uebersetzen_portion_bloecke: int = Field(default=30, ge=1)      # höchstens so viele Blöcke je Anfrage
    uebersetzen_nacharbeiten: int = Field(default=2, ge=0)          # so oft wird ein beanstandeter Block nachgearbeitet
    uebersetzen_pruefmodell: str = ""                               # Modell des KI-Prüfers; leer oder nicht angeboten: KI_MODELL
    uebersetzen_nie_klassen: str = "programlisting,screen,literallayout,sourcecode"  # Klassen im EPUB, die nie übersetzt werden
    uebersetzen_anrede: str = Field(default="du", pattern="^(du|Sie)$")          # wie der Leser angesprochen wird
    uebersetzen_laenge_min: float = Field(default=0.8, gt=0)        # Verhältnis Deutsch zu Englisch je Block, kleinstes
    uebersetzen_laenge_max: float = Field(default=1.8, gt=0)        # und größtes
    uebersetzen_laenge_ab_zeichen: int = Field(default=60, ge=0)    # erst ab so vielen Zeichen im Original sagt die Länge etwas
    uebersetzen_takt_s: float = Field(default=300, gt=0)            # so oft sieht der Lauf von selbst nach laufenden Fassungen
    # Gestaltete Deckblätter (BF-59): die Umschlagprüfung findet schlichte Umschläge, die lokale KI ordnet diese Bücher ein
    umschlaege_pruefen_takt_s: float = Field(default=600, gt=0)   # so oft sieht die Umschlagprüfung nach neuen oder geänderten Umschlägen
    # Art aller Werke (BF-77): erst feste Regeln (services/artregeln.py), den Rest die lokale KI, gebündelt
    einordnen_an: bool = True                                    # Art (und, wo das Deckblatt sie braucht, Gattung) bestimmen
    einordnen_takt_s: float = Field(default=600, gt=0)          # so oft sieht das Einordnen von selbst nach offenen Werken
    einordnen_abstand_s: float = Field(default=5, ge=0)         # Pause zwischen zwei Anfragen an die KI
    einordnen_je_anfrage: int = Field(default=40, ge=1, le=200)  # so viele Werke je Anfrage an die KI
    themen_je_anfrage: int = Field(default=20, ge=1, le=100)     # so viele Werke je Anfrage beim Ordnen nach Thema (BF-153)
    einordnen_buch_ab_seiten: int = Field(default=40, ge=0)      # mit ISBN und mehr Seiten: ein Buch
    einordnen_dokument_bis_seiten: int = Field(default=4, ge=0)  # ohne ISBN und höchstens so viele Seiten: ein Dokument
    # Sammlungen finden (BF-66): Reihen aus Titeln und Dateinamen, geprüft von der lokalen KI
    sammlung_vorschlag_ab: int = Field(default=3, ge=2)          # ab so vielen Büchern einer Reihe ein Vorschlag
    sammlungen_finden_abstand_s: float = Field(default=5, ge=0)  # Pause zwischen zwei Anfragen an die KI
    # Katalog (BF-69): Vorgaben; was in den Einstellungen (app_settings, katalog/einstellungen.py) steht, gilt vor ihnen
    katalog_stapel: int = Field(default=500, ge=1)               # so viele Titel je Stapel eines Laufs
    katalog_ki_je_anfrage: int = Field(default=40, ge=1)         # so viele Bücher je Anfrage an die KI
    katalog_sicher_ab: int = Field(default=80, ge=0, le=100)     # so sichere Vorschläge sind vorab angehakt
    katalog_teilen_ab: int = Field(default=300, ge=1)            # über so vielen Treffern wird eine Kategorie im Entwurf geteilt
    # nur hier einstellbar:
    katalog_abstand_s: float = Field(default=5, ge=0)            # Pause zwischen zwei Anfragen an die KI
    katalog_neu_ab: int = Field(default=3, ge=1)                 # ab so vielen Büchern zählt ein Schlagwort ohne Kategorie als häufig
    # Hinzufügen mit Vorschau (BF-80): Vorgaben; was in den Einstellungen (annahme/einstellungen.py) steht, gilt vor ihnen
    bestaetigen_eingangsordner: bool = False                     # der Eingangsordner wartet auf die Bestätigung
    bestaetigen_ordner: bool = False                             # Ordner auf dem Gerät (Einlese-Ordner, externe Sammlung) ebenso
    zip_dateien_hoechstens: int = Field(default=2000, ge=1)      # so viele Einträge darf eine ZIP haben
    zip_datei_mb_hoechstens: int = Field(default=2048, ge=1)     # so groß darf ein Eintrag ausgepackt sein
    zip_gesamt_mb_hoechstens: int = Field(default=16384, ge=1)   # so groß darf alles zusammen ausgepackt sein
    zip_tiefe_hoechstens: int = Field(default=16, ge=1)          # so viele Ordner tief darf ein Eintrag liegen
    zip_verhaeltnis_hoechstens: int = Field(default=200, ge=1)   # so stark darf ein Eintrag gepackt sein (ausgepackt durch gepackt)
    # Begleitmaterial (BF-81)
    material_abgleich_takt_s: float = Field(default=86400, gt=0)  # so oft sucht der Abgleich neben den Originalen nach Material
    # Lücken in Sammlungen (BF-75): je Sammlung und Sprache höchstens eine Abfrage der Quellen, im Hintergrund
    luecken_takt_s: float = Field(default=600, gt=0)             # so oft sieht das Nachschlagen nach, was noch nie gefragt wurde
    luecken_abstand_s: float = Field(default=10, ge=0)           # Pause zwischen zwei Abfragen (Sammlung und Sprache)
    ablage_umbenennen_abstand_s: float = Field(default=0.2, ge=0)   # Pause zwischen zwei Umbenennungen in der Kellerwolke (BF-129)
    auftrag_sperre_warten_s: float = Field(default=10, ge=0)       # so lange wartet ein Auftrag, wenn die Datenbank gerade belegt ist
    auftrag_sperre_versuche: int = Field(default=6, ge=1)           # so oft hintereinander, dann gilt es als Fehler
    wiki_sammlung: str = "Wikibooks"                                   # Sammlung für Auszüge aus Wikis (BF-133), leer: keine
    ki_titel_je_anfrage: int = Field(default=30, ge=1, le=200)    # so viele Titel sieht die KI je Anfrage beim Glätten (BF-129)
    reihenwiki_enabled: bool = True                              # Wiki einer Reihe als Quelle der Pflege (BF-129, quellen/reihenwiki.py)
    reihenwiki_abstand_s: float = Field(default=12, ge=1)         # mindestens so viel Pause zwischen zwei Seiten (bei 5 s wies ein Wiki nach 74 ab); mehr, wenn die robots.txt es verlangt

    # Quellen für Angaben zu Büchern und Autoren (backend/app/quellen), jede freiwillig und ohne Schlüssel.
    # Google Books antwortet seit 2026 nur noch mit eigenem Schlüssel
    google_books_enabled: bool = True
    google_books_api_key: str = ""
    openlibrary_enabled: bool = True
    openlibrary_rate_limit: int = 1    # Anfragen je Sekunde
    wikipedia_enabled: bool = True     # Wikipedia und Wikidata
    dnb_enabled: bool = True           # Deutsche Nationalbibliothek
    k10plus_enabled: bool = True       # Verbundkatalog K10plus
    crossref_enabled: bool = True      # Fachartikel und Fachbücher mit DOI
    gnd_enabled: bool = True           # Gemeinsame Normdatei (Autoren)
    gutenberg_enabled: bool = True     # gemeinfreie Bücher
    # Gemeinfreie Bücher (BF-98): der eigene Katalog vom Spiegel (quellen/gutenberg_katalog.py) im Ort Suchindex, Vorschläge beim
    # Tippen nur aus ihm; "Bei Gutendex suchen" fragt den Suchdienst ausdrücklich und fällt bei einer Störung auf den Katalog zurück
    gutenberg_katalog_pfad: str = Field(default="/cache/epub/feeds/pg_catalog.csv.gz", pattern=r"^/[\w./-]+$")   # Katalogdatei auf den Spiegeln
    gutenberg_katalog_tage: int = Field(default=7, ge=1)       # älter als so viele Tage: die nächtliche Pflege erneuert ihn
    gutenberg_suche_geduld_s: float = Field(default=120, gt=0)  # so lange wartet "Bei Gutendex suchen" auf eine Antwort
    buchfrage_stellen: int = Field(default=8, ge=1, le=30)    # so viele Stellen nach Bedeutung liest die KI je Frage an ein Buch (BF-151)
    gespraech_runden: int = Field(default=6, ge=0, le=50)     # so viele frühere Runden liest die KI im Gespräch mit (BF-158)
    gnd_geduld_s: float = Field(default=45, gt=0)              # die Normdatei braucht zeitweise über 20 s (gemessen BF-146)
    quellen_kontakt: str = ""          # freiwillig: Adresse einer Seite oder Mail im Ausweis der App, manche Quellen erlauben damit mehr
    quellen_hintergrund_tag: int | None = Field(default=None, ge=1)  # gesetzt: höchstens so viele Anfragen je Quelle und Tag in Hintergrundläufen; leer: die Grenze jeder Quelle (quellen/regeln.py, BF-146)
    quellen_vorrat_mb: int = Field(default=32, ge=1)          # so viel dürfen gemerkte Antworten in der Datenbank belegen
    suche_ausdruck_s: float = Field(default=5.0, gt=0)        # so lange darf ein regulärer Ausdruck im Buch suchen

    # Host-Pfade (von Docker durchgereicht, für Anzeige im Frontend)
    host_storage_dir: str = ""
    host_external_dir: str = ""
    host_import_dir: str = ""
    host_database_dir: str = ""

    # Anbieter für Fundus (fundus-anbieter/1): Apps rufen mit ihrem App-Schlüssel der Kellerwolke;
    # geprüft wird bei der Kellerwolke, wer ruft. Nur die genannten Apps dürfen den Bestand lesen.
    kellerwolke_url: str = ""
    kellerwolke_ca: str = ""          # Zertifikatsstelle für https zur Kellerwolke; leer: die üblichen Stellen
    kellerwolke_schluessel_datei: str = ""   # eigener App-Zugang der Kellerwolke (Datei, Modus 0600)
    anmeldung_konten: str = ""        # weitere Konten der Kellerwolke, die die App nutzen dürfen (kommagetrennt)
    fundus_apps: str = "Fundus"       # Kommagetrennte Namen der Apps, die den Bestand lesen dürfen
    # Buchseiten ausfüllen (HELF-609): Adresse von Klartext; leer: die Fähigkeit fehlt, vorhandene Eintragungen bleiben zu sehen
    klartext_url: str = ""
    klartext_schluessel_datei: str = ""      # Schlüssel aus Klartext für Textstellen (HELF-685, Datei, Modus 0600); leer: keine Taste "Klartext"
    klartext_bereich: str = "buecherfreunde:5b0c7a52-6f1e-4d5b-9a35-b0c5e17e0609"       # der Bereich der Buchseiten in Klartext, dort fest
    schreib_apps: str = "Klartext"    # Kommagetrennte Namen der Apps, die Eintragungen lesen und schreiben dürfen (api/schreiben.py)
    klartext_still_bis_s: int = Field(default=60, ge=10)      # Klartext fragt alle paar Sekunden; bleibt es länger still, zeigt die Lampe es
    eintragung_bis_mb: int = Field(default=40, ge=1)          # so groß darf ein ausgefülltes Blatt werden

    # Sicherungsregel (backend/app/services/sicherung.py): regelmäßig nur, wenn die jüngste älter ist als
    # sicherung_abstand_tage, vor dem Aktualisieren nur, wenn sie älter ist als sicherung_vor_ausrollen_ab_stunden; nie
    # ohne Änderung; es bleiben höchstens sicherung_behalten Stände.
    sicherung_abstand_tage: int = 7
    sicherung_vor_ausrollen_ab_stunden: int = 24
    sicherung_behalten: int = Field(default=3, ge=1)

    # Ersteinrichtung (BF-82, backend/app/einrichtung, docs/neubau/EINRICHTUNG.md); was in den Einstellungen steht, gilt vor diesen Vorgaben
    schluessel_datei: Path = Path("")                        # eigene Schlüsseldatei der App (Modus 0600); leer: schluessel.json beim Bestand
    sicherung_in_kellerwolke: bool = True                    # Sicherungen auch in der Kellerwolke ablegen (Apps/BücherFreunde/Sicherung)
    persoenlich_in_kellerwolke: bool = True                  # Persönliches je Buch und Profil als Begleiter "persoenlich", dazu die Profile
    persoenlich_ruhe_s: float = Field(default=30, ge=0)      # so lange nach der letzten Änderung wartet das Nachführen eines Buchs
    persoenlich_takt_s: float = Field(default=60, gt=0)      # so oft sieht das Nachführen nach, auch ohne Anstoß
    persoenlich_je_runde: int = Field(default=50, ge=1)      # höchstens so viele Begleiter je Runde
    persoenlich_abstand_s: float = Field(default=0.5, ge=0)  # Pause zwischen zwei Begleitern, damit die Kellerwolke frei bleibt
    wiederherstellen_mb_hoechstens: int = Field(default=4096, ge=1)   # so groß darf eine Sicherung ausgepackt sein
    einrichtung_abstand_s: float = Field(default=0.1, ge=0)  # Pause je Buch in Prüfung, Neuaufbau und Kopieren der Originale
    einrichtung_pruefungen_je_minute: int = Field(default=6, ge=1)   # vor dem ersten Konto: so viele Anfragen an Adressen je Minute
    umzug_code_gilt_min: int = Field(default=15, ge=1)       # so lange gilt der Einmalcode des Umzugs
    umzug_versuche: int = Field(default=5, ge=1)             # so viele falsche Codes, dann gilt der Umzug nicht mehr
    umzug_sitzung_stunden: int = Field(default=72, ge=1)     # so lange darf das neue Gerät nach dem Code Originale holen
    umzug_nur_https: bool = True                             # das neue Gerät spricht mit dem alten nur über https

    # Logging
    log_level: str = "info"

    # Version (nur lesend)
    version: str = _read_version()

    model_config = {
        "env_file": str(_project_root() / ".env"),
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    def model_post_init(self, _kontext) -> None:
        if not self.suche_dir.name:
            self.suche_dir = self.database_dir
        if not self.umschlaege_dir.name:
            self.umschlaege_dir = self.storage_dir

    @property
    def host_pfade(self) -> dict[str, str]:
        """Pfade auf dem Gerät, wie Compose sie eingehängt hat (nur zur Anzeige)."""
        return {"bestand": self.host_database_dir, "suche": "", "texte": self.host_storage_dir, "umschlaege": "", "zwischen": "Arbeitsspeicher" if "/app/" in str(self.zwischen_dir) else ""}

    @property
    def eingang_dir(self) -> Path:
        """Der Eingang ohne Kellerwolke (BF-80): Hochgeladenes, auch Ausgepacktes, bis es im Regal ist; was nicht übernommen
        wird, bleibt hier liegen. Dauerhaft, weil eine Vorschau über Tage und einen Neustart wartet."""
        return self.storage_dir / "eingang"

    @property
    def database_path(self) -> Path:
        return self.database_dir / "buecherfreunde.db"

    @property
    def backup_dir(self) -> Path:
        return self.database_dir / "backups"

    @property
    def schluessel_pfad(self) -> Path:
        """Die eigene Schlüsseldatei (core/schluessel.py): ohne Angabe neben der Datenbank, nie in einer Sicherung."""
        return self.schluessel_datei if self.schluessel_datei.name else self.database_dir / "schluessel.json"

    def public_config(self) -> dict:
        """Gibt die öffentlich sichtbaren Konfigurationswerte zurück (ohne Token)."""
        return {
            "version": self.version,
            "external_port": self.external_port,
            "google_books": {
                "aktiviert": self.google_books_enabled,
                "hat_api_key": bool(self.google_books_api_key),
            },
            "openlibrary": {
                "aktiviert": self.openlibrary_enabled,
                "rate_limit": self.openlibrary_rate_limit,
            },
            "wikipedia": {
                "aktiviert": self.wikipedia_enabled,
            },
            "quellen": {
                "dnb": self.dnb_enabled,
                "k10plus": self.k10plus_enabled,
                "crossref": self.crossref_enabled,
                "gnd": self.gnd_enabled,
                "gutenberg": self.gutenberg_enabled,
                "kontakt": bool(self.quellen_kontakt),
                "hintergrund_tag": self.quellen_hintergrund_tag,
            },
            # KI über die Leitstelle; der Feldname ist der, den die Oberfläche liest
            "lm_studio": {
                "aktiviert": bool(self.leitstelle_adresse.strip() and _schluessel_da("leitstelle")),
                "url": self.leitstelle_adresse,
                "modell": self.ki_modell,
            },
            "pfade": {
                "speicher": str(self.storage_dir),
                "extern": str(self.external_dir),
                "import": str(self.import_dir),
                "datenbank": str(self.database_dir),
            },
        }


def _schluessel_da(art: str) -> bool:
    from backend.app.core import schluessel        # liest selbst die Einstellungen; erst beim Aufruf, nie beim Laden

    return schluessel.stand(schluessel.Art(art)).eingetragen


settings = Settings()
