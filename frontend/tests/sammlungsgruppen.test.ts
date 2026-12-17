// BF-148: eine Kategorie mit mehreren Sammlungen steht in der Leiste einmal; erfundene Namen
import { describe, expect, it } from "vitest";
import { gruppieren, kategorie, reihe } from "../src/lib/sammlungsgruppen";
import type { Sammlung } from "../src/lib/typen";

const s = (id: number, name: string, buch_anzahl: number) => ({ id, name, buch_anzahl, description: "", color: "#000", art: "reihe", hefte_je_jahr: null, ab_jahr: null, bis_jahr: null }) as Sammlung;

describe("sammlungsgruppen", () => {
  it("trennt Kategorie und Reihe", () => {
    expect([kategorie("Erna Beispiel | Gartenreihe"), reihe("Erna Beispiel | Gartenreihe")]).toEqual(["Erna Beispiel", "Gartenreihe"]);
    expect([kategorie("Garten-Reihe"), reihe("Garten-Reihe")]).toEqual(["", "Garten-Reihe"]);
  });
  it("fasst mehrere Sammlungen einer Kategorie zusammen, an der Stelle der ersten", () => {
    const e = gruppieren([s(1, "Apfelreihe", 5), s(2, "Erna Beispiel | Garten", 3), s(3, "Mondreihe", 2), s(4, "Erna Beispiel | Meer", 4), s(5, "Zora Probe - Allein", 1)]);
    expect(e.map((x) => (x.art === "gruppe" ? `${x.name} (${x.anzahl}: ${x.sammlungen.map((g) => g.id).join(",")})` : x.sammlung.name)))
      .toEqual(["Apfelreihe", "Erna Beispiel (7: 2,4)", "Mondreihe", "Zora Probe - Allein"]);
  });
});
