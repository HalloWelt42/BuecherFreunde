<script lang="ts">
  // Breite des Blatts für alle Formate, je Gerät gemerkt (BF-36, BF-157): Textspalte in Text, Markdown und EPUB, Seite im PDF
  import { blattbreite, BREITEN } from "../../lib/leser/leseraum.svelte";
  import Chip from "../../lib/teile/Chip.svelte";
  import Stufenregler from "./Stufenregler.svelte";

  const SPRUNG = 40;
  const { bereich } = blattbreite;

  // Voll steht der Regler ganz rechts; ein Schritt nach links führt zurück zur Breite davor
  function waehle(breite: number) {
    if (blattbreite.voll && breite >= bereich.max - SPRUNG) blattbreite.voll = false;
    else blattbreite.wert = breite;
  }
</script>

<div class="feld">
  Breite
  <div class="tastenraster" style:--spalten="4">{#each BREITEN as [w, t, breite] (w)}<Chip text={t} gedrueckt={blattbreite.grenze === breite} onclick={() => blattbreite.waehle(breite)} />{/each}</div>
</div>
<Stufenregler name="Genaue Breite" wert={blattbreite.voll ? bereich.max : blattbreite.wert} {bereich} sprung={SPRUNG} anzeige={blattbreite.voll ? "ganzer Platz" : `${blattbreite.wert} px`} onwahl={waehle} />
