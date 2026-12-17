// BF-151: Verweise [n] in einer Antwort werden Sprünge zu ihren Belegen
import { describe, expect, it } from "vitest";
import { stuecke } from "../src/ansichten/buch/antworttext";

describe("antworttext", () => {
  it("trennt Text und Verweise", () => {
    expect(stuecke("Erna zündet das Licht an [1][3]. Sonst nichts.")).toEqual([
      { art: "text", text: "Erna zündet das Licht an " }, { art: "beleg", nr: 1 }, { art: "beleg", nr: 3 }, { art: "text", text: ". Sonst nichts." },
    ]);
    expect(stuecke("Ohne Beleg")).toEqual([{ art: "text", text: "Ohne Beleg" }]);
  });
});
