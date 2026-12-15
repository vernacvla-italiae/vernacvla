"""Five poems of Cesare Pavese translated into Piedmontese on pms.wikisource, aligned by line with Pavese's Italian
on it.wikisource (Poesie edite e inedite, ed. Calvino) and cut into chunks of at most 4 lines ending at a stanza or
sentence end, as in poesie_pms_wikisource.py; a poem whose line counts differ is aligned by stanza if the stanza
counts agree. Run with --download first."""
import gzip, html, json, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from poesie_pms_wikisource import poem_stanzas, poem_pairs

DATA = pathlib.Path(__file__).resolve().parents[2] / "data"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
POEMS = {"A vnirà la mòrt e a l’avrà ij tò euj": "Verrà la morte e avrà i tuoi occhi", "Agonìa": "Agonia",
         "Antenà": "Antenati", "Dëlcò ti it ses colin-a": "Anche tu sei collina", "Mit": "Mito"}


def parse(wiki, page, prop):
    time.sleep(1.1)
    q = dict(action="parse", page=page, prop=prop, format="json", formatversion=2)
    url = f"https://{wiki}.wikisource.org/w/api.php?" + urllib.parse.urlencode(q)
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read())["parse"][prop]


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    out = {}
    for pms, it in POEMS.items():
        out[pms] = {"pms": parse("pms", f"Cesare Pavese/{pms}", "wikitext"), "it": parse("it", it, "text")}
    (raw / "pages.json.gz").write_bytes(gzip.compress(json.dumps(out, ensure_ascii=False).encode("utf-8")))


def it_stanzas(h):
    """Stanzas of the div.poem blocks of the rendered Italian page."""
    blocks = re.findall(r'<div class="poem">(.*?)</div>', h, flags=re.S)
    s = "\n".join(blocks)
    s = re.sub(r'<span class="numeroriga".*?</span>|<sup.*?</sup>', "", s, flags=re.S)
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"</p>\s*<p>", "\n\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")
    return poem_stanzas(s)


def main():
    d = DATA / "piemontese/pavese"
    raw = d / "raw"
    if "--download" in sys.argv:
        download(raw)
        return
    pages = json.loads(gzip.decompress((raw / "pages.json.gz").read_bytes()))
    rows = []
    for title, p in pages.items():
        dia = poem_stanzas(re.search(r"<poem>(.*?)</poem>", p["pms"], flags=re.S)[1])
        dia = [s for s in ([l for l in st if "Pavese" not in l] for st in dia) if s]  # the translator's credit line
        ita = it_stanzas(p["it"])
        got = poem_pairs(dia, ita)
        print(title, sum(map(len, dia)), sum(map(len, ita)), "lines,", len(got), "pairs", file=sys.stderr)
        rows += [("pms", a, "it", b, "", 0, POEMS[title]) for a, b in got]
    write(d, rows)


if __name__ == "__main__":
    main()
