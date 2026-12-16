<script lang="ts">
  // Wiki der Reihe (BF-129): wo die Seite je Band steht, und der Abgleich als Auftrag. Was er findet, schlägt "Angaben prüfen" vor.
  import { gleicheWikiAb, ladeWiki, stelleWikiEin } from "../../lib/api/collections";
  import { zahl } from "../../lib/format";
  import { melde } from "../../lib/stand/meldungen.svelte";
  import { frage } from "../../lib/stand/rueckfrage.svelte";
  import Balken from "../../lib/teile/Balken.svelte";
  import Knopf from "../../lib/teile/Knopf.svelte";
  import type { Wikieinstellung, Wikistand } from "../../lib/typen";

  let { sammlung, onneu }: { sammlung: number; onneu: () => void } = $props();

  const TAKT_MS = 3000;
  const LEER: Wikieinstellung = { adresse: "", seite: "", titel_feld: "Titel", autor_feld: "Autor" };

  let stand = $state<Wikistand | null>(null);
  let bearbeiten = $state(false);
  let angaben = $state<Wikieinstellung>({ ...LEER });
  let laeuft = $state(false);

  let rechner = $derived(stand?.einstellung ? new URL(stand.einstellung.adresse).hostname : "");
  let offen = $derived(stand ? stand.gesamt - stand.fertig - stand.fehlt - stand.fehler : 0);

  async function laden() {
    try {
      const vorher = stand?.laeuft;
      stand = await ladeWiki(sammlung);
      if (vorher && !stand.laeuft) onneu();
    } catch (e) {
      melde.schlecht(e, "Wiki nicht gelesen");
    }
  }
  $effect(() => {
    void laden();
    const takt = setInterval(() => stand?.laeuft && void laden(), TAKT_MS);
    return () => clearInterval(takt);
  });

  function oeffnen() {
    angaben = { ...(stand?.einstellung ?? LEER) };
    bearbeiten = true;
  }

  async function speichern(e: SubmitEvent) {
    e.preventDefault();
    laeuft = true;
    try {
      stand = await stelleWikiEin(sammlung, angaben);
      bearbeiten = false;
    } catch (f) {
      melde.schlecht(f, "Wiki nicht gespeichert");
    } finally {
      laeuft = false;
    }
  }

  async function austragen() {
    if (!(await frage({ titel: "Wiki austragen?", folgen: [`Was das Wiki zu ${zahl(stand?.fertig ?? 0)} Bänden wusste, ist vergessen.`, "Die Bücher bleiben, wie sie sind."], ja: "Austragen" }))) return;
    stand = await stelleWikiEin(sammlung, null);
    bearbeiten = false;
    onneu();
  }

  async function abgleichen() {
    try {
      stand = await gleicheWikiAb(sammlung);
    } catch (f) {
      melde.schlecht(f, "Abgleich nicht begonnen");
    }
  }
</script>

<section class="wikiquelle">
  {#if bearbeiten}
    <form class="formular" onsubmit={speichern}>
      <label class="feld">Adresse der Seiten<input class="eingabe" bind:value={angaben.adresse} required placeholder="https://wiki.example/wiki/" /></label>
      <label class="feld">Seite je Band<input class="eingabe" bind:value={angaben.seite} required placeholder="Heft {"{band}"}" /></label>
      <div class="reihe">
        <label class="feld">Feld Titel<input class="eingabe" bind:value={angaben.titel_feld} required /></label>
        <label class="feld">Feld Autor<input class="eingabe" bind:value={angaben.autor_feld} required /></label>
      </div>
      <span class="reihe">
        {#if stand?.einstellung}<Knopf text="Austragen" symbol="trash" frei onclick={() => void austragen()} />{/if}
        <span class="schiebt reihe">
          <Knopf text="Abbrechen" onclick={() => (bearbeiten = false)} />
          <button class="knopf haupt" type="submit" disabled={laeuft || !angaben.seite.includes("{band}")}>Speichern</button>
        </span>
      </span>
    </form>
  {:else if stand}
    <div class="reihe">
      <b>Wiki</b>
      {#if stand.einstellung}
        <span class="leise">{rechner}{stand.gesamt ? `, ${zahl(stand.fertig)} von ${zahl(stand.gesamt)} Bänden gelesen` : ""}{stand.fehlt ? `, ${zahl(stand.fehlt)} ohne Seite` : ""}{stand.fehler ? `, ${zahl(stand.fehler)} nicht gelesen` : ""}</span>
      {:else}
        <span class="leise">keins eingetragen</span>
      {/if}
      <span class="schiebt reihe">
        <Knopf text={stand.einstellung ? "Einstellen" : "Eintragen"} symbol="pen" klein frei onclick={oeffnen} />
        {#if stand.einstellung}<Knopf text="Abgleichen" symbol="rotate" klein gesperrt={stand.laeuft} onclick={() => void abgleichen()} />{/if}
      </span>
    </div>
    {#if stand.laeuft && stand.gesamt}<Balken anteil={(stand.gesamt - offen) / stand.gesamt} name="Abgleich mit dem Wiki" />{/if}
  {/if}
</section>

<style>
  .wikiquelle {
    display: grid;
    gap: 0.5rem;
    padding-block-end: 0.5rem;
    border-block-end: 1px solid var(--linie);
  }
</style>
