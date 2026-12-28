import { describe, expect, it } from "vitest";
import { fundstelleIn, vonHierAus } from "../src/lib/leser/epub/fundstelle";
import { belegort } from "../src/lib/schale/belegort";

const kapitel = (inhalt: string): Document => new DOMParser().parseFromString(`<html><head><title>Der Turm am Fluss</title><style>p { color: red }</style></head><body>${inhalt}</body></html>`, "text/html");

describe("Fundstelle im EPUB (BF-158)", () => {
  it("findet den Wortlaut über Absätze, Umbrüche, Auszeichnung und weiche Trennstellen hinweg und zeigt ganze Wörter", () => {
    const doc = kapitel("<h2>Der Turm</h2><p>Erna steigt\n   die <em>steile</em> Trep\u00adpe hinauf.</p><p>Oben brennt Licht.</p>");
    const b = fundstelleIn(doc, "urm Erna steigt die steile Treppe hinauf. Oben bre")!;
    expect(b.toString()).toBe("TurmErna steigt\n   die steile Trep\u00adpe hinauf.Oben brennt");
    expect([b.startContainer.parentElement?.tagName, b.endContainer.parentElement?.tagName]).toEqual(["H2", "P"]);
  });

  it("findet auch Programmcode", () => {
    const doc = kapitel("<p>Beispiel:</p><pre>$(\".lampe\")\n   .slideDown(\"slow\");</pre>");
    expect(fundstelleIn(doc, "$(\".lampe\") .slideDown(\"slow\");")?.startContainer.parentElement?.tagName).toBe("PRE");
  });

  it("begnügt sich mit einer Hälfte, wenn mitten darin etwas steht, das die Suche nicht kennt", () => {
    const doc = kapitel("<p>Die Lampe am Felsen leuchtet weit<sup>12</sup> über das dunkle Wasser hinaus.</p>");
    expect(fundstelleIn(doc, "Die Lampe am Felsen leuchtet weit über das dunkle Wasser hinaus.")?.toString()).toContain("Lampe am Felsen");
  });

  it("findet nichts, wo nichts steht, und nimmt zu kurze Stellen nicht an", () => {
    const doc = kapitel("<p>Oben brennt Licht.</p>");
    expect([fundstelleIn(doc, "Unten im Keller ist es dunkel."), fundstelleIn(doc, "Licht"), fundstelleIn(doc, "Der Turm am Fluss")]).toEqual([null, null, null]);
  });

  it("sucht vom vermuteten Kapitel aus nach außen", () => {
    expect(vonHierAus(5, 2)).toEqual([2, 1, 3, 0, 4]);
    expect(vonHierAus(3, -1)).toEqual([0, 1, 2]);
    expect(vonHierAus(3, 9)).toEqual([2, 1, 0]);
  });
});

describe("Ort eines Belegs", () => {
  const beleg = { nummer: 1, buch: 7, titel: "Das Licht am Felsen", seite: 12, gedruckt: "", stelle: "ündete die Lampe an und wartete, bis draußen das letzte Boot vorbeigefahren war", format: "epub" };
  it("ist im PDF die Seite, gedruckt vor der Datei, sonst der Anfang der Stelle in ganzen Wörtern", () => {
    expect(belegort({ ...beleg, format: "pdf" })).toBe("Seite 12");
    expect(belegort({ ...beleg, format: "pdf", gedruckt: "10" })).toBe("Seite 10");
    expect(belegort(beleg)).toBe('"die Lampe an und wartete, bis draußen das letzte Boot ..."');
    expect(belegort({ ...beleg, stelle: "" })).toBe("");
  });
});
