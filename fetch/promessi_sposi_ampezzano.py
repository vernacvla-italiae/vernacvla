"""Passages of Manzoni's I promessi sposi translated into Ampezzan Ladin (lld_misc) by Bruno Apollonio (the teacher of
Cortina whose grammar is ladino/apollonio-ampezzano), transcribed on it.wikisource ("Passi dei Promessi Sposi in
ampezzano": Don Abbondio and the bravi of chapter I, pieces of chapters III and XXXVIII), aligned with the Italian of the
1840 edition on it.wikisource.

    python fetch/promessi_sposi_ampezzano.py <data> [--download]

The Ampezzan text is split into sentences and dialogue turns; for each of its paragraphs the closest Italian sentence
(Dice coefficient of character trigrams, accents removed) gives an anchor, and the paragraph is aligned with the 40
Italian sentences around it by a monotone alignment with 1-1, 1-2, 2-1 and 2-2 beads that leaves sentences out at no
cost. A bead is kept if that coefficient is at least 0.3 and the lengths differ by less than a factor 1.45.
clean=0, group = chapter of the Italian.
"""
import functools, gzip, html, json, re, sys, time, unicodedata, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import sentences

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://it.wikisource.org/w/api.php?"
LLD = "Passi dei Promessi Sposi in ampezzano"
ROMAN = ["Introduzione"] + ["Capitolo " + r for r in (
    "I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX XXI XXII XXIII XXIV XXV XXVI XXVII "
    "XXVIII XXIX XXX XXXI XXXII XXXIII XXXIV XXXV XXXVI XXXVII XXXVIII").split()]
D = data_dir() / "ladino" / "promessi-sposi-ampezzano"
RAW = D / "raw"


def api(**q):
    q.update(format="json", formatversion=2)
    time.sleep(1.1)
    return json.loads(urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA),
                                             timeout=120).read())


def plain_html(h):
    h = re.sub(r"(?s)<style.*?</style>|<sup[^>]*>.*?</sup>|<span[^>]*numeropagina.*?</a></span>", " ", h)
    h = re.sub(r"(?s)<ol class=\"references\">.*", "", h)
    h = re.sub(r"<br\s*/?>|</p>|</div>|</dd>", "\n", h)
    t = html.unescape(re.sub(r"<[^>]+>", "", h))
    return t


if "--download" in sys.argv:
    RAW.mkdir(parents=True, exist_ok=True)
    p = api(action="query", prop="revisions", rvprop="content", rvslots="main", titles=LLD)["query"]["pages"][0]
    (RAW / "ampezzano.wiki.gz").write_bytes(gzip.compress(p["revisions"][0]["slots"]["main"]["content"].encode()))
    chapters = {}
    for c in ROMAN:          # the chapters transclude their Pagina: pages, so the rendered text is taken (stored as plain text)
        chapters[c] = plain_html(api(action="parse", page=f"I promessi sposi (1840)/{c}", prop="text")["parse"]["text"])
    (RAW / "manzoni-1840.json.gz").write_bytes(gzip.compress(json.dumps(chapters, ensure_ascii=False).encode()))


def norm(s):
    s = s.replace("’", "'").replace("—", "-").replace("–", "-")
    s = re.sub(r"\[p\. ?\d+\s*modifica\s*\]|\[\d+\]|(?:^|\s)\](?=\S)", " ", s)     # page-number rests
    return " ".join(s.split()).strip(" -")


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = " ".join(re.sub(r"[^a-z ]", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())
    return frozenset(t[i:i + 3] for i in range(len(t) - 2))


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def lexalign(a, b, gain=0.15):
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
            for di, dj in ((1, 1), (1, 2), (2, 1), (2, 2)):
                if i >= di and j >= dj:
                    v = S[i - di][j - dj] + dice(" ".join(a[i - di:i]), " ".join(b[j - dj:j])) - gain
                    if v > best:
                        best, arg = v, (di, dj)
            if arg:
                S[i][j], B[i][j] = best, arg
    out, i, j = [], n, m
    while i or j:
        di, dj = B[i][j]
        if di and dj:
            out.append((a[i - di:i], b[j - dj:j]))
        i, j = i - di, j - dj
    return out[::-1]


def segs(text):
    """Sentences, with dialogue dashes as boundaries too."""
    out = []
    for s in sentences(text):
        out += [norm(x) for x in re.split(r"\s-\s(?=[A-ZÀ-Ú«\"])|(?<=[.!?…])\s*-\s", s) if len(norm(x)) > 3]
    return out


src = gzip.decompress((RAW / "ampezzano.wiki.gz").read_bytes()).decode()
src = src[src.index("}}", src.index("Intestazione")) + 2:]
src = re.sub(r"\[\[Categoria:[^\]]*\]\]|<[^>]+>|\{\{[^{}]*\}\}", " ", src)
paras = [p for p in re.split(r"\n\s*\n|\n:", src) if p.strip()]

chap = json.loads(gzip.decompress((RAW / "manzoni-1840.json.gz").read_bytes()))
ita = []                                                         # (chapter, sentence)
for c in ROMAN:
    body = plain_html(chap[c])
    for line in body.split("\n"):
        if len(line.split()) > 2:
            ita += [(c, s) for s in segs(line)]
its = [s for _, s in ita]

rows, seen = [], set()
for p in paras:
    a = segs(" ".join(p.split()))
    if not a:
        continue
    best = max(((dice(x, y), k) for x in a for k, y in enumerate(its)), default=(0, 0))
    k = best[1]
    lo, hi = max(0, k - 20), min(len(its), k + 20)
    for xs, ys in lexalign(a, its[lo:hi]):
        x, y = " ".join(xs), " ".join(ys)
        if dice(x, y) < 0.3 or not 1 / 1.45 <= len(x) / len(y) <= 1.45 or (x, y) in seen:
            continue
        seen.add((x, y))
        if "-v" in sys.argv:
            print(round(dice(x, y), 2), round(len(x) / len(y), 2), x[:60], "|", y[:60], file=sys.stderr)
        rows.append(("lld_misc", x, "it", y, "", 0, ita[lo + its[lo:hi].index(ys[0])][0]))
write(D, rows)
