"""The European Charter for Regional or Minority Languages (Strasbourg, 1992) in Piedmontese on pms.wikisource
("Carta Europenga"), aligned with the Italian translation on it.wikisource and with the English text on
en.wikisource. Each text is cut into the preamble and the 23 articles; inside an article the paragraphs and list
items (whose numbers and letters are dropped) are aligned paragraph by paragraph and then sentence by sentence (Gale
and Church, fetch/_align.py). An Italian pair is kept only if the two sides share enough character trigrams, an
English pair only if its length cost is low.

    python fetch/carta_europenga_pms.py [<data>] [--download]

clean=0, group = article.
"""
import functools, gzip, json, re, sys, time, pathlib, unicodedata, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _align import align_text

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
_args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = pathlib.Path(_args[0] if _args else pathlib.Path(__file__).resolve().parents[2] / "data") / "piemontese" / "carta-europenga"
PAGES = {"pms": ("pms", "Carta Europenga"),
         "it": ("it", "Carta europea delle lingue regionali o minoritarie Strasburgo, 5 novembre 1992"),
         "en": ("en", "European Charter for Regional or Minority Languages")}
HEAD = {"pms": re.compile(r"^'''\s*ART\.?\s*(\d+)\b.*$", re.I | re.M),
        "it": re.compile(r"^;?\s*Art\.\s*(\d+)\b.*$", re.M),
        "en": re.compile(r"^=+\s*Article\s+(\d+)\b.*$", re.M)}
START = {"pms": "Jë Stat mèmber", "it": "Gli Stati membri", "en": "The member States"}
MIN_DICE = 0.3
ITEM = re.compile(r"^\s*(?:[#*:;]+\s*)?(?:\(?(?:[a-z]|[ivx]{1,4})[.)]:?|\d+\.:?)\s*(?=\S)", re.I)


def download():
    raw = D / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    out = {}
    for k, (wiki, t) in PAGES.items():
        q = urllib.parse.urlencode({"action": "parse", "page": t, "prop": "wikitext", "format": "json", "formatversion": 2})
        time.sleep(1.1)
        out[k] = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://{wiki}.wikisource.org/w/api.php?" + q, headers=UA), timeout=120).read())["parse"]["wikitext"]
    (raw / "carta.json.gz").write_bytes(gzip.compress(json.dumps(out, ensure_ascii=False).encode("utf-8")))


def units(block, hard_wrapped):
    """Paragraphs and list items of a block of wikitext, without markup, numbers and headings."""
    block = re.sub(r"<[^>]+>|\{\{[^}]*\}\}|'{2,}", "", block)
    block = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", block)
    out = []
    for line in block.split("\n"):
        line = line.rstrip()
        if not line.strip() or line.lstrip().startswith("="):
            if not hard_wrapped:
                out.append("")
            elif not line.strip():
                out.append("")
            continue
        is_item = bool(re.match(r"^\s*[#*:;]", line)) or bool(ITEM.match(line))
        t = line
        while ITEM.match(t):
            t = ITEM.sub("", t, count=1)
        t = re.sub(r"\s+(?:[a-z]|[ivx]{1,4})\.:$", "", t.lstrip("#*:; ").strip())
        if re.fullmatch(r"(?i)(part[ei]?|parte)\s+[IV\d]+\b.*", t) and len(t) < 80:
            continue  # heading of a part
        if hard_wrapped and out and out[-1] and not is_item:
            out[-1] += " " + t
        else:
            out.append(t)
    return [" ".join(u.split()) for u in out if u.strip()]


def articles(k, s):
    s = s[s.find(START[k]):]
    parts = HEAD[k].split(s)
    arts = {0: parts[0]}
    for n, body in zip(parts[1::2], parts[2::2]):
        arts[int(n)] = body
    return {n: units(b, k == "it") for n, b in arts.items()}


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = " ".join(re.sub(r"[^a-z ]", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())
    return {t[i:i + 3] for i in range(len(t) - 2)}


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def main():
    if "--download" in sys.argv:
        download()
        return
    pages = json.loads(gzip.decompress((D / "raw" / "carta.json.gz").read_bytes()))
    A = {k: articles(k, s) for k, s in pages.items()}
    rows = []
    for n, pa in sorted(A["pms"].items()):
        for pivot in ("it", "en"):
            pb = A[pivot].get(n)
            if not pa or not pb:
                continue
            for x, y in align_text(pa, pb, max_cost=6.0 if pivot == "it" else 4.0):
                if pivot == "it" and dice(x, y) < MIN_DICE:
                    continue
                if 0.5 <= len(x) / len(y) <= 2:
                    rows.append(("pms", x.strip(" ;,"), pivot, y.strip(" ;,"), "", 0, f"art{n}" if n else "preamble"))
    write(D, rows)


main()
