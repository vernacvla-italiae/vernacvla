"""Il Vento di Tramontana e il Sole: the Aesop fable that Daniele Vitali, Luciano Canepari and their co-authors had
translated and read by native speakers for the site Al dialàtt bulgnaiṡ (www.bulgnais.com/ventoesole.html), one
version per place, each aligned by sentences with the Italian text the speakers translated -> comuni/vento-sole.

    python fetch/vento_sole.py [<data>] [--download]

The main page lists the versions by region and province, each linking to a page (ventoesole/VS-<place>.html)
that shows the written version as a PDF (VS-<place>.pdf) beside the recording. Only the versions of Emilia-Romagna
and San Marino (eml) and of Tuscany, Umbria, Marche and Lazio (cit) are taken, with these exceptions: the Tuscan
Romagna (Firenzuola, Marradi, Palazzuolo sul Senio) and the Gallo-Picene coast of the Marche (Pesaro, Fano,
Marotta, Senigallia) are eml, as in the other sources of data/; the Lunigiana, the Garfagnana, the Pistoia Apennine
(Pavana, Frassignoni, Campaldaio), the upper Marecchia and Metauro valleys and Pontinia (Venetian settlers) and
Lenola (southern type) are left out, since their dialects are transitional or of another group. The texts of the
PDFs are kept gzipped in raw/texts.json.gz; --download is resumable (versions already there are not fetched again)
and makes one request a second.

Each version is cut into sentences and aligned with the sentences of the Italian by the length-based aligner of
_align.py (one-to-one, one-to-two and two-to-one beads), dropping beads of high cost. The PDFs of some versions draw
special letters with a private font that pdftotext reads as ASCII signs ("via<adåur" for "viażadåur"); sentences
with such signs (or with a "q" not before "u", which such fonts use for a nasal vowel) are left out, and so are
beads whose words share less than a fifth of their consonant skeletons with the Italian (baleani_miracoli.cognates):
the speakers often add a closing question or a note, which shifts the last beads. The fable is short (seven sentences), so each version gives few pairs; the
translations follow the Italian closely, but they are free in places: clean=0, group = place.
"""
import gzip, html, json, re, subprocess, sys, tempfile, time, pathlib, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _align import gale_church, sentences
from baleani_miracoli import cognates

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SITE = "https://www.bulgnais.com/"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "comuni" / "vento-sole"
RAW = D / "raw"
REGION = {"EMILIA-ROMAGNA": "eml", "TOSCANA": "cit", "UMBRIA": "cit", "MARCHE": "cit", "LAZIO": "cit"}
EML = {"Firenzuola", "Marradi", "PalazzuoloSenio", "Pesaro-Vincenzi", "Pesaro-Mercantini", "Pesaro-Melchiorri", "Fano",
       "Marotta", "Senigallia-Barucca", "Senigallia-Giraldi", "SanMarino", "Serravalle"}
SKIP = {  # Lunigiana and Apuan Alps, Garfagnana, Pistoia Apennine, upper Marecchia and Metauro, Pontinia, Lenola
    "Albiano", "Albiano-Ottolini", "Antona", "Antona-Mariotti", "Aulla", "Bagnone", "Barbarasco", "Bratto", "Carrara",
    "Cervara", "Comano", "Fivizzano", "Fosdinovo", "Giovagallo", "Groppoli", "LiccianaNardi", "Massa", "Montignoso",
    "Pontremoli", "Pontremoli-Pinotti", "Sassalbo", "Succisa", "Zeri-Patigno", "Zeri-Rossano", "Virgoletta",
    "Brica", "Camporgiano", "CastelnuovoGarfagnana", "Colognora", "Cune", "Gorfigliano", "SantAnastasio",
    "Sermezzana", "Sillano", "VagliSopra", "Pavana", "Pavana-Petrucciani", "Pavana-Guccini", "Frassignoni",
    "Campaldaio-EnzoRamazzotti", "Campaldaio-RenzaRamazzotti", "BadiaTedalda", "Sestino", "SantaSofiaMarecchia",
    "Urbino", "Pergola", "BelforteIsauro", "SanGiorgiodiPesaro", "SanLorenzoinCampo", "Pontinia", "Lenola"}
ODD = re.compile(r"[<>§#@{}|~^\\_=\[\]$™≈£¢¤¥¨©®¯°±µ¶·¸º¹½¾¿ıõãœ\d]|q(?!u)|\w[!\"]\w|[a-zà-ÿ][A-Z]\b")


def get(url):
    """The page or PDF; a name with accents ("Forlì") is tried in UTF-8 and then in the cp1252 of the site."""
    for enc in ("utf-8", "cp1252"):
        time.sleep(1.05)
        try:
            u = urllib.parse.quote(url, safe=":/%", encoding=enc)
            return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
        except urllib.error.HTTPError:
            if url.isascii() or enc == "cp1252":
                raise


def versions(page):
    """[(place, lang)] of the main page, in its order."""
    reg, out = None, []
    for m in re.finditer(r'(?s)<a[^>]*href="ventoesole/VS-([^"]+)\.html?"|REGIONE\s+([A-Z][A-Z\'\s-]+?)\s*<|(San Marino)',
                         page):
        if m[2]:
            reg = " ".join(m[2].split())
        elif m[3] and reg in REGION:
            reg = "SAN MARINO"
        elif m[1]:
            place = m[1]
            if place in SKIP:
                continue
            if place in EML:
                out.append((place, "eml"))
            elif reg in REGION:
                out.append((place, REGION[reg]))
    return list(dict.fromkeys(out))


def italian(page):
    """The Italian text the speakers translated: the paragraphs from the title to the question that closes it."""
    s = html.unescape(re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "", page))
    s = " ".join(re.sub(r"<[^>]+>", " ", s).split())
    m = re.search(r"Il Vento di Tramontana e il Sole (Un giorno il Vento.*?più forte di lei\.)", s)
    return m[1]


def pdf_text(b):
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(b)
        f.flush()
        return subprocess.run(["pdftotext", f.name, "-"], capture_output=True).stdout.decode("utf-8", "replace")


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    main = RAW / "ventoesole.html.gz"
    if not main.exists():
        main.write_bytes(gzip.compress(get(SITE + "ventoesole.html")))
    page = gzip.decompress(main.read_bytes()).decode("cp1252", "replace")
    store = RAW / "texts.json.gz"
    texts = json.loads(gzip.decompress(store.read_bytes())) if store.exists() else {}
    for k, (place, _) in enumerate(versions(page)):
        if place in texts:
            continue
        try:
            texts[place] = pdf_text(get(f"{SITE}ventoesole/VS-{place}.pdf"))
        except urllib.error.HTTPError:             # the PDF has another name: read it from the version's page
            try:
                p = get(f"{SITE}ventoesole/VS-{place}.html").decode("cp1252", "replace")
                src = re.search(r'(?i)<iframe[^>]*src="([^"]+\.pdf)"', p)
                texts[place] = pdf_text(get(f"{SITE}ventoesole/{src[1]}")) if src else ""
            except urllib.error.HTTPError:
                texts[place] = ""
        if k % 20 == 0:
            store.write_bytes(gzip.compress(json.dumps(texts, ensure_ascii=False).encode("utf-8")))
            print(k, place, flush=True)
    store.write_bytes(gzip.compress(json.dumps(texts, ensure_ascii=False).encode("utf-8")))


def body(text, place):
    """The fable without the heading lines (place name, title of the fable)."""
    lines = [" ".join(l.split()) for l in text.replace("\f", "\n").split("\n")]
    lines = [l for l in lines if l]
    while lines and not re.search(r"[.!?;,]", lines[0]) and len(lines[0]) < 60:
        lines = lines[1:]
    t = " ".join(lines)
    t = re.split(r"\b(?:Nota|Note)\s*\d*\s*[-–:]", t)[0]       # the notes of the transcriber
    t = re.sub(r"(?<=[^\W\d])\d\b", "", t)                   # their call numbers ("Tramontana1")
    return re.sub(r"(\w)- (\w)", r"\1\2", t)


def rows():
    page = gzip.decompress((RAW / "ventoesole.html.gz").read_bytes()).decode("cp1252", "replace")
    it = sentences(italian(page))
    texts = json.loads(gzip.decompress((RAW / "texts.json.gz").read_bytes()))
    for place, lang in versions(page):
        t = body(texts.get(place, ""), place)
        ds = sentences(t)
        if len(ds) < 4 or not 0.6 <= len(t) / len(" ".join(it)) <= 1.6:
            continue
        for a, b, cost in gale_church(ds, it):
            d, i = " ".join(a), " ".join(b)
            if a and b and cost <= 6.0 and not ODD.search(d) and cognates(d, i) >= 0.2:
                yield lang, d, "it", i, "", 0, place


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    print(write(D, rows()))
