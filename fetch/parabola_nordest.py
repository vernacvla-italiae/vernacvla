"""The parable of the Prodigal Son (Luke 15:11-32) in three 19th-century versions of the north-east transcribed on
it.wikisource and not in the Biondelli, Salvioni or Haller sets already in data/: Tergestine, the extinct Friulian-type
speech of old Trieste, by Giuseppe Mainati (1841, "Parabula del fi prodigh"), the extinct Friulian-type speech of
Muggia by Martino Pulgher ("La parabola del figliol prodigo", dialetto muglisano), both filed as fur like
friulano/mainati-tergestino, and Trentino (vec) by Francesco Lunelli, printed in C. Perini, Trento e suoi contorni
(1868). Each is aligned with the Italian Diodati 1885 and the English KJV (ebible.org ita1885, eng-kjv, read from
veneto/bonaparte-matteo/raw).

    python fetch/parabola_nordest.py <data> [--download]

The Tergestine and Muggia versions number their verses, so they are paired verse by verse. The Trentino one has no
numbers and is free in places: its sentences are aligned with the verses as in parabola_ladina.py (Dice coefficient
of character trigrams, monotone 1-1, 1-2, 2-1 and 2-2 beads); a bead is kept if that coefficient is at least 0.25
and the lengths differ by less than a factor 2. clean=0, group = version.
"""
import functools, gzip, html, json, re, sys, time, unicodedata, zipfile, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import sentences

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
PAGES = {  # page: (lang, group, numbered)
    "Parabula del fi prodigh": ("fur", "mainati-tergestino", True),
    "La parabola del figliol prodigo": ("fur", "pulgher-muggia", True),
    "Trento e suoi contorni. Guida del viaggiatore/Costumi e condizioni sociali de' Trentini/Saggio del dialetto "
    "trentino": ("vec", "lunelli-trentino", False),
}
d = data_dir()
D = d / "comuni" / "parabola-nordest"
BIB = d / "veneto" / "bonaparte-matteo" / "raw"


def api(**q):
    q.update(format="json", formatversion=2)
    req = urllib.request.Request("https://it.wikisource.org/w/api.php?" + urllib.parse.urlencode(q), headers=UA)
    time.sleep(1.1)
    return json.loads(urllib.request.urlopen(req, timeout=120).read())


if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for i, t in enumerate(PAGES):
        # rendered text: the Trentino page transcludes its two Pagina: pages
        h = api(action="parse", page=t, prop="text")["parse"]["text"]
        (D / "raw" / f"{i}.html.gz").write_bytes(gzip.compress(h.encode()))


def text_of(i):
    t = gzip.decompress((D / "raw" / f"{i}.html.gz").read_bytes()).decode()
    t = re.sub(r"(?s)<style.*?</style>|<sup[^>]*>.*?</sup>", "", t)
    t = re.sub(r"(?s)<span[^>]*class=\"[^\"]*numeropagina[^\"]*\".*?</span>", " ", t)
    t = re.sub(r"(?s)<ol class=\"references\">.*", "", t)                       # the notes
    t = re.sub(r"<br\s*/?>|</p>|</div>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("’", "'")
    t = re.sub(r"\[p\. \d+\s+modifica\s*\]\s*", " ", t)                     # page breaks, mid-sentence
    t = re.sub(r"\[[^\]\n]*\]|\(sic\)|\(\?\)|\s\](?=\s)", " ", t)            # editorial notes, page-number rests
    return t


def luke(v):
    out = []
    for line in zipfile.ZipFile(BIB / f"{v}_vpl.zip").read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
        m = re.match(r"LUK 15:(\d+) (.*)", line)
        if m and 11 <= int(m[1]) <= 32:
            out.append(m[2].replace("[", "").replace("]", "").replace("¶", "").strip())
    return out


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = " ".join(re.sub(r"[^a-z ]", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())
    return {t[i:i + 3] for i in range(len(t) - 2)}


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def lexalign(a, b, gain=0.12):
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
            out.append((a[i - di:i], list(range(j - dj, j))))
        i, j = i - di, j - dj
    return out[::-1]


it, en = luke("ita1885"), luke("eng-kjv")
it[0], en[0] = it[0].replace("DISSE ancora: ", ""), en[0].replace("And he said, ", "")   # 15:11, not in the versions
rows = []
for i, (title, (lang, group, numbered)) in enumerate(PAGES.items()):
    t = text_of(i)
    if numbered:
        verses = {}
        num = r"(?:^|(?<=[\s;:.]))(\d{2})\.\s"                     # verse numbers, also run into a line
        for m in re.finditer(num + r"+(.+?)(?=" + num + r"|\Z)", t, flags=re.S | re.M):
            verses[int(m[1])] = " ".join(m[2].split())
        for v, x in verses.items():
            if 11 <= v <= 32 and 0.5 <= len(x) / len(it[v - 11]) <= 2:
                rows.append((lang, x, "it", it[v - 11], "", 0, group))
                rows.append((lang, x, "en", en[v - 11], "", 0, group))
    else:
        body = t[t.index("Gh'era n'om"):]
        segs = [s for s in sentences(" ".join(body.split())) if re.search(r"\w{2}", s)]
        for xs, js in lexalign(segs, it):
            x, y = " ".join(xs), " ".join(it[j] for j in js)
            if dice(x, y) < 0.25 or not 0.5 <= len(x) / len(y) <= 2:
                continue
            rows.append((lang, x, "it", y, "", 0, group))
            rows.append((lang, x, "en", " ".join(en[j] for j in js), "", 0, group))
write(D, rows)
