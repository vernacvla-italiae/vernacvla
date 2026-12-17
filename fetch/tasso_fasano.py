"""Lo Tasso napoletano: the Gerusalemme liberata in the Neapolitan of Gabriele Fasano (1689; Napoli, Porcelli,
1786 edition, 2 volumes, Google Books scans on the Internet Archive) aligned by octave with Tasso's text
proofread on it.wikisource; public domain, the Wikisource transcription CC BY-SA 4.0.

    python fetch/tasso_fasano.py <data> [--download]

Fasano translates octave by octave, so each canto of the Neapolitan has the same octaves as Tasso's, plus
the "Argomiento" that renders the argument printed before the canto. The Neapolitan comes from the OCR
(djvu.txt): an octave starts at a line "N." whose number the OCR often misreads or drops, so the text
between two such lines is cut into octaves only when it has 8, 16, 24 ... verse lines (or 7 for one
octave that lost a line); page heads, catchwords and the other segments are dropped. The octaves are
aligned in order with Tasso's (it.wikisource, "Gerusalemme liberata/Canto ...", parsed HTML) by dynamic
programming on letter-trigram overlap, and a link is kept when the number read in the OCR is within 2 of
Tasso's or when its two neighbours are kept and consecutive. Fasano's own dedication (I.4, to the
Neapolitan nobility instead of Alfonso d'Este) is left out. OCR errors stay in: clean=0, group = canto.
--download fetches the two OCR texts and the 20 cantos (one request a second) into raw/ (gzipped).
"""
import gzip, html, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
VOLUMES = {"bub_gb_AUhb1p9ugBEC": range(1, 11), "bub_gb_M4Z3u54rYtsC": range(11, 21)}
CANTI = ("primo secondo terzo quarto quinto sesto settimo ottavo nono decimo undicesimo dodicesimo tredicesimo "
         "quattordicesimo quindicesimo sedicesimo diciassettesimo diciottesimo diciannovesimo ventesimo").split()

START = re.compile(r"^\s*([0-9ioIlSsZzOtTgG]{1,3})\s*[.,\-·:]\s*(\S.*)$")
ARG = re.compile(r"rgom|rcom", re.I)
NOISE = re.compile(r"Digit|by\s+Go|Google|SALEMME|ompetu|^\W*CANTO\b|^\W*DELLA\b", re.I)
DIGITS = str.maketrans("ioIlSsZzOtTgG", "1011552201196")


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def verse(l):
    return len(re.findall(r"[A-Za-zÀ-ÿ’']{2,}", l)) >= 2 and sum(c.isalpha() for c in l) >= 10


def caps(l):
    letters = [c for c in l if c.isalpha()]
    return bool(letters) and sum(c.isupper() for c in letters) / len(letters) > 0.6


def nap_octaves(path):
    """[(number read or None, lines)] in book order; number 0 for an Argomiento."""
    segs, cur = [], None
    for l in gzip.open(path, "rt", encoding="utf-8", errors="replace"):
        l = l.strip()
        if not l:
            continue
        if ARG.search(l):
            cur = [0]
            segs.append(cur)
            continue
        if NOISE.search(l):
            continue
        m = START.match(l)
        if m and verse(m.group(2)):
            try:
                n = int(m.group(1).translate(DIGITS))
            except ValueError:
                n = None
            cur = [n, m.group(2)]
            segs.append(cur)
        elif cur is not None and verse(l) and not caps(l):
            cur.append(l)
    out = []
    for n, *ls in segs:
        ls = [l for l in ls if not caps(l)]
        if n == 0:
            if len(ls) in (7, 8):
                out.append((0, ls))
        elif len(ls) == 7:
            out.append((n, ls))
        elif len(ls) % 8 == 0:
            for k in range(0, len(ls), 8):
                out.append((None if n is None else n + k // 8, ls[k:k + 8]))
    return out


def roman(s):
    v = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
    return sum(-v[a] if v.get(b, 0) > v[a] else v[a] for a, b in zip(s, s[1:] + " "))


def ita_octaves(path):
    """{stanza number: lines} of a canto, 0 for the argument."""
    t = gzip.open(path, "rt", encoding="utf-8").read()
    t = re.sub(r'(?s)<style.*?</style>|<span class="numeroriga"[^>]*>.*?</span>', "", t)
    t = re.sub(r'(?s)<span class="numeropagina.*?</span></span></span>', "", t)
    t = re.sub(r'<span id="[^"]*" title="Àncora:[^"]*" class="Citazione">\s*([IVXLC]+)\.\s*</span>',
               lambda m: "\n§%d§\n" % roman(m.group(1)), t)
    t = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br[^>]*>|</p>|</div>", "\n", t)))
    lines = [l for l in (" ".join(x.split()) for x in t.split("\n")) if l]
    a = next(i for i, l in enumerate(lines) if l.startswith("ARGOMENTO"))
    c = next(i for i, l in enumerate(lines) if i > a and re.match(r"CANTO [A-ZÉ]+\.?$", l))
    out, cur = {0: lines[a + 1:c], 1: []}, 1
    for l in lines[c + 1:]:
        m = re.match(r"§(\d+)§$", l)
        if m:
            cur = int(m.group(1))
            out[cur] = []
        elif l != "FINE.":
            out[cur].append(l)
    for k, ls in out.items():  # a couplet repeated across a page break
        seen = set()
        out[k] = [l for l in ls if not (l in seen or seen.add(l))]
    return out


def tri(s):
    s = " ".join(re.sub(r"[^a-zà-ÿ ]", " ", s.lower()).split())
    return {s[i:i + 3] for i in range(len(s) - 2)}


def align(A, B, thr=0.12):
    """Monotone 1-1 links (i, j) maximising the sum of (trigram Jaccard - thr)."""
    ta, tb = [tri(" ".join(x)) for x in A], [tri(" ".join(x)) for x in B]
    n, m = len(A), len(B)
    S = [[0.0] * (m + 1) for _ in range(n + 1)]
    P = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        Si, Sp, Pi, a = S[i], S[i - 1], P[i], ta[i - 1]
        for j in range(1, m + 1):
            best, p = Sp[j], 1
            if Si[j - 1] > best:
                best, p = Si[j - 1], 2
            b = tb[j - 1]
            s = len(a & b) / (len(a | b) or 1) - thr
            if s > 0 and Sp[j - 1] + s > best:
                best, p = Sp[j - 1] + s, 3
            Si[j], Pi[j] = best, p
    i, j, res = n, m, []
    while i and j:
        p = P[i][j]
        if p == 3:
            res.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif p == 1:
            i -= 1
        else:
            j -= 1
    return res[::-1]


def tidy(s):
    """Stanza number and OCR debris at the start, stray symbols, the commonest OCR misreadings."""
    s = re.sub(r"^[^A-Za-zÀ-ÿ]*(?:[A-Za-z]\s*[.*•]\s*[\d.\s*•]+)?", "", s)
    s = re.sub(r"^[\wÀ-ÿ]{0,3}\s*\d+\s*[.\-*•,]*\s+|^[\wÀ-ÿ]{1,3}\s*[.\-]+\s*[\d.\-]*\s+", "", s)
    for _ in range(2):  # a leftover token of the misread number: "fi.'", "j2'.", "i", "io" before a capital
        tok, _, rest = s.partition(" ")
        if rest and (re.search(r"[^A-Za-zÀ-ÿ’']", tok) and len(tok) <= 5 or tok in set("ijlstxyIJ")
                     or tok in ("io", "jo", "oo", "iO", "jO", "to", "il", "ii", "ij") and rest[:1].isupper()):
            s = rest
    s = re.sub(r"[•■^*$<>»«‘\\|]+|(?<=\s)[.,;:](?=\s)", " ", s)
    s = re.sub(r"\b11\s*’\s*", "ll’", s)
    s = re.sub(r"\b1\s*’\s*", "l’", s)
    s = re.sub(r"\bLI’\s*", "Ll’", s)
    s = re.sub(r"(?<=[a-zà-ÿ,] )Io\b", "lo", s)
    return " ".join(re.sub(r"\s+([,;:.!?])", r"\1", s).split())


def rows(raw):
    for vol, canti in VOLUMES.items():
        nap = nap_octaves(raw / f"{vol}_djvu.txt.gz")
        ita = []
        for c in canti:
            for k, ls in sorted(ita_octaves(raw / f"canto{c:02d}.html.gz").items()):
                ita.append((c, k, ls))
        links = align([x[1] for x in nap], [x[2] for x in ita])
        good = [nap[i][0] is not None and abs(nap[i][0] - ita[j][1]) <= 2 for i, j in links]
        for t, (i, j) in enumerate(links):
            sandwiched = (0 < t < len(links) - 1 and good[t - 1] and good[t + 1]
                          and links[t - 1] == (i - 1, j - 1) and links[t + 1] == (i + 1, j + 1))
            c, k, ls = ita[j]
            if (good[t] or sandwiched) and (c, k) != (1, 4):
                yield "nap", tidy(" ".join(nap[i][1])), "it", " ".join(ls), "", 0, "canto%02d" % c


if __name__ == "__main__":
    out = data_dir() / "napoletano" / "tasso-fasano"
    raw = out / "raw"
    if "--download" in sys.argv:
        raw.mkdir(parents=True, exist_ok=True)
        for vol in VOLUMES:
            f = raw / f"{vol}_djvu.txt.gz"
            if not f.exists():
                f.write_bytes(gzip.compress(get(f"https://archive.org/download/{vol}/{vol}_djvu.txt")))
                time.sleep(1)
        for c, name in enumerate(CANTI, 1):
            f = raw / f"canto{c:02d}.html.gz"
            if not f.exists():
                page = urllib.parse.quote(f"Gerusalemme_liberata/Canto_{name}")
                js = json.loads(get("https://it.wikisource.org/w/api.php?action=parse&prop=text&format=json"
                                    f"&formatversion=2&page={page}"))
                f.write_bytes(gzip.compress(js["parse"]["text"].encode("utf-8")))
                time.sleep(1)
    write(out, rows(raw))
