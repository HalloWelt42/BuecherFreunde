// Kästen eines EPUB auf dem gewählten Papier (BF-159): Infoboxen, Codeblöcke, Tabellenköpfe und Hervorhebungen bringen
// eigene Hintergründe mit. Sie werden einmal je Kapitel gelesen, auf das Papier umgerechnet, und jeder Kasten bekommt eine
// Schrift, die auf ihm zu lesen ist. Bilder zählen nicht als Kasten.
import { kontrast } from "../../farbton";
import { istDunkel } from "../darstellung";

type Farbe = [number, number, number];

/** Was zum Umrechnen nötig ist: Schrift und Grund des Papiers als #rrggbb */
export interface Blattfarben {
  fg: string;
  bg: string;
}

export interface Kastenfarben {
  grund: string;
  schrift: string;
}

/** Gut lesbar ist Text ab 4,5 (WCAG AA), dazu etwas Luft fürs Runden; trägt das Papier selbst weniger, dann so viel wie das Papier */
const KONTRAST = 4.6;
/** So hell war das Blatt, für das die Farben des Buchs gemacht sind */
const WEISS: Farbe = [255, 255, 255];
const MERKMAL = "data-bf-kasten";
const KEIN_KASTEN = new Set(["html", "body", "img", "svg", "picture", "video", "canvas", "image"]);

const ausHex = (h: string): Farbe => [1, 3, 5].map((i) => Number.parseInt(h.slice(i, i + 2), 16) || 0) as Farbe;
const zuHex = (f: Farbe): string => `#${f.map((w) => Math.round(Math.min(255, Math.max(0, w))).toString(16).padStart(2, "0")).join("")}`;
const mische = (a: Farbe, b: Farbe, anteil: number): Farbe => a.map((w, i) => w + (b[i] - w) * anteil) as Farbe;

/** Auf dunklem Papier hebt sich ein Kasten umso mehr ab, je dunkler er auf weißem war; sein Farbton bleibt als Hauch */
function aufDunkel(kasten: Farbe, { fg, bg }: Blattfarben, noetig: number): string {
  const papier = ausHex(bg);
  const mittel = (kasten[0] + kasten[1] + kasten[2]) / 3;
  const abstand = 1 - mittel / 255;
  if (abstand < 0.01) return bg;
  const ton = kasten.map((w) => w - mittel);
  const staerke = Math.min(1.6, 28 / Math.max(1, ...ton.map(Math.abs)));
  let neu = papier.map((w, i) => Math.min(255, Math.max(0, w + 18 + abstand * 90 + ton[i] * staerke))) as Farbe;
  // Die Schrift des Papiers bleibt auf jedem Kasten lesbar, auch bei gedämpften Papieren
  for (let n = 0; n < 40 && kontrast(fg, zuHex(neu)) < noetig; n++) neu = mische(neu, papier, 0.1);
  return zuHex(neu);
}

/** Ein Kasten des Buchs (#rrggbb, wie er auf weißem Blatt aussieht) auf diesem Papier */
export function kastenfarben(kasten: string, blatt: Blattfarben): Kastenfarben {
  const { fg, bg } = blatt;
  const noetig = Math.min(KONTRAST, kontrast(fg, bg));
  if (istDunkel(bg)) return { grund: aufDunkel(ausHex(kasten), blatt, noetig), schrift: fg };
  const papier = ausHex(bg);
  const grund = zuHex(ausHex(kasten).map((w, i) => (w * papier[i]) / 255) as Farbe);
  // Dunkler Kasten auf hellem Papier: dort trägt die Farbe des Papiers als Schrift, zur Not reines Weiß oder Schwarz
  return { grund, schrift: [fg, bg, "#ffffff", "#000000"].find((f) => kontrast(f, grund) >= noetig) ?? fg };
}

/** Farbe und Deckkraft aus dem berechneten Stil: rgb(), rgba() oder color(srgb ...) */
function lies(wert: string): [Farbe, number] {
  const z = (wert.match(/-?[\d.]+(?:e-?\d+)?/g) ?? []).map(Number);
  if (z.length < 3) return [WEISS, 0];
  const mal = wert.startsWith("color(") ? 255 : 1;
  return [[z[0] * mal, z[1] * mal, z[2] * mal], z[3] ?? 1];
}

const gelesen = new WeakMap<Document, string[]>();

/** Die Kastenfarben eines Kapitels; beim ersten Mal, noch ohne den Stil des Lesers, werden die Kästen gesucht und gemerkt */
export function kaestenIn(doc: Document): string[] {
  const schon = gelesen.get(doc);
  if (schon) return schon;
  const farben: string[] = [];
  const auf = new Map<Element, Farbe>();
  const sicht = doc.defaultView;
  for (const e of sicht ? doc.body?.querySelectorAll("*") ?? [] : []) {
    const darunter = auf.get(e.parentElement!) ?? WEISS;
    const [farbe, deckt] = KEIN_KASTEN.has(e.localName) || e.closest("svg") ? [WEISS, 0] : lies(sicht!.getComputedStyle(e).backgroundColor);
    const grund = deckt > 0 ? mische(darunter, farbe, Math.min(1, deckt)) : darunter;
    auf.set(e, grund);
    if (deckt <= 0) continue;
    const hex = zuHex(grund);
    if (!farben.includes(hex)) farben.push(hex);
    e.setAttribute(MERKMAL, String(farben.indexOf(hex)));
  }
  gelesen.set(doc, farben);
  return farben;
}

/** Regeln für die Kästen eines Kapitels. :not(#bf) hebt sie über jede Regel des Buchs, auch über !important an Klassen */
export function kastenCss(farben: string[], blatt: Blattfarben, durchsichtig: boolean): string {
  const vorrang = ":not(#bf):not(#bf)";
  if (durchsichtig) return `[${MERKMAL}]${vorrang} { background-color: transparent !important; }`;
  return farben.map((f, i) => {
    const { grund, schrift } = kastenfarben(f, blatt);
    return `[${MERKMAL}="${i}"]${vorrang} { background-color: ${grund} !important; color: ${schrift} !important; }`;
  }).join("\n");
}

/** Durchsichtige Schaubilder sind für weißes Papier gezeichnet; auf dunklem bekommen sie eine helle Platte */
export const bildplatteCss = (bg: string): string => (istDunkel(bg) ? "img, svg { background-color: #ffffff !important; color: #1a1a1a !important; }" : "");
