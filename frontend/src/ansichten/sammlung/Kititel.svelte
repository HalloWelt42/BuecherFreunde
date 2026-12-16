<script lang="ts">
  // Titel mit der KI glätten (BF-129): ein Auftrag über die Leitstelle; was die KI vorschlägt, erscheint als Vorschlag in "Angaben prüfen".
  import { glaetteTitel, ladeKititel } from "../../lib/api/collections";
  import { zahl } from "../../lib/format";
  import { melde } from "../../lib/stand/meldungen.svelte";
  import Balken from "../../lib/teile/Balken.svelte";
  import Knopf from "../../lib/teile/Knopf.svelte";
  import type { Kistand } from "../../lib/typen";

  let { sammlung, onneu }: { sammlung: number; onneu: () => void } = $props();
  const TAKT_MS = 3000;
  let stand = $state<Kistand | null>(null);

  async function laden() {
    try {
      const vorher = stand?.laeuft;
      stand = await ladeKititel(sammlung);
      if (vorher && !stand.laeuft) onneu();
    } catch (e) {
      melde.schlecht(e, "Stand der KI nicht gelesen");
    }
  }
  $effect(() => {
    void laden();
    const takt = setInterval(() => stand?.laeuft && void laden(), TAKT_MS);
    return () => clearInterval(takt);
  });

  async function glaetten() {
    try {
      stand = await glaetteTitel(sammlung);
    } catch (e) {
      melde.schlecht(e, "Glätten nicht begonnen");
    }
  }
</script>

{#if stand}
  <section class="kititel">
    <div class="reihe">
      <b>KI</b>
      <span class="leise">{stand.gesamt ? `${zahl(stand.fertig)} von ${zahl(stand.gesamt)} Titeln geprüft${stand.fehler ? `, ${zahl(stand.fehler)} nicht geprüft` : ""}` : "Titel noch nicht geprüft"}</span>
      <span class="schiebt"><Knopf text="Titel glätten" symbol="wand-magic-sparkles" klein gesperrt={stand.laeuft} onclick={() => void glaetten()} /></span>
    </div>
    {#if stand.laeuft && stand.gesamt}<Balken anteil={(stand.fertig + stand.fehler) / stand.gesamt} name="Titel glätten" />{/if}
  </section>
{/if}

<style>
  .kititel {
    display: grid;
    gap: 0.5rem;
    padding-block: 0.5rem;
    border-block-end: 1px solid var(--linie);
  }
</style>
