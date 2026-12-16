// BF-128: Im Menü "Sammlung" der Vorschau lässt sich eine neue Sammlung anlegen; das Formular gibt sie zurück,
// damit die Vorschau sie gleich den angehakten Dateien zuordnet.
import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import Sammlungsformular from "../src/ansichten/einstellungen/Sammlungsformular.svelte";
import Feldwahl from "../src/ansichten/hinzu/vorschau/Feldwahl.svelte";
import { bestand } from "../src/lib/stand/bestand.svelte";

describe("Neue Sammlung in der Vorschau", () => {
  beforeEach(() => {
    bestand.sammlungen = [{ id: 3, name: "Reise in Bänden", description: "", color: "#1f9a82", buch_anzahl: 4 }] as typeof bestand.sammlungen;
  });

  it("das Menü bietet neben den vorhandenen Sammlungen eine neue an", async () => {
    const onneu = vi.fn();
    const onwahl = vi.fn();
    render(Feldwahl, { feld: "sammlung", zeilen: [], onwahl, onneu, onschliessen: () => {} });
    expect(screen.getByText("Reise in Bänden")).toBeTruthy();
    await fireEvent.click(screen.getByText("Neue Sammlung"));
    expect(onneu).toHaveBeenCalledOnce();
    expect(onwahl).not.toHaveBeenCalled();
  });

  it("das Formular gibt die angelegte Sammlung zurück", async () => {
    const angelegt = { id: 9, name: "Sternenfahrer", description: "", color: "#1f9a82", buch_anzahl: 0 };
    // Anlegen antwortet mit der Sammlung; danach lädt der Bestand neu und bekommt leere Listen
    globalThis.fetch = vi.fn((weg: string, init?: RequestInit) => {
      const daten = init?.method === "POST" ? angelegt : ["/api/categories", "/api/collections"].includes(weg.split("?")[0]) ? [] : {};
      return Promise.resolve(new Response(JSON.stringify(daten), { status: 200 }));
    }) as unknown as typeof fetch;
    const onangelegt = vi.fn();
    const onschliessen = vi.fn();
    render(Sammlungsformular, { sammlung: null, onangelegt, onschliessen });
    await fireEvent.input(screen.getByLabelText("Name"), { target: { value: "Sternenfahrer" } });
    await fireEvent.submit(document.getElementById("sammlungsformular")!);
    await waitFor(() => expect(onangelegt).toHaveBeenCalledWith(angelegt));
    expect(onschliessen).toHaveBeenCalled();
  });
});
