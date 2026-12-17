"""Lord Dunsany, The King of Elfland's Daughter (1924), in the Piedmontese translation "La Fija dël Rè dj'Arfaj"
published on pms.wikisource (34 chapters), aligned with Dunsany's English on en.wikisource. Each chapter is aligned
paragraph by paragraph and then sentence by sentence (Gale and Church, fetch/_align.py), and a sentence bead is
kept only if its length cost is below 3, the two sides are of comparable length and the proper names and key words of
the story (Alveric/Alverich, Orion, Lirazel, Elfland/Arfaj, unicorn/lioncòrn, troll/sërvan, Freer/Preciàire, ...)
occur on both sides alike; one name on one side only (the translator often writes the name for "he") is allowed when
the cost is below 1.

    python fetch/dunsany_pms.py <data> [--download]

--download stores the rendered HTML of each chapter (one request a second) in raw/, gzipped. The translator's
footnotes, the chapter titles and the running heads of the English scan are dropped. clean=0, group = dunsany-<chapter>.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import gale_church, sentences

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "piemontese" / "dunsany-elfland"
N = 34
PMS = "La Fija dël Rè dj'Arfaj/Capitol {:02d}"
EN = "The King of Elfland's Daughter/Chapter {}"
NAMES = [("Alveric", "Alverich"), ("Orion", "Orion"), ("Lirazel", "Lirazel"), ("Lurulu", "Lurulu"), ("Narl", "Narl"),
         ("Ziroonderel", "Ziroonderel"), ("Threl", "Threl"), ("Zend", "Zend"), ("Oth", "Oth"), ("Rannok", "Rannok"),
         ("Thyl", "Thyl"), ("Guhic", "Guhic"), ("Vand", "Vand"), ("Elfland|[Ee]lfin|Elf ", "Arfaj"),
         ("unicorn", "lioncòrn"), ("Freer", "Preci"), ("Erl", "Erl"), ("troll", "sërvan")]


def names(t, side):
    return {k for k, n in enumerate(NAMES) if re.search(r"\b(?:%s)" % n[side], t)}


def get(wiki, title):
    if wiki == "pms":     # the Piedmontese pages separate paragraphs by single newlines, which the parser merges
        q = urllib.parse.urlencode({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                                    "titles": title, "format": "json", "formatversion": 2})
        req = urllib.request.Request(f"https://{wiki}.wikisource.org/w/api.php?" + q, headers=UA)
        time.sleep(1.1)
        p = json.loads(urllib.request.urlopen(req, timeout=120).read())["query"]["pages"][0]
        return p["revisions"][0]["slots"]["main"]["content"]
    q = urllib.parse.urlencode({"action": "parse", "page": title, "prop": "text", "format": "json", "formatversion": 2})
    req = urllib.request.Request(f"https://{wiki}.wikisource.org/w/api.php?" + q, headers=UA)
    time.sleep(1.1)
    return json.loads(urllib.request.urlopen(req, timeout=120).read())["parse"]["text"]


if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for c in range(1, N + 1):
        for side, wiki, t in (("pms", "pms", PMS), ("en", "en", EN)):
            f = D / "raw" / f"{side}-{c:02d}.{'wiki' if side == 'pms' else 'html'}.gz"
            if not f.exists():
                f.write_bytes(gzip.compress(get(wiki, t.format(c)).encode()))


def wiki_paragraphs(f):
    s = gzip.decompress(f.read_bytes()).decode()
    s = re.sub(r"<ref[^>]*>.*?</ref>|<ref[^>]*/>|\{\{[^{}]*\}\}|\[\[(?:File|Figura|Categorìa|Category):[^\]]*\]\]", "", s, flags=re.S)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"'{2,}|<[^>]+>", "", s)
    out = []
    for t in s.split("\n"):
        t = " ".join(html.unescape(t).replace("*", " ").split())
        if t and not t.startswith(("=", "|", "{", "}", "-")) and sum(ch.isalpha() for ch in t) > 1:
            out.append(t)
    return out


def paragraphs(f):
    s = gzip.decompress(f.read_bytes()).decode()
    s = re.sub(r"<style.*?</style>|<table.*?</table>|<sup[^>]*class=\"reference\".*?</sup>|<ol class=\"references\".*?</ol>"
               r"|<span[^>]*class=\"pagenum[^\"]*\".*?</span>", "", s, flags=re.S)
    s = re.sub(r'<img[^>]*alt="([A-Z])"[^>]*>', r"\1", s)       # drop initial of en.wikisource
    out = []
    for p in re.findall(r"<p>(.*?)</p>", s, flags=re.S):
        t = html.unescape(re.sub(r"<[^>]+>", "", p)).replace("\xa0", " ").replace("​", "")
        t = re.sub(r"\[p\.\s*\d+\s*\w*\]|\[\d+\]|\*", " ", t)
        t = " ".join(t.split())
        if not t or "dc:" in t or re.fullmatch(r"(?i)(cap(ìtol|itol)?|chapter)?\.?\s*[IVXL\d]+\.?|[\W\d]*", t):
            continue
        letters = [ch for ch in t if ch.isalpha()]
        if sum(ch.isupper() for ch in letters) > 0.6 * len(letters):
            continue                                       # heading in capitals
        if out and t[0].islower() and not re.search(r"[.!?:;»”\"]$", out[-1]):
            out[-1] += " " + t                             # paragraph cut by a page break
        else:
            out.append(t)
    return out


rows = []
for c in range(1, N + 1):
    a, b = wiki_paragraphs(D / "raw" / f"pms-{c:02d}.wiki.gz"), paragraphs(D / "raw" / f"en-{c:02d}.html.gz")
    if not a or not b:
        print("chapter", c, "missing", file=sys.stderr)
        continue
    for ga, gb, _ in gale_church(a, b):
        if not ga or not gb:
            continue
        sa, sb = [s for p in ga for s in sentences(p)], [s for p in gb for s in sentences(p)]
        for xa, xb, cost in gale_church(sa, sb):
            if not xa or not xb or cost >= 3:
                continue
            x, y = " ".join(xa).strip(" —-―–"), " ".join(xb).strip(" —-―–")
            diff = len(names(x, 1) ^ names(y, 0))
            if (diff == 0 or (diff == 1 and cost < 1)) and 0.6 <= len(x) / len(y) <= 1.8:
                rows.append(("pms", x, "en", y, "", 0, f"dunsany-{c}"))
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", D / "pairs.tsv")
