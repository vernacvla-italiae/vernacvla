"""Dissionari Italian-Piemontèis on pms.wikisource: the Italian - Piedmontese dictionary kept by the wiki for its
translators, one list item per Italian headword ("* '''Cadere''' (vi): casché, robaté, tombé; '''cadere a capo
fitto''': tombé a testa prima"). Each Italian headword, and each Italian phrase or sense in bold inside the item, is
paired with the first Piedmontese equivalent that follows it; labels in parentheses ((fig), (fam), (volg), (di
foglie ...)) and remarks in brackets are dropped. clean=0, group = headword. Run with --download first."""
import gzip, html, json, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

DATA = pathlib.Path(__file__).resolve().parents[2] / "data"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
LETTERS = "a b c d e f g h i j k l m n o p q r s t u v w x y z".split()
OUT = DATA / "piemontese/dissionari-wikisource"


def get(url):
    time.sleep(1.1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    out = {}
    for l in LETTERS:
        q = dict(action="parse", page=f"Dissionari Italian-Piemontèis/{l}", prop="wikitext", format="json", formatversion=2)
        d = json.loads(get("https://pms.wikisource.org/w/api.php?" + urllib.parse.urlencode(q)))
        if "parse" in d:
            out[l] = d["parse"]["wikitext"]
    (raw / "dissionari.json.gz").write_bytes(gzip.compress(json.dumps(out, ensure_ascii=False).encode("utf-8")))


def plain(s):
    s = re.sub(r"<ref.*?</ref>|<[^>]+>", "", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[[^\]]*\]|\([^)]*\)|\{\{[^}]*\}\}", " ", s)  # labels, remarks, templates
    return html.unescape(s).replace("’", "'").replace("‘", "'").strip()


BOLD = re.compile(r"'''(.+?)'''")
POS = re.compile(r"^\s*\((?:s|v|agg|ag|avv|cong|prep|pron|inter|int|loc|art|num)[^)]*\)\s*", re.I)
FUNC = set("a al alla allo ai agli alle da dal dalla di del della dei in nel nella con su sul per il lo la i gli le un una".split())
BAD = re.compile(r"[=>]|\bV\.|\bvedi\b|\bcfr\b", re.I)


def first(eq, whole=False):
    """The first Piedmontese equivalent of a list "casché, robaté, tombé"; None if the list opens with an Italian
    label in plain text ("commerciante di asini: asné, ..."), which cannot be told from Piedmontese. whole: an
    Italian phrase with a comma ("se riesci, bene, sennò pazienza") takes everything up to the semicolon."""
    eq = plain(eq).lstrip(" :.,;")
    for e in re.split(r";|\.\s" if whole else r"[,;]|\.\s", eq):
        if ":" in e:
            return None
        e = e.strip(" .'\"")
        if e and not BAD.search(e) and any(c.isalpha() for c in e):
            return re.sub(r"\s+", " ", e)
    return None


def entries(text):
    for line in text.splitlines():
        if not line.startswith("*"):
            continue
        line = line.lstrip("* ")
        # a bold Italian item and the text up to the next bold item
        spans = list(BOLD.finditer(line))
        if not spans or spans[0].start() > 0:
            continue
        head = plain(spans[0][1]).strip(" :")
        for i, m in enumerate(spans):
            it = plain(m[1]).strip(" :.,;")
            tail = line[m.end(): spans[i + 1].start() if i + 1 < len(spans) else len(line)]
            if i == 0:
                tail = POS.sub("", tail)
            if not tail.lstrip(" '").startswith(":") and i > 0 and ":" not in m[1]:
                continue  # a bold word inside a list of equivalents, not an Italian item
            parts = [p.strip() for p in it.split(",")]
            if len(parts) > 1 and any(p in FUNC for p in parts):
                continue  # an inverted headword ("carlona, alla")
            if len(parts) > 1 and all(len(p.split()) <= 2 for p in parts):
                it, pms = parts[0], first(tail)  # Italian synonyms: the first one with the first equivalent
            else:
                pms = first(tail, len(parts) > 1)
            if not it or not pms or ";" in it or pms.endswith(",") or BAD.search(it) or len(it.split()) > 12:
                continue
            it = it[0].lower() + it[1:] if it[:1].isupper() and not it[1:2].isupper() else it
            yield it, pms, head


def main():
    raw = OUT / "raw"
    if "--download" in sys.argv:
        download(raw)
        return
    pages = json.loads(gzip.decompress((raw / "dissionari.json.gz").read_bytes()))
    rows = []
    for l, w in pages.items():
        for it, pms, head in entries(w):
            if pms.lower() != it.lower():
                rows.append(("pms", pms, "it", it, "", 0, head))
    write(OUT, rows)


main()
