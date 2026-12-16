"""BF-130: Titel und Autor glätten, ohne Datenbank; nur erfundene Namen."""

from backend.app.angabenpflege.regeln import autor_glatt, glaetten, titel_ohne_zusatz, umlaute, woerter


def test_zusaetze_fallen_weg():
    assert titel_ohne_zusatz("Der weite Wald: Roman (German Edition)") == "Der weite Wald"
    assert titel_ohne_zusatz("Kalte Spur (Deutsche Ausgabe)") == "Kalte Spur"
    assert titel_ohne_zusatz("Roman") == "Roman"


def test_umlaute_nur_mit_beleg():
    text = woerter("Eine gefährliche Reise. Gefährliche Wege führen nach Israel, sagte Michael am Feuer.")
    assert umlaute("Gefaehrliche Wege", text) == "Gefährliche Wege"
    assert umlaute("Michael am Feuer in Israel", text) == "Michael am Feuer in Israel"
    assert umlaute("Gefaehrliche Wege", {}) == "Gefaehrliche Wege"


def test_autor():
    assert autor_glatt("Muster, Erika") == "Erika Muster"
    assert autor_glatt("authors_sort") == ""
    assert autor_glatt("Unbekannt") == ""
    assert autor_glatt("Muster, Erika; Probe, Hans") == "Erika Muster, Hans Probe"
    assert autor_glatt("Erika Muster, Hans Probe") == "Erika Muster, Hans Probe"


def test_vertauscht():
    g = glaetten("Probe, Hans de", "Silberfund", bekannte={"hans de probe": 3})
    assert (g.titel, g.autor) == ("Silberfund", "Hans de Probe")
    g = glaetten("Goldgrube", "Erika Muster", bekannte={"erika muster": 3})
    assert (g.titel, g.autor) == ("Goldgrube", "Erika Muster")


def test_bindestrich_im_wort():
    assert titel_ohne_zusatz("Funkenflug - Die Probe-Thriller") == "Funkenflug - Die Probe-Thriller"


WIKI = "Erfundener Artikel\n1\nErfundener Artikel\nText über etwas Erfundenes.\n" + "x " * 100 + \
       "\nQuelle(n) und Bearbeiter des/der Artikel(s)\nLizenz\nGNU Free Documentation License\n"


def test_wikiauszug():
    g = glaetten("(anonymous)", "(anonymous)", WIKI)
    assert g.wiki and g.titel == "Erfundener Artikel" and g.autor == ""
    assert glaetten("Eigener Titel", "", WIKI).titel == "Eigener Titel"
    assert not glaetten("Fachbuch", "Erika Muster", "Wie die Wikipedia schreibt, ...").wiki
    kopf = "Erfundene Person\n1\nErfundene Person\nText.\n" + "x " * 50 + "\nGNU Free Documentation License\n"
    assert glaetten("(anonymous)", "", kopf).titel == "Erfundene Person"
    quelle = "Kurs\nvon Erika Muster\n" + "x " * 50 + "\nSiehe de.wikibooks.org und die Wikipedia.\n"
    assert not glaetten("Kurs", "Erika Muster", quelle).wiki


def test_getauschter_autor_in_bekannter_folge():
    g = glaetten("Muster Erika", "Goldgrube", bekannte={"erika muster": 3})
    assert (g.titel, g.autor) == ("Goldgrube", "Erika Muster")


def test_namensfolge_nach_mehrheit():
    from backend.app.angabenpflege.regeln import namensfolge
    bek = {"erika muster": 9, "muster erika": 4}
    assert namensfolge("Muster Erika", bek) == "Erika Muster"
    assert namensfolge("Erika Muster", bek) == "Erika Muster"
    assert namensfolge("Muster Erika, Hans Probe", bek) == "Erika Muster, Hans Probe"
    assert glaetten("Goldgrube", "Muster Erika", bekannte=bek).autor == "Erika Muster"


def test_zugehoerigkeit():
    from backend.app.angabenpflege.regeln import Sammlungsbild, zugehoerigkeit
    bilder = [Sammlungsbild(id=7, name="Sternfahrer", autoren={"erika muster"})]
    z = zugehoerigkeit("0023 . Kalte Sonne", "ERIKA MUSTER", "x.epub", "Sternfahrer Nr. 23\nKalte Sonne", bilder)
    assert z and z.sammlung == 7 and z.band == "23"
    assert zugehoerigkeit("Kalte Sonne", "Hans Probe", "x.epub", "Sternfahrer Nr. 23", bilder) is None
    assert zugehoerigkeit("0023 Kalte Sonne", "Erika Muster", "x.epub", "Ein anderer Roman", bilder) is None
