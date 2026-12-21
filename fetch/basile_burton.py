"""G. B. Basile, Lo cunto de li cunti (Neapolitan, Gutenberg 77385-6, the files of napoletano/basile-croce/raw)
aligned with the English translation of Sir Richard Burton (Il Pentamerone; or, The Tale of Tales, London, Henry
and Co., 1893; reprint New York, Boni and Liveright, 1927), from the OCR of the reprint on the Internet Archive.
Public domain (Basile, 1634-36; Burton, 1821-1890).

    python fetch/basile_burton.py <data> [--download]

Burton's tales are found by the line "Of the <ordinal> Day" under each heading (50 of them, 10 a day; the tenth of
the fifth day is the end of the frame story, Basile's "Scompetura", as in basile-croce). The argument in capitals
after the heading is paired with Basile's argument; the rest of the tale, up to the next heading or to the eclogue
that closes a day, is aligned by clause length (fetch/_align.py) with a bonus for shared names and Latin words;
since Burton condenses and reorders, only the chunks that this alignment and the plain one of _align.align_chunks
agree on, at most 200 characters long, are kept (see sure()). Running heads, page numbers and lines in capitals are
dropped, words broken at the end of a line are joined (also in the arguments, keeping compounds such as
"myrtle-tree"), and the arguments are put in sentence case with the names of the characters capitalised. Burton
translates closely but with archaic English and the OCR has errors, so clean=0; group = day.tale. --download
fetches the OCR into raw/burton.txt.gz.
"""
import gzip, re, sys, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import CLAUSE, FINAL, LOOSE, _cost, align_chunks

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://archive.org/download/ilpentameroneort0000basi/ilpentameroneort0000basi_djvu.txt"
DAY = {w: i + 1 for i, w in enumerate("first second third fourth fifth".split())}
ANCHOR = re.compile(r"^\s*of the (\w+) day\.?\s*$", re.I)
STOP = re.compile(r"^\s*(?:ECLOGUE\b(?!.*\d)|END OF THE)")
NOISE = re.compile(r"DIVERSION|ECLOGUE|^\W*\d+\W*$|^\W{0,3}$")
ROMAN = {r: i + 1 for i, r in enumerate("I II III IV V VI VII VIII IX X".split())}


def caps(l):
    letters = [c for c in l if c.isalpha()]
    return len(letters) >= 3 and sum(c.isupper() for c in letters) / len(letters) > 0.8


VOCAB = set()                                         # lowercase words of the OCR, filled by burton()


def join(lines):
    """Lines joined, with words broken at the end of a line ("daugh-", "ter"; "WILL~", "ING" in the arguments)
    joined again, unless the joined word never occurs and the hyphenated one does ("myrtle-tree")."""
    text = ""
    for l in lines:
        l = l.strip()
        m = re.search(r"(\w+)[-~]$", text)
        if m and l[:1].isalpha():
            w = re.match(r"\w+", l).group(0)
            joined, hyph = (m.group(1) + w).lower(), (m.group(1) + "-" + w).lower()
            text = text[:-1] + ("-" if joined not in VOCAB and hyph in VOCAB else "") + l
        else:
            text += " " + l
    return " ".join(text.split())


def sentence_case(a, body):
    """An argument printed in capitals, in sentence case: a capital after each full stop, and the names of the
    characters (words found capitalised but never lowercase inside a sentence of the tale) capitalised again."""
    lower = set(re.findall(r"\b[a-z]+\b", body))
    names = {w for w in re.findall(r"(?<=[a-z,;] )[A-Z][a-z]+", body) if w.lower() not in lower}
    a = re.sub(r"\b[a-z]+\b", lambda m: m.group(0).capitalize() if m.group(0).capitalize() in names else m.group(0),
               a.lower())
    return re.sub(r"(^|[.!?] [“‘\"']?)([a-z])", lambda m: m.group(1) + m.group(2).upper(), a)


def burton(raw):
    lines = gzip.decompress(raw.read_bytes()).decode("utf-8").splitlines()
    VOCAB.update(re.findall(r"[\w-]+", "\n".join(lines).lower()))
    anchors = [(i, m.group(1).lower()) for i, l in enumerate(lines) if (m := ANCHOR.match(l))]
    out, seen = {}, {}
    for n, (i, day) in enumerate(anchors):
        d = DAY[day]
        seen[d] = seen.get(d, 0) + 1
        end = anchors[n + 1][0] if n + 1 < len(anchors) else len(lines)
        arg, body, in_arg = [], [], True
        for l in lines[i + 1:end]:
            if STOP.match(l):
                break
            if NOISE.search(l):
                continue
            if caps(l):
                if in_arg:
                    arg.append(l)
                continue
            in_arg = in_arg and not l.strip()
            body.append(l)
        b = re.sub(r"\b([A-Z]{2,})(?= [a-z])", lambda m: m.group(1).capitalize(), join(body))  # "THE wife"
        out[(d, seen[d])] = (sentence_case(join(arg), b), b)
    return out


NAME = re.compile(r"(?<=[^.!?«“‘'\s] )[A-ZÀ-Ý][a-zà-ÿ’']{2,}")
BONUS = 1.5


def anchors(clauses):
    """The anchors of each clause: proper names (capitalised words not opening a sentence) by their first three
    letters, and words of 6 letters or more by their first four, which catch the Latin words that Neapolitan and
    English share ("compassione", "compassion"; "grammatica", "grammar")."""
    out = []
    for c in clauses:
        names = {"N" + w[:3].lower() for w in NAME.findall(" " + c[1:]) if w.lower() not in STOPCAPS}
        words = {"W" + strip(w)[:4] for w in re.findall(r"[^\W\d_]{6,}", c.lower())}
        out.append(names | words)
    return out


def strip(w):
    return unicodedata.normalize("NFKD", w).encode("ascii", "ignore").decode()


STOPCAPS = set("the and but then now so when signore segnore rrè re prencepe king prince queen regina "
               "lord sole sun cielo heaven ammore love fortuna fortune dio god".split())


def gale_church_anchored(a, b, beads=LOOSE):
    """Gale and Church over clauses, with a bonus for each proper name a bead shares on both sides, so that the
    names of the characters keep the two texts in step where Burton condenses or expands."""
    la, lb = [len(x) for x in a], [len(x) for x in b]
    na, nb = anchors(a), anchors(b)
    c = sum(lb) / max(sum(la), 1)
    inf = float("inf")
    D = [[inf] * (len(b) + 1) for _ in range(len(a) + 1)]
    B = [[None] * (len(b) + 1) for _ in range(len(a) + 1)]
    D[0][0] = 0.0
    for i in range(len(a) + 1):
        for j in range(len(b) + 1):
            for di, dj in beads:
                if (i or j) and i >= di and j >= dj and D[i - di][j - dj] < inf:
                    shared = set().union(*na[i - di:i]) & set().union(*nb[j - dj:j])
                    v = (D[i - di][j - dj] + _cost(sum(la[i - di:i]), sum(lb[j - dj:j]), c, (di, dj), beads)
                         - BONUS * len(shared))
                    if v < D[i][j]:
                        D[i][j], B[i][j] = v, (di, dj)
    out, i, j = [], len(a), len(b)
    while i or j:
        di, dj = B[i][j]
        out.append((a[i - di:i], b[j - dj:j]))
        i, j = i - di, j - dj
    return out[::-1]


def align(ta, tb, max_len=300):
    """Clauses aligned, merged back into chunks that end a sentence on both sides (as _align.align_chunks)."""
    ca = [x for x in CLAUSE.split(ta) if x]
    cb = [x for x in CLAUSE.split(tb) if x]
    xa, xb = [], []
    for ga, gb in gale_church_anchored(ca, cb):
        if not ga or not gb:
            xa, xb = [], []
            continue
        xa += ga
        xb += gb
        ja, jb = " ".join(xa), " ".join(xb)
        if (FINAL.search(ja) and FINAL.search(jb)) or min(len(ja), len(jb)) > max_len:
            yield ja, jb
            xa, xb = [], []


def sure(t, r):
    """Long chunks are where Burton condenses or reorders, and the alignment drifts: only short chunks are kept,
    with the English 0.6 to 1.8 times as long as the Neapolitan, ending both as questions or both not, and none
    from the eclogues (speakers "Fab.", "Jac.")."""
    if max(len(t), len(r)) > 200 or re.search(r"\b[A-Z][a-z]{1,3}\. [A-Z]", t):
        return False
    if not 0.6 <= len(r) / len(t) <= 1.8:            # one side much longer: a clause missed or added
        return False
    return t.rstrip(" ’'\"”»").endswith("?") == r.rstrip(" ’'\"”»").endswith("?")


def basile(raw):
    """{(day, tale): (argument, text)} of the Neapolitan, with the tale headings of basile_croce.py."""
    files = ["77385-0.txt", "77386-0.txt"]
    lines = [l for f in files for l in (raw / f).read_text(encoding="utf-8").splitlines()]
    end = re.compile(r"^\s*(EGROCA|EGLOGA|NOTE:|\*\*\* END|[A-Z]+ JORNATA|SCOMPETURA\.$)")
    out, cur = {}, None
    for line in lines:
        if line.startswith("SCOMPETURA DE LO CUNTO"):
            cur = (5, 10)
            out[cur] = []
            continue
        m = re.match(r"TRATTENEMIENTO ([IVX]+) De la Jornata (Primma|[IVX]+)", line)
        if m:
            cur = (ROMAN.get(m.group(2), 1), ROMAN[m.group(1)])
            out[cur] = []
            continue
        if end.match(line):
            cur = None
        elif cur:
            out[cur].append(line)
    res = {}
    for k, ls in out.items():
        pars = [re.sub(r"\[\d+\]|\[Illustrazione[^\]]*\]|_", "", p) for p in re.split(r"\n\s*\n", "\n".join(ls))]
        pars = [" ".join(p.split()) for p in pars if p.strip() and not p.strip().isupper()]
        res[k] = (pars[0], " ".join(pars[1:]))
    return res


if __name__ == "__main__":
    data = data_dir()
    out = data / "napoletano" / "basile-burton"
    raw = out / "raw" / "burton.txt.gz"
    if "--download" in sys.argv:
        raw.parent.mkdir(parents=True, exist_ok=True)
        raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(URL, headers=UA),
                                                             timeout=300).read()))
    en, nap = burton(raw), basile(data / "napoletano" / "basile-croce" / "raw")
    print(len(en), len(nap), sorted(set(en) ^ set(nap)), file=sys.stderr)
    rows = []
    for k in sorted(set(en) & set(nap)):
        (ea, et), (na, nt) = en[k], nap[k]
        plain = set(align_chunks(nt, et))
        pairs = ([(na, ea)] if ea else []) + [p for p in align(nt, et) if p in plain and sure(*p)]
        rows += [("nap", t, "en", r, "", 0, "%d.%d" % k) for t, r in pairs]
    write(out, rows)
