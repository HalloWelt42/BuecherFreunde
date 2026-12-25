// Textstellen in Klartext übernehmen (HELF-685): Ort der Auswahl, Seitenwahl mit Suche, neuer Seite und Fehlern, Auswahl halten
import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import { vi } from "vitest";
import * as api from "../src/lib/api/textstellen";
import Seitenwahl from "../src/ansichten/leser/Seitenwahl.svelte";
import { beobachteAuswahl } from "../src/lib/leser/auswahl";
import { fundstelle } from "../src/lib/leser/sitzung.svelte";
import { melde } from "../src/lib/stand/meldungen.svelte";

const WAHL: api.Seitenwahl = {
  seiten: [{ bereich: "nas:a", pfad: "Deichbau.md", titel: "Deichbau", bereich_name: "Notizen" }],
  neu: { bereich: "nas:a", bereich_name: "Notizen", titel: "Wolken" },
};
const STELLE = { text: "Ein Satz", stelle: "page:4" };
afterEach(() => vi.restoreAllMocks());

it("nimmt den Ort eines EPUB aus der Kurzform und kürzt lange Stellen auf das Erlaubte", () => {
  const a = { text: "x".repeat(6000), x: 0, oben: 0, unten: 0 };
  expect(fundstelle({ ...a, cfi: "epubcfi(/6/4)", ort: "62%" })).toMatchObject({ stelle: "epubcfi(/6/4)", prozent: 62 });
  expect(fundstelle({ ...a, cfi: "page:4", ort: "S.4" }).prozent).toBeNull();
  expect(fundstelle({ ...a, cfi: "page:4", ort: "S.4" }).text).toHaveLength(5000);
});

it("hängt mit einem Tipp an, sucht und legt neu an", async () => {
  const laden = vi.spyOn(api, "ladeSeiten").mockResolvedValue(WAHL);
  const nimm = vi.spyOn(api, "uebernimm").mockResolvedValue({ titel: "Deichbau" });
  const gut = vi.spyOn(melde, "gut").mockReturnValue();
  const fertig = vi.fn();
  render(Seitenwahl, { props: { buch: 7, stelle: STELLE, onfertig: fertig } });
  await fireEvent.click(await screen.findByRole("button", { name: /^Deichbau/ }));
  expect(nimm).toHaveBeenLastCalledWith(7, STELLE, { bereich: "nas:a", pfad: "Deichbau.md" });
  await waitFor(() => expect(fertig).toHaveBeenCalledOnce());
  expect(gut).toHaveBeenLastCalledWith('An "Deichbau" angehängt');
  await fireEvent.input(screen.getByRole("searchbox"), { target: { value: "Wol" } });
  await waitFor(() => expect(laden).toHaveBeenLastCalledWith(7, "Wol"));
  await fireEvent.click(screen.getByRole("button", { name: /Neue Seite/ }));
  expect(nimm).toHaveBeenLastCalledWith(7, STELLE, { bereich: "nas:a", titel: "Wolken" });
});

it("bleibt bei einem Fehler offen und sagt, warum", async () => {
  vi.spyOn(api, "ladeSeiten").mockResolvedValue(WAHL);
  vi.spyOn(api, "uebernimm").mockRejectedValue(new Error("Klartext antwortet nicht."));
  const schlecht = vi.spyOn(melde, "schlecht").mockReturnValue();
  const fertig = vi.fn();
  render(Seitenwahl, { props: { buch: 7, stelle: STELLE, onfertig: fertig } });
  const taste = await screen.findByRole("button", { name: /^Deichbau/ });
  await fireEvent.click(taste);
  await waitFor(() => expect(schlecht).toHaveBeenCalledOnce());
  expect(fertig).not.toHaveBeenCalled();
  await waitFor(() => expect((taste as HTMLButtonElement).disabled).toBe(false));
});

it("hält die Auswahl, solange das Suchfeld im Menü den Fokus hat", async () => {
  document.body.innerHTML = '<div id="f">Text</div><div data-haelt-auswahl><input></div>';
  const tun = vi.fn();
  const ab = beobachteAuswahl(document.querySelector<HTMLElement>("#f")!, () => ({ cfi: "", ort: "" }), tun);
  document.querySelector("input")!.focus();
  dispatchEvent(new Event("pointerup"));
  await new Promise((r) => setTimeout(r, 20));
  expect(tun).not.toHaveBeenCalled();
  document.querySelector("input")!.blur();
  dispatchEvent(new Event("pointerup"));
  await waitFor(() => expect(tun).toHaveBeenCalledWith(null));
  ab();
});
