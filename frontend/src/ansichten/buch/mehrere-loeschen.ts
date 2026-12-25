// Mehrere Bücher löschen (HELF-640): derselbe Weg wie beim einzelnen (BF-60), mit den Folgen aller gewählten Bücher
import { loescheBuch, loeschfolgenViele } from "../../lib/api/books";
import { ApiError } from "../../lib/api/client";
import { anzahl, groesse } from "../../lib/format";
import { gemeinsamerOrdner } from "../../lib/pfade";
import { fehlertext, melde } from "../../lib/stand/meldungen.svelte";
import { frage } from "../../lib/stand/rueckfrage.svelte";
import type { Loeschfolgen } from "../../lib/typen";
import { folgensaetze, verlustsatz } from "./loeschen";

type Datei = NonNullable<Loeschfolgen["datei"]>;

const dateien = (f: Loeschfolgen): Datei[] => [f.datei, ...(f.formate ?? []), ...(f.material ?? [])].filter((d): d is Datei => !!d);
const summe = (fs: Loeschfolgen[], was: (f: Loeschfolgen) => number) => fs.reduce((n, f) => n + was(f), 0);
const gesamt = (d: Datei[]) => groesse(d.reduce((n, x) => n + x.groesse, 0));

/** Die Folgen aller Bücher zusammen, nur was es gibt; bei einem Buch dieselben Sätze wie auf seiner Seite */
export function sammelsaetze(fs: Loeschfolgen[]): string[] {
  if (fs.length === 1) return folgensaetze(fs[0]);
  const aus: string[] = [];
  const verlust = verlustsatz({
    notizen: summe(fs, (f) => f.notizen), markierungen: summe(fs, (f) => f.markierungen),
    etiketten: summe(fs, (f) => f.etiketten), blaetter: summe(fs, (f) => f.blaetter),
  });
  if (verlust) aus.push(verlust);
  const gelesen = fs.filter((f) => f.lesestand || f.vorlesestelle).length;
  if (gelesen) aus.push(`Der Lesestand geht bei ${anzahl(gelesen, "Buch", "Büchern")} verloren.`);
  const alle = fs.flatMap(dateien);
  const korb = alle.filter((d) => d.papierkorb);
  const fort = alle.filter((d) => !d.papierkorb);
  if (korb.length) aus.push(`${anzahl(korb.length, "Datei kommt", "Dateien kommen")} in den Papierkorb der Kellerwolke und ${korb.length === 1 ? "lässt" : "lassen"} sich dort zurückholen, ${gesamt(korb)}.`);
  if (fort.length) aus.push(`${anzahl(fort.length, "Datei liegt", "Dateien liegen")} nur auf diesem Gerät und ${fort.length === 1 ? "ist" : "sind"} danach fort, ${gesamt(fort)}.`);
  return aus;
}

/** Jede Datei mit ihrem Ort, unter dem Ordner, den alle in der Kellerwolke gemeinsam haben */
export function dateiliste(fs: Loeschfolgen[]): { titel: string; eintraege: string[] } | undefined {
  if (fs.length === 1) return undefined;                    // dort nennen die Sätze die Pfade schon
  const alle = fs.flatMap(dateien);
  const titel = gemeinsamerOrdner(alle.filter((d) => d.papierkorb).map((d) => d.pfad));
  return { titel, eintraege: alle.map((d) => (d.papierkorb ? d.pfad.slice(titel ? titel.length + 1 : 0) : `${d.pfad}, nur auf diesem Gerät`)) };
}

/**
 * Fragt mit allen Folgen nach und löscht dann Buch für Buch; `geloescht` hört nach jedem, welches fort ist. Beim ersten Fehler
 * ist Schluss, die übrigen Bücher bleiben. Liefert false, wenn nichts gelöscht wurde.
 */
export async function mehrereLoeschen(ids: number[], geloescht: (id: number) => void): Promise<boolean> {
  let fs: Loeschfolgen[];
  try {
    fs = await loeschfolgenViele(ids);
  } catch (e) {
    melde.schlecht(e, "Folgen nicht ermittelt, nichts gelöscht");
    return false;
  }
  const buecher = anzahl(ids.length, "Buch", "Bücher");
  const ja = await frage({
    titel: ids.length === 1 ? "Buch löschen?" : `${buecher} löschen?`, text: fs.length === 1 ? fs[0].titel : undefined,
    folgen: sammelsaetze(fs), liste: dateiliste(fs), ja: ids.length === 1 ? "Löschen" : `${buecher} löschen`,
  });
  if (!ja) return false;
  let weg = 0;
  for (const id of ids) {
    try {
      await loescheBuch(id);
    } catch (e) {
      if (!(e instanceof ApiError && e.status === 404)) {   // 404: inzwischen schon fort
        melde.schlecht(`${weg} von ${ids.length} gelöscht. ${fehlertext(e)}`);
        return weg > 0;
      }
    }
    weg++;
    geloescht(id);
  }
  const imKorb = fs.length > 0 && fs.flatMap(dateien).every((d) => d.papierkorb);
  melde.gut(`${buecher} gelöscht.${imKorb ? " Die Dateien liegen im Papierkorb der Kellerwolke." : ""}`);
  return true;
}
