<script lang="ts">
  // Schwebt an der Auswahl: markieren, kopieren, vorlesen, in Schnellnotiz oder Buchnotiz. An einem Rechteck einer gescannten Seite
  // (BF-123) steht darüber, was die Lesung gerade liest; markieren geht sofort, was den Text braucht, wartet auf ihn.
  import { offenesFeld } from "../../lib/flucht";
  import { kopiere } from "../../lib/kopieren";
  import { bezugAus } from "../../lib/leser/bezug";
  import { istBereich } from "../../lib/leser/pdf/lesung.svelte";
  import { alsZitat, fundstelle, type Lesesitzung } from "../../lib/leser/sitzung.svelte";
  import { melde } from "../../lib/stand/meldungen.svelte";
  import { vorlesen } from "../../lib/stand/vorlesen.svelte";
  import { anschluesse } from "../../lib/stand/anschluesse.svelte";
  import { gespraech } from "../../lib/stand/gespraech.svelte";
  import { nachschlag } from "../../lib/stand/nachschlag.svelte";
  import Knopf from "../../lib/teile/Knopf.svelte";
  import Symbol from "../../lib/teile/Symbol.svelte";
  import { textstellen } from "../../lib/stand/textstellen.svelte";
  import Farbreihe from "./Farbreihe.svelte";
  import Seitenwahl from "./Seitenwahl.svelte";

  let { sitzung, rahmen, onabwahl }: { sitzung: Lesesitzung; rahmen: HTMLElement; onabwahl: () => void } = $props();

  const NOTIZEN_HOECHSTENS = 6;
  let schritt = $state<"tun" | "notiz" | "klartext">("tun");
  let a = $derived(sitzung.auswahl!);
  let lesung = $derived(istBereich(a) ? a.lesung : null);
  let wartet = $derived(istBereich(a) && !a.text);
  let breite = $state(0);
  let hoehe = $state(0);

  // Über der Auswahl, sonst darunter, immer im Rahmen
  let ort = $derived.by(() => {
    const r = rahmen.getBoundingClientRect();
    const links = Math.max(8, Math.min(r.width - breite - 8, a.x - r.left - breite / 2));
    const oben = a.oben - r.top - hoehe - 10;
    const unten = Math.min(r.height - hoehe - 8, a.unten - r.top + 10);
    return { links, oben: oben > 60 ? oben : Math.max(8, unten) };
  });

  // Die Stimmen schon erfragen, wenn das Menü aufgeht: manche kommen erst etwas später
  $effect(() => vorlesen.pruefe());
  $effect(() => void textstellen.pruefe());

  // Esc und ein Druck daneben schließen, wie bei jedem Feld (lib/flucht.ts)
  let menue: HTMLElement | undefined = $state();
  $effect(() => offenesFeld(() => [menue], zu));

  function zu() {
    lesung?.beende();
    sitzung.auswahl = null;
    onabwahl();
  }

  async function tun(arbeit: () => unknown, text = "") {
    await arbeit();
    if (text) melde.gut(text);
    zu();
  }

  function lies() {
    vorlesen.entsperre();
    vorlesen.lies(a.text, "Auswahl");
    zu();
  }
</script>

<!-- Ein Druck auf das Menü darf die Auswahl im Text nicht aufheben -->
<div class="auswahlmenue glas dicht" role="dialog" tabindex="-1" aria-label="Auswahl" bind:this={menue} bind:offsetWidth={breite} bind:offsetHeight={hoehe} style:left="{ort.links}px" style:top="{ort.oben}px" style:visibility={breite ? "visible" : "hidden"} onmousedown={(e) => e.target instanceof HTMLInputElement || e.preventDefault()}>
  {#if schritt === "tun"}
    {#if lesung}
      {#if lesung.stand === "offen"}<p class="lesezeile leise"><Symbol name="circle-notch" dreht />Text wird gelesen</p>
      {:else if lesung.text}<p class="lesezeile gelesen">{lesung.text}</p>
      {:else}<p class="lesezeile leise">{lesung.stand === "fehler" ? `Nicht gelesen: ${lesung.grund}` : lesung.grund}</p>{/if}
    {/if}
    {#if a.cfi && sitzung.mitStellen}<Farbreihe name="Markieren" wert={sitzung.stift ? sitzung.stiftfarbe : ""} onwahl={(f) => void tun(() => sitzung.markiere(a, f))} />{/if}
    <div class="reihe knoepfe">
      <Knopf text="Kopieren" symbol="copy" klein frei gesperrt={wartet} onclick={() => void tun(() => kopiere(a.text))} />
      <Knopf text="Vorlesen" symbol="volume-low" klein frei gesperrt={wartet} onclick={lies} />
      <Knopf text="Schnellnotiz" symbol="note-sticky" klein frei gesperrt={wartet} titel="An die Schnellnotiz anhängen" onclick={() => void tun(() => sitzung.anSchnellnotiz(alsZitat(a)))} />
      <Knopf text="Schnellnotiz ersetzen" symbol="right-left" nur klein frei gesperrt={wartet} onclick={() => void tun(() => sitzung.ersetzeSchnellnotiz(alsZitat(a)))} />
      {#if sitzung.mitStellen}<Knopf text="Buchnotiz" symbol="pen" klein frei gesperrt={wartet} onclick={() => (schritt = "notiz")} />{/if}
      {#if textstellen.bereit && sitzung.mitStellen && a.cfi}<Knopf text="Klartext" symbol="file-lines" klein frei gesperrt={wartet} titel="In eine Seite in Klartext übernehmen" onclick={() => (schritt = "klartext")} />{/if}
      {#if anschluesse.jetzt.nachschlag}<Knopf text="Nachschlagen" symbol="book-atlas" klein frei gesperrt={wartet} onclick={() => void tun(() => nachschlag.oeffne(a.text))} />{/if}
      {#if anschluesse.jetzt.assistent}<Knopf text="Assistent" symbol="comments" klein frei gesperrt={wartet} onclick={() => void tun(() => gespraech.oeffne(bezugAus(sitzung, a.text)))} />{/if}
    </div>
  {:else if schritt === "klartext"}
    <Seitenwahl buch={sitzung.buch.id} stelle={fundstelle(a)} onzurueck={() => (schritt = "tun")} onfertig={zu} />
  {:else}
    <div class="reihe knoepfe">
      <Knopf text="Zurück" symbol="arrow-left" nur klein frei onclick={() => (schritt = "tun")} />
      <Knopf text="Neue Buchnotiz" symbol="plus" klein onclick={() => void tun(async () => { if (await sitzung.neueNotiz(alsZitat(a), a.ort)) melde.gut("Buchnotiz angelegt"); })} />
    </div>
    <div class="stellenliste">
      {#each sitzung.notizen.slice(0, NOTIZEN_HOECHSTENS) as n (n.id)}
        <div class="notizwahl">
          <span class="kurz">{n.content.slice(0, 60)}</span>
          <Knopf text="Anhängen" symbol="plus" nur klein frei onclick={() => void tun(() => sitzung.setzeNotiz(n, `${n.content}\n\n${alsZitat(a)}`), "Angehängt")} />
          <Knopf text="Ersetzen" symbol="right-left" nur klein frei onclick={() => void tun(() => sitzung.setzeNotiz(n, alsZitat(a)), "Ersetzt")} />
        </div>
      {/each}
    </div>
  {/if}
</div>

<style>
  .knoepfe {
    gap: 0;
  }
  .lesezeile {
    margin: 0 0.375rem 0.25rem;
    max-width: 22rem;
    font-size: 0.8125rem;
  }
  .lesezeile.leise {
    display: flex;
    gap: 0.4em;
    align-items: center;
    color: var(--leise);
  }
  .lesezeile.gelesen {
    display: -webkit-box;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
    white-space: pre-line;
  }
  .notizwahl {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto;
    align-items: center;
    padding-left: 0.5rem;
  }
  .kurz {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-size: 0.875rem;
  }
</style>
