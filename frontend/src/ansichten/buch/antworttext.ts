// Der Text einer Antwort in Stücke: Text und Verweise [n] auf ihre Belege (BF-151)
export type Stueck = { art: "text"; text: string } | { art: "beleg"; nr: number };

export function stuecke(antwort: string): Stueck[] {
  const aus: Stueck[] = [];
  let ab = 0;
  for (const m of antwort.matchAll(/\[(\d{1,3})\]/g)) {
    if (m.index > ab) aus.push({ art: "text", text: antwort.slice(ab, m.index) });
    aus.push({ art: "beleg", nr: Number(m[1]) });
    ab = m.index + m[0].length;
  }
  if (ab < antwort.length) aus.push({ art: "text", text: antwort.slice(ab) });
  return aus;
}
