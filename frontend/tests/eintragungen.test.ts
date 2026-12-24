// HELF-609: mit dem Stift ausgefüllte Seiten im Leser
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import Ausfuelltaste from "../src/ansichten/leser/Ausfuelltaste.svelte";
import Eintragungsebene from "../src/ansichten/leser/Eintragungsebene.svelte";
import type { Eintragung } from "../src/lib/api/eintragungen";
import { Eintragungsstand } from "../src/lib/leser/eintragungen.svelte";

const e = (id: string, anders: Partial<Eintragung> = {}): Eintragung => ({
  id, buch: 7, seite: 12, nummer: 1, fassung: "f1", striche: 5, hoehe: 1131, zettel: [], angelegt_am: "2026-12-10T09:00:00Z", geaendert_am: "2026-12-10T09:00:00Z",
  adresse: `https://klartext.example/${id}`, ...anders,
});

let antwort: { ausfuellen: boolean; eintragungen: Eintragung[] };
let anfragen: { weg: string; inhalt?: unknown }[];

beforeEach(() => {
  localStorage.clear();
  anfragen = [];
  antwort = { ausfuellen: true, eintragungen: [e("a"), e("b", { nummer: 2, angelegt_am: new Date().toISOString() })] };
  vi.stubGlobal("fetch", vi.fn(async (weg: string, init?: RequestInit) => {
    anfragen.push({ weg, inhalt: init?.body ? JSON.parse(String(init.body)) : undefined });
    if (init?.method === "POST") {
      const neu = e("c", { nummer: 3, striche: 0 });
      antwort = { ...antwort, eintragungen: [...antwort.eintragungen, neu] };
      return new Response(JSON.stringify(neu));
    }
    return weg.includes(".svg") ? new Response("<svg/>", { headers: { "Content-Type": "image/svg+xml" } }) : new Response(JSON.stringify(antwort));
  }));
  URL.createObjectURL = vi.fn(() => "blob:bild");
  URL.revokeObjectURL = vi.fn();
  vi.stubGlobal("ResizeObserver", class {
    observe() {}
    unobserve() {}
    disconnect() {}
  });
  vi.stubGlobal("IntersectionObserver", class {
    constructor(private ruf: (e: { isIntersecting: boolean }[]) => void) {}
    observe() { this.ruf([{ isIntersecting: true }]); }
    disconnect() {}
  });
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function stand(): Promise<Eintragungsstand> {
  const s = new Eintragungsstand(7);
  await s.lade();
  return s;
}

describe("Durchgänge einer Seite", () => {
  it("zeigt den jüngsten, bis ein früherer gewählt ist", async () => {
    const s = await stand();
    expect(s.aktuell(12)?.id).toBe("b");
    s.an = false;
    s.waehle(antwort.eintragungen[0]);
    expect(s.aktuell(12)?.id).toBe("a");
    expect(s.an).toBe(true);
    expect(s.aktuell(13)).toBeNull();
  });

  it("beginnt einen neuen, die früheren bleiben", async () => {
    const s = await stand();
    await s.neu(12);
    expect(anfragen.some((a) => (a.inhalt as { neu?: boolean })?.neu === true)).toBe(true);
    expect(s.durchgaenge(12).map((d) => d.id)).toEqual(["c", "b", "a"]);
    expect(s.aktuell(12)?.id).toBe("c");
  });

  it("merkt sich je Gerät, ob die Eintragungen zu sehen sind", async () => {
    (await stand()).an = false;
    expect(new Eintragungsstand(7).an).toBe(false);
  });

  it("behält beim erneuten Laden ohne Netz, was da ist", async () => {
    const s = await stand();
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("offline"); }));
    await s.lade();
    expect(s.durchgaenge(12)).toHaveLength(2);
  });

  it("holt die Tinte je Fassung einmal", async () => {
    const s = await stand();
    await Promise.all([s.tinte(s.aktuell(12)!), s.tinte(s.aktuell(12)!)]);
    expect(anfragen.filter((a) => a.weg.includes("ebene.svg?v=f1"))).toHaveLength(1);
  });
});

describe("Taste und Menü", () => {
  it("heißt Weiter, wo schon etwas steht, sonst Ausfüllen", async () => {
    const s = await stand();
    const { rerender } = render(Ausfuelltaste, { stand: s, seite: 12, titel: "Übungsheft" });
    expect(screen.getByText("Weiter")).toBeTruthy();
    await rerender({ stand: s, seite: 13, titel: "Übungsheft" });
    expect(screen.getByText("Ausfüllen")).toBeTruthy();
  });

  it("nennt die Durchgänge mit Tag und bietet einen neuen an", async () => {
    render(Ausfuelltaste, { stand: await stand(), seite: 12, titel: "Übungsheft" });
    await fireEvent.click(screen.getByRole("button", { name: "Durchgänge und Export" }));
    expect(screen.getByRole("button", { name: /Durchgang 2\s*heute/ }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("button", { name: /Durchgang 1\s*10\.12\.2026/ })).toBeTruthy();
    expect((screen.getByRole("button", { name: "Neuer Durchgang" }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("lässt ohne das Recht zu schreiben nur ansehen", async () => {
    antwort.ausfuellen = false;
    render(Ausfuelltaste, { stand: await stand(), seite: 12, titel: "Übungsheft" });
    expect(screen.queryByText("Weiter")).toBeNull();
    await fireEvent.click(screen.getByRole("button", { name: "Durchgänge und Export" }));
    expect(screen.queryByRole("button", { name: "Neuer Durchgang" })).toBeNull();
    expect(screen.getByRole("button", { name: "PDF mit Eintragungen" })).toBeTruthy();
  });
});

describe("Ebene auf der Seite", () => {
  it("legt die Tinte über die Seite und klappt einen Zettel auf und zu", async () => {
    const s = await stand();
    const zettel = [{ kachel: "k4", name: "4", oben: 664, x: 410, y: 792, w: 354, h: 262 }];
    const { container } = render(Eintragungsebene, { stand: s, eintragung: e("b", { zettel }), mass: 1 });
    await waitFor(() => expect(screen.getByAltText("Eintragungen")).toBeTruthy());
    const marke = screen.getByRole("button", { name: "Zettel zu Aufgabe 4" });
    await fireEvent.click(marke);
    await waitFor(() => expect(container.querySelector(".zettel")).toBeTruthy());
    expect(parseFloat((container.querySelector(".zettel") as HTMLElement).style.left)).toBeCloseTo(51.25);
    await fireEvent.click(marke);
    expect(container.querySelector(".zettel")).toBeNull();
  });
});
