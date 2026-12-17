<script lang="ts">
  // Themen-Sammlungen (BF-153): Fachtexte, die keine Bücher sind, ordnet die KI nach Thema. Erst sehen, dann übernehmen;
  // danach kommen neue Dokumente von selbst in ihre Sammlung, solange "Neue gleich einsortieren" an ist.
  import { ladeThemen, ordneThemen, schalteThemenAutomatik, uebernehmeThemen } from "../../lib/api/themen";
  import { anzahl, zahl } from "../../lib/format";
  import { melde } from "../../lib/stand/meldungen.svelte";
  import Karte from "../../lib/teile/Karte.svelte";
  import Knopf from "../../lib/teile/Knopf.svelte";
  import Schalter from "../../lib/teile/Schalter.svelte";
  import type { Themenstand } from "../../lib/typen";

  const TAKT_MS = 5000;
  let stand = $state<Themenstand | null>(null);
  let arbeitet = $state(false);
  let vorgeschlagen = $derived(stand ? stand.themen.reduce((n, t) => n + t.vorgeschlagen, 0) : 0);

  async function laden() {
    try {
      stand = await ladeThemen();
    } catch (e) {
      melde.schlecht(e, "Themen nicht gelesen");
    }
  }
  $effect(() => {
    void laden();
    const takt = setInterval(() => stand?.offen && void laden(), TAKT_MS);
    return () => clearInterval(takt);
  });

  async function tun(was: () => Promise<Themenstand>, fehler: string) {
    arbeitet = true;
    try {
      stand = await was();
    } catch (e) {
      melde.schlecht(e, fehler);
    } finally {
      arbeitet = false;
    }
  }

  const uebernehmen = () => tun(async () => {
    const r = await uebernehmeThemen();
    melde.gut(`${anzahl(r.uebernommen, "Dokument", "Dokumente")} einsortiert`);
    return r.stand;
  }, "Nicht übernommen");
</script>

{#if stand}
  <Karte titel={`Themen: ${stand.kategorie}`} symbol="microchip" breit id="themen">
    {#snippet neben()}<Knopf text="Ordnen" symbol="wand-magic-sparkles" klein laeuft={arbeitet} onclick={() => void tun(ordneThemen, "Ordnen nicht begonnen")} />{/snippet}
    <p class="leise">
      Fachtexte ohne ISBN, die keine Bücher sind, nach Thema.
      {#if stand.offen}Noch {zahl(stand.offen)} offen.{/if}
      {zahl(stand.keins)} kein Fachtext, {zahl(stand.mit_isbn)} mit ISBN im Text{stand.ohne_antwort ? `, ${zahl(stand.ohne_antwort)} ohne Antwort` : ""}.
    </p>
    <div class="themen">
      {#each stand.themen as t (t.schluessel)}
        <div class="thema platte">
          <div class="kopf"><b>{t.name}</b><span class="leise zahlen">{zahl(t.vorgeschlagen)} neu{t.uebernommen ? `, ${zahl(t.uebernommen)} drin` : ""}</span></div>
          {#if t.beispiele.length}
            <ul class="leise">{#each t.beispiele as b (b.id)}<li><a href="/book/{b.id}">{b.title}</a></li>{/each}</ul>
          {/if}
        </div>
      {/each}
    </div>
    <div class="reihe fuss">
      <span>Neue gleich einsortieren</span>
      <Schalter an={stand.automatisch} name="Neue gleich einsortieren" gesperrt={arbeitet} onwahl={(an) => void tun(() => schalteThemenAutomatik(an), "Nicht umgeschaltet")} />
      <span class="schiebt"><Knopf text={`${zahl(vorgeschlagen)} übernehmen`} symbol="check" gesperrt={!vorgeschlagen || arbeitet} onclick={() => void uebernehmen()} /></span>
    </div>
  </Karte>
{/if}

<style>
  .themen {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 18rem), 1fr));
    gap: 0.5rem;
  }
  .thema {
    min-width: 0;
    display: grid;
    align-content: start;
    gap: 0.25rem;
    padding: 0.5rem;
  }
  .kopf {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 0.5rem;
  }
  .zahlen {
    white-space: nowrap;
  }
  ul {
    min-width: 0;
    margin: 0;
    padding-inline-start: 1rem;
    font-size: 0.9em;
  }
  li {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .fuss {
    gap: 0.75rem;
  }
</style>
