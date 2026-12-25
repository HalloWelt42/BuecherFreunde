// HELF-640: Mehrere Bücher löschen, mit den Folgen aller Bücher; nach einem Fehler bleiben die übrigen gewählt
import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import Auswahlleiste from "../src/ansichten/bibliothek/Auswahlleiste.svelte";
import { dateiliste, sammelsaetze } from "../src/ansichten/buch/mehrere-loeschen";
import { gemeinsamerOrdner } from "../src/lib/pfade";
import { auswahl } from "../src/lib/stand/auswahl.svelte";
import { ich } from "../src/lib/stand/ich.svelte";
import { melde } from "../src/lib/stand/meldungen.svelte";
import { rueckfrage } from "../src/lib/stand/rueckfrage.svelte";
import type { Loeschfolgen } from "../src/lib/typen";

const folgen = (n: number, anders: Partial<Loeschfolgen> = {}): Loeschfolgen => ({
  titel: `Band ${n}`, autor: "", notizen: 0, markierungen: 0, etiketten: 0, blaetter: 0, lesestand: false, vorlesestelle: false, regale: 0,
  datei: { pfad: `Apps/BücherFreunde/Bücher/B/Band ${n}.pdf`, groesse: 1000000, papierkorb: true }, abschnitte: null, formate: [], material: [], ...anders,
});

describe("Folgen für mehrere Bücher", () => {
  it("zählt zusammen und nennt jede Datei unter dem gemeinsamen Ordner", () => {
    const fs = [
      folgen(1, { notizen: 2, lesestand: true, formate: [{ pfad: "Apps/BücherFreunde/Bücher/B/Band 1.epub", groesse: 500000, papierkorb: true }] }),
      folgen(2, { notizen: 1, markierungen: 4 }),
      folgen(3, { datei: { pfad: "Band 3.pdf", groesse: 2000000, papierkorb: false } }),
    ];
    expect(sammelsaetze(fs)).toEqual([
      "3 Notizen und 4 Markierungen gehen verloren.",
      "Der Lesestand geht bei 1 Buch verloren.",
      "3 Dateien kommen in den Papierkorb der Kellerwolke und lassen sich dort zurückholen, 2,5 MB.",
      "1 Datei liegt nur auf diesem Gerät und ist danach fort, 2,0 MB.",
    ]);
    expect(dateiliste(fs)).toEqual({ titel: "Apps/BücherFreunde/Bücher/B", eintraege: ["Band 1.pdf", "Band 1.epub", "Band 2.pdf", "Band 3.pdf, nur auf diesem Gerät"] });
  });

  it("sagt bei einem Buch dasselbe wie dessen Seite", () => {
    expect(sammelsaetze([folgen(1)])).toEqual(["Die Datei kommt in den Papierkorb der Kellerwolke und lässt sich dort zurückholen: Apps/BücherFreunde/Bücher/B/Band 1.pdf, 1,0 MB."]);
    expect(dateiliste([folgen(1)])).toBeUndefined();
  });

  it("findet den gemeinsamen Ordner", () => {
    expect(gemeinsamerOrdner(["a/b/x", "a/c/y"])).toBe("a");
    expect(gemeinsamerOrdner(["a/x", "b/y"])).toBe("");
    expect(gemeinsamerOrdner([])).toBe("");
  });
});

describe("Auswahlleiste", () => {
  /** Ein Server, bei dem `kaputt` nicht in den Papierkorb kommt */
  function server(kaputt?: number): string[] {
    const geloescht: string[] = [];
    globalThis.fetch = vi.fn((weg: string, init?: RequestInit) => {
      const antwort = (daten: unknown, status = 200) => Promise.resolve(new Response(JSON.stringify(daten), { status }));
      if (weg.endsWith("/loeschfolgen")) return antwort((JSON.parse(String(init?.body)).book_ids as number[]).map((n) => folgen(n)));
      if (init?.method === "DELETE") {
        if (weg.endsWith(`/${kaputt}`)) return antwort({ detail: "Nicht gelöscht, das Buch bleibt: Die Kellerwolke antwortet nicht" }, 502);
        geloescht.push(weg);
        return antwort({ geloescht: true });
      }
      return antwort(["/api/categories", "/api/collections"].includes(weg.split("?")[0]) ? [] : {});
    }) as unknown as typeof fetch;
    return geloescht;
  }

  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(ich, "darf").mockReturnValue(true);
    auswahl.ersetze([1, 2, 3]);
  });

  it("löscht nach dem Ja jedes Buch einzeln und leert die Auswahl", async () => {
    const geloescht = server();
    const gefragt = vi.spyOn(rueckfrage, "stelle").mockResolvedValue(true);
    const gut = vi.spyOn(melde, "gut");
    render(Auswahlleiste);
    await fireEvent.click(screen.getByText("Löschen"));
    await waitFor(() => expect(gut).toHaveBeenCalledWith("3 Bücher gelöscht. Die Dateien liegen im Papierkorb der Kellerwolke."));
    expect(gefragt.mock.calls[0][0].liste?.eintraege).toEqual(["Band 1.pdf", "Band 2.pdf", "Band 3.pdf"]);
    expect(geloescht).toEqual(["/api/books/1", "/api/books/2", "/api/books/3"]);
    expect(auswahl.zahl).toBe(0);
  });

  it("löscht ohne Ja nichts", async () => {
    const geloescht = server();
    const gefragt = vi.spyOn(rueckfrage, "stelle").mockResolvedValue(false);
    render(Auswahlleiste);
    await fireEvent.click(screen.getByText("Löschen"));
    await waitFor(() => expect(gefragt).toHaveBeenCalled());
    expect(geloescht).toEqual([]);
    expect(auswahl.zahl).toBe(3);
  });

  it("hält beim ersten Fehler an, die übrigen bleiben gewählt", async () => {
    const geloescht = server(2);
    vi.spyOn(rueckfrage, "stelle").mockResolvedValue(true);
    const schlecht = vi.spyOn(melde, "schlecht");
    render(Auswahlleiste);
    await fireEvent.click(screen.getByText("Löschen"));
    await waitFor(() => expect(schlecht).toHaveBeenCalledWith("1 von 3 gelöscht. Nicht gelöscht, das Buch bleibt: Die Kellerwolke antwortet nicht"));
    expect(geloescht).toEqual(["/api/books/1"]);
    expect(auswahl.ids).toEqual([2, 3]);
  });
});
