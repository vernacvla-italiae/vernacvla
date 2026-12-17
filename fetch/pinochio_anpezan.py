"""Pinocchio in Ampezzan Ladin ("Pinochio par anpezan. Ra storia de un buratin de len", translated by Ernesto Majoni
Coleto, 2008) from it.wikisource, aligned with Collodi's Italian (Le avventure di Pinocchio, 1883, also from
it.wikisource) chapter by chapter, then sentence by sentence (each line of dialogue apart). The Ampezzan version is abridged and free, so a
length-based aligner fails; sentences are aligned instead by the Dice coefficient of their character trigrams
(accents removed), which the many cognates make reliable, and a bead is kept only if that coefficient is at least
0.3, the lengths differ by at most a factor 1.5 (beyond it one side has a sentence or a clause more) and neither
side is longer than 400 characters.

    python fetch/pinochio_anpezan.py <data> [--download]

--download stores the rendered HTML of the 36 chapters of each version (one request a second) in raw/, gzipped.
clean=0, group = chapter.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import sentences
import functools, unicodedata

MIN = 0.3
RATIO = 1.5     # beyond it one side has a clause or a sentence more
LONG = 400      # beads of many sentences are left out

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
TITLES = {"lld": "Pinochio par anpezan/Capitolo {}", "it": "Le avventure di Pinocchio/Capitolo {}"}
D = data_dir() / "ladino" / "pinochio-anpezan"


def get(title):
    q = urllib.parse.urlencode({"action": "parse", "page": title, "prop": "text", "format": "json", "formatversion": 2})
    req = urllib.request.Request("https://it.wikisource.org/w/api.php?" + q, headers=UA)
    time.sleep(1)
    return json.loads(urllib.request.urlopen(req, timeout=120).read())["parse"]["text"]


if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for k, t in TITLES.items():
        for c in range(1, 37):
            f = D / "raw" / f"{k}-{c:02d}.html.gz"
            if not f.exists():
                f.write_bytes(gzip.compress(get(t.format(c)).encode()))


def paragraphs(f):
    s = gzip.decompress(f.read_bytes()).decode()
    s = re.sub(r"<style.*?</style>|<sup[^>]*class=\"reference\".*?</sup>|<ol class=\"references\".*?</ol>", "", s, flags=re.S)
    # the page numbers, "[p. 8 modifica]", with nested spans
    s = re.sub(r'<span[^>]*class="[^"]*numeropagina[^"]*".*?\]</span>', "", s, flags=re.S)
    out = []
    for p in re.findall(r"<p>(.*?)</p>", s, flags=re.S):
        t = html.unescape(re.sub(r"<[^>]+>", "", p)).replace("\xa0", " ")
        t = re.sub(r"\[p\.\s*\d+\s*modifica\]|\[\d+\]|\[sic\]|^[IVXL]+\.\s+", " ", t)   # also "XIX." of the summaries
        t = " ".join(t.split())
        if t and "dc:" not in t and not re.fullmatch(r"(?i)cap(itolo)?\.?\s*[IVXL\d]+\.?|[\W\d]*", t):
            out.append(t)
    return out


TURN = re.compile(r"(?<=[.!?…:])\s*[-–—―]\s*(?=[«“\"A-ZÀ-ÚÈÉÌÒÙ])")   # "? - Tendi", "— Bada": a new line of dialogue


def units(p):
    """The sentences of a paragraph, each line of dialogue apart, so that a line one side leaves out is not merged."""
    return [y.strip(" —-–―") for x in sentences(p) for y in TURN.split(x) if y.strip(" —-–―")]


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = " ".join(re.sub(r"[^a-z ]", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())
    return {t[i:i + 3] for i in range(len(t) - 2)}


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def lexalign(a, b, gain=0.2):
    """Monotone alignment of two lists of sentences maximising the sum of (Dice of character trigrams - gain) over
    beads of 1-1, 1-2 and 2-1 sentences; sentences left out cost nothing (the translation is abridged)."""
    n, m = len(a), len(b)
    S = [[0.0] * (m + 1) for _ in range(n + 1)]
    B = [[None] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            best, arg = -1.0, None
            if i and S[i - 1][j] > best:
                best, arg = S[i - 1][j], (1, 0)
            if j and S[i][j - 1] > best:
                best, arg = S[i][j - 1], (0, 1)
            for di, dj in ((1, 1), (1, 2), (2, 1)):
                if i >= di and j >= dj:
                    if abs(i / max(n, 1) - j / max(m, 1)) > 0.35:   # far from the diagonal
                        continue
                    v = S[i - di][j - dj] + dice(" ".join(a[i - di:i]), " ".join(b[j - dj:j])) - gain
                    if v > best:
                        best, arg = v, (di, dj)
            if arg:
                S[i][j], B[i][j] = best, arg
    out, i, j = [], n, m
    while i or j:
        di, dj = B[i][j]
        if di and dj:
            out.append((" ".join(a[i - di:i]), " ".join(b[j - dj:j])))
        i, j = i - di, j - dj
    return out[::-1]


rows = []
for c in range(1, 37):
    a, b = paragraphs(D / "raw" / f"lld-{c:02d}.html.gz"), paragraphs(D / "raw" / f"it-{c:02d}.html.gz")
    if not a or not b:
        print("chapter", c, "missing", file=sys.stderr)
        continue
    sa = [x for p in a for x in units(p)]
    sb = [x for p in b for x in units(p)]
    for x, y in lexalign(sa, sb):
        if dice(x, y) >= MIN and 1 / RATIO <= len(x) / len(y) <= RATIO and max(len(x), len(y)) <= LONG:
            rows.append(("lld_misc", x.strip(" —-―"), "it", y.strip(" —-―"), "", 0, f"cap-{c}"))
write(D, rows)
