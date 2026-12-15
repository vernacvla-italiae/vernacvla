"""Genoese translations by Cino Peripateta (Lulu, 2019) on lij.wikisource: "I Aventüe du Pinocchiu" (Collodi, 36
chapters, in the spelling with u for o of the translator) aligned with Collodi's Italian (it.wikisource, "Le
avventure di Pinocchio (1892)"), and "O fantaxima de Canterville" (Wilde, 7 chapters, the version in the spelling
with o) aligned with Wilde's English (en.wikisource, "The Canterville Ghost"). Each chapter is aligned paragraph by
paragraph and then sentence by sentence (Gale and Church, fetch/_align.py); an Italian bead is kept only if the two
sides share enough character trigrams (the many cognates make this a check of the alignment), an English bead only
if its length cost is low.

    python fetch/peripateta.py <data> [--download]

--download stores the rendered HTML of each chapter (one request a second) in raw/, gzipped. clean=0, group =
work-chapter.
"""
import functools, gzip, html, json, re, sys, time, pathlib, unicodedata, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import align_text

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "ligure" / "peripateta"
# work -> (chapters, (wiki, title) of the Genoese, (wiki, title, pivot) of the original)
WORKS = {"pinocchio": (36, ("lij", "Pinocchiu 2019/{}"), ("it", "Le avventure di Pinocchio (1892)/Capitolo {}", "it")),
         "canterville": (7, ("lij", "O fantaxima de Canterville/{}"), ("en", "The Canterville Ghost/Chapter {}", "en"))}
MIN_DICE = 0.25


def get(wiki, title):
    q = urllib.parse.urlencode({"action": "parse", "page": title, "prop": "text", "format": "json", "formatversion": 2})
    req = urllib.request.Request(f"https://{wiki}.wikisource.org/w/api.php?" + q, headers=UA)
    time.sleep(1.1)
    return json.loads(urllib.request.urlopen(req, timeout=120).read())["parse"]["text"]


if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for w, (n, (wl, tl), (wo, to, _)) in WORKS.items():
        for c in range(1, n + 1):
            for side, wiki, t in (("lij", wl, tl), ("orig", wo, to)):
                f = D / "raw" / f"{w}-{side}-{c:02d}.html.gz"
                if not f.exists():
                    f.write_bytes(gzip.compress(get(wiki, t.format(c)).encode()))


def paragraphs(f, summary=False):
    s = gzip.decompress(f.read_bytes()).decode()
    s = re.sub(r"<style.*?</style>|<table.*?</table>|<sup[^>]*class=\"reference\".*?</sup>|<ol class=\"references\".*?</ol>", "", s, flags=re.S)
    s = re.sub(r'<img[^>]*alt="([A-Z])"[^>]*>', r"\1", s)       # drop initial of en.wikisource
    out = []
    for p in re.findall(r"<p>(.*?)</p>", s, flags=re.S):
        t = html.unescape(re.sub(r"<[^>]+>", "", p)).replace("\xa0", " ").replace("\u200b", "")
        t = re.sub(r"\[p\.\s*\d+\s*\w*\]|\[\d+\]|⇔|\]", " ", t)
        t = " ".join(t.split())
        if not t or "dc:" in t or re.fullmatch(r"(?i)(cap(itolo)?|chapter)?\.?\s*[IVXL\d]+\.?|[\W\d]*", t):
            continue
        letters = [ch for ch in t if ch.isalpha()]
        if sum(ch.isupper() for ch in letters) > 0.6 * len(letters):
            continue                                       # caption of an illustration
        if out and t[0].islower() and not re.search(r"[.!?:;»”\"]$", out[-1]):
            out[-1] += " " + t                             # paragraph cut by a page break
        else:
            out.append(t)
    return out[1:] if summary else out                     # the summary that opens each chapter of the 1892 Pinocchio


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = " ".join(re.sub(r"[^a-z ]", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())
    return {t[i:i + 3] for i in range(len(t) - 2)}


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def strip(s):
    return s.strip(" —-―–")


rows = []
for w, (n, _, (_, _, pivot)) in WORKS.items():
    for c in range(1, n + 1):
        a = paragraphs(D / "raw" / f"{w}-lij-{c:02d}.html.gz")
        b = paragraphs(D / "raw" / f"{w}-orig-{c:02d}.html.gz", summary=pivot == "it")
        if not a or not b:
            print(w, "chapter", c, "missing", file=sys.stderr)
            continue
        for x, y in align_text(a, b, max_cost=8.0 if pivot == "it" else 5.0):
            if pivot == "it" and dice(x, y) < MIN_DICE:
                continue
            if 0.5 <= len(x) / len(y) <= 2:
                rows.append(("lij", strip(x), pivot, strip(y), "", 0, f"{w}-{c}"))
write(D, rows)
