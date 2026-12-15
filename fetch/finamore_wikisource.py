"""G. Finamore, Vocabolario dell'uso abruzzese (2nd ed., Città di Castello, Lapi, 1893), the part proofread on
it.wikisource (Indice:Vocabolario dell'uso abruzzese.djvu, pages 11-72 at level 3 in December 2026): the
grammar ("Appunti di Morfologia"), the word lists of the "Elementi per lo studio della fonetica delle parlate"
and the first pages (A-C) of the Italian-dialect part. Public domain (Finamore, 1836-1923); transcription
CC BY-SA 4.0. The rest of the book is still unproofread there; data/abruzzese/finamore is the OCR of the
whole book, so the two overlap and are to be deduplicated.

    python fetch/finamore_wikisource.py <data> [--download]

The transcription keeps the typography of the book, dialect in italics and Italian in roman or bold:
  * grammar (pages 26-39): ''dialect'', Italian rendering (up to ; or .), as in "''Pijje la mójje'', Prende
    moglie" (the first of comma-separated renderings that start with a capital letter);
  * phonetics (pages 40-58): '''Italian''' — ''Lanciano form'' — G. ''form of Gessopalena'' ...: the first
    form, which is the Lanciano one when unlabelled or labelled L.;
  * Italian-dialect part (pages 59-72): '''Italian''', ''dialect'' and the phrases "“— a opra„, ''Jì' a
    jjurante''", with the dash replaced by the headword.
The accents the book puts on the Italian to mark open and close vowels (Argènto) are removed except on
the last letter. clean=0, group = page of the djvu. --download fetches the wikitext of the pages into raw/pages.json.gz.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://it.wikisource.org/w/api.php?"
INDEX = "Vocabolario dell'uso abruzzese.djvu"


def get(params):
    time.sleep(1)
    params.update(format="json", formatversion=2)
    url = API + urllib.parse.urlencode(params)
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read())


def download(raw):
    pages, cont = {}, {}
    while True:
        d = get(dict(action="query", generator="allpages", gapnamespace=108, gapprefix=INDEX + "/", gaplimit=50,
                     prop="revisions", rvprop="content", rvslots="main", **cont))
        for p in d["query"]["pages"]:
            if "revisions" in p:
                pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
        if "continue" not in d:
            break
        cont = d["continue"]
    raw.mkdir(parents=True, exist_ok=True)
    (raw / "pages.json.gz").write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def strip(t):
    """Wikitext of a page without header, notes and templates (keeping the text of {{pt}} and {{Ec}})."""
    if "<pagequality level=\"3\"" not in t and "<pagequality level=\"4\"" not in t:
        return ""
    t = re.sub(r"(?s)<noinclude>.*?</noinclude>|<ref>.*?</ref>", "", t)
    t = re.sub(r"\{\{pt\|[^|{}]*\|([^{}]*)\}\}", r"\1", t)
    t = re.sub(r"\{\{[Ee]c\|[^|{}]*\|([^{}]*)\}\}", r"\1", t)
    for _ in range(3):
        t = re.sub(r"\{\{[^{}]*\}\}", "", t)
    return re.sub(r"<[^>]+>", "", t)


def tidy(s):
    s = re.sub(r"'{2,}|\*", "", s)
    return " ".join(s.split()).strip(" ,;:")


ACC = str.maketrans("àèéìíòóùú", "aeeiioouu")


def italian(s):
    """The book marks the open and close vowels of the Italian (Argènto, Candéla): keep only final accents."""
    return re.sub(r"\w+", lambda w: w.group()[:-1].translate(ACC) + w.group()[-1], s)


def grammar(t):
    pat = (r"(?:^|(?<=[:;.)\]]) )''([^'\n]+?)'',\s+([A-ZÀÈÉÌÒÙ][^;:.'\n()\[\]—]*?)(?=[;.:]|\s—|\s\(|\s\[|$)")
    for m in re.finditer(pat, t, flags=re.M):
        d, it = m.group(1), m.group(2)
        if re.search(r"\b(ecc|usato|sim|signif)\b", it) or d.startswith("—"):
            continue
        it = re.split(r", (?=[A-ZÀÈÉÌÒÙ])", it)[0]
        yield tidy(d), tidy(it)


def phonetics(t):
    for line in t.split("\n"):
        m = re.match(r"'''([^']+?)\s*'''\s*—\s*(?:L\.[^']*?)?''([^']+?)''", line.strip())
        if m:
            it = re.sub(r"-[ae]$", "", m.group(1).strip())  # "mèzzo-a": masculine only
            yield tidy(m.group(2)), tidy(it)


def dictionary(t):
    for seg in re.split(r"‖|\s\|\s|\n", t):
        h = re.search(r"'''([^']+?)''',\s*''([^']+?)''", seg)
        if not h:
            continue
        head = tidy(h.group(1))
        yield tidy(h.group(2)), head
        for m in re.finditer(r"“([^“„]+?)\s*„,\s*''([^']+?)''", seg):
            p = tidy(m.group(1).replace("—", head.lower(), 1))
            yield tidy(m.group(2)), p[:1].upper() + p[1:]


if __name__ == "__main__":
    data = data_dir()
    out = data / "abruzzese" / "finamore-wikisource"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    pages = json.loads(gzip.decompress((raw / "pages.json.gz").read_bytes()))
    rows = []
    for title, text in sorted(pages.items(), key=lambda kv: int(kv[0].rsplit("/", 1)[1])):
        n, t = int(title.rsplit("/", 1)[1]), strip(text)
        f = grammar if 26 <= n <= 39 else phonetics if 40 <= n <= 58 else dictionary if n >= 59 else None
        if f:
            rows += [("abr", d, "it", italian(it), "", 0, str(n)) for d, it in f(t) if "..." not in d]
    write(out, rows)
