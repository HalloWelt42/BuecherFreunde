<script lang="ts">
  // Diese Seite mit dem Stift ausfüllen (HELF-609, Entwurf Buchseiten 01): öffnet sie in Klartext. Daneben das Menü mit den
  // Durchgängen der Seite, dem Schalter für die Eintragungen und dem PDF.
  import { datum, zeitpunkt } from "../../lib/format";
  import type { Eintragungsstand } from "../../lib/leser/eintragungen.svelte";
  import Menue from "../../lib/teile/Menue.svelte";
  import Schalter from "../../lib/teile/Schalter.svelte";
  import Symbol from "../../lib/teile/Symbol.svelte";

  let { stand, seite, titel }: { stand: Eintragungsstand; seite: number; titel: string } = $props();

  let offen = $state(false);
  let anker = $state<HTMLElement | null>(null);
  let durchgaenge = $derived(stand.durchgaenge(seite));
  let jetzt = $derived(stand.aktuell(seite));

  const tag = (wert: string) => (zeitpunkt(wert)?.toDateString() === new Date().toDateString() ? "heute" : datum(wert));
  function tun(arbeit: () => unknown) {
    offen = false;
    void arbeit();
  }
</script>

<span class="ausfuellen" class:allein={!stand.ausfuellen}>
  {#if stand.ausfuellen}
    <button type="button" title="Diese Seite mit dem Stift ausfüllen" disabled={stand.laeuft} onclick={() => void stand.fuelleAus(seite)}><Symbol name={stand.laeuft ? "circle-notch" : "pen"} dreht={stand.laeuft} /><span>{jetzt?.striche ? "Weiter" : "Ausfüllen"}</span></button>
  {/if}
  <button type="button" class="mehr" title="Durchgänge und Export" aria-label="Durchgänge und Export" aria-expanded={offen} bind:this={anker} onclick={() => (offen = !offen)}><Symbol name={stand.ausfuellen ? "chevron-down" : "pen"} /></button>
</span>

{#if offen}
  <Menue {anker} name="Durchgänge und Export" breite="330px" onschliessen={() => (offen = false)}>
    <div class="punkte">
      <div class="zeile"><Symbol name="eye" /><span>Eintragungen zeigen</span><Schalter an={stand.an} name="Eintragungen zeigen" onwahl={(an) => (stand.an = an)} /></div>
      <hr />
      {#each durchgaenge as d (d.id)}
        <button type="button" class="zeile" aria-pressed={d.id === jetzt?.id} onclick={() => tun(() => stand.waehle(d))}><Symbol name={d.id === jetzt?.id ? "pen" : "clock-rotate-left"} /><span>Durchgang {d.nummer}</span><span class="wann">{tag(d.angelegt_am)}</span></button>
      {/each}
      {#if stand.ausfuellen}
        <button type="button" class="zeile" disabled={stand.laeuft || !durchgaenge[0]?.striche} onclick={() => tun(() => stand.neu(seite))}><Symbol name="plus" /><span>Neuer Durchgang</span></button>
      {/if}
      <hr />
      <button type="button" class="zeile" disabled={stand.laeuft || !jetzt?.striche} onclick={() => tun(() => jetzt && stand.pdf(jetzt, `${titel}, Seite ${seite}.pdf`))}><Symbol name="file-pdf" /><span>PDF mit Eintragungen</span></button>
    </div>
  </Menue>
{/if}

<style>
  .ausfuellen {
    display: flex;
    flex: none;
    height: 44px;
    margin-left: 6px;
    border-radius: 6px;
    overflow: hidden;
    background: var(--messing-flaeche);
    color: var(--auf-messing);
    font-weight: 600;
  }
  .ausfuellen button {
    display: flex;
    align-items: center;
    gap: 9px;
    height: 44px;
    padding: 0 14px;
    cursor: pointer;
  }
  .ausfuellen button:disabled {
    cursor: default;
  }
  .ausfuellen .mehr {
    width: 44px;
    padding: 0;
    justify-content: center;
    background: rgb(0 0 0 / 0.14);
  }
  .ausfuellen.allein .mehr {
    background: none;
  }
  .zeile {
    display: grid;
    grid-template-columns: 34px minmax(0, 1fr) auto;
    align-items: center;
    width: 100%;
    min-height: 46px;
    padding: 0 10px 0 6px;
    border-radius: 6px;
    text-align: left;
  }
  button.zeile {
    cursor: pointer;
  }
  button.zeile:hover:not(:disabled) {
    background: var(--vertieft);
  }
  button.zeile[aria-pressed="true"] {
    background: var(--messing-hauch);
    font-weight: 600;
  }
  button.zeile:disabled {
    opacity: 0.45;
    cursor: default;
  }
  .zeile > :global(i) {
    justify-self: center;
    color: var(--leise);
  }
  .wann {
    color: var(--leise);
  }
  hr {
    height: 1px;
    margin: 6px;
    border: 0;
    background: var(--linie);
  }
</style>
