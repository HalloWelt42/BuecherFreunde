// Ausgefüllte Seiten im offenen Buch (HELF-609): welche Durchgänge es gibt, welcher zu sehen ist, ihre Tinte als Bild
import { beginneEintragung, holeEintragungen, holeSeitePdf, holeTinte, holeZettel, type Eintragung } from "../api/eintragungen";
import { melde } from "../stand/meldungen.svelte";

const SCHALTER = "eintragungen_zeigen";

function gemerkt(): boolean {
  try {
    return localStorage.getItem(SCHALTER) !== "nein";
  } catch {
    return true;
  }
}

export class Eintragungsstand {
  #alle = $state.raw<Eintragung[]>([]);
  /** Von Hand gewählter Durchgang je Seite; sonst gilt der jüngste */
  #gewaehlt = $state.raw<ReadonlyMap<number, string>>(new Map());
  #an = $state(gemerkt());
  /** Dieses Profil kann hier Seiten ausfüllen */
  ausfuellen = $state(false);
  /** Ein Durchgang wird gerade geöffnet oder angelegt */
  laeuft = $state(false);
  #bilder = new Map<string, Promise<string>>();

  constructor(readonly buch: number) {}

  /** Eintragungen zeigen; gilt für das Gerät */
  get an(): boolean {
    return this.#an;
  }
  set an(wert: boolean) {
    this.#an = wert;
    try {
      localStorage.setItem(SCHALTER, wert ? "ja" : "nein");
    } catch {
      // ohne Speicher gilt es für diese Seite
    }
  }

  async lade(): Promise<void> {
    try {
      const stand = await holeEintragungen(this.buch);
      this.#alle = stand.eintragungen;
      this.ausfuellen = stand.ausfuellen;
    } catch {
      // Ohne Antwort bleibt, was da ist; das Buch lässt sich auch so lesen
    }
  }

  /** Durchgänge einer Seite, der jüngste zuerst */
  durchgaenge(seite: number): Eintragung[] {
    return this.#alle.filter((e) => e.seite === seite).reverse();
  }

  /** Der Durchgang, um den es auf dieser Seite geht */
  aktuell(seite: number): Eintragung | null {
    const da = this.durchgaenge(seite);
    return da.find((e) => e.id === this.#gewaehlt.get(seite)) ?? da[0] ?? null;
  }

  waehle(e: Eintragung): void {
    this.#gewaehlt = new Map(this.#gewaehlt).set(e.seite, e.id);
    this.an = true;
  }

  /** Zum Schreiben nach Klartext: in den gezeigten Durchgang, sonst in den ersten dieser Seite */
  async fuelleAus(seite: number): Promise<void> {
    await this.#versuche(async () => {
      const e = this.aktuell(seite) ?? (await beginneEintragung(this.buch, seite));
      if (!e.adresse) throw new Error("Klartext ist gerade nicht angeschlossen");
      location.assign(e.adresse);
    });
  }

  /** Noch einmal üben: ein leerer Durchgang, der frühere bleibt */
  async neu(seite: number): Promise<void> {
    await this.#versuche(async () => {
      const e = await beginneEintragung(this.buch, seite, true);
      await this.lade();
      this.waehle(e);
    });
  }

  async pdf(e: Eintragung, name: string): Promise<void> {
    await this.#versuche(async () => {
      const adresse = URL.createObjectURL(await holeSeitePdf(e));
      Object.assign(document.createElement("a"), { href: adresse, download: name }).click();
      setTimeout(() => URL.revokeObjectURL(adresse), 60_000);
    });
  }

  async #versuche(arbeit: () => Promise<void>): Promise<void> {
    if (this.laeuft) return;
    this.laeuft = true;
    try {
      await arbeit();
    } catch (grund) {
      melde.schlecht(grund);
    } finally {
      this.laeuft = false;
    }
  }

  // -- Bilder: je Fassung einmal geholt ---------------------------------------------------------------------------------

  tinte(e: Eintragung): Promise<string> {
    return this.#bild(`${e.id} ${e.fassung}`, () => holeTinte(e));
  }
  zettel(e: Eintragung, kachel: string): Promise<string> {
    return this.#bild(`${e.id} ${e.fassung} ${kachel}`, () => holeZettel(e, kachel));
  }

  #bild(schluessel: string, hole: () => Promise<Blob>): Promise<string> {
    const da = this.#bilder.get(schluessel);
    if (da) return da;
    const neu = hole().then((b) => URL.createObjectURL(b));
    this.#bilder.set(schluessel, neu);
    neu.catch(() => this.#bilder.delete(schluessel));
    return neu;
  }

  beende(): void {
    for (const b of this.#bilder.values()) void b.then((a) => URL.revokeObjectURL(a), () => {});
    this.#bilder.clear();
  }
}
