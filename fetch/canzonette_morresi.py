"""Verses of the folk songs of Morra De Sanctis (Avellino, Irpinia) collected by Gerardo Di Pietro
(Brani di canzonette popolari che si cantavano in Morra De Sanctis, 2016, an extract of the appendix
of his dictionary), each with the author's Italian version, from the OCR of the booklet on the
Internet Archive. Irpinian goes under nap.

    python fetch/canzonette_morresi.py <data> [--download]

The booklet prints each stanza and then its Italian version, line by line, between paragraphs of
comment in Italian; in a few pages the two columns of the layout are interleaved. Lines longer than a
verse are taken as comment and dropped; the others are told Morrese or Italian by function words and
endings (Morrese -u, ju, lu, re, nu, ca, pe, cu, de; Italian -o, il, di, che, per, con), and the two
sequences are aligned in order by dynamic programming on letter trigrams (the two sides are cognate),
keeping only one-to-one links whose similarity passes a threshold and whose lengths agree (this drops
most lines of the prose tale near the end, whose two versions wrap at different words). group = song (a run of verses
between two comments). clean=0.
"""
import gzip, os, re, sys, unicodedata, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "canzonette-morresi")
ID = "canzonettepopolarimorresi."
NAME = "Canzonette%20popolari%20morresi._djvu.txt"
RAW = os.path.join(D, "raw", "canzonette_morresi.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{NAME}", headers=UA)
    gzip.open(RAW, "wb").write(urllib.request.urlopen(req, timeout=120).read())

WORD = re.compile(r"[^\W\d_]+", re.U)
MOR = set("ju iu lu ru re nu nun ngi nge ngè ca pe cu de stu ssu quiddru quéddra quiddri chiù mmé mé "
          "té sì so tèngu vogliu mamma".split())
ITA = set("il lo gli i di del della dello dei degli delle al alla ai dal dalla nel nella che per con un "
          "una uno non io questo questa quello quella sono più mio tuo suo".split())
MAX_VERSE = 48


def lean(line):
    m = i = 0
    for w in WORD.findall(line.lower()):
        if w in MOR or (len(w) > 2 and w.endswith("u") and w not in ("più", "giù", "su", "tu")) or "ddr" in w:
            m += 1
        elif w in ITA or (len(w) > 2 and w.endswith("o")):
            i += 1
    return m - i


def grams(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = " " + re.sub(r"[^a-z ]", "", s) + " "
    return {s[k:k + 3] for k in range(len(s) - 2)}


def sim(a, b):
    ga, gb = grams(a), grams(b)
    return 2 * len(ga & gb) / (len(ga) + len(gb) or 1)


def align(dia, ita):
    """Monotonic 1-1 / 1-0 / 0-1 alignment maximising trigram similarity; returns the 1-1 links."""
    n, m = len(dia), len(ita)
    S = [[0.0] * (m + 1) for _ in range(n + 1)]
    B = [[None] * (m + 1) for _ in range(n + 1)]
    for a in range(n + 1):
        for b in range(m + 1):
            if a == b == 0:
                continue
            best = (-1e9, None)
            if a and b:
                s = sim(dia[a - 1][1], ita[b - 1][1])
                best = max(best, (S[a - 1][b - 1] + s - 0.15, "d"))
            if a:
                best = max(best, (S[a - 1][b], "a"))
            if b:
                best = max(best, (S[a][b - 1], "b"))
            S[a][b], B[a][b] = best
    links, a, b = [], n, m
    while a or b:
        t = B[a][b]
        if t == "d":
            links.append((dia[a - 1], ita[b - 1]))
            a, b = a - 1, b - 1
        elif t == "a":
            a -= 1
        else:
            b -= 1
    return links[::-1]


text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
song, dia, ita = 0, [], []
for ln in text.split("\n"):
    s = " ".join(ln.split()).strip()
    if not s or re.fullmatch(r"[\d\W]+", s) or s.isupper():
        continue
    if len(s) > MAX_VERSE:
        song += 1                     # a comment: the verses after it belong to another song
        continue
    s = re.sub(r"^11 ", "Il ", s)     # the OCR reads "Il" at the start of a line as "11"
    lv = lean(s)
    if lv > 0:
        dia.append((song, s))
    elif lv < 0:
        ita.append((song, s))
rows = []
for (sd, d), (si, i) in align(dia, ita):
    nd, ni = len(WORD.findall(d)), len(WORD.findall(i))
    if abs(sd - si) <= 1 and sim(d, i) >= 0.33 and d.lower() != i.lower() and abs(nd - ni) <= 2 \
            and 0.7 <= len(d) / len(i) <= 1.45:
        rows.append(("nap", d.strip(" ,;."), "it", i.strip(" ,;."), "", 0, f"canzone-{sd}"))
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
