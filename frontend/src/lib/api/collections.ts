// Sammlungen, dazu die festen Listen der Arten und Gattungen
import { del, get, patch, post, put } from "./client";
import type { Art, Buch, Jahrgaenge, Gattung, Kistand, Pflegeansicht, Wikieinstellung, Wikistand, Sammlung, Sammlungseinstellungen, Sammlungsvorschlag, Vorschlagsstand } from "../typen";

export const ladeTypen = (): Promise<Art[]> => get("/api/collections/typen");
export const ladeGattungen = (): Promise<Gattung[]> => get("/api/collections/gattungen");

export const ladeSammlungen = (): Promise<Sammlung[]> => get("/api/collections");
export const holeSammlung = (id: number): Promise<Sammlung & { buecher?: Buch[] }> => get(`/api/collections/${id}`);
export const erstelleSammlung = (daten: Record<string, unknown>): Promise<Sammlung> => post("/api/collections", daten);
export const aktualisiereSammlung = (id: number, daten: Record<string, unknown>): Promise<Sammlung> => patch(`/api/collections/${id}`, daten);
/** Die Hefte einer Zeitschrift nach Jahrgängen mit den fehlenden Ausgaben (BF-131) */
export const ladeJahrgaenge = (id: number): Promise<Jahrgaenge> => get(`/api/collections/${id}/jahrgaenge`);
export const loescheSammlung = (id: number): Promise<unknown> => del(`/api/collections/${id}`);
export const buchZuordnen = (sammlung: number, buch: number, band = ""): Promise<unknown> => post(`/api/collections/${sammlung}/buch/${buch}`, { band_nummer: band });
export const buchAusSammlung = (sammlung: number, buch: number): Promise<unknown> => del(`/api/collections/${sammlung}/buch/${buch}`);

/** Bandnummern 1 bis n in dieser Reihenfolge (BF-67) */
export const setzeReihenfolge = (sammlung: number, buecher: number[]): Promise<unknown> => put(`/api/collections/${sammlung}/reihenfolge`, { book_ids: buecher });

// Ab wie vielen Büchern eine Sammlung als ein Eintrag steht (BF-66)
export const ladeSammlungseinstellungen = (): Promise<Sammlungseinstellungen> => get("/api/collections/einstellungen");
export const speichereSammlungseinstellungen = (werte: Sammlungseinstellungen): Promise<Sammlungseinstellungen> => put("/api/collections/einstellungen", werte);

// Gefundene Reihen als Vorschläge (BF-66)
export const ladeVorschlaege = (): Promise<Sammlungsvorschlag[]> => get("/api/collections/vorschlaege");
/** Beginnt den Suchlauf im Hintergrund; läuft schon einer, bleibt es bei ihm */
export const sucheVorschlaege = (): Promise<Vorschlagsstand> => post("/api/collections/vorschlaege/suchen");
export const vorschlagsstand = (): Promise<Vorschlagsstand> => get("/api/collections/vorschlaege/stand");
/** Ohne Änderung so, wie gefunden; sonst mit eigenem Namen und nur den gewählten Büchern */
export const legeVorschlagAn = (id: number, aenderung?: { name: string; book_ids: number[] }): Promise<Sammlung> => post(`/api/collections/vorschlaege/${id}/anlegen`, aenderung);
export const verwirfVorschlag = (id: number): Promise<unknown> => post(`/api/collections/vorschlaege/${id}/verwerfen`);

/** Angaben einer Sammlung prüfen (BF-129): die Vorschläge, und die angehakten übernehmen */
export const ladePflege = (id: number): Promise<Pflegeansicht> => get(`/api/collections/${id}/pflege`);
export const uebernimmPflege = (id: number, ids: number[]): Promise<{ geaendert: number; herausgenommen: number }> => post(`/api/collections/${id}/pflege`, { ids });
export const ladeWiki = (id: number): Promise<Wikistand> => get(`/api/collections/${id}/pflege/wiki`);
export const stelleWikiEin = (id: number, e: Wikieinstellung | null): Promise<Wikistand> => put(`/api/collections/${id}/pflege/wiki`, e);
export const gleicheWikiAb = (id: number): Promise<Wikistand> => post(`/api/collections/${id}/pflege/wiki/abgleichen`, {});
export const ladeKititel = (id: number): Promise<Kistand> => get(`/api/collections/${id}/pflege/ki`);
export const glaetteTitel = (id: number): Promise<Kistand> => post(`/api/collections/${id}/pflege/ki/glaetten`, {});
