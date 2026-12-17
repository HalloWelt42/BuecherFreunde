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


def test_fussnoten_und_kein_name():
    """BF-146: Fußnotenzeichen aus PDF-Angaben fallen weg, Programme und Versionsangaben sind keine Autoren."""
    assert autor_glatt("Erika Muster1") == "Erika Muster"
    assert autor_glatt("Max Probe*2") == "Max Probe"
    assert autor_glatt("Lena Beispiel1 3") == "Lena Beispiel"
    assert autor_glatt("=1=Otto Probe1") == "Otto Probe"
    assert autor_glatt("Paul (001) Muster") == "Paul Muster"
    assert autor_glatt("Erika Muster\\") == "Erika Muster"
    assert autor_glatt("Scanner2") == ""
    assert autor_glatt("Werkzeug 19.01") == ""
    assert autor_glatt("Inc. jemand@example.org") == ""
    assert autor_glatt("Unbekannter Autor") == ""
    assert autor_glatt("abc") == ""
    assert autor_glatt("Erika Muster/ Max Probe") == "Erika Muster, Max Probe"
    assert autor_glatt("E. T. A. Probe") == "E. T. A. Probe"


def test_schreibweise_der_mehrheit_und_initiale():
    """BF-146: ein Name trägt die Schreibweise der meisten Bücher, eine Initiale den eindeutigen vollen Vornamen."""
    from backend.app.services.sammlungsfinder import normiert
    bekannte = {normiert("Jean-Paul Mustré"): 9, normiert("K. L. Probe"): 8, normiert("Erika Beispiel"): 12}
    schreibweisen = {normiert("Jean-Paul Mustré"): "Jean-Paul Mustré", normiert("K. L. Probe"): "K. L. Probe",
                     normiert("Erika Beispiel"): "Erika Beispiel"}
    assert glaetten("T", "Jean-Paul Mustre", "", bekannte, schreibweisen).autor == "Jean-Paul Mustré"
    assert glaetten("T", "K.L.Probe", "", bekannte, schreibweisen).autor == "K. L. Probe"
    assert glaetten("T", "E Beispiel", "", bekannte, schreibweisen).autor == "Erika Beispiel"
    assert glaetten("T", "F Beispiel", "", bekannte, schreibweisen).autor == "F Beispiel"
    zwei = {**bekannte, normiert("Emil Beispiel"): 3}
    assert glaetten("T", "E Beispiel", "", zwei, schreibweisen).autor == "E Beispiel"      # zwei passen: bleibt


def test_namensfolge_drei_woerter_und_gleichstand():
    """BF-146: "Muster Erika Maria" wird "Erika Maria Muster"; bei gleich vielen Büchern entscheidet, welches Wort sonst vorn steht."""
    from backend.app.angabenpflege.regeln import namensfolge
    from backend.app.services.sammlungsfinder import normiert
    bekannte = {normiert("Erika Maria Muster"): 4, normiert("Muster Erika Maria"): 1}
    assert namensfolge("Muster Erika Maria", bekannte) == "Erika Maria Muster"
    gleich = {normiert("Probe Lena"): 1, normiert("Lena Probe"): 1, normiert("Lena Beispiel"): 3, normiert("Lena Muster"): 2}
    assert namensfolge("Probe Lena", gleich) == "Lena Probe"
    assert namensfolge("Lena Probe", gleich) == "Lena Probe"
    assert autor_glatt("www.beispiel-seite.de") == "" and autor_glatt("Beispiel.com") == ""


def test_vertauscht_und_nachname_allein():
    """BF-146: Name vorn im Titel, Nachname allein, drei Wörter mit Nachname vorn; erfundene Autoren."""
    from backend.app.services.sammlungsfinder import normiert
    namen = ["Erika Maria Muster", "Paul Probe", "Jean le Mustré"]
    b = {normiert(x): 5 for x in namen}
    s = {normiert(x): x for x in namen}
    assert (lambda g: (g.titel, g.autor))(glaetten("Muster Erika Maria", "Der Weg", "", b, s)) == ("Der Weg", "Erika Maria Muster")
    assert (lambda g: (g.titel, g.autor))(glaetten("Probe, Paul - Reihe 3", "Der Fluss", "", b, s)) == ("Der Fluss", "Paul Probe")
    assert glaetten("Ein Titel", "Mustre", "", b, s).autor == "Jean le Mustré"
    assert glaetten("Ein Titel", "Unbekanntname", "", b, s).autor == "Unbekanntname"
    assert autor_glatt("Erika Muster and Paul Probe") == "Erika Muster, Paul Probe"
    assert autor_glatt("Muster_ Erika") == "Erika Muster"
    assert autor_glatt("Erika Muster (Beispiel GmbH)") == "Erika Muster"
    assert autor_glatt("admin") == "" and autor_glatt("jemand") == ""



def test_zugehoerigkeit_ueber_bandtitel():
    """BF-147: der Titel eines bekannten Bands und der Autor der Reihe reichen; erfundene Reihe."""
    from backend.app.angabenpflege.regeln import Sammlungsbild, bandtitel, zugehoerigkeit
    reihe = Sammlungsbild(id=7, name="Gartenreihe", autoren={"erika muster"},
                          baende={bandtitel("Grünes Tal : Roman"): "1", bandtitel("Blaues Meer"): "2"})
    zu = zugehoerigkeit("Grünes Tal", "Erika Muster", "grünes tal.epub", "", [reihe])
    assert (zu.sammlung, zu.band) == (7, "1")
    assert zugehoerigkeit("Blaues Meer - Roman", "Erika Muster", "", "", [reihe]).band == "2"
    assert zugehoerigkeit("Blaues Meer", "Paul Probe", "", "", [reihe]) is None, "anderer Autor"
    assert zugehoerigkeit("Rotes Haus", "Erika Muster", "", "", [reihe]) is None, "unbekannter Band"


def test_sammlungsname_mit_kategorie():
    """BF-147: "Kategorie | Reihe" im Namen einer Sammlung; erfundene Namen."""
    from backend.app.luecken.dienst import reihenname
    from backend.app.services.sammlungsname import kategorie, reihe
    assert (kategorie("Erna Beispiel | Gartenreihe"), reihe("Erna Beispiel | Gartenreihe")) == ("Erna Beispiel", "Gartenreihe")
    assert (kategorie("Sternenfahrer"), reihe("Sternenfahrer")) == ("", "Sternenfahrer")
    assert reihe("Garten-Reihe") == "Garten-Reihe"
    assert reihenname([], "Erna Beispiel | Gartenreihe") == "Gartenreihe"


def test_keine_zeitschrift_ueber_text_und_nummer():
    """BF-150: "die Woche" am Textanfang und eine Nummer vorn machen aus einem Roman kein Heft; erfundener Titel."""
    from backend.app.angabenpflege.regeln import Sammlungsbild, zugehoerigkeit
    blatt = Sammlungsbild(id=3, name="Die Woche", autoren=set(), art="zeitschrift")
    reihe = Sammlungsbild(id=4, name="Die Woche", autoren=set(), art="reihe")
    assert zugehoerigkeit("1 Der Zauberer", "", "1 der zauberer.pdf", "Die Woche verging ...", [blatt]) is None
    assert zugehoerigkeit("1 Der Zauberer", "", "1 der zauberer.pdf", "Die Woche verging ...", [reihe]).sammlung == 4


def test_neue_reihe_in_die_kategorie_ihres_autors():
    """BF-152: eine neue Sammlung eines Autors mit Kategorie kommt in sie; erfundene Namen."""
    from backend.app.services.sammlungsname import einreihen
    k = {"Erna Beispiel"}
    assert einreihen("Gartenreihe", "erna  beispiel", k) == "Erna Beispiel | Gartenreihe"
    assert einreihen("Gartenreihe", "Zora Probe", k) == "Gartenreihe"
    assert einreihen("Erna Beispiel | Meer", "Erna Beispiel", k) == "Erna Beispiel | Meer"
