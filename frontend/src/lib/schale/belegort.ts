// Wo ein Beleg des Assistenten steht: im PDF die Seite, sonst der Anfang der Stelle (BF-158)
import type { Antwortbeleg } from "../api/helfer";
import { anriss } from "../format";
import { mitSeiten } from "../lesestand";

export function belegort(b: Antwortbeleg): string {
  if (b.gedruckt) return `Seite ${b.gedruckt}`;
  if (mitSeiten(b.format)) return b.seite ? `Seite ${b.seite}` : "";
  return b.stelle ? `"${anriss(b.stelle)} ..."` : "";
}
