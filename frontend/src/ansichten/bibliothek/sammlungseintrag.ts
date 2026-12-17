// Wie eine große Sammlung als ein Eintrag der Bibliothek erscheint (BF-66)
import { anzahl, zahl } from "../../lib/format";
import type { Buch, Sammlungseintrag } from "../../lib/typen";

/** Eine Sammlung öffnet ihre Seite, eine Kategorie die Bibliothek mit ihren Sammlungen (BF-152) */
export const sammlungsweg = (s: Pick<Sammlungseintrag, "id" | "kategorie">): string =>
  s.kategorie ? `/?${new URLSearchParams({ sammlungskategorie: s.kategorie })}` : `/collection/${s.id}`;

/** Die Art auf dem Schild: "Sammlung" oder bei einer Kategorie "20 Sammlungen" */
export const sammlungsart = (s: Pick<Sammlungseintrag, "kategorie" | "sammlungen">): string =>
  s.kategorie ? anzahl(s.sammlungen, "Sammlung", "Sammlungen") : "Sammlung";

export const baende = (n: number): string => anzahl(n, "Band", "Bände");

/** Der Name auf dem Schild: "Nina Beispiel | Insel-Saga" ohne die Kategorie, wenn sie schon als Autor dasteht (BF-147) */
export function schildname(s: Sammlungseintrag): string {
  const vorn = `${s.autor} | `;
  return s.autor && s.name.startsWith(vorn) ? s.name.slice(vorn.length) : s.name;
}

/** Hinweis und Beschriftung: alles, was das Schild zeigt, in einer Zeile je Angabe */
export function sammlungshinweis(s: Sammlungseintrag): string {
  return [sammlungsart(s), schildname(s), s.autor, baende(s.anzahl)].filter(Boolean).join("\n");
}

/** Lagen im Stapel wie im Entwurf: das erste Buch vorn, das zweite ganz hinten, das dritte dazwischen */
export function stapellagen(umschlaege: Buch[]): { vorn: Buch | null; hinten: Buch | null; mitte: Buch | null } {
  return { vorn: umschlaege[0] ?? null, hinten: umschlaege[1] ?? null, mitte: umschlaege[2] ?? null };
}

/** Zahlzeile der Bibliothek: "4.734 Bücher, davon 105 in 4 Sammlungen" */
export function zahlzeile(gesamt: number, inSammlungen: number, sammlungen: number): string {
  const buecher = anzahl(gesamt, "Buch", "Bücher");
  return sammlungen > 0 ? `${buecher}, davon ${zahl(inSammlungen)} in ${anzahl(sammlungen, "Sammlung", "Sammlungen")}` : buecher;
}
