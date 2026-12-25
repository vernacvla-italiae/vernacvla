"""Il Goffredo del signor Torquato Tasso travestito alla rustica bergamasca by Carlo Assonica (Venezia, 1670; 2nd
edition 1674): Tasso's Gerusalemme liberata retold octave by octave in rustic Bergamasque, printed facing Tasso's
octaves, from the OCR of the two Google scans on the Internet Archive, paired with the octaves of Tasso's Italian from
it.wikisource (the Firenze 1823 edition, read from the raw files of data/ligure/gerusalemme-zeneize, which
gerusalemme_zeneize.py downloads). lombardo/traduzioni-wikisource has only the argument and 11 octaves of canto I.

    python fetch/assonica_goffredo.py <data> --download     # the OCR of the two copies, then the pairs
    python fetch/assonica_goffredo.py <data>

The OCR is cut into blocks at the lines with fewer than 12 letters (stanza numbers, running heads); blocks of 8, 16 or
24 lines are octaves, blocks dense in small numbers are the footnotes that gloss the Bergamasque words in Italian and
are dropped, and any other block is broken. An octave whose letter trigrams match an octave of Tasso (Jaccard >= 0.3,
the long s read as s) is one of the Italian octaves printed in the book, the others are Bergamasque. The book prints
a page of Tasso and then the page of Bergamasque that renders it, so a run of Bergamasque octaves renders the
octaves from the first key of the Tasso run before it to the key before the Tasso run after it; the run is used only
when it has exactly as many octaves as that window (at most 8), and is paired in order. A broken block between them
voids the window. When both copies give an octave, the two readings must agree (ratio >= 0.75 on the letters; the
1674 edition revises a few octaves of canto I) and the one with fewer OCR artefacts is kept. Cleaning: the footnote
calls (digits) and stray signs are removed, "'1" and "'I" are read as "'l", "eh" as "ch", a lone "c" as "e", "(T"
as "ss", the long s read as f is put back before a consonant that cannot follow f ("Lancaftr", "fpada") and, before
a vowel, when the word with s is known from the Bergamasque and Brescian sources of data/lombardo or from Tasso and
the word with f is not (likewise "fl", "ff", "if" read for "st" or "ss", and e read as c between consonants); an
octave with a word broken at a line end, or that still has a capital or a digit inside a word or more than two words
with impossible clusters, is left out. The Bergamasque is a burlesque travesty, free in places, and the OCR keeps
misread letters: clean=0, group = canto-stanza of Tasso.
"""
import collections, difflib, gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
import gerusalemme_zeneize as gz

DATA = data_dir()
D = DATA / "lombardo" / "assonica-goffredo"
IT = DATA / "ligure" / "gerusalemme-zeneize" / "raw"
COPIES = ["bub_gb_cxCdS1VBKVsC", "bub_gb_M3lgCg5zTXQC"]          # 1670, 1674
LEX = ["tiraboschi", "tiraboschi-proverbi", "tiraboschi-equivalenti", "melchiori", "rosa-proverbi",
       "scaramella-bresciano", "bonaparte-matteo", "samarani-cremasco"]

if "--download" in sys.argv:
    import time
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for c in COPIES:
        f = D / "raw" / f"{c}_djvu.txt.gz"
        if not f.exists():
            u = f"https://archive.org/download/{c}/{c}_djvu.txt"
            f.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=gz.UA)).read()))
            time.sleep(1.1)

tasso = {n: gz.stanzas(IT / f"it{n:02d}.html.gz") for n in range(1, 21)}
ORDER = [(c, k) for c in range(1, 21) for k in sorted(tasso[c])]
POS = {ck: i for i, ck in enumerate(ORDER)}


def tri(s):
    s = re.sub(r"[^a-z]", "", s.lower().replace("ſ", "s").replace("f", "s").replace("u", "v"))
    return {s[i:i + 3] for i in range(len(s) - 2)}


TRI = [tri(tasso[c][k]) for c, k in ORDER]
INV = collections.defaultdict(list)
for i, t in enumerate(TRI):
    for g in t:
        INV[g].append(i)


def tasso_key(o):
    """The position in ORDER of the Tasso octave that o reproduces, or None."""
    a, c = tri(o), collections.Counter()
    for g in a:
        c.update(INV[g])
    if not c:
        return None
    i = max(c, key=lambda i: c[i] / (len(a) + len(TRI[i]) - c[i]))
    return i if c[i] / (len(a) + len(TRI[i]) - c[i]) >= 0.3 else None


def items(copy):
    text = gzip.open(D / "raw" / f"{copy}_djvu.txt.gz", "rt", encoding="utf-8", errors="replace").read()
    blocks, cur = [], []
    for l in (" ".join(l.split()) for l in text.split("\n")):
        if not l:
            continue
        if sum(c.isalpha() for c in l) < 12:
            if cur:
                blocks.append(cur)
            cur = []
        else:
            cur.append(l)
    blocks.append(cur)
    out = []
    for b in blocks:
        if len(b) % 8 == 0 and len(b) <= 24:
            for i in range(0, len(b), 8):
                o = b[i:i + 8]
                k = tasso_key(" ".join(o))
                out.append(("B", o) if k is None else ("T", k))
        elif sum(len(re.findall(r"(?<!\w)\d{1,2}(?!\w)", l)) for l in b) >= len(b) or re.search(r"CANTO", b[0]):
            continue                                       # footnotes, canto headings
        else:
            out.append(("X",))
    return out


def align(its):
    runs = []
    for it in its:
        if runs and runs[-1][0] == it[0]:
            runs[-1][1].append(it)
        else:
            runs.append((it[0], [it]))
    out = {}
    for i, (kind, run) in enumerate(runs):
        if kind != "B" or i == 0 or i + 1 == len(runs) or runs[i - 1][0] != "T" or runs[i + 1][0] != "T":
            continue
        tk = [x[1] for x in runs[i - 1][1]]
        a, c = tk[0], runs[i + 1][1][0][1]
        if tk == sorted(tk) and all(a <= x < c for x in tk) and c - a == len(run) <= 8:
            for j, (_, o) in enumerate(run):
                out[ORDER[a + j]] = o
    return out


def lexicon():
    words = collections.Counter()
    for n in LEX:
        for p in (DATA / "lombardo" / n / "pairs.tsv",):
            if p.exists():
                for line in open(p, encoding="utf-8"):
                    f = line.split("\t")
                    if f[0] in ("lmo_east", "lmo"):
                        words.update(re.findall(r"[a-zàèéìòóùü]+", f[1].lower()))
    for c in tasso:
        for v in tasso[c].values():
            words.update(re.findall(r"[a-zàèéìòóùü]+", v.lower()))
    return words


WORDS = lexicon()
BADF = re.compile(r"f(?=[bcdgkmnpqstvxz])", re.I)      # f before these is the long s ("ft", "fp", "fc", "fm")


def unf(w):
    """The long s read as f, and e read as c between consonants ("pcnsèt"), put back where that gives a known word."""
    w = BADF.sub(lambda m: "s" if m[0] == "f" else "S", w)
    lw = w.lower()
    if lw in WORDS:
        return w
    fs = [i for i, ch in enumerate(lw) if ch == "f" and i < len(lw) - 1]
    cs = [m.start() + 1 for m in re.finditer(r"(?=[bdfgkmnpqstvz]c[bdfgkmnpqstvz])", lw)]
    for a, b in (("fl", "st"), ("fl", "ss"), ("ff", "ss"), ("if", "ss")):
        for m in re.finditer(a, lw):
            t = lw[:m.start()] + b + lw[m.end():]
            if t in WORDS:
                return "".join(t[i].upper() if w[i].isupper() else t[i] for i in range(len(w)))
    for pos, new in ((fs, "s"), (cs, "e")):
        for sub in ([pos] if len(pos) > 1 else []) + [[i] for i in pos]:
            t = "".join(new if i in sub else ch for i, ch in enumerate(lw))
            if t in WORDS:
                return "".join(t[i].upper() if w[i].isupper() else t[i] for i in range(len(w)))
    return w


def tidy(o):
    s = " / ".join(o)
    s = re.sub(r"[’`‘]", "'", s)
    if re.search(r"\(\s?\w+[.,;:?!]?\s*(?:/|$)|\w-\s*(?:/|$)", s):
        return None                         # a word broken at the line end, its tail printed after a bracket
    s = re.sub(r"'\s?[17I](?![\w])", "'l", s)
    s = re.sub(r"\(T|fT", "ss", s)
    s = re.sub(r"(?<![^\W\d_])eh(?![^\W\d_])", "ch", s)
    s = re.sub(r"(?<![^\W\d_])c(?![^\W\d_'])", "e", s)
    s = re.sub(r"(?<!\S)[\d*•■»«°^~_|\\{}<>%$#@&]+(?!\S)|[*•■»«°^~_|\\{}<>%$#@&\"]", " ", s)
    s = re.sub(r"(?<=\s)[.,;:'!]+(?=\s)", " ", s)
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    s = " ".join(unf(w) for w in s.split())
    s = s.replace(" / ", "\n")
    lines = [l.strip(" ,'") for l in s.split("\n")]
    if len(lines) != 8 or any(sum(c.isalpha() for c in l) < 10 for l in lines):
        return None
    t = " ".join(lines)
    if re.search(r"\d|[a-zà-ÿ][A-Z]|/", t):
        return None
    odd = [w for w in re.findall(r"[^\W\d_]+", t)
           if re.search(r"(?i)[^aeiouàèéìòóùüy]{4}|ii|rn[^aeiou]|[bdfgkmnpqstvz]c[bdfgkmnpqstvz]"
                        r"|^[^aeiouàèéìòóùüy]{3,}$", w)]
    return t if len(odd) <= 2 else None


def artefacts(o):
    t = " ".join(o)
    return len(re.findall(r"\d|[^\w\s',.;:!?()-]|[a-zà-ÿ][A-Z]", t))


if __name__ == "__main__":
    al = [align(items(c)) for c in COPIES]
    rows, stats = [], collections.Counter()
    for ck in ORDER:
        rd = [a[ck] for a in al if ck in a]
        if not rd:
            continue
        if len(rd) == 2:
            nz = [re.sub(r"[^a-zà-ÿ]", "", " ".join(r).lower()) for r in rd]
            if difflib.SequenceMatcher(None, nz[0], nz[1], autojunk=False).ratio() < 0.75:
                stats["disagree"] += 1
                continue
            rd.sort(key=artefacts)
        t = next((x for x in map(tidy, rd) if x), None)
        if not t:
            stats["noisy"] += 1
            continue
        stats["kept"] += 1
        rows.append(("lmo_east", t, "it", tasso[ck[0]][ck[1]], "", 0, f"canto{ck[0]:02d}-{ck[1]}"))
    print(dict(stats), "octaves", len(ORDER), file=sys.stderr)
    write(D, rows)
