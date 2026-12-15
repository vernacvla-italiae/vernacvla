"""The parable of the Prodigal Son (Luke 15:11-32) in ten 19th-century Ladin versions transcribed on it.wikisource:
the six of Joseph Theodor Haller (1832; Badiot, Marebbano, Fassan brach and cazet, Fodom, Gherdëina), those of Antonio
Soraperra (1841, Fassan), Ujep Antone Vian (1864, Gherdëina), Massimiliano Constantini (Ampezzan) and an anonymous
Gherdëina one, aligned with the Italian Diodati 1885 and the English KJV (ebible.org ita1885, eng-kjv, read from
veneto/bonaparte-matteo/raw).

    python fetch/parabola_ladina.py <data> [--download]

The versions carry no verse numbers and are free in places, so their sentences are aligned with the verses by the
Dice coefficient of character trigrams (accents removed) in a monotone alignment that allows 1-1, 1-2, 2-1 and
2-2 beads and leaves sentences out at no cost; a bead is kept if that coefficient is at least 0.25 and the lengths
differ by less than a factor 2. clean=0, group = version.
"""
import functools, gzip, html, json, re, sys, time, unicodedata, zipfile, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import sentences

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
PAGES = {  # page: {section marker or None: (lang, group)}
    "La Parabola del Figliol Prodigo (Haller)": {
        "badiot": ("lld", "haller-badiot"), "brach": ("lld_fassan", "haller-brach"),
        "cazet": ("lld_fassan", "haller-cazet"), "fodom": ("lld_misc", "haller-fodom"),
        "Gherdeina": ("lld_gherd", "haller-gherdeina"), "mareo": ("lld", "haller-mareo")},
    "La parabola del figliuol Prodigo (Soraperra)": {None: ("lld_fassan", "soraperra")},
    "'L figliuol prodigo": {None: ("lld_gherd", "vian")},
    "Parabola del Figliol Prodigo (ampezzano)": {None: ("lld_misc", "constantini")},
    "Pezz della parabula d' l fi prodigo": {None: ("lld_gherd", "anonimo-gherdeina")},
}
d = data_dir()
D = d / "ladino" / "parabola-ladina"
BIB = d / "veneto" / "bonaparte-matteo" / "raw"

if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for i, t in enumerate(PAGES):
        q = urllib.parse.urlencode({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                                    "titles": t, "format": "json", "formatversion": 2})
        req = urllib.request.Request("https://it.wikisource.org/w/api.php?" + q, headers=UA)
        page = json.loads(urllib.request.urlopen(req, timeout=120).read())["query"]["pages"][0]
        (D / "raw" / f"{i}.wiki.gz").write_bytes(gzip.compress(page["revisions"][0]["slots"]["main"]["content"].encode()))
        time.sleep(1)


def luke(v):
    out = []
    for line in zipfile.ZipFile(BIB / f"{v}_vpl.zip").read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
        m = re.match(r"LUK 15:(\d+) (.*)", line)
        if m and 11 <= int(m[1]) <= 32:
            out.append(m[2].replace("[", "").replace("]", "").strip())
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


def segments(text):
    text = re.sub(r"<[^>]+>|\{\{[^{}]*\}\}|'''?", " ", html.unescape(text))
    out = []
    for line in text.split("\n"):
        line = " ".join(line.split())
        if not line or re.match(r"(?i)(la )?parab|dialetto|pezz della", line):
            continue
        out += [s for s in sentences(line) if re.search(r"\w{2}", s)]
    return out


it, en = luke("ita1885"), luke("eng-kjv")
rows = []
for i, (title, parts) in enumerate(PAGES.items()):
    text = gzip.decompress((D / "raw" / f"{i}.wiki.gz").read_bytes()).decode()
    text = text[text.index("}}", text.index("Intestazione")) + 2:]
    if None in parts:
        chunks = {None: text}
    else:
        bits = re.split(r"^'''([^']+)'''\s*$", text, flags=re.M)
        chunks = {bits[k].strip(): bits[k + 1] for k in range(1, len(bits) - 1, 2)}
    for key, (lang, group) in parts.items():
        segs = segments(chunks.get(key, ""))
        for xs, js in lexalign(segs, it):
            x, y = " ".join(xs), " ".join(it[j] for j in js)
            if dice(x, y) < 0.25 or not 0.5 <= len(x) / len(y) <= 2:
                continue
            rows.append((lang, x, "it", y, "", 0, group))
            rows.append((lang, x, "en", " ".join(en[j] for j in js), "", 0, group))
write(D, rows)
