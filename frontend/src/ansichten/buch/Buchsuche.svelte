<script lang="ts">
  // Im Buch suchen: wörtlich mit Schaltern, nach Bedeutung oder als Frage an das Buch (BF-151), deren Antworten bleiben
  import { volltextSuche, type Buchtreffer } from "../../lib/api/books";
  import { ladeBuchfragen, loescheBuchfrage, stelleBuchfrage } from "../../lib/api/buchfragen";
  import { frage as rueckfrage } from "../../lib/stand/rueckfrage.svelte";
  import { sucheBedeutung } from "../../lib/api/orte";
  import { ersteMarkierung } from "../../lib/auszug";
  import { anzahl, zahl } from "../../lib/format";
  import { leseAdresse } from "../../lib/lesestand";
  import { anschluesse } from "../../lib/stand/anschluesse.svelte";
  import Auszug from "../../lib/teile/Auszug.svelte";
  import Chip from "../../lib/teile/Chip.svelte";
  import Haekchen from "../../lib/teile/Haekchen.svelte";
  import Karte from "../../lib/teile/Karte.svelte";
  import Knopf from "../../lib/teile/Knopf.svelte";
  import Segment from "../../lib/teile/Segment.svelte";
  import type { Bedeutungstreffer, BuchEinzeln, Buchfrage as Frage } from "../../lib/typen";
  import Buchfrage from "./Buchfrage.svelte";
  import { stellenort, stellenziel } from "./stelle";

  let { buch }: { buch: BuchEinzeln } = $props();

  type Art = "wort" | "sinn" | "frage";
  const JE_SCHRITT = 8;
  const NACHFRAGEN_MS = 2500;
  let wort = $state("");
  // Nach Bedeutung, wenn sie da ist (BF-151); wörtlich geht immer
  let art = $state<Art>(anschluesse.jetzt.bedeutung ? "sinn" : "wort");
  let arten = $derived<[Art, string][]>([["wort", "Wörtlich"], ["sinn", "Bedeutung"], ...(anschluesse.jetzt.ki ? [["frage", "Fragen"] as [Art, string]] : [])]);

  // Fragen an das Buch: gemerkt, bis sie jemand löscht; solange eine läuft, fragt die Liste nach
  let fragen = $state<Frage[]>([]);
  let offen = $state<Record<string, boolean>>({});
  let laeuft = $derived(fragen.some((f) => f.stand === "laeuft"));
  async function ladeFragen() {
    if (!anschluesse.jetzt.ki) return;
    try {
      fragen = await ladeBuchfragen(buch.id);
    } catch {
      /* ohne Fragen bleibt die Suche, wie sie ist */
    }
  }
  $effect(() => {
    void buch.id;
    void ladeFragen();
  });
  $effect(() => {
    if (!laeuft) return;
    const uhr = setInterval(() => void ladeFragen(), NACHFRAGEN_MS);
    return () => clearInterval(uhr);
  });

  async function stelle(text: string) {
    const neu = await stelleBuchfrage(buch.id, text);
    fragen = [neu, ...fragen];
    offen = { ...offen, [neu.id]: true };
  }

  async function loesche(f: Frage) {
    const ja = await rueckfrage({
      titel: "Frage löschen?",
      folgen: [`"${f.frage}"`, f.stand === "fertig" ? `Die Antwort und ihre ${f.belege.length} Belege verschwinden mit ihr.` : "Sie hat keine Antwort.", "Das lässt sich nicht zurückholen."],
      ja: "Frage löschen",
      symbol: "trash",
    });
    if (!ja) return;
    await loescheBuchfrage(buch.id, f.id);
    fragen = fragen.filter((x) => x.id !== f.id);
  }

  async function nochmal(f: Frage) {
    await stelle(f.frage);
    await loescheBuchfrage(buch.id, f.id);
    fragen = fragen.filter((x) => x.id !== f.id);
  }
  let schalterOffen = $state(false);
  let schalter = $state({ ganzes_wort: false, gross_klein: false, regex: false });
  let woerter = $state<Buchtreffer[]>([]);
  let sinn = $state<Bedeutungstreffer[]>([]);
  let gesamt = $state(0);
  let gezeigt = $state(JE_SCHRITT);
  let sucht = $state(false);
  let stand = $state("");

  async function suche() {
    const frage = wort.trim();
    if (frage.length < 2) return;
    sucht = true;
    stand = "";
    gezeigt = JE_SCHRITT;
    try {
      if (art === "frage") {
        await stelle(frage);
        wort = "";
      } else if (art === "wort") {
        const a = await volltextSuche(buch.id, frage, schalter);
        woerter = a.treffer;
        gesamt = a.gesamt;
        stand = gesamt ? anzahl(gesamt, "Stelle", "Stellen") : "Keine Stelle gefunden.";
      } else {
        const a = await sucheBedeutung(frage, 20, buch.id);
        sinn = a.treffer;
        stand = !a.verfuegbar ? (a.grund ?? "Die Suche nach Bedeutung ist gerade nicht da.") : a.treffer.length ? anzahl(a.treffer.length, "Stelle", "Stellen") : "Keine Stelle gefunden.";
      }
    } catch (e) {
      stand = e instanceof Error ? e.message : String(e);
      woerter = [];
      sinn = [];
    } finally {
      sucht = false;
    }
  }

  function setzeArt(neu: Art) {
    art = neu;
    stand = "";
    if (neu !== "frage") void suche();
  }

  function setzeSchalter(name: keyof typeof schalter, an: boolean) {
    schalter[name] = an;
    void suche();
  }

  // Der Sprung zeigt die Stelle (stelle.ts)
  const ziel = (t: Buchtreffer) => stellenziel(buch, t, ersteMarkierung(t.kontext) || wort.trim());
  const ort = (t: Buchtreffer) => stellenort(buch, t);
  let laenge = $derived(art === "wort" ? woerter.length : art === "sinn" ? sinn.length : 0);
</script>

<Karte titel="Im Buch suchen" symbol="magnifying-glass">
  <form class="reihe" onsubmit={(e) => { e.preventDefault(); void suche(); }}>
    <input class="eingabe feldwort" type="search" bind:value={wort} aria-label="Suchwort" placeholder={art === "wort" ? "Wort oder Satz" : art === "frage" ? "Frage an das Buch" : "Worum es gehen soll"} enterkeyhint={art === "frage" ? "send" : "search"} />
    {#if anschluesse.jetzt.bedeutung}<Segment name="Suche im Buch" werte={arten} wert={art} onwahl={setzeArt} />{/if}
    <Knopf text={art === "frage" ? "Fragen" : "Suchen"} symbol={art === "frage" ? "paper-plane" : "magnifying-glass"} nur klein art="submit" laeuft={sucht} gesperrt={wort.trim().length < (art === "frage" ? 3 : 2)} />
  </form>
  {#if stand}<p class="leise zahl" role="status">{stand}</p>{/if}

  <div>
    {#if art === "wort"}
      {#each woerter.slice(0, gezeigt) as t, n (n)}
        <div class="stelle"><i></i><span class="zitat"><Auszug text={t.kontext} /></span><Chip text={ort(t)} href={ziel(t)} /></div>
      {/each}
    {:else if art === "sinn"}
      {#each sinn.slice(0, gezeigt) as t, n (n)}
        <div class="stelle"><i></i><span><span class="zitat">{t.auszug}</span><br /><span class="leise">{t.naehe}{t.gedruckt ? `, gedruckt ${t.gedruckt}` : ""}</span></span><Chip text={t.seite ? `Seite ${zahl(t.seite)}` : "Öffnen"} href={leseAdresse(buch.id, { page: t.seite ?? undefined, stelle: t.auszug.slice(0, 80) })} /></div>
      {/each}
    {/if}
  </div>
  <div class="reihe">
    {#if laenge > gezeigt}<Knopf text="Weitere {Math.min(JE_SCHRITT, laenge - gezeigt)} zeigen" symbol="chevron-down" klein onclick={() => (gezeigt += JE_SCHRITT)} />{/if}
    {#if art === "wort"}<Knopf text="Ganzes Wort, Groß und klein, Muster" symbol="sliders" klein frei aufgeklappt={schalterOffen} onclick={() => (schalterOffen = !schalterOffen)} />{/if}
  </div>
  {#if fragen.length}
    <h3 class="gefragt">Gefragt</h3>
    {#each fragen as f (f.id)}<Buchfrage buch={buch.id} frage={f} offen={offen[f.id] ?? false} onumschalten={() => (offen = { ...offen, [f.id]: !offen[f.id] })} onloeschen={() => void loesche(f)} onneu={() => void nochmal(f)} />{/each}
  {:else if art === "frage"}
    <p class="leise">Die Frage geht an die Stellen, die die Suche nach Bedeutung im Buch findet. Die KI antwortet nur aus ihnen und nennt sie als Belege zum Springen. Fragen und Antworten bleiben hier, bis du sie löschst.</p>
  {/if}
  {#if schalterOffen && art === "wort"}
    <div class="reihe">
      <Haekchen text="Ganzes Wort" an={schalter.ganzes_wort} onwahl={(an) => setzeSchalter("ganzes_wort", an)} />
      <Haekchen text="Groß und klein unterscheiden" an={schalter.gross_klein} onwahl={(an) => setzeSchalter("gross_klein", an)} />
      <Haekchen text="Muster (regulärer Ausdruck)" an={schalter.regex} onwahl={(an) => setzeSchalter("regex", an)} />
    </div>
  {/if}
</Karte>

<style>
  .feldwort {
    flex: 1 1 8rem;
  }
  .gefragt {
    font-size: .9375rem;
    font-weight: 600;
    margin-top: .5rem;
  }
</style>
