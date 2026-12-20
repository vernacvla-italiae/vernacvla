"""Calabrian versions of cantos of Dante's Inferno printed in S. De Chiara, Dante e la Calabria (2nd ed., Cosenza,
Aprea, 1910; Internet Archive OCR of two Google scans), aligned by tercet with Dante's text (it.wikisource).

    python fetch/dechiara_dante.py <data> [--download]

Part IV of the book ("Canti della Divina Commedia tradotti in dialetto calabrese") gives the Calabrian of the
Cosenza area of Francesco Toscani (canto I, 1881), Vincenzo Gallo "il Chitarraro" of Rogliano (III, the first
tercets of IV, V, VI, XIII, XXV), Paolo Scaglione (XXV) and Luigi Gallucci (XXXIII, 1847), most of them excerpts.
The versions render Dante tercet by tercet, but the excerpts skip passages without a mark, so the place of a
Calabrian stanza is found by content: each stanza is scored against every tercet of its canto (letter trigrams
after folding the Calabrian vowels, plus the rhyme endings), and a monotonic path with a penalty for every jump is
found; a stanza is kept only inside a run of at least 3 stanzas that follow consecutive tercets of Dante with a
mean score well above chance (precision over recall). The two scans (archive.org danteelacalabri01chiagoog,
better OCR, and danteelacalabri00chiagoog, which has pages the first one lacks) are aligned separately and a
tercet of Dante takes the stanza of the first scan when both give one. The Italian footnotes (glosses of words)
are not taken. --download fetches the two OCR texts and the 8 cantos of it.wikisource (one request a second).
clean=0, group = <translator>-<canto>.<tercet>.
"""
import gzip, re, sys, time, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

d = data_dir() / "calabrese" / "dechiara-dante"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SCANS = ["danteelacalabri01chiagoog", "danteelacalabri00chiagoog"]
CANTI = "I III IV V VI XIII XXV XXXIII".split()


def download():
    (d / "raw").mkdir(parents=True, exist_ok=True)
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
    for s in SCANS:
        time.sleep(1.1)
        gzip.open(d / "raw" / (s + "_djvu.txt.gz"), "wb").write(get("https://archive.org/download/%s/%s_djvu.txt" % (s, s)))
    for c in CANTI:
        time.sleep(1.1)
        gzip.open(d / "raw" / ("ita_%s.wiki.gz" % c), "wb").write(
            get("https://it.wikisource.org/w/index.php?title=Divina_Commedia/Inferno/Canto_%s&action=raw" % c))


def dante(c):
    """The tercets of canto c (the last line, alone, is joined to the last tercet)."""
    src = gzip.open(d / "raw" / ("ita_%s.wiki.gz" % c), "rt", encoding="utf-8").read()
    poem = re.search(r"<poem>(.*?)</poem>", src, re.S).group(1)
    poem = re.sub(r"\{\{[Rr]\|\d+\}\}|<ref.*?</ref>|<[^>]+>|''+", "", poem)
    poem = re.sub(r"\{\{§\|[^{}|]*\|([^{}]*)\}\}", r"\1", poem)
    poem = re.sub(r"\{\{§\|[^{}|]*\|([^{}]*)$", r"\1", poem, flags=re.M)
    poem = re.sub(r"\{\{[^{}]*\}\}|\}\}|\{\{§\|[^|]*\|", "", poem)
    out = []
    for st in re.split(r"\n\s*\n", poem):
        lines = [l.strip() for l in st.splitlines() if sum(ch.isalpha() for ch in l) >= 3]
        if len(lines) == 1 and out:
            out[-1] += " " + lines[0]
        elif lines:
            out.append(" ".join(lines))
    return out


HEAD = re.compile(r"^CANTO ([IVXL]+)\b")
SKIP = re.compile(r"DE\s*Chiara|Calabria|Google|^\W*\d|^\(|^\{|^\[")


def sections(scan):
    """[(canto, translator, [stanza])] of part IV of the book, in order."""
    text = gzip.open(d / "raw" / (scan + "_djvu.txt.gz"), "rt", encoding="utf-8").read()
    start = text.index("\nCANTO I.")
    end = text.index("Volumi ed opuscoli", start)
    out = []
    for block in re.split(r"\n\s*\n", text[start:end]):
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        if not lines:
            continue
        m = HEAD.match(lines[0])
        if m and m.group(1) in CANTI:
            c = m.group(1)
            trad = {"I": "toscani", "XXXIII": "gallucci"}.get(c, "gallo")
            if c == "XXV" and any(o[0] == "XXV" for o in out):
                trad = "scaglione"
            out.append([c, trad, []])
            continue
        if not out:
            continue
        if 3 <= len(lines) <= 4 and all(len(l) <= 60 and not SKIP.search(l) and sum(ch.isalpha() for ch in l) >= 8
                                        for l in lines):
            out[-1][2].append(lines)
    return out


def fold(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(ch for ch in s if ch.isalpha() or ch == " ")
    s = s.replace("o", "u").replace("e", "i").replace("j", "i").replace("y", "i")
    s = re.sub(r"(\w)\1+", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def grams(s):
    s = " " + fold(s) + " "
    return {s[i:i + 3] for i in range(len(s) - 2)}


def rhymes(lines):
    return [fold(l).split()[-1][-3:] if fold(l).split() else "" for l in lines]


def score(st, tg, tr):
    g = grams(" ".join(st))
    dice = 2 * len(g & tg) / (len(g) + len(tg) or 1)
    r = rhymes(st)
    rh = sum(1 for x in r if x and x in tr) / 3
    return dice + 0.3 * rh


def align(stanzas, ter):
    """Viterbi: stanza j -> tercet i (strictly increasing) or none; a jump costs JUMP."""
    JUMP, NONE = 0.15, 0.22
    tg = [grams(t) for t in ter]
    tr = [set(rhymes(re.split(r"(?<=[a-zà-ù,;:.!?»’'])\s+(?=[A-Z«])", t))) for t in ter]
    n, m = len(stanzas), len(ter)
    S = [[score(stanzas[j], tg[i], tr[i]) for i in range(m)] for j in range(n)]
    NEG = -1e9
    # state m = "none" (stanza not placed); last placed tercet carried as separate dimension is too costly,
    # so "none" keeps the last tercet index in a parallel array
    best = [[NEG] * (m + 1) for _ in range(n)]
    back = [[None] * (m + 1) for _ in range(n)]
    lastp = [[-1] * (m + 1) for _ in range(n)]
    for j in range(n):
        for i in range(m + 1):
            if j == 0:
                best[j][i] = NONE if i == m else S[j][i] - (JUMP if i else 0)
                lastp[j][i] = -1 if i == m else i
                continue
            for k in range(m + 1):
                if best[j - 1][k] == NEG:
                    continue
                prev = lastp[j - 1][k]
                if i == m:
                    v, lp = best[j - 1][k] + NONE, prev
                elif i > prev:
                    v, lp = best[j - 1][k] + S[j][i] - (0 if i == prev + 1 else JUMP), i
                else:
                    continue
                if v > best[j][i]:
                    best[j][i], back[j][i], lastp[j][i] = v, k, lp
    i = max(range(m + 1), key=lambda k: best[n - 1][k])
    path = [None] * n
    for j in range(n - 1, -1, -1):
        path[j] = None if i == m else i
        i = back[j][i]
    # runs of consecutive stanzas on consecutive tercets
    out, run = [], []
    for j in range(n + 1):
        if j < n and path[j] is not None and run and path[j] == path[run[-1]] + 1 and j == run[-1] + 1:
            run.append(j)
            continue
        if len(run) >= 3 and sum(S[r][path[r]] for r in run) / len(run) >= 0.33:
            # a stanza is kept only if no tercet near its place fits it better (a shifted run is dropped)
            out += [(r, path[r], S[r][path[r]]) for r in run
                    if S[r][path[r]] >= max(S[r][max(path[r] - 2, 0):path[r] + 3])]
        run = [j] if j < n and path[j] is not None else []
    return out


def rows():
    got = {}
    for scan in SCANS:
        for c, trad, sts in sections(scan):
            ter = dante(c)
            for j, i, s in align(sts, ter):
                if len(sts[j]) == 4 and i != len(ter) - 1:  # four lines: two stanzas run together
                    continue
                text = " / ".join(re.sub(r"\s*[\(\{\[][^\s()\[\]{}]{1,3}[\)\}\]]|\s*[\^♦•■\\*~|_]|\s+\W$|\s*\*$", "", l)
                                  for l in sts[j])
                key = (trad, c, i)
                if key not in got:
                    got[key] = (text, ter[i], s)
    for (trad, c, i), (text, ita, s) in sorted(got.items(), key=lambda x: (x[0][0], CANTI.index(x[0][1]), x[0][2])):
        yield "cal", text, "it", ita, "", 0, "%s-%s.%d" % (trad, c, i + 1)


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(d, rows())
