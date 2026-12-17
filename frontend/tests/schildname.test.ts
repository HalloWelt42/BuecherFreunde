// BF-147: die Kategorie vor " | " steht nicht doppelt auf dem Schild, wenn sie schon der Autor ist; erfundene Namen
import { describe, expect, it } from "vitest";
import { schildname } from "../src/ansichten/bibliothek/sammlungseintrag";

const eintrag = (name: string, autor: string) => ({ id: 1, name, autor, anzahl: 3, kategorie: "", sammlungen: 1, umschlaege: [] });

describe("schildname", () => {
  it("lässt die Kategorie weg, wenn sie der Autor ist", () => {
    expect(schildname(eintrag("Erna Beispiel | Gartenreihe", "Erna Beispiel"))).toBe("Gartenreihe");
  });
  it("behält den ganzen Namen unter anderem Autor oder ohne Kategorie", () => {
    expect(schildname(eintrag("Erna Beispiel | Deckname", "Zora Probe"))).toBe("Erna Beispiel | Deckname");
    expect(schildname(eintrag("Sternenfahrer", "Erna Beispiel"))).toBe("Sternenfahrer");
  });
});

describe("Kategorie als ein Eintrag (BF-152)", () => {
  it("führt in die Bibliothek der Kategorie und nennt ihre Sammlungen", async () => {
    const { sammlungsart, sammlungsweg } = await import("../src/ansichten/bibliothek/sammlungseintrag");
    const k = { id: 4, kategorie: "Erna Beispiel", sammlungen: 3 };
    expect([sammlungsweg(k), sammlungsart(k)]).toEqual(["/?sammlungskategorie=Erna+Beispiel", "3 Sammlungen"]);
    expect([sammlungsweg({ id: 4, kategorie: "" }), sammlungsart({ kategorie: "", sammlungen: 1 })]).toEqual(["/collection/4", "Sammlung"]);
  });
});
