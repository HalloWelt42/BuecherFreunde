<script lang="ts">
  // Breite des Blatts, je Gerät gemerkt (BF-36, BF-157): die Textspalte oder die Seite im PDF
  import { BREITEN, type Blattbreite } from "../../lib/leser/leseraum.svelte";
  import Chip from "../../lib/teile/Chip.svelte";
  import Stufenregler from "./Stufenregler.svelte";

  let { fuer }: { fuer: Blattbreite } = $props();
  const SPRUNG = 40;
  let bereich = $derived(fuer.bereich);

  // Voll steht der Regler ganz rechts; ein Schritt nach links führt zurück zur Breite davor
  function waehle(breite: number) {
    if (fuer.voll && breite >= bereich.max - SPRUNG) fuer.voll = false;
    else fuer.wert = breite;
  }
</script>

<div class="feld">
  Breite
  <div class="tastenraster" style:--spalten="4">{#each BREITEN as [w, t, breite] (w)}<Chip text={t} gedrueckt={fuer.grenze === breite} onclick={() => fuer.waehle(breite)} />{/each}</div>
</div>
<Stufenregler name="Genaue Breite" wert={fuer.voll ? bereich.max : fuer.wert} {bereich} sprung={SPRUNG} anzeige={fuer.voll ? "ganzer Platz" : `${fuer.wert} px`} onwahl={waehle} />
