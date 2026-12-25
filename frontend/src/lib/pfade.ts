// Pfade in der Kellerwolke, mit "/" getrennt

/** Der Ordner, in dem alle liegen; leer, wenn sie keinen gemeinsam haben */
export function gemeinsamerOrdner(pfade: string[]): string {
  const ordner = pfade.map((p) => p.split("/").slice(0, -1));
  let gemeinsam = ordner[0] ?? [];
  for (const o of ordner) {
    let n = 0;
    while (n < gemeinsam.length && n < o.length && gemeinsam[n] === o[n]) n++;
    gemeinsam = gemeinsam.slice(0, n);
  }
  return gemeinsam.join("/");
}
