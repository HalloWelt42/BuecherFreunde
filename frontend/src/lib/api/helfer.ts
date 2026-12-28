// Helfer beim Lesen: Nachschlagen und das Gespräch über ein Buch
import { anfrage, get } from "./client";

export interface Nachschlagtreffer {
  buch: string;
  buchtitel: string;
  pfad: string;
  titel: string;
  auszug: string;
  anker: string;
  bild: string;
}

export interface Nachschlagartikel {
  buch: string;
  buchtitel: string;
  pfad: string;
  titel: string;
  html: string;
  anker: string;
  bild: string;
  abschnitte: { anker: string; titel: string }[];
  adresse: string;
}

export const sucheNach = (q: string, nurTitel = false): Promise<Nachschlagtreffer[]> => get("/api/nachschlag/suche", { q, nur_titel: nurTitel || undefined });
export const ladeArtikel = (buch: string, pfad: string, q = "", anker = ""): Promise<Nachschlagartikel> => get("/api/nachschlag/artikel", { buch, pfad, q, anker });

export interface Stelle {
  buch?: number;
  seite?: number;
  text?: string;
}

/** Woraus die Antwort kommt: nur aus der gewählten Stelle, aus diesem Buch oder aus allen Büchern */
export type Quelle = "stelle" | "buch" | "buecher";

export interface Gespraechsfrage {
  frage: string;
  stelle: Stelle;
  verlauf: { frage: string; stelle: string; antwort: string }[];
  quelle: Quelle;
}

export interface Antwortbeleg {
  nummer: number;
  buch: number;
  titel: string;
  seite: number | null;
  /** Wie die Seite im Buch heißt */
  gedruckt: string;
  /** Wortlaut, an dem der Leser die Stelle findet */
  stelle: string;
  /** Format der Datei */
  format: string;
}

export type Antwortzeile =
  | { art: "stand"; text: string }
  | { art: "text"; text: string }
  | { art: "ende"; fehler: string; hinweis: string; belege: Antwortbeleg[] };

/** Die Antwort als Strom aus Zeilen; wer abbricht, hält auch die KI an. */
export const frageStrom = (frage: Gespraechsfrage, abbruch: AbortSignal): Promise<Response> =>
  anfrage("/api/gespraech", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(frage), signal: abbruch });
