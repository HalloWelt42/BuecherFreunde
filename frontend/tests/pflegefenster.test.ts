// BF-129: Angaben prüfen. Vorschläge nach Teilen, alles Änderbare angehakt, Zweifel ohne Haken, Übernehmen erst nach der Rückfrage.
import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import Pflegefenster from "../src/ansichten/sammlung/Pflegefenster.svelte";
import { rueckfrage } from "../src/lib/stand/rueckfrage.svelte";

const ANSICHT = {
  sammlung_id: 4, name: "Sternenfahrer", buecher: 3,
  vorschlaege: [
    { buch_id: 1, titel: "Sternenfahrer - 12 - Das Tor", dateiname: "12 - Das Tor.epub", heraus: "", zweifel: [],
      aenderungen: [{ feld: "band", alt: "1", neu: "12", herkunft: "regel", grund: "Nummer im Titel" }] },
    { buch_id: 2, titel: "Ein fremder Roman", dateiname: "2009 - Ein fremder Roman.epub", heraus: "Die Nummer 2009 steht nur im Dateinamen", zweifel: [], aenderungen: [] },
    { buch_id: 3, titel: "Ohne Nummer", dateiname: "ohne.epub", heraus: "", zweifel: ["Weder Titel noch Dateiname nennen eine Nummer"], aenderungen: [] },
  ],
};

describe("Pflegefenster", () => {
  it("zeigt die Teile und übernimmt nach der Rückfrage nur Änderbares", async () => {
    const gesendet: unknown[] = [];
    globalThis.fetch = vi.fn((weg: string, init?: RequestInit) => {
      if (init?.method === "POST") gesendet.push(JSON.parse(String(init.body)));
      const daten = init?.method === "POST" ? { geaendert: 1, herausgenommen: 1 } : weg.includes("/pflege") ? ANSICHT : ["/api/categories", "/api/collections"].includes(weg.split("?")[0]) ? [] : {};
      return Promise.resolve(new Response(JSON.stringify(daten), { status: 200 }));
    }) as unknown as typeof fetch;
    vi.spyOn(rueckfrage, "stelle").mockResolvedValue(true);
    const onschliessen = vi.fn();
    render(Pflegefenster, { sammlung: 4, onschliessen });
    await screen.findByText("Gehört nicht dazu");
    expect(screen.getByText("Neue Angaben")).toBeTruthy();
    expect(screen.getByText("Zum Ansehen")).toBeTruthy();
    await fireEvent.click(screen.getByText("Übernehmen (2)"));
    await waitFor(() => expect(onschliessen).toHaveBeenCalled());
    expect(rueckfrage.stelle).toHaveBeenCalledOnce();
    expect(gesendet).toEqual([{ ids: [2, 1] }]);
  });
});
