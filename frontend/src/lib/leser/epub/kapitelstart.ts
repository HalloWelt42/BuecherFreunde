// Manche Browser melden einen blockierten Kapitelrahmen nur in der Konsole.
// In diesem Fall bleibt der Start der Lesebibliothek unbegrenzt offen.
export class KapitelstartFehler extends Error {}

export async function warteAufKapitel(start: Promise<void>, signal: AbortSignal): Promise<void> {
  signal.throwIfAborted();
  let uhr: ReturnType<typeof setTimeout>;
  let abbrechen: () => void;
  const grenze = new Promise<never>((_, verwerfe) => {
    uhr = setTimeout(() => verwerfe(new KapitelstartFehler("Das EPUB-Kapitel konnte nicht angezeigt werden.")), 30000);
    abbrechen = () => verwerfe(signal.reason);
    signal.addEventListener("abort", abbrechen, { once: true });
  });
  try {
    await Promise.race([start, grenze]);
  } finally {
    clearTimeout(uhr!);
    signal.removeEventListener("abort", abbrechen!);
  }
}
