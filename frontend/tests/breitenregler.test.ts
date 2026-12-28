// Der Regler für die Breite des Blatts (BF-157): jeder Schritt ist zu sehen, gewählt wird nur, was ins Fenster passt
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import Breitenregler from "../src/ansichten/leser/Breitenregler.svelte";
import { blattbreite } from "../src/lib/leser/leseraum.svelte";

const taste = (name: string) => screen.getByRole("button", { name }) as HTMLButtonElement;
const gewaehlt = vi.fn();
const zeige = (platz: number) => render(Breitenregler, { fuer: blattbreite, platz, onwahl: gewaehlt });

beforeEach(() => {
  gewaehlt.mockClear();
  blattbreite.waehle(720);
});
afterEach(cleanup);

describe("Regler für die Breite", () => {
  it("geht von Voll Schritt für Schritt schmaler, vom Rand des Fensters aus, und wieder zurück zu Voll", async () => {
    blattbreite.waehle(880);
    blattbreite.waehle(Infinity);
    zeige(1077);
    expect(taste("Genaue Breite größer").disabled).toBe(true);
    await fireEvent.click(taste("Genaue Breite kleiner"));
    expect([blattbreite.voll, blattbreite.wert]).toEqual([false, 1020]);
    await fireEvent.click(taste("Genaue Breite kleiner"));
    expect(blattbreite.wert).toBe(980);
    for (let i = 0; i < 3; i++) await fireEvent.click(taste("Genaue Breite größer"));
    expect(blattbreite.voll).toBe(true);
  });

  it("zeigt eine Breite über dem Platz als ganzen Platz und sperrt Tasten, die nicht hineinpassen", async () => {
    blattbreite.waehle(1040);
    zeige(742);
    expect(taste("Breit").disabled).toBe(true);
    expect([taste("Mittel").disabled, taste("Voll").disabled]).toEqual([false, false]);
    expect(screen.getByText("ganzer Platz")).toBeTruthy();
    await fireEvent.click(taste("Genaue Breite kleiner"));
    expect(blattbreite.wert).toBe(700);
  });

  it("meldet jede Wahl, auch die der schon gemerkten Breite", async () => {
    zeige(1077);
    await fireEvent.click(taste("Mittel"));
    expect([blattbreite.wert, gewaehlt.mock.calls.length]).toEqual([720, 1]);
  });
});
