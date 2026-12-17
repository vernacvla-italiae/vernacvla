"""Fedele Romani, Abruzzesismi, 3rd ed. (Firenze, Bemporad, 1907): the words and locutions that Abruzzese
speakers carry into Italian, each with its dialect form in parentheses and the right Italian word ("Accoglier
l'acqua (accòjje l'äcque) = Attinger l'acqua"), from the transcription on it.wikisource. Public domain (Romani,
1855-1910); transcription CC BY-SA.

    python fetch/romani_abruzzesismi.py [<data>] [--download]

Only the dialect form and the Italian after "=" are paired (the Italianized form and the example sentences,
which are regional Italian, are not used); of numbered meanings ("1. Casa da contadini; 2. Podere") the first
is kept. Dialect of the province of Teramo (Romani was from Colledara), in the author's spelling with ä, ë for
the reduced vowels. clean=0, group = chapter. --download fetches the rendered chapters into raw/.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://it.wikisource.org/w/api.php?"
BOOK = "Abruzzesismi (1907)"
CHAPTERS = ["III. - Errori di parole/1. Parole che non esistono nella lingua",
            "III. - Errori di parole/2. Parole che esistono nella lingua, ma con altro significato",
            "III. - Errori di parole/3. Parole fuori d'uso",
            "IV. - Frasi, locuzioni e modi dialettali",
            "V. - Errori di grammatica"]
ENTRY = re.compile(r"^(?:[a-z]\)\.?\s*)?([^=()«»]+?)\s*\(([^()]+)\)\s*=\s*(.+)$")


def download(raw):
    pages = {}
    for c in CHAPTERS:
        time.sleep(1)
        q = dict(action="parse", page=f"{BOOK}/{c}", prop="text", format="json")
        d = json.loads(urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA),
                                              timeout=120).read())
        pages[c] = d["parse"]["text"]["*"]
    raw.mkdir(parents=True, exist_ok=True)
    (raw / "chapters.json.gz").write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def lines(h):
    h = re.sub(r"(?s)<style.*?</style>|<sup[^>]*>.*?</sup>|<span[^>]*class=\"[^\"]*numeropagina.*?</span>", "", h)
    h = re.sub(r"<br ?/?>|</p>|</div>|</dd>|</li>", "\n", h)
    return [" ".join(html.unescape(re.sub(r"<[^>]+>", "", l)).split()) for l in h.split("\n")]


def pairs(h):
    for l in lines(h):
        l = re.sub(r"\[p\. \d+ modifica\]\s*|\[\d+\]", "", l).strip()
        m = ENTRY.match(l)
        if not m:
            continue
        d, it = m[2].strip(" ,;"), m[3]
        it = re.sub(r"^1\.\s*", "", it)
        it = re.split(r";\s*2\.|\s2\.\s|;", it)[0].strip(" .,")
        if d and it and len(it.split()) <= 8 and not re.search(r"\d|\bV\.|cfr", d + it):
            yield d, it


if __name__ == "__main__":
    out = data_dir() / "abruzzese" / "romani-abruzzesismi"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    pages = json.loads(gzip.decompress((raw / "chapters.json.gz").read_bytes()))
    rows = []
    for c in CHAPTERS:
        rows += [("abr", d, "it", it, "", 0, c.split("/")[-1].split(" - ")[-1]) for d, it in pairs(pages[c])]
    write(out, rows)
