import { describe, expect, it } from "vitest";
import { kontrast } from "../src/lib/farbton";
import { FARBTHEMEN } from "../src/lib/leser/darstellung";
import { epubCss, setzeStil, type Epubdarstellung } from "../src/lib/leser/epub/stile";
import { bildplatteCss, kaestenIn, kastenCss, kastenfarben } from "../src/lib/leser/epub/kasten";

const [HELL, , , DUNKEL] = FARBTHEMEN;
const KAESTEN = ["#ffffff", "#fafafa", "#ecf1f7", "#fbecec", "#fbf6e6", "#e4e4e4", "#cccccc", "#97cbff", "#bbbbbb", "#939598", "#7c7c7c", "#b8860b", "#b22222", "#1f7a1f", "#1f4e79", "#14110b", "#000000"];
const darstellung = (teil: Partial<Epubdarstellung> = {}): Epubdarstellung => ({ groesse: 100, schrift: "", zeilen: 1.6, fg: DUNKEL.fg, bg: DUNKEL.bg, randTransparent: false, blattTransparent: false, einseitig: true, ...teil });

function kapitel(stil: string, inhalt: string): Document {
  const rahmen = document.createElement("iframe");
  document.body.append(rahmen);
  const doc = rahmen.contentDocument!;
  doc.head.innerHTML = `<style>${stil}</style>`;
  doc.body.innerHTML = inhalt;
  return doc;
}

describe("Kästen im EPUB auf jedem Papier (BF-159)", () => {
  it.each(FARBTHEMEN)("bleiben auf $name lesbar", (papier) => {
    for (const k of KAESTEN) {
      const { grund, schrift } = kastenfarben(k, papier);
      expect(kontrast(schrift, grund), `${k} auf ${papier.name}`).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("lassen auf weißem Papier die Farben des Buchs, auf dunklen Balken wird die Schrift hell", () => {
    expect(kastenfarben("#ecf1f7", HELL)).toEqual({ grund: "#ecf1f7", schrift: HELL.fg });
    expect(kastenfarben("#1f4e79", HELL)).toEqual({ grund: "#1f4e79", schrift: "#ffffff" });
  });

  it("gehen in Weiß im dunklen Papier auf und behalten sonst ihren Farbton", () => {
    expect(kastenfarben("#ffffff", DUNKEL).grund).toBe(DUNKEL.bg);
    const [r, g, b] = [1, 3, 5].map((i) => Number.parseInt(kastenfarben("#fbecec", DUNKEL).grund.slice(i, i + 2), 16));
    expect(r).toBeGreaterThan(g);
    expect(g).toBe(b);
    expect(Math.max(r, g, b)).toBeLessThan(100);
  });

  it("verlangen nicht mehr, als ein eigenes Papier mit wenig Kontrast selbst hat", () => {
    const matt = { fg: "#777777", bg: "#333333" };
    const { grund, schrift } = kastenfarben("#cccccc", matt);
    expect(schrift).toBe(matt.fg);
    expect(kontrast(schrift, grund)).toBeGreaterThan(kontrast(matt.fg, matt.bg) - 0.1);
  });

  it("werden einmal gelesen, Durchscheinendes über dem Kasten darunter, Bilder nicht", () => {
    const doc = kapitel(".info { background: #cccccc } .hauch { background: rgba(0, 0, 0, 0.5) } img { background: #fff }", '<div class="info"><p>a</p><p class="hauch">b</p></div><p>c</p><img alt="">');
    expect(kaestenIn(doc)).toEqual(["#cccccc", "#666666"]);
    expect([...doc.querySelectorAll("[data-bf-kasten]")].map((e) => e.className)).toEqual(["info", "hauch"]);
    const d = darstellung();
    setzeStil(doc, d, epubCss(d, ""), "de");
    expect(kaestenIn(doc)).toEqual(["#cccccc", "#666666"]);
  });

  it("folgen jedem Wechsel des Papiers, auch gegen !important im Buch", () => {
    const doc = kapitel("div.info.wichtig { background-color: #cccccc !important; color: #000000 !important }", '<div class="info wichtig"><b>a</b></div>');
    const kasten = doc.querySelector("div")!;
    const farben = () => { const s = doc.defaultView!.getComputedStyle(kasten); return [s.backgroundColor, s.color]; };
    const rgb = (h: string) => `rgb(${[1, 3, 5].map((i) => Number.parseInt(h.slice(i, i + 2), 16)).join(", ")})`;
    for (const papier of [DUNKEL, HELL, DUNKEL]) {
      const d = darstellung({ fg: papier.fg, bg: papier.bg });
      setzeStil(doc, d, epubCss(d, ""), "de");
      const soll = kastenfarben("#cccccc", papier);
      expect(farben()).toEqual([rgb(soll.grund), rgb(soll.schrift)]);
    }
  });

  it("verschwinden auf durchsichtigem Papier ganz", () => {
    expect(kastenCss(["#cccccc"], DUNKEL, true)).toContain("background-color: transparent");
  });

  it("geben durchsichtigen Schaubildern nur auf dunklem Papier eine helle Platte", () => {
    expect(bildplatteCss(DUNKEL.bg)).toContain("#ffffff");
    expect(bildplatteCss(HELL.bg)).toBe("");
  });
});
