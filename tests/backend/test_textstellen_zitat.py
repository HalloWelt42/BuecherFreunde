"""Eine Textstelle als Zitat (HELF-685): Ort, Weg, Wortlaut, Markdown."""

import pytest

from backend.app.textstellen import zitat


@pytest.mark.parametrize(("stelle", "prozent", "ort", "weg"), [
    ("page:9", None, "Seite 9", "/book/3/read?page=9"),
    ("page:9:bereich:0.1000,0.1000,0.5000,0.2000", None, "Seite 9", "/book/3/read?page=9"),
    ("percent:51.7", None, "52 %", "/book/3/read?percent=51.7"),
    ("epubcfi(/6/4!/4/2)", 12, "12 %", "/book/3/read?cfi=epubcfi%28%2F6%2F4%21%2F4%2F2%29"),
    ("epubcfi(/6/4!/4/2)", None, "", "/book/3/read?cfi=epubcfi%28%2F6%2F4%21%2F4%2F2%29"),
])
def test_ort_und_weg(stelle, prozent, ort, weg):
    assert (zitat.ort(stelle, prozent), zitat.weg(3, stelle)) == (ort, weg)


def test_umbrueche_des_satzes_verschwinden():
    assert zitat.fliessend("Der Gras-\nnarbe hilft\nRegen.\n\n Vor-\nund Nachteile, Nord-\nSee, a\u00adb") == "Der Grasnarbe hilft Regen.\n\nVor- und Nachteile, Nord- See, ab"


@pytest.mark.parametrize(("text", "zeile"), [
    ("a * b_c [x] <b> $5$ `d` \\", r"> a \* b\_c \[x\] \<b\> \$5\$ \`d\` \\"),
    ("# Kein Titel", r"> \# Kein Titel"), ("- keine Liste", r"> \- keine Liste"), ("12. Mai", r"> 12\. Mai"),
    ("[!note] Kasten", r"> \[!note\] Kasten"), ("Preis: 5 - 7 Euro, C#", "> Preis: 5 - 7 Euro, C#"),
])
def test_wortlaut_bleibt_wortlaut(text, zeile):
    assert zitat.markdown(text, "Buch", "", "https://b").split("\n")[0] == zeile


def test_zitat_mit_absaetzen_und_quelle():
    assert zitat.markdown("Eins.\n\nZwei.", "Titel [A]", "Seite 1", "https://b/x") == "> Eins.\n>\n> Zwei.\n>\n> [Titel \\[A\\], Seite 1](https://b/x)"
    assert zitat.angehaengt("", "> x") == "> x\n" and zitat.angehaengt("a\n\n\n", "> x") == "a\n\n> x\n"
