"""Der Name einer Sammlung kann ihre Kategorie tragen: "Nina Beispiel | Insel-Saga" gehört zur Kategorie "Nina Beispiel", die
Reihe heißt "Insel-Saga" (BF-147). Die Bibliothek stellt in der Ordnung "Sammlung" die Sammlungen einer Kategorie
nebeneinander; Quellen und Erkennen fragen nach der Reihe allein."""

from __future__ import annotations

KATEGORIE_TRENNER = " | "                    # kommt in echten Namen nicht vor, anders als " - " (BF-149)


def kategorie(name: str) -> str:
    """Der Teil vor dem Trenner, ohne Trenner leer."""
    vorn, trenner, _ = name.partition(KATEGORIE_TRENNER)
    return vorn.strip() if trenner else ""


def reihe(name: str) -> str:
    """Der Name ohne die Kategorie."""
    _, trenner, hinten = name.partition(KATEGORIE_TRENNER)
    return hinten.strip() if trenner and hinten.strip() else name


def einreihen(name: str, autor: str, kategorien: set[str]) -> str:
    """Eine neue Sammlung eines Autors, der schon eine Kategorie hat, kommt in sie: "Insel-Saga" von Nina Beispiel wird
    "Nina Beispiel | Insel-Saga" (BF-152). Ein Name mit eigener Kategorie bleibt, wie er ist."""
    gleich = {k.casefold(): k for k in kategorien}
    k = gleich.get(" ".join(autor.split()).casefold())
    return f"{k}{KATEGORIE_TRENNER}{name}" if k and not kategorie(name) else name
