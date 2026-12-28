<script lang="ts">
  // Breite des Blatts, je Gerät gemerkt (BF-36, BF-157): die Textspalte oder die Seite im PDF
  import { BREITEN, type Blattbreite } from "../../lib/leser/leseraum.svelte";
  import Chip from "../../lib/teile/Chip.svelte";
  import Stufenregler from "./Stufenregler.svelte";

  // platz: so breit kann das Blatt gerade werden; onwahl: nach jeder Wahl, auch wenn sie die gemerkte Breite bestätigt
  let { fuer, platz, onwahl = undefined }: { fuer: Blattbreite; platz: number; onwahl?: () => void } = $props();
  const SPRUNG = 40;
  // Der Regler reicht so weit wie der Platz: jeder Schritt ist zu sehen, ganz rechts ist das Blatt voll
  let bereich = $derived.by(() => {
    const { min, max, schritt, vorgabe } = fuer.bereich;
    const ende = Math.max(min + schritt, Math.min(max, Math.floor(platz / schritt) * schritt));
    return { min, max: ende, schritt, vorgabe: Math.min(vorgabe, ende) };
  });
  let ganz = $derived(fuer.grenze >= bereich.max);

  function waehle(breite: number) {
    fuer.waehle(breite);
    onwahl?.();
  }
</script>

<div class="feld">
  Breite
  <div class="tastenraster" style:--spalten="4">{#each BREITEN as [w, t, breite] (w)}<Chip text={t} gedrueckt={fuer.grenze === breite} gesperrt={Number.isFinite(breite) && breite > platz} titel={Number.isFinite(breite) && breite > platz ? "So breit ist das Fenster gerade nicht" : undefined} onclick={() => waehle(breite)} />{/each}</div>
</div>
<Stufenregler name="Genaue Breite" wert={ganz ? bereich.max : fuer.wert} {bereich} sprung={SPRUNG} anzeige={ganz ? "ganzer Platz" : `${fuer.wert} px`} onwahl={(breite) => waehle(breite >= bereich.max ? Infinity : breite)} />
