// BF-158: das Gespräch über ein Buch schickt den Verlauf mit, liest die Antwort als Strom und hält auf Wunsch an
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { anschluesse } from "../src/lib/stand/anschluesse.svelte";
import { gespraech } from "../src/lib/stand/gespraech.svelte";

const OHNE = anschluesse.jetzt;
let gefragt: Record<string, any>[] = [];

/** Der Server antwortet mit diesen Zeilen; `halb` lässt den Strom ohne letzte Zeile enden */
function antworte(zeilen: object[]) {
  vi.stubGlobal("fetch", vi.fn(async (_weg: string, wahl: RequestInit) => {
    gefragt.push(JSON.parse(String(wahl.body)));
    return new Response(zeilen.map((z) => JSON.stringify(z)).join("\n") + "\n", { headers: { "Content-Type": "application/x-ndjson" } });
  }));
}

const ENDE = { art: "ende", fehler: "", hinweis: "", belege: [] };

beforeEach(() => {
  gefragt = [];
  gespraech.neu();
  gespraech.quelle = "buch";
  anschluesse.jetzt = { ...OHNE, ki: true, bedeutung: true };
});
afterEach(() => {
  vi.unstubAllGlobals();
  anschluesse.jetzt = OHNE;
});

describe("Gespräch über ein Buch", () => {
  it("setzt die Antwort aus Stücken zusammen und nennt ihre Belege", async () => {
    const beleg = { nummer: 2, buch: 7, titel: "Das Licht am Felsen", seite: 12, gedruckt: "10", stelle: "Erna zündete die Lampe an.", format: "pdf" };
    antworte([{ art: "stand", text: "Denkt nach" }, { art: "text", text: "Erna " }, { art: "text", text: "macht Licht [2]." }, { ...ENDE, belege: [beleg] }]);
    gespraech.oeffne({ buch: 7, titel: "Das Licht am Felsen", text: "Es wurde hell." });
    await gespraech.frage("Wer war das?");
    const [r] = gespraech.runden;
    expect([r.antwort, r.laeuft, r.fehler, r.belege]).toEqual(["Erna macht Licht [2].", false, "", [beleg]]);
    expect(gefragt[0]).toEqual({ frage: "Wer war das?", stelle: { buch: 7, text: "Es wurde hell." }, verlauf: [], quelle: "buch" });
  });

  it("schickt den Verlauf mit, die Stelle nur einmal", async () => {
    antworte([{ art: "text", text: "So." }, ENDE]);
    gespraech.oeffne({ buch: 7, text: "Ein Satz." });
    await gespraech.frage("Was heißt das?", "stelle");
    gespraech.quelle = "buecher";
    await gespraech.frage("Und warum?");
    expect(gefragt.map((g) => g.quelle)).toEqual(["stelle", "buecher"]);
    expect(gefragt[1].stelle).toEqual({ buch: 7 });
    expect(gefragt[1].verlauf).toEqual([{ frage: "Was heißt das?", stelle: "Ein Satz.", antwort: "So." }]);
  });

  it("fragt ohne Buch alle Bücher, ohne Suche nach Bedeutung nur die Stelle", async () => {
    antworte([ENDE]);
    gespraech.oeffne({});
    await gespraech.frage("Worum geht es?");
    anschluesse.jetzt = { ...OHNE, ki: true };
    gespraech.oeffne({ buch: 7, text: "Ein Satz." });
    await gespraech.frage("Was heißt das?");
    expect(gefragt.map((g) => g.quelle)).toEqual(["buecher", "stelle"]);
  });

  it("zeigt den Grund des Servers und merkt, wenn die Antwort abbricht", async () => {
    antworte([{ ...ENDE, fehler: "Die Leitstelle ist gerade nicht erreichbar" }]);
    await gespraech.frage("Hallo?");
    antworte([{ art: "text", text: "Halb" }]);
    await gespraech.frage("Und jetzt?");
    expect(gespraech.runden.map((r) => r.fehler)).toEqual(["Die Leitstelle ist gerade nicht erreichbar", "Die Antwort brach ab"]);
  });

  it("gibt es nur mit KI, zu ganzen Büchern nur mit der Suche nach Bedeutung", () => {
    expect([gespraech.geht(), gespraech.geht("Text")]).toEqual([true, true]);
    anschluesse.jetzt = { ...OHNE, ki: true };
    expect([gespraech.geht(), gespraech.geht("Text")]).toEqual([false, true]);
    anschluesse.jetzt = OHNE;
    expect(gespraech.geht("Text")).toBe(false);
  });
});
