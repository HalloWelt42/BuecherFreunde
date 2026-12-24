"""Ob Klartext mitarbeitet: Es fragt alle paar Sekunden nach den Blättern (api/schreiben.py). Der letzte angenommene Aufruf ist
damit der Beweis, dass Adresse, Schlüssel und Erlaubnis auf dem Weg hierher stimmen; eine eigene Anfrage an Klartext sähe nur
dessen Anmeldung. Gemerkt wird nur im Speicher, nach einem Neustart meldet es sich von selbst wieder."""

from __future__ import annotations

import time

from backend.app.core.config import settings

_zuletzt: float | None = None


def gemeldet() -> None:
    global _zuletzt
    _zuletzt = time.monotonic()


def stand() -> tuple[str, str]:
    """Lampe und Text für die Verbindungen."""
    if _zuletzt is None:
        return "warn", "hat sich seit dem Start noch nicht gemeldet"
    still = time.monotonic() - _zuletzt
    if still <= settings.klartext_still_bis_s:
        return "gut", "füllt Buchseiten mit dem Stift aus"
    minuten = max(1, round(still / 60))
    return "schlecht", f"meldet sich seit {minuten} {'Minute' if minuten == 1 else 'Minuten'} nicht"
