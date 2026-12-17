<script lang="ts">
  // Eine Frage an das Buch (BF-151): zu aufklappbar, offen mit Antwort, Verweisen auf die Belege und den Belegen mit Sprung
  import { datumZeit, zahl } from "../../lib/format";
  import { leseAdresse } from "../../lib/lesestand";
  import Chip from "../../lib/teile/Chip.svelte";
  import Knopf from "../../lib/teile/Knopf.svelte";
  import Symbol from "../../lib/teile/Symbol.svelte";
  import type { Beleg, Buchfrage } from "../../lib/typen";
  import { stuecke } from "./antworttext";

  let { buch, frage, offen, onumschalten, onloeschen, onneu }: { buch: number; frage: Buchfrage; offen: boolean; onumschalten: () => void; onloeschen: () => void; onneu: () => void } = $props();

  const sprung = (b: Beleg) => leseAdresse(buch, { page: b.seite ?? undefined, stelle: b.auszug.slice(0, 80) });
  const ort = (b: Beleg) => (b.gedruckt ? `Seite ${b.gedruckt}` : b.seite ? `Seite ${zahl(b.seite)}` : "Öffnen");
  let belege = $derived(new Map(frage.belege.map((b) => [b.nr, b])));
</script>

<div class="buchfrage">
  <button type="button" class="kopfzeile" aria-expanded={offen} onclick={onumschalten}>
    <Symbol name={offen ? "chevron-down" : "chevron-right"} />
    <span class="was"><b>{frage.frage}</b><span class="leise">{datumZeit(frage.gestellt_am)}</span></span>
    {#if frage.stand === "laeuft"}<span class="marke-text info"><Symbol name="circle-notch" dreht />antwortet</span>
    {:else if frage.stand === "fehler"}<span class="marke-text warn"><Symbol name="triangle-exclamation" />ohne Antwort</span>
    {:else}<span class="leise zahl">{frage.belege.length} Belege</span>{/if}
  </button>
  {#if offen}
    <div class="inhalt-frage">
      {#if frage.stand === "laeuft"}
        <p class="leise">Die Suche nach Bedeutung holt die passenden Stellen, dann antwortet die KI daraus. Das kann etwas dauern.</p>
      {:else if frage.stand === "fehler"}
        <p class="marke-text warn">{frage.grund}</p>
      {:else}
        <p class="antwort">{#each stuecke(frage.antwort) as s, n (n)}{#if s.art === "text"}{s.text}{:else if belege.get(s.nr)}<a class="verweis" href={sprung(belege.get(s.nr)!)} title={ort(belege.get(s.nr)!)}>{s.nr}</a>{:else}[{s.nr}]{/if}{/each}</p>
        {#each frage.belege as b (b.nr)}
          <div class="stelle"><i></i><span><span class="leise">{b.nr}</span> <span class="zitat">{b.auszug}</span><br /><span class="leise">{b.naehe}</span></span><Chip text={ort(b)} href={sprung(b)} /></div>
        {/each}
        {#if frage.modell}<p class="leise">Beantwortet von {frage.modell}</p>{/if}
      {/if}
      <div class="reihe">
        {#if frage.stand === "fehler"}<Knopf text="Noch einmal fragen" symbol="rotate-right" klein onclick={onneu} />{/if}
        <Knopf text="Löschen" symbol="trash" klein frei onclick={onloeschen} />
      </div>
    </div>
  {/if}
</div>

<style>
  .buchfrage {
    border-top: 1px solid rgb(var(--kante) / .35);
  }
  .kopfzeile {
    display: flex;
    align-items: center;
    gap: .5rem;
    width: 100%;
    padding: .5rem 0;
    text-align: left;
    background: none;
    border: 0;
    color: inherit;
    font: inherit;
    cursor: pointer;
  }
  .was {
    display: flex;
    flex-direction: column;
    flex: 1 1 auto;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .inhalt-frage {
    display: grid;
    gap: .5rem;
    padding: 0 0 .75rem 1.5rem;
  }
  .antwort {
    white-space: pre-line;
    line-height: 1.55;
  }
  .verweis {
    font-size: .75em;
    vertical-align: super;
    padding: 0 .2em;
    text-decoration: none;
    color: var(--messing);
  }
</style>
