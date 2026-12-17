// Sammlungen einer Kategorie (BF-147/148): "Nina Beispiel | Insel-Saga" gehört zur Kategorie "Nina Beispiel". In der Leiste
// steht eine Kategorie mit mehreren Sammlungen nur einmal; ihre Sammlungen klappen darunter auf. Gegenstück zu
// backend/app/services/sammlungsname.py.
import type { Sammlung } from "./typen";

export const KATEGORIE_TRENNER = " | ";

/** Der Teil vor dem Trenner, ohne Trenner leer */
export function kategorie(name: string): string {
  const stelle = name.indexOf(KATEGORIE_TRENNER);
  return stelle > 0 ? name.slice(0, stelle).trim() : "";
}

/** Der Name ohne die Kategorie */
export function reihe(name: string): string {
  const stelle = name.indexOf(KATEGORIE_TRENNER);
  const hinten = stelle > 0 ? name.slice(stelle + KATEGORIE_TRENNER.length).trim() : "";
  return hinten || name;
}

export type Leisteneintrag =
  | { art: "sammlung"; sammlung: Sammlung }
  | { art: "gruppe"; name: string; anzahl: number; sammlungen: Sammlung[] };

/** Die Sammlungen in ihrer Reihenfolge; eine Kategorie mit mehreren steht als ein Eintrag an der Stelle ihrer ersten */
export function gruppieren(liste: readonly Sammlung[]): Leisteneintrag[] {
  const je = new Map<string, Sammlung[]>();
  for (const s of liste) {
    const k = kategorie(s.name);
    if (k) je.set(k, [...(je.get(k) ?? []), s]);
  }
  const aus: Leisteneintrag[] = [];
  const gesetzt = new Set<string>();
  for (const s of liste) {
    const k = kategorie(s.name);
    const glieder = k ? je.get(k) ?? [] : [];
    if (glieder.length < 2) aus.push({ art: "sammlung", sammlung: s });
    else if (!gesetzt.has(k)) {
      gesetzt.add(k);
      aus.push({ art: "gruppe", name: k, anzahl: glieder.reduce((n, g) => n + g.buch_anzahl, 0), sammlungen: glieder });
    }
  }
  return aus;
}
