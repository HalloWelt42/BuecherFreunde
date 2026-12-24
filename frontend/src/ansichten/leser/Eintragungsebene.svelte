<script lang="ts">
  // Was mit dem Stift auf dieser Seite steht (HELF-609), über dem Gedruckten. Ein beschriebener Zettel hat eine Marke am rechten
  // Rand der Seite; sie klappt ihn auf. Reicht der Platz daneben nicht, sitzt sie innen. Geholt wird erst, was in die Nähe kommt.
  import type { Eintragung } from "../../lib/api/eintragungen";
  import type { Eintragungsstand } from "../../lib/leser/eintragungen.svelte";
  import Symbol from "../../lib/teile/Symbol.svelte";

  let { stand, eintragung, mass }: { stand: Eintragungsstand; eintragung: Eintragung; mass: number } = $props();

  /** Breite des Blatts in Klartext, Breite und Abstand der Marken */
  const BLATT = 800;
  const MARKE = { breite: 40, abstand: 48 };

  let ort: HTMLElement | undefined = $state();
  let nah = $state(false);
  let innen = $state(false);
  let hoehe = $state(0);
  let offen = $state<string | null>(null);

  $effect(() => {
    if (!ort) return;
    const beobachter = new IntersectionObserver((e) => (nah ||= e.some((x) => x.isIntersecting)), { rootMargin: "100% 0px" });
    beobachter.observe(ort);
    return () => beobachter.disconnect();
  });
  $effect(() => {
    void [mass, hoehe];
    const seite = ort?.getBoundingClientRect();
    const raum = ort?.closest(".seiten")?.getBoundingClientRect();
    if (seite && raum) innen = seite.right + MARKE.breite > raum.right;
  });

  const anteil = (wert: number, von: number) => `${(wert / von) * 100}%`;
  /** Marken auf Höhe ihrer Aufgabe, nie übereinander */
  let marken = $derived.by(() => {
    let frei = 0;
    return eintragung.zettel.toSorted((a, b) => a.oben - b.oben).map((z) => {
      const oben = Math.max(frei, (z.oben / eintragung.hoehe) * hoehe);
      frei = oben + MARKE.abstand;
      return { z, oben };
    });
  });
  let zettel = $derived(eintragung.zettel.find((z) => z.kachel === offen));
</script>

<div class="eintragungen" bind:this={ort} bind:clientHeight={hoehe}>
  {#if nah}
    {#await stand.tinte(eintragung) then bild}<img class="tinte" src={bild} alt="Eintragungen" draggable="false" />{:catch}<span class="fehlt">Eintragungen nicht geladen</span>{/await}
    {#if zettel}
      {#await stand.zettel(eintragung, zettel.kachel) then bild}
        <img class="zettel" src={bild} alt="Zettel zu Aufgabe {zettel.name}" draggable="false" style:left={anteil(zettel.x, BLATT)} style:top={anteil(zettel.y, eintragung.hoehe)} style:width={anteil(zettel.w, BLATT)} />
      {/await}
    {/if}
  {/if}
</div>
{#each marken as { z, oben } (z.kachel)}
  <button type="button" class="zettelmarke" class:innen aria-pressed={offen === z.kachel} title="Zettel zu Aufgabe {z.name}" aria-label="Zettel zu Aufgabe {z.name}" style:top="{oben}px" onclick={(e) => { e.stopPropagation(); offen = offen === z.kachel ? null : z.kachel; }}><Symbol name="note-sticky" /></button>
{/each}

<style>
  .eintragungen {
    position: absolute;
    inset: 0;
    z-index: 2;
    pointer-events: none;
  }
  .tinte {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
  }
  .zettel {
    position: absolute;
    height: auto;
    border-radius: 3px;
    box-shadow: 3px 5px 0 rgb(0 0 0 / 0.16);
  }
  .fehlt {
    position: absolute;
    right: 0.5rem;
    top: 0.5rem;
    padding: 0.25rem 0.5rem;
    border-radius: 4px;
    background: #ffe28a;
    color: #3a2c00;
    font-size: 0.8125rem;
  }
  .zettelmarke {
    position: absolute;
    z-index: 3;
    right: -40px;
    width: 40px;
    height: 44px;
    border-radius: 0 6px 6px 0;
    background: #ffe28a;
    color: #3a2c00;
    display: grid;
    place-items: center;
    cursor: pointer;
  }
  .zettelmarke.innen {
    right: 0;
    border-radius: 6px 0 0 6px;
  }
  /* Marke und unten hinausragender Zettel stehen neben der Seite */
  :global(.pdfseite:has(> .zettelmarke)) {
    overflow: visible;
  }
  :global(.leser[data-papier="dunkel"]) .tinte {
    filter: invert(0.88) hue-rotate(180deg) brightness(1.1);
  }
  :global(.leser[data-papier="kontrast"]) .tinte {
    filter: invert(1) hue-rotate(180deg);
  }
  :global(.leser:is([data-papier="dunkel"], [data-papier="kontrast"])) .zettel {
    filter: brightness(0.88);
  }
</style>
