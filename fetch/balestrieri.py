"""La Gerusalemme liberata travestita in lingua milanese of Domenico Balestrieri (Milano, 1772), Tasso's poem retold in
Milanese octave by octave, from the raw OCR text (not proofread) of the Collezione delle migliori opere scritte in
dialetto milanese (vol. 7) on the multilingual wikisource.org, aligned by octave with Tasso's Italian from
it.wikisource (the Firenze 1823 edition, read from the raw files of data/ligure/gerusalemme-zeneize, which
gerusalemme_zeneize.py downloads). The page of canto XII holds canto XIII again, so canto XII is left out. Canto I of
Ariosto's Orlando furioso in Milanese by Francesco Bellati (1773, reprinted in vol. 9 of the same Collezione, 1806),
also raw OCR on wikisource.org, is aligned the same way with the Italian of it.wikisource ("Orlando furioso (1928)").

    python fetch/balestrieri.py <data> [--download]

The OCR gives no stanza numbers: the verse lines are cut into octaves at the blank lines (a page break may split an
octave, the pieces are joined when they add up to 8 lines, an octave with lost or split lines is dropped).
Balestrieri adds and drops a few octaves, so the octaves are aligned by a monotone path that maximises the share of
shared word stems, and a pair on the path is kept only if its score beats the 3 octaves before and after it on both
sides. The argument printed before each canto is stanza 0. The OCR noise is partly removed (see tidy()), and an
octave in which letters mixed with digits remain is left out; the versions are free and burlesque: clean=0, group =
canto-stanza of the Italian.
"""
import gzip, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
import gerusalemme_zeneize as gz

DATA = data_dir()
D = DATA / "lombardo" / "balestrieri"
IT = DATA / "ligure" / "gerusalemme-zeneize" / "raw"
SKIP = {12}
GAIN, WIN = 0.12, 3

if "--download" in sys.argv:
    import json, time, urllib.parse, urllib.request
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for n in range(1, 21):
        f = D / "raw" / f"lmo{n:02d}.txt.gz"
        if f.exists():
            continue
        q = dict(action="parse", page=f"Gerusalemme liberata/{n:02d}", prop="wikitext", format="json", formatversion=2)
        time.sleep(1.1)
        r = urllib.request.urlopen(urllib.request.Request("https://wikisource.org/w/api.php?" + urllib.parse.urlencode(q), headers=gz.UA), timeout=120)
        f.write_bytes(gzip.compress(json.loads(r.read())["parse"]["wikitext"].encode()))
    f = D / "raw" / "bellati.txt.gz"
    if not f.exists():
        q = dict(action="parse", page="Orlando Furioso, cant 1", prop="wikitext", format="json", formatversion=2)
        time.sleep(1.1)
        r = urllib.request.urlopen(urllib.request.Request("https://wikisource.org/w/api.php?" + urllib.parse.urlencode(q), headers=gz.UA), timeout=120)
        f.write_bytes(gzip.compress(json.loads(r.read())["parse"]["wikitext"].encode()))
    f = D / "raw" / "ariosto01.html.gz"
    if not f.exists():
        f.write_bytes(gzip.compress(gz.parse("it", "Orlando furioso (1928)/Canto 1").encode()))


def octaves(name):
    t = gzip.decompress((D / "raw" / f"{name}.txt.gz").read_bytes()).decode()
    p = t[t.find("<poem>"):t.rfind("</poem>")]
    out, cur = [], []
    for b in re.split(r"\n\s*\n", p):
        ls = [l.strip() for l in b.split("\n")
              if len(re.findall(r"[a-zA-Z]", l)) > 8 and not l.strip().startswith(("<", "==", "[[", "Arg"))]
        if not ls:
            continue
        cur += ls
        if len(cur) == 8:
            out.append(" ".join(cur))
            cur = []
        elif len(cur) > 8:
            cur = []
    return out


def tidy(s):
    """The OCR misreadings that can be undone ("E1" for "El", "1'", "1/" and "V" for "l'", "eh'" for "ch'", "£" for
    "E") are corrected and the stray signs removed; None if letters mixed with digits remain."""
    s = s.replace("£", "E")
    s = re.sub(r"(?<![^\W\d_])E1(?![^\W_])", "El", s)
    s = re.sub(r"(?<![^\W\d_])1[’'/]", "l'", s)
    s = re.sub(r"(?<=\s)V(?=\s+[aeiouàèéìòóù])", "l'", re.sub(r"(?<![^\W\d_])eh'", "ch'", s))
    s = re.sub(r"(?<=\s)[\d§$*«»<>|^~]+(?=\s)|[*«»§<>|^~$%\\{}\[\]♦◆•■#¥€©°_„\"&/]", " ", s)
    s = re.sub(r"(?<=\s)[;']+(?=\s)", " ", s)
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    s = " ".join(s.split())
    return None if re.search(r"[^\W\d_]\d|\d[^\W\d_]", s) else s


def stems(s):
    return {x[:4] for x in re.sub(r"[^a-zà-ÿ ]", " ", s.lower()).split() if len(x) > 3}


def sim(a, b):
    A, B = stems(a), stems(b)
    return len(A & B) / max(1, min(len(A), len(B)))


def path(A, B):
    n, m = len(A), len(B)
    S = [[0.0] * (m + 1) for _ in range(n + 1)]
    P = [[None] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            best, arg = -1e9, None
            if i and S[i - 1][j] > best:
                best, arg = S[i - 1][j], (1, 0)
            if j and S[i][j - 1] > best:
                best, arg = S[i][j - 1], (0, 1)
            if i and j and S[i - 1][j - 1] + sim(A[i - 1], B[j - 1]) - GAIN > best:
                best, arg = S[i - 1][j - 1] + sim(A[i - 1], B[j - 1]) - GAIN, (1, 1)
            if arg:
                S[i][j], P[i][j] = best, arg
    out, i, j = [], n, m
    while i or j:
        di, dj = P[i][j]
        if di and dj:
            out.append((i - 1, j - 1))
        i, j = i - di, j - dj
    return out[::-1]


rows = []
WORKS = [(f"lmo{n:02d}", IT / f"it{n:02d}.html.gz", f"canto{n:02d}") for n in range(1, 21) if n not in SKIP]
WORKS.append(("bellati", D / "raw" / "ariosto01.html.gz", "furioso01"))
for name, itf, tag in WORKS:
    A = octaves(name)
    it = gz.stanzas(itf)
    ks = sorted(it)
    B = [it[k] for k in ks]
    kept = 0
    for i, j in path(A, B):
        s = sim(A[i], B[j])
        near = [sim(A[i], B[x]) for x in range(max(0, j - WIN), min(len(B), j + WIN + 1)) if x != j]
        near += [sim(A[y], B[j]) for y in range(max(0, i - WIN), min(len(A), i + WIN + 1)) if y != i]
        if s > max(near + [0]) and tidy(A[i]):
            rows.append(("lmo", tidy(A[i]), "it", B[j], "", 0, f"{tag}-{ks[j]}"))
            kept += 1
    print(tag, "lmo", len(A), "it", len(B), "kept", kept, file=sys.stderr)
write(D, rows)
