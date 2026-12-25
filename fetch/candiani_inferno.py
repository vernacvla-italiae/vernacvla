"""Dante's Inferno in Milanese by Francesco Candiani (L'Inferno di Dante esposto in dialetto milanese, Milano,
1860), from the OCR of the University of California copy (Google scan) on the Internet Archive, aligned with
Dante's text of it.wikisource.

    python fetch/candiani_inferno.py <data> [--download]

Candiani renders the cantos in six-line stanzas (ABABCC), freely and with additions, so a stanza covers one to
three of Dante's tercets (about 1.3 on average). The stanzas of a canto are cut from the OCR (blocks of verse lines
between page furniture, the halves of a stanza split by a page break joined again), and the tercets of the canto
are shared out among them by a monotone alignment that maximises the letter-trigram overlap of the cognates
(each stanza takes 1-3 consecutive tercets, each tercet goes to one stanza). Pairs whose overlap is low (most of
them a stanza of Candiani's own additions or an alignment slip) are left out. Verse, free rendering, OCR errors
(the commonest, "Tè" for "l'è" and "'1" for "'l", corrected) left in: clean=0, group = canto.
"""
import gzip, math, os, re, sys, time, unicodedata, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "lombardo", "candiani-inferno")
RAW = os.path.join(D, "raw")
ID = "linfernodidante01candgoog"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ROMAN = "I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX XXI XXII XXIII XXIV XXV XXVI " \
        "XXVII XXVIII XXIX XXX XXXI XXXII XXXIII XXXIV".split()
MIN_SIM = 0.14


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read()


if "--download" in sys.argv:
    os.makedirs(RAW, exist_ok=True)
    with gzip.open(os.path.join(RAW, ID + "_djvu.txt.gz"), "wb") as f:
        f.write(get(f"https://archive.org/download/{ID}/{ID}_djvu.txt"))
    for i, r in enumerate(ROMAN, 1):
        time.sleep(1.1)
        with gzip.open(os.path.join(RAW, "ita_%d.wiki.gz" % i), "wb") as f:
            f.write(get("https://it.wikisource.org/w/index.php?title=Divina_Commedia/Inferno/Canto_%s&action=raw" % r))

HEAD = re.compile(r"^\W*[CG][AÀ]['N]+[TI]\b|^C[AÀ]'?N[tT]\b")


def is_verse(l):
    return sum(c.isalpha() for c in l) >= 8 and not re.match(r"(?i)dante\W+inferno", l)


def cantos():
    """The 34 cantos of Candiani, each a list of stanzas (lists of lines)."""
    L = [" ".join(l.split()) for l in
         gzip.open(os.path.join(RAW, ID + "_djvu.txt.gz"), "rt", encoding="utf-8").read().split("\n")]
    start = [i for i, l in enumerate(L) if HEAD.match(l) and len(l) < 30]
    end = next(i for i, l in enumerate(L) if l.startswith("ERRATA"))
    assert len(start) == 34, len(start)
    out = []
    for k, s in enumerate(start):
        blocks = [[]]
        for l in L[s + 1:(start[k + 1] if k + 1 < len(start) else end)]:
            if is_verse(l):
                blocks[-1].append(l)
            elif blocks[-1]:
                blocks.append([])
        stanzas = []
        for b in filter(None, blocks):
            if stanzas and len(stanzas[-1]) < 6 and len(stanzas[-1]) + len(b) <= 7:
                stanzas[-1] += b                      # a stanza split by a page break
            else:
                stanzas.append(b)
        out.append(stanzas)
    return out


def template(m):
    name, *a = m.group(1).split("|")
    if name.strip() in ("§", "AutoreCitato", "Ac"):
        return a[-1] if len(a) > 1 or name.strip() != "§" else ""   # {{§|anchor}} is only an anchor
    return a[1] if name.strip() == "§§/Tc" and len(a) > 1 else ""


def tercets(c):
    src = gzip.open(os.path.join(RAW, "ita_%d.wiki.gz" % c), "rt", encoding="utf-8").read()
    poem = re.search(r"<poem>(.*?)</poem>", src, re.S).group(1)
    while "{{" in poem:
        new = re.sub(r"\{\{([^{}]*)\}\}", template, poem)
        if new == poem:
            break
        poem = new
    poem = re.sub(r"<ref.*?</ref>|<[^>]+>|''+", "", poem)
    poem = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", poem)
    ls = [l.strip() for l in poem.splitlines() if sum(ch.isalpha() for ch in l) >= 3]
    t = [ls[i:i + 3] for i in range(0, len(ls) - 1, 3)]
    if len(ls) % 3 == 1:
        t[-1].append(ls[-1])                          # the last line of the canto joins the last tercet
    return [" ".join(x).replace("’", "'") for x in t]


def grams(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = re.sub(r"[^a-z ]", "", s.replace("oeu", "o").replace("ceu", "o"))
    g = set()
    for w in s.split():
        if len(w) >= 4:
            w = w[:5]
            g |= {w[i:i + 3] for i in range(len(w) - 2)}
    return g


def sim(a, b):
    A, B = grams(a), grams(b)
    return len(A & B) / math.sqrt(len(A) * len(B) + 1)


def align(st, te):
    n, m, NEG = len(st), len(te), -1e9
    S = [[NEG] * (m + 1) for _ in range(n + 1)]
    B = [[0] * (m + 1) for _ in range(n + 1)]
    S[0][0] = 0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            for k in (1, 2, 3):
                if j >= k and S[i - 1][j - k] > NEG:
                    v = S[i - 1][j - k] + sim(st[i - 1], " ".join(te[j - k:j])) - 0.08 * (k == 3)
                    if v > S[i][j]:
                        S[i][j], B[i][j] = v, k
    if S[n][m] <= NEG:
        return []
    out, i, j = [], n, m
    while i:
        k = B[i][j]
        out.append((st[i - 1], " ".join(te[j - k:j])))
        i, j = i - 1, j - k
    return out[::-1]


def clean(s):
    s = s.replace("’", "'").replace("£1 ", "El ").replace("£ ", "E ").replace("^", "")
    s = re.sub(r"(?<![\w'])[TVYF] ?'?[èé]\b", "l'è", s)        # the OCR reads "l'è" as "Tè", "Ve", "V è"
    s = re.sub(r"(?<=\s)'1\b|(?<=\w')1\b", "l", s)          # and "'l" as "'1"
    return re.sub(r"\s+([,;:.!?])", r"\1", s)


def rows():
    for c, stz in enumerate(cantos(), 1):
        st = [" / ".join(clean(l) for l in x) for x in stz if len(x) >= 5]
        for a, b in align(st, tercets(c)):
            if sim(a, b) >= MIN_SIM and not re.search(r"[■{}\[\]<>*%$&#@~\\|]", a):
                yield "lmo", a, "it", b, "", 0, "canto%02d" % c


if __name__ == "__main__":
    counts = write(D, rows())
    print(counts, "->", os.path.join(D, "pairs.tsv"))
