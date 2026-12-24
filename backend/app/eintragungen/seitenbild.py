"""Eine Buchseite als Bild, in wenigen festen Breiten: So liegt sie in Klartext unter der Tinte, auch ohne Netz gemerkt."""

from __future__ import annotations

import io
from pathlib import Path

import fitz
from PIL import Image

BREITEN = (800, 1600, 3200)
GUETE = 88


def breite_waehlen(wunsch: int) -> int:
    """Die kleinste feste Breite, die reicht."""
    return next((b for b in BREITEN if b >= wunsch), BREITEN[-1])


def bild(pfad: Path, seite: int, breite: int) -> bytes:
    """Die Dateiseite (ab 1) als WebP; IndexError, wenn es sie nicht gibt."""
    with fitz.open(str(pfad)) as doc:
        if not 1 <= seite <= doc.page_count:
            raise IndexError(seite)
        s = doc[seite - 1]
        m = breite / s.rect.width
        p = s.get_pixmap(matrix=fitz.Matrix(m, m), alpha=False)
        aus = io.BytesIO()
        Image.frombytes("RGB", (p.width, p.height), p.samples).save(aus, "WEBP", quality=GUETE, method=2)
    return aus.getvalue()
