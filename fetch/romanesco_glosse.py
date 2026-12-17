"""Footnote glosses of Romanesco poems on it.wikisource other than Belli's Sonetti (belli_sonetti.py): Luigi
Ferretti, Centoventi sonetti in dialetto romanesco (Firenze, Barbèra, 1879), Cesare Pascarella, La scoperta de
l'America (1894), Giggi Zanazzo, Li quattro mejo fichi der bigonzo (1881) and 'N' infornata ar Teatro Nazionale,
the songs and rhymes of Francesco Sabatini, Il volgo di Roma (1890), from the proofread "Pagina:" pages of
their Index files, and the single poems of the main namespace whose header gives "romanesco" as the original
language (Chiappini, Zanazzo and others; the "(Vigolo)" pages of Belli are left out, since belli-sonetti has the
same notes). The note under a word or phrase gives its Italian ("Ch'ariprovassi de venìtte<ref>Che riprovasse di
venirti.</ref>"); the Romanesco span is found as in belli_sonetti.py (imported: the end of the verse before the
marker most similar to the rendering, after a spelling normalisation, or the last word for a one-word note);
Chiappini writes the word in the note ("Vò' de riffa = immediatamente."), which then gives both sides. Notes
that explain rather than translate (etymologies, customs, places) are left out. lang cit, clean=0, group = page.

    python fetch/romanesco_glosse.py <data> [--download]
"""
import gzip, json, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from belli_sonetti import PUNCT, gloss, sim, span, strip

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://it.wikisource.org/w/api.php?"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
OUT = pathlib.Path(args[0] if args else pathlib.Path(__file__).resolve().parents[2] / "data") / "comuni" / \
    "romanesco-glosse"
RAW = OUT / "raw" / "pages.json.gz"
INDEX = ["Ferretti - Centoventi sonetti in dialetto romanesco.pdf", "La scoperta de l'America.djvu",
         "Li quattro mejo fichi der bigonzo.djvu", "Pascarella - Sonetti.djvu", "'N' infornata ar Teatro Nazionale.pdf",
         "Francesco Sabatini - Il volgo di Roma - 1890.pdf"]
SEARCH = "insource:/Lingua originale del testo *= *[Rr]omanesc/"


def api(**q):
    time.sleep(1.1)
    q.update(format="json", formatversion=2)
    return json.loads(urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA),
                                             timeout=120).read())


def download():
    pages = {}
    queries = [dict(generator="allpages", gapnamespace=108, gapprefix=i + "/", gaplimit=50) for i in INDEX]
    queries.append(dict(generator="search", gsrsearch=SEARCH, gsrnamespace=0, gsrlimit=50))
    for g in queries:
        q = dict(action="query", prop="revisions", rvprop="content", rvslots="main", **g)
        while True:
            d = api(**q)
            for p in d.get("query", {}).get("pages", []):
                if "revisions" in p and "(Vigolo)" not in p["title"]:
                    pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
            if "continue" not in d:
                break
            q.update(d["continue"])
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def rows():
    pages = json.loads(gzip.decompress(RAW.read_bytes()))
    for title in sorted(pages):
        group = title.replace("Pagina:", "")
        for poem in re.findall(r"(?s)<poem[^>]*>(.*?)</poem>", pages[title]):
            for line in poem.split("\n"):
                pos = 0
                for m in re.finditer(r"(?s)<ref>(.*?)</ref>", line):
                    seg, pos = strip(line[pos:m.start()]), m.end()
                    eq = re.match(r"\s*([^=<>{}]{2,40}?)\s*=\s*(.*)", m[1], re.S)
                    if eq:                         # Chiappini's "Vò' de riffa = immediatamente."
                        g = gloss(eq[2])
                        if g and not re.match(r"(?i)(da|dal|dalla|dai|così|cosi|come|per)\b", g[0]):
                            yield "cit", strip(eq[1]), "it", g[0], "", 0, group
                        continue
                    g = gloss(m[1])
                    if not g or not seg:
                        continue
                    g, n = g
                    if n > 4 and len(g.split()) == 1 and g[:1].isupper():
                        continue                   # a name and its explanation ("Pelosi, celebre maestro ...")
                    c = span(seg, g, n == 1)
                    last = seg.split()[-1].strip(PUNCT) if seg.split() else ""
                    if not c and len(g.split()) == 1 and len(last) > 1 and sim(last, g) >= 0.5:
                        c = last                   # "Èccheme<ref>Eccomi.</ref>": capitalised, so not taken above
                    if not c or c.lower() == g.lower():
                        continue
                    if c[:1].islower():
                        g = g[:1].lower() + g[1:]
                    yield "cit", c, "it", g, "", 0, group


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    print(write(OUT, rows()))
