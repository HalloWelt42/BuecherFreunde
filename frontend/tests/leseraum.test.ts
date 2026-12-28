// Aufteilung des Leseraums (BF-35, BF-36, BF-41): Rand für die Marken, Feld daneben, Breite des Blatts
import { alsMass, blattbreite, BREITEN, hoechsteSeitenbreite, MARKENRAND, platzFuersBlatt, seitenbreite, teileAuf, type Raumlage } from "../src/lib/leser/leseraum.svelte";
import { einpassen } from "../src/lib/leser/pdf/zoom";

const lage = (teil: Partial<Raumlage>): Raumlage => ({ breite: 1428, feld: 320, rand: 16, telefon: false, vollbild: false, marken: true, feldOffen: false, ...teil });

describe("Aufteilung des Leseraums", () => {
  it("hält rechts einen Rand für die breiten Marken frei, nur wenn sie an sind", () => {
    expect(teileAuf(lage({}))).toEqual({ markenrand: MARKENRAND, feldDaneben: false, rechts: MARKENRAND });
    expect(teileAuf(lage({ marken: false }))).toEqual({ markenrand: 0, feldDaneben: false, rechts: 0 });
  });

  it("gibt dem offenen Feld seinen Platz neben dem Blatt, wenn das Blatt breit genug bleibt", () => {
    const a = teileAuf(lage({ feldOffen: true }));
    expect(a.feldDaneben).toBe(true);
    expect(a.rechts).toBe(MARKENRAND + 320 + 10);
    // Tablet hochkant: zu schmal, das Feld schwebt darüber wie bisher
    expect(teileAuf(lage({ breite: 822, feldOffen: true })).feldDaneben).toBe(false);
  });

  it("nimmt dem Blatt beim Einstellen der Breite nichts weg: passt beides nicht nebeneinander, schwebt das Feld", () => {
    const fenster = lage({ breite: 1143, feldOffen: true });
    expect(teileAuf(fenster).feldDaneben).toBe(true);
    expect(teileAuf({ ...fenster, blatt: 720 }).feldDaneben).toBe(true);
    for (const blatt of [880, 1040, Infinity]) expect(teileAuf({ ...fenster, blatt })).toEqual({ markenrand: MARKENRAND, feldDaneben: false, rechts: MARKENRAND });
    // Breites Fenster: beides hat Platz, nur ein volles Blatt nicht
    expect(teileAuf(lage({ breite: 1900, feldOffen: true, blatt: 1040 })).feldDaneben).toBe(true);
    expect(teileAuf(lage({ breite: 1900, feldOffen: true, blatt: Infinity })).feldDaneben).toBe(false);
    expect([platzFuersBlatt(fenster), platzFuersBlatt(lage({ breite: 1143, marken: false }))]).toEqual([1077, 1111]);
  });

  it("ändert am Telefon und im Vollbild nichts", () => {
    expect(teileAuf(lage({ telefon: true, feldOffen: true }))).toEqual({ markenrand: 0, feldDaneben: false, rechts: 0 });
    expect(teileAuf(lage({ vollbild: true, feldOffen: true }))).toEqual({ markenrand: 0, feldDaneben: false, rechts: 0 });
  });
});

describe("Breite des Blatts", () => {
  it("bleibt in ihren Grenzen und Schritten", () => {
    const { min, max } = blattbreite.bereich;
    blattbreite.wert = 10;
    expect(blattbreite.wert).toBe(min);
    blattbreite.wert = 99999;
    expect(blattbreite.wert).toBe(max);
    blattbreite.wert = 731;
    expect(blattbreite.wert).toBe(740);
    blattbreite.wert = blattbreite.bereich.vorgabe;
  });

  it("gilt für die Seite im PDF am Rechner, nicht im Vollbild und nicht am Telefon", () => {
    expect(hoechsteSeitenbreite({ telefon: false, vollbild: false })).toBe(blattbreite.wert);
    expect(hoechsteSeitenbreite({ telefon: false, vollbild: true })).toBe(Infinity);
    expect(hoechsteSeitenbreite({ telefon: true, vollbild: false })).toBe(Infinity);
  });

  it("nimmt voll den ganzen Platz und behält die Breite davor (BF-157)", () => {
    blattbreite.waehle(540);
    blattbreite.waehle(Infinity);
    expect([blattbreite.voll, blattbreite.grenze, blattbreite.wert]).toEqual([true, Infinity, 540]);
    expect(hoechsteSeitenbreite({ telefon: false, vollbild: false })).toBe(Infinity);
    expect(localStorage.getItem("leser.breite.voll")).toBe("1");
    blattbreite.wert = 500;
    expect([blattbreite.voll, blattbreite.grenze, localStorage.getItem("leser.breite.voll")]).toEqual([false, 500, null]);
    blattbreite.wert = blattbreite.bereich.vorgabe;
    expect(BREITEN.filter(([, , b]) => b === blattbreite.grenze).map(([w]) => w)).toEqual(["mittel"]);
    expect([alsMass(720), alsMass(Infinity)]).toEqual(["720px", "100%"]);
  });

  it("folgt im PDF der Textspalte, bis dort jemand selbst wählt; die Textspalte bleibt davon unberührt", () => {
    blattbreite.wert = 880;
    expect([seitenbreite.grenze, seitenbreite.gewaehlt]).toEqual([880, true]);
    seitenbreite.voll = true;
    expect([seitenbreite.grenze, blattbreite.grenze, hoechsteSeitenbreite({ telefon: false, vollbild: false })]).toEqual([Infinity, 880, Infinity]);
    seitenbreite.voll = false;
    blattbreite.wert = 540;
    expect([seitenbreite.grenze, localStorage.getItem("leser.breite.seite"), localStorage.getItem("leser.breite.seite.voll")]).toEqual([880, "880", null]);
    blattbreite.wert = seitenbreite.wert = 720;
  });

  it("zählt voll auch beim Blättern nur die Breite, eine ganze Seite bleibt ganz", () => {
    const seite = { breite: 500, hoehe: 700 };
    const platz = { breite: 1016, hoehe: 700 };
    expect(einpassen("einzeln", seite, platz, Infinity, true)).toBe(2.032);
    expect(einpassen("doppel", seite, platz, Infinity, true)).toBe(1);
    expect(einpassen("doppel", { breite: 250, hoehe: 700 }, platz, Infinity, true)).toBe(2);
    expect(einpassen("seite", seite, platz, Infinity, true)).toBe(1);
  });

  it("zählt geblättert nur die Breite, sobald sie über die übliche hinausgeht, und kehrt zur ganzen Seite zurück", () => {
    blattbreite.waehle(720);
    expect(blattbreite.ueberHoehe).toBe(false);
    for (const breit of [1040, Infinity]) {
      blattbreite.waehle(breit);
      expect(blattbreite.ueberHoehe).toBe(true);
      blattbreite.ganzeSeite();
      expect([blattbreite.ueberHoehe, blattbreite.grenze]).toEqual([false, 720]);
    }
    blattbreite.waehle(540);
    blattbreite.ganzeSeite();
    expect(blattbreite.grenze).toBe(540);
    blattbreite.waehle(720);
  });

  it("begrenzt im PDF die Seite beim Einpassen, in der Doppelseite jede der beiden", () => {
    const seite = { breite: 500, hoehe: 700 };
    expect(einpassen("breite", seite, { breite: 1400, hoehe: 700 }, 800)).toBe(1.6);
    expect(einpassen("breite", seite, { breite: 600, hoehe: 700 }, 800)).toBe(1.2);
    expect(einpassen("seite", seite, { breite: 1400, hoehe: 2000 }, 600)).toBe(1.2);
    expect(einpassen("doppel", seite, { breite: 2016, hoehe: 7000 }, 600)).toBe(1.2);
    expect(einpassen("doppel", seite, { breite: 1016, hoehe: 7000 }, 800)).toBe(1);
  });
});
