"""BF-129: Ein Wiki zu einer Reihe als Quelle. Vorlagenfelder, Weiterleitung, Klartext, Autoren, Crawl-delay."""

from backend.app.quellen import reihenwiki

SEITE = """{{Heft Zyklus 3
|Nummer = 12
|Titel = Das Tor der&nbsp;''tausend'' Monde<ref>Erstausgabe</ref>
|Untertitel = Ein Bild {{Jahr|2010}} | mit Strich
|Autor = [[Erna Beispiel]] und [[Otto Muster|O. Muster]] ''(zusammen mit [[Ida Probe]])''
|Erscheinungsdatum = Freitag, {{EVJ|2010}}
}}

== Handlung ==
Viel Text, der nicht zählt.
"""


def test_felder_der_ersten_vorlage():
    f = reihenwiki.felder(reihenwiki._kopf(SEITE))
    assert f["nummer"] == "12"
    assert f["untertitel"].startswith("Ein Bild {{Jahr|2010}}")              # der Strich in der inneren Vorlage trennt nicht
    a = reihenwiki.angaben("Das Tor", reihenwiki._kopf(SEITE), "Titel", "autor")
    assert a is not None
    assert a.titel == "Das Tor der tausend Monde"
    assert a.autoren == ["Erna Beispiel", "O. Muster"]


def test_ohne_felder_nichts():
    assert reihenwiki.angaben("x", "{{Begriffsklärung}}", "Titel", "Autor") is None
    assert reihenwiki._kopf("Nur Text ohne Vorlage") == ""


def test_seitenname_und_adresse():
    assert reihenwiki.seitenname("Quelle:SF{band}", 7) == "Quelle:SF7"
    assert reihenwiki.seitenadresse("https://wiki.example/wiki/", "Das Tor der Monde") == "https://wiki.example/wiki/Das_Tor_der_Monde"


def test_crawl_delay_nur_fuer_alle():
    robots = "User-agent: Suchmaschine\nCrawl-delay: 30\n\nUser-agent: *\nDisallow: /intern/\nCrawl-delay: 5 # bitte\n"
    assert reihenwiki.crawl_delay(robots) == 5
    assert reihenwiki.crawl_delay("") == 0


def test_benannte_zeichen():
    assert reihenwiki.autoren("[[H.&nbsp;G. Probst]] & [[Erna Beispiel]]") == ["H. G. Probst", "Erna Beispiel"]
    assert reihenwiki.klartext("Der Versuchs&shy;garten") == "Der Versuchsgarten"


def test_ziel_einer_weiterleitung_ohne_benannte_zeichen():
    """BF-160: "M&nbsp;19" wörtlich gefragt gibt es nicht; ein Wiki wies das mit 403 ab, und der Abgleich stand still."""
    assert reihenwiki.zielseite("#REDIRECT [[Gruß aus Q&nbsp;7]]") == "Gruß aus Q 7"
    assert reihenwiki.zielseite("#WEITERLEITUNG [[Nacht &amp; Tag&#160;(Heft)#Handlung|Text]]") == "Nacht & Tag (Heft)"
    assert reihenwiki.zielseite("{{Heft|Titel = [[Q&nbsp;7]]}}") == ""
    assert reihenwiki.seitenadresse("https://wiki.example/wiki/", reihenwiki.zielseite("#REDIRECT [[Gruß aus Q&nbsp;7]]")) == "https://wiki.example/wiki/Gru%C3%9F_aus_Q_7"
