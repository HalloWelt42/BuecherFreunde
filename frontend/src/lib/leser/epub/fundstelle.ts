// Findet den Wortlaut einer Fundstelle in einem Kapitel (BF-158). Der Text der Suche kennt weder Umbrüche noch Absätze des Kapitels,
// darum zählen nur Buchstaben und Ziffern.
const ZAEHLT = /[\p{L}\p{N}]/u;
const NICHT_GELESEN = "script, style, title";
/** Kürzer wäre die Stelle überall */
const MINDESTENS = 12;

interface Zeichenkarte {
  text: string;
  orte: [knoten: Text, versatz: number][];
}

const kern = (text: string): string => [...text].filter((z) => z.length === 1 && ZAEHLT.test(z)).join("");

function karteVon(doc: Document): Zeichenkarte {
  const orte: Zeichenkarte["orte"] = [];
  let text = "";
  const lauf = doc.createTreeWalker(doc.body ?? doc.documentElement, NodeFilter.SHOW_TEXT);
  for (let k = lauf.nextNode() as Text | null; k; k = lauf.nextNode() as Text | null) {
    if (k.parentElement?.closest(NICHT_GELESEN)) continue;
    for (let i = 0; i < k.data.length; i++) {
      if (!ZAEHLT.test(k.data[i])) continue;
      text += k.data[i];
      orte.push([k, i]);
    }
  }
  return { text, orte };
}

/** Erst die ganze Stelle, dann ihre Hälften: eine Fußnotenziffer mitten darin soll sie nicht verstecken */
function wortlaute(stelle: string): string[] {
  const ganz = kern(stelle);
  const mitte = Math.ceil(ganz.length / 2);
  return [ganz, ganz.slice(0, mitte), ganz.slice(mitte)].filter((w) => w.length >= MINDESTENS);
}

export function fundstelleIn(doc: Document, stelle: string): Range | null {
  const { text, orte } = karteVon(doc);
  for (const wort of wortlaute(stelle)) {
    const ab = text.indexOf(wort);
    if (ab < 0) continue;
    let [[anfang, von], [ende, bis]] = [orte[ab], orte[ab + wort.length - 1]];
    // Die Suche schneidet mitten im Wort, gezeigt werden ganze
    while (von > 0 && ZAEHLT.test(anfang.data[von - 1])) von--;
    while (bis + 1 < ende.length && ZAEHLT.test(ende.data[bis + 1])) bis++;
    const bereich = doc.createRange();
    bereich.setStart(anfang, von);
    bereich.setEnd(ende, bis + 1);
    return bereich;
  }
  return null;
}

/** Alle Kapitel, das vermutete zuerst, dann seine Nachbarn */
export function vonHierAus(anzahl: number, hier: number): number[] {
  const abstand = (i: number) => Math.abs(i - hier);
  return Array.from({ length: anzahl }, (_, i) => i).sort((a, b) => abstand(a) - abstand(b) || a - b);
}
