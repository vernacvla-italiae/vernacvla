"""Dar Fòldjo, the news bulletin of the Comune and the Kulturinstitut of Lusérn in Cimbrian, Italian and German
(mediateca.istitutocimbro.it, PDF issues 2000-2025); owner Comune di Luserna / Kulturinstitut Lusérn, no license
stated, research use only.

    python fetch/foldjo.py <data> [--download]

Only the pdftotext output of each issue is kept (gzipped). Each paragraph is labelled Cimbrian, Italian or
German by counts of function words; the Cimbrian and the Italian paragraphs, in reading order, are joined into
two streams, split into sentences and aligned by length (Gale and Church, in a band around the diagonal since
an issue holds the same articles in the same order in each language). The layout (columns, captions, pull
quotes) moves sentences around and many Cimbrian articles are summaries rather than translations, so a bead is
kept only if its cost is low, a neighbouring bead is low too, the numbers of the two sides agree, and enough of
its Cimbrian words have a likely translation on the Italian side: identical words and names, a shared prefix of 5
letters, or word pairs associated (Dice >= 0.25, seen twice) in the other Cimbrian - Italian sources
(trento, zimbarbort, kulturinstitut, treffan). Only issues with at least 20 such beads and a median share
>= 0.25 are kept (translated issues; in practice only July 2025, since in the others about a quarter of the
pairs that passed were misaligned), and within them a bead needs a share >= 0.25 and a ratio of the lengths in
characters (Cimbrian / Italian) between 0.7 and 1.4. The beads of July 2025 that still pass but are misaligned
or summaries (checked by hand, DROP) score like the good ones, so they are dropped by the start of their text.
"""
import collections, csv, gzip, os, re, statistics, subprocess, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _align import LOOSE, _cost, sentences  # noqa: E402
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "cimbro", "foldjo")
R = os.path.join(D, "raw")
SITE = "https://mediateca.istitutocimbro.it"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

IT = set("il lo la le gli di del della dei delle che è e per non con una uno sono nel nella alla al anche si ha più "
         "come questo questa ma ci da dal sul tra fra essere stato loro nostro nostra".split())
DE = set("der die das und ist nicht mit zu den ein eine einen sich auch für im dem auf wird sind wurde werden bei aus "
         "nach wie oder des als noch über unsere unser".split())
CIM = set("dar un iz boda hatt soin pitt ’z ke nèt azpe baz håm khint zo asó att bar biar ditza disa soinda ombrómm "
          "vo hèrta o gest geat machan dise alle".split())
# beads of July 2025 checked by hand: a different sentence on the Italian side, or a Cimbrian summary
DROP = ("Di arbat boda iz drå", "Lusérn iz an insél", "In Muséo izta khent offegetånt", "Di auzelgom, inngerichtet",
        "Di djungen boda bartn arbatn", "Balda eppaz khint nemear getånt", "Hèrta ankunto dar arbat")


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()


def download():
    os.makedirs(R, exist_ok=True)
    page = get(SITE + "/dar-Foldjo.page").decode("utf-8")
    pdfs = list(dict.fromkeys(re.findall(r'href="(/applications/webwork/site_bibliocim/media/foldjo/[^"]+\.pdf)"', page)))
    print(len(pdfs), "issues", flush=True)
    for u in pdfs:
        out = os.path.join(R, os.path.basename(u)[:-4].lower() + ".txt.gz")
        if os.path.exists(out):
            continue
        tmp = out[:-7] + ".pdf"
        open(tmp, "wb").write(get(SITE + urllib.parse.quote(u)))
        txt = subprocess.run(["pdftotext", tmp, "-"], capture_output=True, text=True).stdout
        os.remove(tmp)
        gzip.open(out, "wt", encoding="utf-8").write("<!-- %s -->\n" % (SITE + u) + txt)


def lang(p):
    w = re.findall(r"[’']?\w+", p.lower())
    s = {"it": sum(x in IT for x in w), "de": sum(x in DE for x in w), "cim": sum(x in CIM for x in w)}
    best = max(s, key=s.get)
    if s[best] >= max(2, 0.08 * len(w)) and sorted(s.values())[-2] < 0.6 * s[best]:
        return best
    return None


def streams(text):
    out = {"cim": [], "it": []}
    for p in re.split(r"\n\s*\n", text):
        p = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", p)  # words hyphenated at the end of a line
        p = re.sub(r"\s+", " ", p).strip()
        lab = lang(p)
        if lab in out and len(p) > 30:
            out[lab].append(p)
    return {k: [s for s in sentences(" ".join(v)) if len(s) > 1] for k, v in out.items()}


def banded(a, b, w=120):
    """Gale and Church restricted to |j - i m / n| <= w; returns [(a_items, b_items, cost)]."""
    la, lb = [len(x) for x in a], [len(x) for x in b]
    c = sum(lb) / sum(la)
    n, m = len(a), len(b)
    D, B = {(0, 0): 0.0}, {}
    for i in range(n + 1):
        jc = round(i * m / n)
        for j in range(max(0, jc - w), min(m, jc + w) + 1):
            if i == j == 0:
                continue
            best = None
            for di, dj in LOOSE:
                p = (i - di, j - dj)
                if p in D:
                    v = D[p] + _cost(sum(la[i - di:i]), sum(lb[j - dj:j]), c, (di, dj), LOOSE)
                    if best is None or v < best:
                        best, bb = v, (di, dj)
            if best is not None:
                D[(i, j)], B[(i, j)] = best, bb
    out, i, j = [], n, m
    while i or j:
        di, dj = B[(i, j)]
        out.append((a[i - di:i], b[j - dj:j], D[(i, j)] - D[(i - di, j - dj)]))
        i, j = i - di, j - dj
    return out[::-1]


def tokens(s):
    return [w for w in re.findall(r"\w+", s.lower()) if len(w) > 2]


def lexicon():
    pairs = []
    for name in ("trento", "zimbarbort", "kulturinstitut", "treffan"):
        f = os.path.join(os.path.dirname(D), name, "pairs.tsv")
        if os.path.exists(f):
            pairs += [(set(tokens(r[1])), set(tokens(r[3]))) for r in list(csv.reader(open(f, encoding="utf-8"), delimiter="\t"))[1:]]
    cc, ci, co = collections.Counter(), collections.Counter(), collections.Counter()
    for a, b in pairs:
        cc.update(a)
        ci.update(b)
        co.update((x, y) for x in a for y in b)
    lex = collections.defaultdict(set)
    for (x, y), n in co.items():
        if n >= 2 and 2 * n / (cc[x] + ci[y]) >= 0.25:
            lex[x].add(y)
    return lex


def share(a, b, lex):
    A, B = tokens(a), set(tokens(b))
    hit = sum(1 for x in A if x in B or lex.get(x, set()) & B or (len(x) >= 5 and any(x[:5] == y[:5] for y in B)))
    return hit / len(A) if A else 0


def rows(th=2.5):
    lex = lexicon()
    for issue, kept in beads(th):
        sc = [share(x, y, lex) for x, y in kept]
        if len(sc) < 20 or statistics.median(sc) < 0.25:  # not a translated issue
            continue
        for (x, y), s in zip(kept, sc):
            if s >= 0.25 and 0.7 <= len(x) / len(y) <= 1.4 and not x.startswith(DROP):
                yield ["cim", x, "it", y, "", 0, issue]


def beads(th):
    for fn in sorted(os.listdir(R)):
        if not fn.endswith(".txt.gz"):
            continue
        s = streams(gzip.open(os.path.join(R, fn), "rt", encoding="utf-8").read())
        if len(s["cim"]) < 20 or len(s["it"]) < 20:
            continue
        r, kept = banded(s["cim"], s["it"]), []
        ok = [bool(a and b) and c < th for a, b, c in r]
        for k, (a, b, c) in enumerate(r):
            if not ok[k] or not ((k > 0 and ok[k - 1]) or (k + 1 < len(r) and ok[k + 1])):
                continue
            x, y = " ".join(a), " ".join(b)
            dx, dy = set(re.findall(r"\d+", x)), set(re.findall(r"\d+", y))
            if (dx or dy) and not dx & dy:
                continue
            kept.append((x, y))
        yield fn[:-7], kept


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(D, rows())
