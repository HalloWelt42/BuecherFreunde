// Gespräch über ein Buch oder eine Stelle im kleinen Fenster (BF-158). Der Verlauf lebt nur hier und geht mit jeder Frage mit;
// antworten lässt der Server die KI der Leitstelle, auf Wunsch aus Stellen der eigenen Bücher.
import { frageStrom, type Antwortbeleg, type Antwortzeile, type Quelle, type Stelle } from "../api/helfer";
import { zeilenAus } from "../vorlesen/zeilen";
import { anschluesse } from "./anschluesse.svelte";

export interface Runde {
  frage: string;
  stelle: string;
  antwort: string;
  laeuft: boolean;
  /** Was gerade geschieht, solange noch keine Antwort dasteht */
  stand: string;
  fehler: string;
  hinweis: string;
  belege: Antwortbeleg[];
}

export interface Bezug extends Stelle {
  /** Wie das Buch heißt, nur zum Zeigen */
  titel?: string;
}

/** Diese Grenzen kennt der Server auch (services/gespraech.py); hier gekürzt, damit eine lange Auswahl nicht scheitert */
const STELLE_HOECHSTENS = 12_000;
const RUNDEN_HOECHSTENS = 20;

class Gespraechsstand {
  offen = $state(false);
  bezug = $state.raw<Bezug>({});
  runden = $state<Runde[]>([]);
  /** Woraus eine freie Frage beantwortet wird, wenn ein Buch dazugehört */
  quelle = $state<Exclude<Quelle, "stelle">>("buch");
  #abbruch: AbortController | null = null;

  laeuft = $derived(this.runden.at(-1)?.laeuft ?? false);

  /** Zu einem gewählten Text lässt sich immer fragen, zu ganzen Büchern nur, wenn die Suche nach Bedeutung Stellen findet. */
  geht(text = ""): boolean {
    const a = anschluesse.jetzt;
    return a.ki && (a.bedeutung || !!text.trim());
  }

  /** Öffnet das Fenster mit einer Stelle; gefragt wird erst, wenn der Mensch fragt. */
  oeffne(bezug: Bezug): void {
    this.offen = true;
    this.bezug = bezug;
  }

  schliesse(): void {
    this.offen = false;
  }

  neu(): void {
    this.halt();
    this.runden = [];
  }

  loeseStelle(): void {
    this.bezug = { buch: this.bezug.buch, titel: this.bezug.titel };
  }

  async frage(text: string, quelle?: Quelle): Promise<void> {
    if (this.laeuft) return;
    const { titel: _titel, ...stelle } = this.bezug;
    stelle.text = stelle.text?.slice(0, STELLE_HOECHSTENS);
    const verlauf = this.runden.filter((r) => r.antwort).slice(-RUNDEN_HOECHSTENS).map(({ frage, stelle, antwort }) => ({ frage, stelle, antwort }));
    this.runden.push({ frage: text, stelle: stelle.text ?? "", antwort: "", laeuft: true, stand: "", fehler: "", hinweis: "", belege: [] });
    const runde = this.runden[this.runden.length - 1];
    const abbruch = new AbortController();
    this.#abbruch = abbruch;
    try {
      const antwort = await frageStrom({ frage: text, stelle, verlauf, quelle: this.#woraus(quelle, stelle) }, abbruch.signal);
      this.loeseStelle();
      let fertig = false;
      if (antwort.body) for await (const z of zeilenAus<Antwortzeile>(antwort.body)) fertig = this.#uebernimm(runde, z) || fertig;
      if (!fertig && !abbruch.signal.aborted) runde.fehler = "Die Antwort brach ab";
    } catch (e) {
      if (!abbruch.signal.aborted) runde.fehler = e instanceof Error ? e.message : String(e);
    } finally {
      runde.laeuft = false;
    }
  }

  /** Ohne Suche nach Bedeutung bleibt nur die Stelle, ohne Buch nur alle Bücher. */
  #woraus(quelle: Quelle | undefined, stelle: Stelle): Quelle {
    if (quelle === "stelle" || !anschluesse.jetzt.bedeutung) return "stelle";
    return stelle.buch ? (quelle ?? this.quelle) : "buecher";
  }

  #uebernimm(runde: Runde, z: Antwortzeile): boolean {
    if (z.art === "stand") runde.stand = z.text;
    else if (z.art === "text") runde.antwort += z.text;
    else {
      runde.belege = z.belege;
      runde.fehler = z.fehler;
      runde.hinweis = z.hinweis;
      return true;
    }
    return false;
  }

  /** Schließt den Strom; damit hört auch die KI auf zu rechnen. */
  halt(): void {
    this.#abbruch?.abort();
  }
}

export const gespraech = new Gespraechsstand();
