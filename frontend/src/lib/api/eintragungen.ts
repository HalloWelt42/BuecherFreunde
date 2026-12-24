// Mit dem Stift ausgefüllte Buchseiten (HELF-609): Durchgänge je Seite, ihre Tinte als Bild, eine Seite als PDF
import { download, get, post } from "./client";

/** Ein beschriebener Zettel, in Blattpixeln der Seite (800 breit) */
export interface Zettelmarke {
  kachel: string;
  name: string;
  /** Oberkante der Aufgabe, zu der er gehört */
  oben: number;
  x: number;
  y: number;
  w: number;
  h: number;
}

/** Ein Durchgang auf einer Seite */
export interface Eintragung {
  id: string;
  buch: number;
  seite: number;
  /** Der wievielte Durchgang dieser Seite */
  nummer: number;
  fassung: string;
  striche: number;
  /** Höhe der Seite in Blattpixeln */
  hoehe: number;
  zettel: Zettelmarke[];
  angelegt_am: string;
  geaendert_am: string;
  /** Das Blatt in Klartext; leer, wenn Klartext nicht angeschlossen ist */
  adresse: string;
}

export interface Buchstand {
  /** Dieses Profil kann hier Seiten ausfüllen */
  ausfuellen: boolean;
  eintragungen: Eintragung[];
}

const weg = (buch: number) => `/api/books/${buch}/eintragungen`;

export const holeEintragungen = (buch: number): Promise<Buchstand> => get(weg(buch));
/** Der Durchgang, in dem es weitergeht; mit `neu` ein weiterer */
export const beginneEintragung = (buch: number, seite: number, neu = false): Promise<Eintragung> => post(weg(buch), { seite, neu });
export const holeTinte = (e: Eintragung): Promise<Blob> => download(`${weg(e.buch)}/${e.id}/ebene.svg?v=${e.fassung}`);
export const holeZettel = (e: Eintragung, kachel: string): Promise<Blob> => download(`${weg(e.buch)}/${e.id}/zettel/${encodeURIComponent(kachel)}.svg?v=${e.fassung}`);
export const holeSeitePdf = (e: Eintragung): Promise<Blob> => download(`${weg(e.buch)}/${e.id}/seite.pdf`);
