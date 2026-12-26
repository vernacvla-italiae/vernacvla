"""Il Vento di Tramontana e il Sole in the dialects of Liguria, Lombardy and Piedmont, from the collection of Daniele
Vitali, Luciano Canepari and their co-authors on the site Al dialàtt bulgnaiṡ (www.bulgnais.com/ventoesole.html),
one version per place, each aligned by sentences with the Italian text the speakers translated -> comuni/vento-sole-nw.

    python fetch/vento_sole_nw.py [<data>] [--download]

As vento_sole.py, whose reader, PDF extraction and filters this converter uses with the versions of the north-west,
which vento_sole.py does not take. The language is set by place (PLACE below), not by region, because the
administrative regions cut across the dialect areas: the Novarese is lmo, the Novese, Ovadese and upper Scrivia
valley of the province of Alessandria and the Upper Tanaro (Garessio, Viozene, from the survey of Rebaudo) are lij,
Giaglione (Susa valley) and Villaretto (Usseglio, Lanzo valleys) are frp, Bergamo, Brescia and Crema lmo_east. Left
out as transitional or of another group: the province of Mantua, Casalmaggiore and the Oltrepò Pavese (Emilian),
the lower Lodigiano on the Po, Tortona, Volpedo and Garbagna, Basaluzzo, Pozzolo Formigaro and Fresonara, the
Lunigiana of the province of La Spezia (Sarzana, Castelnuovo Magra, Molicciara, Ortonovo), Soncino, Agnadello and
Castelleone (between Cremona, Crema and Brescia), and the Bergamasque of Brazilian emigrants. The PDF texts are
kept gzipped in raw/texts.json.gz; --download is resumable and makes one request a second.

The north-western PDFs are written in the phonetic spelling of the site with a private font: the letters that mean
the same in every PDF are restored (normalize), the notes are cut, the Italian is taken with its two closing
questions (which these speakers translate), and the beads are filtered as in vento_sole.py. Torino and Villanova
Canavese, whose PDFs hold a second version in another spelling without a note to cut it at, fail the length check
and are left out. A sample of 40 pairs read by eye was right. clean=0, group = place.
"""
import gzip, html, json, pathlib, re, sys, urllib.error
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
import vento_sole as V

D = V.DATA / "comuni" / "vento-sole-nw"
RAW = D / "raw"
LIJ = ("Genova Genova-Durante SestriLevante Ventimiglia LaSpezia LaSpezia-Fregoso BorghettodiVara Brugnato Follo "
       "Serra-Lerici Lerici Madrignano Pignone SanTerenzo VareseLigure Savona Giusvalla Pigna Badalucco Ceriana "
       "Civezza "
       "NoviLigure ArquataScrivia CabellaLigure MongiardinoLigure Ovada Garessio Viozene")
LMO = ("Como Barzano Milano Milano-GPrato Binasco CerroMaggiore Melegnano BustoArsizio Lodi Lodi-SanBernardo Pavia "
       "Vigevano Tromello Villanterio MezzanaRabattone Sannazzaro-de-Burgondi Cremona Pizzighettone Soresina Vescovato "
       "Novara Borgolavezzaro Borgomanero Cameri Galliate Trecate")
LMO_EAST = "Bergamo Brescia Brescia-Bertuzzi Concesio-padre Concesio-figlio Gargnano Crema"
PMS = ("Alessandria Alessandria-Garuzzo BoscoMarengo CasaleMonferrato Castelceriolo Rivarone Solero Valenza Torino "
       "Lombardore VillanovaCanavese VillanovaCanavese-koin%E8")
FRP = "Giaglione Villaretto"
PLACE = {p: lang for lang, ps in (("lij", LIJ), ("lmo", LMO), ("lmo_east", LMO_EAST), ("pms", PMS), ("frp", FRP))
         for p in ps.split()}


def versions(page):
    """[(place, lang)] of the main page that PLACE names, in its order."""
    places = re.findall(r'<a[^>]*href="ventoesole/VS-([^"]+)\.html?"', page)
    return [(p, PLACE[p]) for p in dict.fromkeys(places) if p in PLACE]


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    main = RAW / "ventoesole.html.gz"
    if not main.exists():
        main.write_bytes(gzip.compress(V.get(V.SITE + "ventoesole.html")))
    page = gzip.decompress(main.read_bytes()).decode("cp1252", "replace")
    store = RAW / "texts.json.gz"
    texts = json.loads(gzip.decompress(store.read_bytes())) if store.exists() else {}
    for k, (place, _) in enumerate(versions(page)):
        if place in texts:
            continue
        name = place.replace("%E8", "è")
        try:
            texts[place] = V.pdf_text(V.get(f"{V.SITE}ventoesole/VS-{name}.pdf"))
        except urllib.error.HTTPError:             # the PDF has another name: read it from the version's page
            try:
                p = V.get(f"{V.SITE}ventoesole/VS-{name}.html").decode("cp1252", "replace")
                src = re.search(r'(?i)<iframe[^>]*src="([^"]+\.pdf)"', p) or re.search(r'(?i)href="([^"]+\.pdf)"', p)
                texts[place] = V.pdf_text(V.get(f"{V.SITE}ventoesole/{src[1]}")) if src else ""
            except urllib.error.HTTPError:
                texts[place] = ""
        if k % 10 == 0:
            store.write_bytes(gzip.compress(json.dumps(texts, ensure_ascii=False).encode("utf-8")))
            print(k, place, len(texts[place]), flush=True)
    store.write_bytes(gzip.compress(json.dumps(texts, ensure_ascii=False).encode("utf-8")))


def italian(page):
    """The Italian text the speakers translated, with the two questions that close it (vento_sole.italian stops
    before them, but the north-western versions translate them, and without them the beads shift)."""
    s = html.unescape(re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "", page))
    s = " ".join(re.sub(r"<[^>]+>", " ", s).split())
    return re.search(r"Il Vento di Tramontana e il Sole (Un giorno il Vento.*?più forte di lei\. .*?\?.*?\?)", s)[1]


def normalize(t, lang):
    """The letters that the site's font draws with other code points, where they mean the same in every PDF:
    ™ open e (V™ntu = Vèntu), @ velar n (Tramunta@a = Tramuntan-a), § voiced s or ʒ (Bi§a = Bisa), ")" inside a
    word ü (duv)u = duvüu), a capital E inside a sentence the schwa ë (dE, mEntél, ant El cél), "!ô!" the tie
    between two words; ø is the open o of the Ligurian versions (førte) and the ö of the Lombard ones; a sound
    in brackets ("fòr(t)", "a(l)") is kept. Signs whose meaning changes from PDF to PDF (≈, ®, µ, £, <) are left,
    and the sentences with them are dropped."""
    t = re.split(r"\n\s*Note?\b", t)[0]                  # the notes, and the versions in other spellings after them
    t = t.replace("!ô!", " ").replace("™", "è").replace("@", "n-").replace("§", "s")
    t = re.sub(r"!(?=\S)", " ", t)
    t = re.sub(r"(?<=[^\W\d_])\)(?=[^\W\d_])", "ü", t)
    t = re.sub(r"(?<=[a-zà-ÿ])E|(?<=[a-zà-ÿ][ '])E(?=[a-zà-ÿ])|(?<=[a-zà-ÿ][ '])E(?= )", "ë", t)
    t = re.sub(r"\((\w{1,3})\)", r"\1", t)
    if lang == "lmo_east":
        t = t.replace("ç", "a")                          # the reduced final a of the Brescian versions (Tramontanç)
    return t.replace("ø", "ò" if lang == "lij" else "ö")


def rows():
    page = gzip.decompress((RAW / "ventoesole.html.gz").read_bytes()).decode("cp1252", "replace")
    it = V.sentences(italian(page))
    texts = json.loads(gzip.decompress((RAW / "texts.json.gz").read_bytes()))
    for place, lang in versions(page):
        t = V.body(normalize(texts.get(place, ""), lang), place)
        ds = V.sentences(t)
        if len(ds) < 4 or not 0.6 <= len(t) / len(" ".join(it)) <= 1.6:
            continue
        for a, b, cost in V.gale_church(ds, it):
            d, i = " ".join(a), " ".join(b)
            if a and b and cost <= 6.0 and not V.ODD.search(d) and not re.search(r"[()]", d) and \
                    V.cognates(d, i) >= 0.2:
                yield lang, d, "it", i, "", 0, place.replace("%E8", "è")


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    print(write(D, rows()))
