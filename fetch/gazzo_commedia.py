"""The Divina Commedia in Genoese by Angelico Federico Gazzo (A Divina Comédia, Genova, 1909), from the OCR of the
University of Illinois copy on the Internet Archive, aligned tercet by tercet with Dante's text of it.wikisource.

    python fetch/gazzo_commedia.py <data> [--download]

Gazzo translates tercet by tercet and prints Dante's line number before each tercet (1, 4, 7, ...), so a tercet of
Gazzo is the numbered line and the two verse lines after it, and is kept only when the third verse line after it
carries the next number (or ends the canto), i.e. when no line was lost or split by the OCR. The cantos are cut where
the numbering starts again from 1 (a number is trusted only if a neighbouring number is 3 or 6 away from it, and a
restart only once the canto has reached nearly its length in Dante). Inferno I-VII, already in ../inferno-gazzo from
the lij.wikisource transcription, are left out. Verse translation, OCR errors (other than "Té" for "l'é" and "0" for "O") left in: clean=0, group = canto.
"""
import gzip, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "ligure", "gazzo-commedia")
RAW = os.path.join(D, "raw")
ID = "divinacomedia00dant"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ROMAN = "I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX XXI XXII XXIII XXIV XXV XXVI " \
        "XXVII XXVIII XXIX XXX XXXI XXXII XXXIII XXXIV".split()
CANTICHE = (("Inferno", 34), ("Purgatorio", 33), ("Paradiso", 33))
SKIP = {("inferno", c) for c in range(1, 8)}          # in ../inferno-gazzo


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read()


if "--download" in sys.argv:
    os.makedirs(RAW, exist_ok=True)
    with gzip.open(os.path.join(RAW, ID + "_djvu.txt.gz"), "wb") as f:
        f.write(get(f"https://archive.org/download/{ID}/{ID}_djvu.txt"))
    for name, n in CANTICHE:
        for i in range(1, n + 1):
            time.sleep(1.1)
            with gzip.open(os.path.join(RAW, "%s_%d.wiki.gz" % (name.lower(), i)), "wb") as f:
                f.write(get("https://it.wikisource.org/w/index.php?title=Divina_Commedia/%s/Canto_%s&action=raw"
                            % (name, ROMAN[i - 1])))


def template(m):
    name, *a = m.group(1).split("|")
    if name.strip() in ("§", "AutoreCitato", "Ac"):
        return a[-1] if len(a) > 1 or name.strip() != "§" else ""   # {{§|anchor}} is only an anchor
    return a[1] if name.strip() == "§§/Tc" and len(a) > 1 else ""


def dante(name, c):
    src = gzip.open(os.path.join(RAW, "%s_%d.wiki.gz" % (name, c)), "rt", encoding="utf-8").read()
    poem = re.search(r"<poem>(.*?)</poem>", src, re.S).group(1)
    while "{{" in poem:
        new = re.sub(r"\{\{([^{}]*)\}\}", template, poem)
        if new == poem:
            break
        poem = new
    poem = re.sub(r"<ref.*?</ref>|<[^>]+>|''+", "", poem)
    poem = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", poem)
    return [l.strip().replace("’", "'") for l in poem.splitlines() if sum(ch.isalpha() for ch in l) >= 3]


NUM = re.compile(r"^(\d{1,3})\s+(\S.*)$")
FURN = re.compile(r"^(?:\d+\s+)?(?:INF[EÈ]RNO|INFERNO|PURGAT\S*|PARAD\S*|CANTO\s+\S+\.?)\s*(?:\d+)?$")


def verses():
    """Gazzo's verse lines from Inferno I 1 to the end of Paradiso: [number or None, text]."""
    L = [" ".join(l.split()) for l in gzip.open(os.path.join(RAW, ID + "_djvu.txt.gz"), "rt", encoding="utf-8")]
    start = next(i for i, l in enumerate(L) if l.startswith("1 A' meytse"))
    V = []
    for l in L[start:]:
        if l.startswith("Aggiunte al Repertorio"):
            break
        if sum(c.isalpha() for c in l) < 8 or FURN.match(l):
            continue
        m = NUM.match(l)
        V.append([int(m.group(1)), m.group(2)] if m and int(m.group(1)) % 3 == 1 else [None, l])
    idx = [i for i, (n, _) in enumerate(V) if n]
    for a, i in enumerate(idx):                       # a number is trusted only next to a consistent one
        near = [V[j][0] for j in idx[max(0, a - 2):a + 3] if j != i and abs(j - i) <= 7]
        if not any(m in (V[i][0] + 3, V[i][0] + 6, V[i][0] - 3, V[i][0] - 6) for m in near):
            V[i] = [None, "%d %s" % tuple(V[i])]
    return V


def cantos():
    """Yields (cantica, canto, [number or None, text] lines)."""
    order = [(name.lower(), c) for name, n in CANTICHE for c in range(1, n + 1)]
    lengths = [len(dante(*k)) for k in order]
    k, prev, cur = 0, 0, []
    for n, t in verses():
        if n is not None and n < prev - 20:
            if prev >= lengths[k] - 15 and k + 1 < len(order):
                yield order[k] + (cur,)
                k, cur = k + 1, []
            else:
                n, t = None, "%d %s" % (n, t)         # a misread number, not a new canto
        if n is not None:
            prev = n
        cur.append((n, t))
    yield order[k] + (cur,)


def clean(s):
    s = s.replace("’", "'").replace("^", "")
    s = re.sub(r"(?<![\w'])[TFV] ?'?(é|ea)\b", r"l'\1", s)      # the OCR reads "l'é", "l'ea" as "Té", "Fé", "Tea"
    s = re.sub(r"^0(?= [^\d\W])", "O", s)                          # and "O", "o" as "0"
    s = re.sub(r"(?<![\w'])0(?= [^\d\W])", "o", s)
    return re.sub(r"\s+([,;:.!?])", r"\1", s)


def rows():
    for name, c, lines in cantos():
        if (name, c) in SKIP:
            continue
        ita = dante(name, c)
        last = len(ita) - 4 if len(ita) % 3 == 1 else len(ita) - 3     # the final single line joins the last tercet
        for i, (n, t) in enumerate(lines):
            if n is None or n > last + 1:
                continue
            if n == last + 1:
                tail = lines[i + 1:i + 4]
                if len(tail) < 3 or any(m is not None for m, _ in tail):
                    continue
                gen, it = [t] + [x for _, x in tail], ita[n - 1:]
            else:
                if i + 3 >= len(lines) or lines[i + 3][0] != n + 3 or any(m is not None for m, _ in lines[i + 1:i + 3]):
                    continue
                gen, it = [t] + [x for _, x in lines[i + 1:i + 3]], ita[n - 1:n + 2]
            if re.search(r"[■{}\[\]<>*%$&#@~\\|]", " ".join(gen)):
                continue
            yield "lij", " / ".join(clean(x) for x in gen), "it", " / ".join(it), "", 0, "%s%02d" % (name[:3], c)


if __name__ == "__main__":
    print(write(D, rows()), "->", os.path.join(D, "pairs.tsv"))
