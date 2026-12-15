"""Nuovo vocabolario tascabile del dialetto napoletano comparato alla lingua italiana (Napoli, Bideri, 1888),
from the proofread transcription of nap.wikisource (Ennece:Nuovo vocabolario tascabile del dialetto
napoletano - 1888.djvu; public domain, transcription CC BY-SA 4.0). Each row of the two-column tables of the
pages is a Neapolitan word or phrase with its Italian equivalents ("Mbottita (seggia)", "Sedia imbottita").

    python fetch/vocabolario_tascabile_1888.py <data> [--download]

Mostly single words, with some phrases; clean=0, group = page. --download fetches the wikitext of the
pages (one request a second) into raw/pages.json.gz.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://nap.wikisource.org/w/api.php?"
INDEX = "Nuovo vocabolario tascabile del dialetto napoletano - 1888.djvu"


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()


def download(raw):
    q = dict(action="query", list="allpages", apnamespace=250, apprefix=INDEX + "/", aplimit=500, format="json")
    titles = [p["title"] for p in json.loads(get(API + urllib.parse.urlencode(q)))["query"]["allpages"]]
    pages = {}
    for t in titles:
        pages[t] = get("https://nap.wikisource.org/w/index.php?" + urllib.parse.urlencode(dict(title=t, action="raw"))).decode("utf-8")
    raw.mkdir(parents=True, exist_ok=True)
    (raw / "pages.json.gz").write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def plain(s):
    s = re.sub(r"<[^>]*>|'''?", "", s)
    s = re.sub(r"\{\{[^{}|]*\|([^{}|]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    return " ".join(s.split()).strip(" .,;")


def pairs(text):
    """(Neapolitan, Italian) of a page: table rows "|nap||it" (an optional "width=..|" cell attribute)."""
    text = re.sub(r"(?s)<noinclude>.*?</noinclude>", "", text)
    for line in text.split("\n"):
        m = re.match(r"\|(?:\s*width=[^|]*\|)?([^|{}][^|]*)\|\|(.+)$", line.strip())
        if m and not line.startswith("|-"):
            yield plain(m.group(1)), plain(m.group(2))


if __name__ == "__main__":
    data = data_dir()
    out = data / "napoletano" / "vocabolario-tascabile-1888"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    pages = json.loads(gzip.decompress((raw / "pages.json.gz").read_bytes()))
    rows = []
    for t, text in sorted(pages.items(), key=lambda kv: int(kv[0].rsplit("/", 1)[1])):
        for nap, it in pairs(text):
            rows.append(("nap", nap, "it", it, "", 0, "p" + t.rsplit("/", 1)[1]))
    write(out, rows)
