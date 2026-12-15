"""Proverbi piemontèis ("Sapiensa antica dël pòpol piemontèis") on pms.wikisource: Piedmontese proverbs and idioms,
one per list item "Piedmontese = Italian", where the Italian is a literal rendering in quotes, a translation, or a
gloss followed by an explanation. Kept: the quoted literal rendering when there is one, otherwise the first sentence
(for a one- or two-word headword only the first clause, which is the Italian equivalent). Run with --download first."""
import gzip, html, json, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

DATA = pathlib.Path(__file__).resolve().parents[2] / "data"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
LETTERS = "a b c d e f g h i j l m n o p q r s t u v".split()


def get(url):
    time.sleep(1.1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    out = {}
    for l in LETTERS:
        q = dict(action="parse", page=f"Proverbi piemontèis/{l}", prop="wikitext", format="json", formatversion=2)
        out[l] = json.loads(get("https://pms.wikisource.org/w/api.php?" + urllib.parse.urlencode(q)))["parse"]["wikitext"]
    (raw / "proverbi.json.gz").write_bytes(gzip.compress(json.dumps(out, ensure_ascii=False).encode("utf-8")))


def plain(s):
    s = re.sub(r"<ref.*?</ref>|<[^>]+>|'{2,}", "", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    return html.unescape(s).replace("’", "'").strip()


QUOTE = re.compile(r'^\s*["“«]([^"”»]{3,})["”»\']')


def italian(pms, it):
    m = QUOTE.match(it)
    if m:
        t = m[1]
    elif it.startswith(('"', '“', '«')):
        return None
    else:
        t = re.split(r"(?<=[^A-Z.]\w)\.(?:\s|$)|:\s|;\s|\s\(", it + " ", 1)[0]
        if len(pms.split()) <= 2:
            t = t.split(",")[0]
    t = re.sub(r"(\w) '(\w)", r"\1'\2", t).strip(" .,:;\"”»")  # "nell 'occhio"
    return t[0].upper() + t[1:] if t else None


def main():
    d = DATA / "piemontese/proverbi-wikisource"
    raw = d / "raw"
    if "--download" in sys.argv:
        download(raw)
        return
    pages = json.loads(gzip.decompress((raw / "proverbi.json.gz").read_bytes()))
    rows, seen = [], 0
    for l, w in pages.items():
        for line in w.splitlines():
            m = re.match(r"#\s*(.+?)\s+=\s+(.+)", line)
            if not m:
                continue
            seen += 1
            pms, it = plain(m[1]).strip(" .:"), plain(m[2])
            if "=" in pms or not it:
                continue
            t = italian(pms, it)
            if t and pms.lower() != t.lower():
                rows.append(("pms", pms, "it", t, "", 0, l))
    print(seen, "items", file=sys.stderr)
    write(d, rows)


main()
