import { KapitelstartFehler, warteAufKapitel } from "../src/lib/leser/epub/kapitelstart";

describe("EPUB-Kapitelstart", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("meldet einen ausbleibenden Kapitelstart", async () => {
    const start = warteAufKapitel(new Promise(() => {}), new AbortController().signal);
    const meldung = expect(start).rejects.toBeInstanceOf(KapitelstartFehler);
    await vi.advanceTimersByTimeAsync(30000);
    await meldung;
  });

  it("beendet die Wartezeit nach der Anzeige und beim Verlassen", async () => {
    const abbruch = new AbortController();
    await warteAufKapitel(Promise.resolve(), abbruch.signal);
    expect(vi.getTimerCount()).toBe(0);
    const start = warteAufKapitel(new Promise(() => {}), abbruch.signal);
    abbruch.abort();
    await expect(start).rejects.toBe(abbruch.signal.reason);
    expect(vi.getTimerCount()).toBe(0);
  });
});
