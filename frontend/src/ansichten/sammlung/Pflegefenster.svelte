<script lang="ts">
  // Angaben prüfen (BF-129): je Buch, was sich an Band, Titel, Autor und Sprache ändern soll, und welche Bücher nicht dazugehören.
  // Alles ist angehakt; übernommen wird erst nach der Rückfrage mit allen Folgen. Zweifel stehen zum Ansehen da und ändern nichts.
  import { ladePflege, uebernimmPflege } from "../../lib/api/collections";
  import { anzahl, zahl } from "../../lib/format";
  import { bestand } from "../../lib/stand/bestand.svelte";
  import { melde } from "../../lib/stand/meldungen.svelte";
  import { frage } from "../../lib/stand/rueckfrage.svelte";
  import Fenster from "../../lib/teile/Fenster.svelte";
  import Haekchen from "../../lib/teile/Haekchen.svelte";
  import Knopf from "../../lib/teile/Knopf.svelte";
  import Zustand from "../../lib/teile/Zustand.svelte";
  import Kititel from "./Kititel.svelte";
  import Wikiquelle from "./Wikiquelle.svelte";
  import { ich } from "../../lib/stand/ich.svelte";
  import type { Pflegeansicht, Pflegefeld, Pflegevorschlag } from "../../lib/typen";

  let { sammlung, onschliessen }: { sammlung: number; onschliessen: () => void } = $props();

  const FELDNAME: Record<Pflegefeld, string> = { band: "Band", titel: "Titel", autor: "Autor", sprache: "Sprache" };
  const HERKUNFT = { regel: "Regel", quelle: "Quelle", ki: "KI" } as const;
  /** So viele Titel nennt die Rückfrage, der Rest steht als Zahl da */
  const TITEL_IN_DER_FRAGE = 8;

  let ansicht = $state<Pflegeansicht | null>(null);
  let fehler = $state("");
  let gewaehlt = $state<ReadonlySet<number>>(new Set());
  let laeuft = $state(false);

  let heraus = $derived(ansicht?.vorschlaege.filter((v) => v.heraus) ?? []);
  let aendern = $derived(ansicht?.vorschlaege.filter((v) => !v.heraus && v.aenderungen.length) ?? []);
  let ansehen = $derived(ansicht?.vorschlaege.filter((v) => !v.heraus && v.zweifel.length) ?? []);
  let zahlGewaehlt = $derived([...heraus, ...aendern].filter((v) => gewaehlt.has(v.buch_id)).length);

  async function laden() {
    fehler = "";
    try {
      ansicht = await ladePflege(sammlung);
      gewaehlt = new Set(ansicht.vorschlaege.filter((v) => v.heraus || v.aenderungen.length).map((v) => v.buch_id));
    } catch (e) {
      fehler = e instanceof Error ? e.message : String(e);
    }
  }
  $effect(() => void laden());

  function waehle(ids: number[], an: boolean) {
    const neu = new Set(gewaehlt);
    for (const id of ids) {
      if (an) neu.add(id);
      else neu.delete(id);
    }
    gewaehlt = neu;
  }

  const titelliste = (vs: Pflegevorschlag[]) =>
    vs.slice(0, TITEL_IN_DER_FRAGE).map((v) => v.titel || v.dateiname).join(", ") + (vs.length > TITEL_IN_DER_FRAGE ? ` und ${vs.length - TITEL_IN_DER_FRAGE} weitere` : "");

  async function uebernimm() {
    const raus = heraus.filter((v) => gewaehlt.has(v.buch_id));
    const neu = aendern.filter((v) => gewaehlt.has(v.buch_id));
    const folgen = [
      ...(neu.length ? [`${anzahl(neu.length, "Buch bekommt", "Bücher bekommen")} neue Angaben, wie in der Liste gezeigt: ${titelliste(neu)}.`] : []),
      ...(raus.length ? [`${anzahl(raus.length, "Buch verlässt", "Bücher verlassen")} die Sammlung und ${raus.length === 1 ? "verliert seinen" : "verlieren ihren"} Band: ${titelliste(raus)}.`] : []),
      "Die Bücher und ihre Dateien bleiben in der Bibliothek.",
    ];
    if (!(await frage({ titel: `Angaben von ${anzahl(zahlGewaehlt, "Buch", "Büchern")} übernehmen?`, folgen, ja: "Übernehmen" }))) return;
    laeuft = true;
    try {
      const r = await uebernimmPflege(sammlung, [...raus, ...neu].map((v) => v.buch_id));
      melde.gut([r.geaendert && `${anzahl(r.geaendert, "Buch", "Bücher")} geändert`, r.herausgenommen && `${anzahl(r.herausgenommen, "Buch", "Bücher")} herausgenommen`].filter(Boolean).join(", "));
      bestand.geaendert();
      onschliessen();
    } catch (e) {
      melde.schlecht(e, "Nicht übernommen");
    } finally {
      laeuft = false;
    }
  }
</script>

{#snippet kopf(text: string, vs: Pflegevorschlag[], waehlbar: boolean)}
  <div class="reihe pflegekopf">
    <b>{text}</b><span class="leise zahl">{zahl(vs.length)}</span>
    {#if waehlbar}
      <span class="schiebt reihe">
        <Knopf text="Alle" klein frei onclick={() => waehle(vs.map((v) => v.buch_id), true)} />
        <Knopf text="Keine" klein frei onclick={() => waehle(vs.map((v) => v.buch_id), false)} />
      </span>
    {/if}
  </div>
{/snippet}

{#snippet buch(v: Pflegevorschlag)}
  <span class="pflegebuch"><span class="pflegetitel">{v.titel || v.dateiname}</span><span class="leise">{v.dateiname}</span></span>
{/snippet}

<Fenster titel="Angaben prüfen" breite="60rem" {onschliessen}>
  <Wikiquelle {sammlung} onneu={() => void laden()} />
  {#if ich.darf("ki")}<Kititel {sammlung} onneu={() => void laden()} />{/if}
  {#if fehler}
    <Zustand art="fehler" text={fehler} onerneut={() => void laden()} />
  {:else if !ansicht}
    <Zustand art="laedt" text="Prüft die Angaben" />
  {:else if !ansicht.vorschlaege.length}
    <Zustand text="Alle {zahl(ansicht.buecher)} Bücher stimmen, es gibt nichts zu ändern." />
  {:else}
    <p class="leise">Vorschläge für {zahl(ansicht.vorschlaege.length)} von {zahl(ansicht.buecher)} Büchern. Nichts ändert sich, bevor du übernimmst.</p>
    {#if heraus.length}
      <section class="pflegeteil">
        {@render kopf("Gehört nicht dazu", heraus, true)}
        {#each heraus as v (v.buch_id)}
          <div class="pflegezeile">
            <Haekchen an={gewaehlt.has(v.buch_id)} name="Herausnehmen: {v.titel}" onwahl={(an) => waehle([v.buch_id], an)} />
            {@render buch(v)}
            <span class="marke-text warn">{v.heraus}</span>
          </div>
        {/each}
      </section>
    {/if}
    {#if aendern.length}
      <section class="pflegeteil">
        {@render kopf("Neue Angaben", aendern, true)}
        {#each aendern as v (v.buch_id)}
          <div class="pflegezeile">
            <Haekchen an={gewaehlt.has(v.buch_id)} name="Ändern: {v.titel}" onwahl={(an) => waehle([v.buch_id], an)} />
            {@render buch(v)}
            <dl class="pflegefelder">
              {#each v.aenderungen as a (a.feld)}
                <dt>{FELDNAME[a.feld]}</dt>
                <dd title="{HERKUNFT[a.herkunft]}: {a.grund}"><span class="leise alt">{a.alt || "leer"}</span> <span class="neu">{a.neu || "leer"}</span></dd>
              {/each}
            </dl>
          </div>
        {/each}
      </section>
    {/if}
    {#if ansehen.length}
      <section class="pflegeteil">
        {@render kopf("Zum Ansehen", ansehen, false)}
        {#each ansehen as v (v.buch_id)}
          <div class="pflegezeile ohnehaken">
            <a href="/book/{v.buch_id}" title="Buch öffnen">{@render buch(v)}</a>
            <span class="leise">{v.zweifel.join(". ")}</span>
          </div>
        {/each}
      </section>
    {/if}
  {/if}
  {#snippet fuss()}
    <span class="schiebt reihe">
      <Knopf text="Abbrechen" onclick={onschliessen} />
      <Knopf text="Übernehmen ({zahl(zahlGewaehlt)})" symbol="check" haupt {laeuft} gesperrt={!zahlGewaehlt || laeuft} onclick={() => void uebernimm()} />
    </span>
  {/snippet}
</Fenster>

<style>
  .pflegeteil {
    display: grid;
    gap: 0.25rem;
    margin-block-start: 0.75rem;
  }
  .pflegekopf {
    margin-block-end: 0.25rem;
  }
  .pflegezeile {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) minmax(0, 1.4fr);
    gap: 0.5rem;
    align-items: start;
    padding-block: 0.25rem;
    border-block-end: 1px solid var(--linie);
  }
  .pflegezeile.ohnehaken {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr);
  }
  .pflegebuch {
    display: grid;
    min-width: 0;
  }
  .pflegebuch > span {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .pflegefelder {
    display: grid;
    grid-template-columns: 5rem minmax(0, 1fr);
    gap: 0 0.5rem;
    margin: 0;
  }
  .pflegefelder dd {
    margin: 0;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .alt {
    text-decoration: line-through;
  }
</style>
