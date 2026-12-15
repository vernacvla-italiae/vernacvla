"""Bergamasque proverbs of Antonio Tiraboschi, Raccolta di proverbi bergamaschi (Bergamo, 1875), from the proofread
transcription of it.wikisource (pages of "Indice:Raccolta di proverbi bergamaschi.djvu"), where each proverb is
"'''Bergamasque''' — ''literal Italian'' — comment". Kept: the italic rendering right after the proverb; left out are
the proverbs answered only by a Tuscan proverb of the same sense ("(Tosc.)"), by a reference ("V. Amore") or by a
comment, and the proverbs of other valleys quoted inside the comments. lmo_east, clean=0, group = section.

    python fetch/tiraboschi_proverbi.py <data> [--download]
"""
import gzip, html, json, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
OUT = data_dir() / "lombardo" / "tiraboschi-proverbi"
RAW = OUT / "raw" / "pages.json.gz"
PREFIX = "Raccolta di proverbi bergamaschi.djvu/"


def download():
    pages, cont = {}, {}
    while True:
        q = dict(action="query", generator="allpages", gapnamespace=108, gapprefix=PREFIX, gaplimit=50,
                 prop="revisions", rvprop="content", rvslots="main", format="json", formatversion=2, **cont)
        time.sleep(1.1)
        d = json.loads(urllib.request.urlopen(urllib.request.Request(
            "https://it.wikisource.org/w/api.php?" + urllib.parse.urlencode(q), headers=UA), timeout=120).read())
        for p in d["query"]["pages"]:
            if "revisions" in p:
                pages[int(p["title"].rsplit("/", 1)[1])] = p["revisions"][0]["slots"]["main"]["content"]
        if "continue" not in d:
            break
        cont = d["continue"]
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def plain(s):
    s = re.sub(r"(?s)<ref.*?</ref>|<[^>]+>", "", s)
    s = re.sub(r"\{\{(?:Sc|Pt|w|AutoreCitato|TestoAssente)\|(?:[^{}|]*\|)?([^{}|]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    return " ".join(html.unescape(s).replace("’", "'").split())


LATIN = re.compile(r"\b(est|et|non|in|ad|cum|qui|quod|sunt|pueri|senes|invocat|abissum|nihil|homo|ubi|tibi|nisi)\b")

if "--download" in sys.argv:
    download()

pages = {int(k): v for k, v in json.loads(gzip.decompress(RAW.read_bytes())).items()}
text = ""
for n in sorted(pages):
    body = re.sub(r"(?s)<noinclude>.*?</noinclude>", "", pages[n])
    text += "\n" + body
section, rows = "", []
for par in re.split(r"\{\{Indentatura[^}]*\}\}|\n\s*\n|<div[^>]*>", text):
    head = re.search(r"\{\{Centrato\|((?:[^{}]|\{\{[^{}]*\}\})+)\}\}", par)
    if head and plain(head[1].replace("'''", "")).isupper():
        section = plain(head[1].replace("'''", "")).strip(" .").capitalize()
        continue
    m = re.match(r"\s*'''((?:(?!''').)+)'''\s*[—-]\s*''((?:(?!'').)+)''(.*)", par, re.S)
    if not m:
        continue
    dia, it, rest = plain(m[1]), plain(m[2]), plain(m[3])
    if re.match(r"\s*\(Tosc", rest) or re.fullmatch(r"V\.?", it) or "'''" in m[2]:
        continue
    dia = dia.strip(" ,;:—-")
    tail = re.search(r"\.\s+([A-Z][^.]*)\.?$", it)      # a Latin proverb after the rendering
    if tail and LATIN.search(tail[1]):
        it = it[:tail.start()]
    it = it.strip(" ,;:—-")
    words = re.findall(r"\w+", it.lower())
    if sum(bool(re.search(r"(um|us|ae|ibus|orum|unt)$", w)) for w in words) * 2 >= len(words):
        continue                                       # a Latin proverb in place of the rendering
    if not dia or not it or len(it.split()) < 2:
        continue
    rows.append(("lmo_east", dia, "it", it, "", 0, section))
write(OUT, rows)
