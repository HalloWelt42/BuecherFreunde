// Textstellen in eine Seite von Klartext übernehmen (HELF-685)
import { get, post } from "./client";

export interface Zielseite {
  bereich: string;
  pfad: string;
  titel: string;
  bereich_name: string;
}

export interface Seitenwahl {
  /** Ohne Suche: zuletzt benutzte zuerst */
  seiten: Zielseite[];
  /** Was "Neue Seite" anlegt; null, wenn Klartext keinen Bereich hat */
  neu: { bereich: string; bereich_name: string; titel: string } | null;
}

/** Was übernommen wird: der Wortlaut und wo er steht */
export interface Fundstelle {
  text: string;
  /** page:N, epubcfi(...) oder percent:N */
  stelle: string;
  /** Wo im Buch, wenn die Stelle selbst es nicht sagt (EPUB) */
  prozent?: number | null;
}

/** Eine vorhandene Seite, oder ohne Pfad eine neue mit diesem Titel */
export interface Ziel {
  bereich: string;
  pfad?: string;
  titel?: string;
}

export const ladeStand = () => get<{ bereit: boolean }>("/api/textstellen/stand");
export const ladeSeiten = (buch: number, q: string) => get<Seitenwahl>(`/api/books/${buch}/textstellen/seiten`, { q });
export const uebernimm = (buch: number, f: Fundstelle, ziel: Ziel) => post<{ titel: string }>(`/api/books/${buch}/textstellen`, { ...f, ...ziel });
