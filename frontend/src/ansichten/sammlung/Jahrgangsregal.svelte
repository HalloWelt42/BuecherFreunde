<script lang="ts">
  // Die Hefte einer Zeitschrift nach Jahrgängen (BF-131): je Jahr eine Reihe der Ausgaben in Folge, fehlende als leerer
  // Platz, solange die Lücken nicht ausgeblendet sind; dahinter die Sonderhefte des Jahres.
  import type { Buch, Jahrgaenge, Jahrgang } from "../../lib/typen";
  import Deckblatt from "../../lib/teile/Deckblatt.svelte";
  import Symbol from "../../lib/teile/Symbol.svelte";
  import Band from "../bibliothek/Band.svelte";
  import type { Regalart } from "../bibliothek/ansicht.svelte";

  let { jahrgaenge, buecher, art, name, mitLuecken }: { jahrgaenge: Jahrgaenge; buecher: Buch[]; art: Regalart; name: string; mitLuecken: boolean } = $props();
  let nachId = $derived(new Map(buecher.map((b) => [b.id, b])));
  const zwei = (n: number) => String(n).padStart(2, "0");
  const hefte = (ids: number[]) => ids.flatMap((i) => nachId.get(i) ?? []);
  /** "10 von 12, 2 Sonderhefte"; ohne Plätze der Folge nur die Sonderhefte */
  function zahlen(j: Jahrgang): string {
    const sonder = j.sonderhefte.length ? `${j.sonderhefte.length} Sonderheft${j.sonderhefte.length === 1 ? "" : "e"}` : "";
    return [j.ausgaben.length ? `${j.ausgaben.length - j.fehlend} von ${j.ausgaben.length}` : "", sonder].filter(Boolean).join(", ");
  }
</script>

{#each jahrgaenge.jahrgaenge as j (j.jahr)}
  <section class="sprachreihe">
    <div class="titelzeile">
      <h2>{j.jahr}</h2>
      <span class="leise zahl">{zahlen(j)}</span>
      {#if j.fehlend}<span class="marke-text lueckenzeile"><Symbol name="puzzle-piece" />{j.fehlend} fehlt</span>{/if}
    </div>
    <div class="regal" class:gross={art === "grid-large"} class:nur={art === "covers"}>
      {#each j.ausgaben as a (a.nr)}
        {#each hefte(a.buch_ids) as b (b.id)}<Band buch={b} gross={art === "grid-large"} />{/each}
        {#if !a.buch_ids.length && mitLuecken}
          <div class="band luecke" aria-label="Ausgabe {zwei(a.nr)}/{j.jahr} fehlt">
            <span class="flaeche">
              <span class="stand"><span class="umschlag platzhalter"><Deckblatt buch={{ id: j.jahr * 1000 + a.nr, title: `${name} ${zwei(a.nr)}/${j.jahr}`, author: "" }} /><span class="nummer">{zwei(a.nr)}</span></span></span>
              <span class="boden"></span>
              <span class="schild"><span class="bandnr">Ausgabe {zwei(a.nr)}/{j.jahr} fehlt</span></span>
            </span>
          </div>
        {/if}
      {/each}
      {#each hefte(j.sonderhefte) as b (b.id)}<Band buch={b} gross={art === "grid-large"} />{/each}
    </div>
  </section>
{/each}
{#if jahrgaenge.ohne_jahr.length}
  <section class="sprachreihe">
    <div class="titelzeile"><h2>Ohne Jahrgang</h2></div>
    <div class="regal" class:gross={art === "grid-large"} class:nur={art === "covers"}>
      {#each hefte(jahrgaenge.ohne_jahr) as b (b.id)}<Band buch={b} gross={art === "grid-large"} />{/each}
    </div>
  </section>
{/if}
