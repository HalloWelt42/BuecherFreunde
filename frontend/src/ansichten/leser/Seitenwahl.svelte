<script lang="ts">
  // In welche Seite von Klartext eine Textstelle kommt (HELF-685): suchen, zuletzt benutzte zuerst, oder eine neue Seite. Ein Tipp
  // hängt das Zitat an, man liest weiter.
  import { ladeSeiten, uebernimm, type Fundstelle, type Seitenwahl, type Ziel } from "../../lib/api/textstellen";
  import { fehlertext, melde } from "../../lib/stand/meldungen.svelte";
  import Knopf from "../../lib/teile/Knopf.svelte";
  import Symbol from "../../lib/teile/Symbol.svelte";

  let { buch, stelle, onzurueck = undefined, onfertig }: { buch: number; stelle: Fundstelle; onzurueck?: () => void; onfertig: () => void } = $props();

  const RUHE_MS = 200;
  let q = $state("");
  let wahl = $state.raw<Seitenwahl | null>(null);
  let fehler = $state("");
  let schreibt = $state(false);

  // Beim Suchen bleibt die alte Liste stehen, bis die neue da ist
  $effect(() => {
    const frage = q.trim();
    let gilt = true;
    const uhr = setTimeout(async () => {
      try {
        const neu = await ladeSeiten(buch, frage);
        if (gilt) [wahl, fehler] = [neu, ""];
      } catch (e) {
        if (gilt) fehler = fehlertext(e);
      }
    }, wahl ? RUHE_MS : 0);
    return () => {
      gilt = false;
      clearTimeout(uhr);
    };
  });

  async function nimm(ziel: Ziel) {
    if (schreibt) return;
    schreibt = true;
    try {
      const { titel } = await uebernimm(buch, stelle, ziel);
      melde.gut(ziel.pfad ? `An "${titel}" angehängt` : `Seite "${titel}" angelegt`);
      onfertig();
    } catch (e) {
      melde.schlecht(e);
    }
    schreibt = false;
  }
</script>

<!-- data-haelt-auswahl: die Auswahl im Text bleibt, auch wenn das Suchfeld den Fokus nimmt (lib/leser/auswahl.ts) -->
<div class="seitenwahl" data-haelt-auswahl>
  <div class="kopfzeile">
    {#if onzurueck}<Knopf text="Zurück" symbol="arrow-left" nur klein frei onclick={onzurueck} />{/if}
    <input class="eingabe" type="search" data-fokus placeholder="Seite in Klartext suchen" aria-label="Seite in Klartext suchen" maxlength="200" bind:value={q} />
  </div>
  <div class="ziele" aria-busy={!wahl && !fehler}>
    {#if fehler}<p class="leise">{fehler}</p>
    {:else if !wahl}<p class="leise"><Symbol name="circle-notch" dreht /> Seiten werden geholt</p>
    {:else}
      {#each wahl.seiten as s (s.bereich + s.pfad)}
        <button type="button" class="ziel" disabled={schreibt} title={s.pfad} onclick={() => void nimm({ bereich: s.bereich, pfad: s.pfad })}><Symbol name="file-lines" /><span class="kurz">{s.titel}</span><span class="bereich leise">{s.bereich_name}</span></button>
      {:else}<p class="leise">Keine Seite gefunden</p>{/each}
    {/if}
  </div>
  {#if wahl?.neu && !fehler}
    {@const neu = wahl.neu}
    <button type="button" class="ziel" disabled={schreibt} onclick={() => void nimm({ bereich: neu.bereich, titel: neu.titel })}><Symbol name="plus" /><span class="kurz">Neue Seite "{neu.titel}"</span><span class="bereich leise">{neu.bereich_name}</span></button>
  {/if}
</div>

<style>
  .seitenwahl {
    width: 20rem;
    max-width: 100%;
    display: grid;
    gap: 0.25rem;
  }
  .kopfzeile {
    display: flex;
    gap: 0.25rem;
    align-items: center;
  }
  .kopfzeile .eingabe {
    flex: 1;
    min-width: 0;
    font-size: 1rem;
  }
  /* Feste Höhe: beim Laden und Suchen springt nichts */
  .ziele {
    height: 12.5rem;
    overflow: auto;
    overscroll-behavior: contain;
  }
  .ziele p {
    margin: 0.625rem;
    font-size: 0.875rem;
  }
  .ziel {
    display: grid;
    grid-template-columns: 1rem minmax(0, 1fr) auto;
    gap: 0.5rem;
    align-items: center;
    width: 100%;
    min-height: 2.5rem;
    padding: 0 0.625rem;
    border-radius: var(--r2);
    text-align: left;
    font-size: 0.9375rem;
  }
  .ziel:is(:hover, :focus-visible) {
    background: var(--vertieft);
  }
  .kurz,
  .bereich {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .bereich {
    max-width: 8rem;
    font-size: 0.875rem;
  }
  @container app (max-width: 720px) {
    .ziel {
      min-height: 2.75rem;
    }
  }
</style>
