"""Parable of the Prodigal Son (Luke 15:11-32) in the Lombard dialects of Bregaglia and of the canton of Ticino
(a district whose name the OCR loses, probably Leventina; Blenio; Bellinzona, abridged; Locarno; a village of the
Locarno district; Vallemaggia), from F. J. Stalder, Die Landessprachen der Schweiz (Aarau, 1819), section IV ("Im
italiänischen Dialekt"), OCR of the University of Toronto scan on the Internet Archive, aligned by verse number with
the Diodati 1885 and the KJV.

    python fetch/stalder_prodigo.py <data> [--download]

The book is printed in Fraktur, and the OCR reads the verse numbers badly ("ii.", "i3A", "»4.", "|5.", "ao.", "3g.",
"31." for 21); a version is located by the first words of its verse 11, and a line opens verse n when its first
token, read character by character, agrees with n (a digit equal to the digit of n, or a letter or mark that the OCR
puts for it: i, l, |, ! for 1, a or 3 for 2, o for 0, § for 5, g for 9, " for 7). A token that agrees with n + 1
opens n + 1, and verse n, which then ran into n - 1, is lost with it. Verses with a running head, a heading or a
footnote run in, with a digit or a stray symbol, a capital inside a word, or a length outside 0.4-1.8 times the
Italian are left out; the apostrophe of l' read as F, P or T ("Fha", "Pera", "Tha") and the article 'l read as '1
are put back. The free paraphrase of Lugano (version 6) is not used. The Bible texts are read from the ebible.org
files of comuni/biondelli-figliol-prodigo/raw (run fetch/biondelli_figliol_prodigo.py --download first). OCR
errors are left: clean=0, group = version.
"""
import gzip, re, sys, pathlib, urllib.request, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

ID = "dielandessprache00staluoft"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "lombardo" / "stalder-prodigo"
RAW = D / "raw" / (ID + "_djvu.txt.gz")
BIBLE = data_dir() / "comuni" / "biondelli-figliol-prodigo" / "raw"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA)).read()))

# version: the first words of its verse 11 in the OCR
VERSIONS = [("Bregaglia", r"Un om vcva dui fi"), ("Ticino, district unreadable (Leventina?)", r"Uu cevt om l'a avuf"),
            ("Blenio", r"Uu taa Lum o"), ("Bellinzona", r"Oum certo uom al gha"),
            ("Locarno", r"On cert qua! oumm"), ("Locarno district, a village", r"tTn omen udgdieva"),
            ("Vallemaggia", r"Ou jera oun oum con du tosoi")]
LOOK = {"1": "1il|!It»*,„tj6", "2": "2a*3$", "0": "0oO", "5": "5§S", "9": "9g", "7": '7";j', "3": "3$", "4": "4",
        "6": "6", "8": "8t"}
NUM = re.compile(r"[^\w\s]?[\w|»*,„$§!\"]{1,2}[.,:;A\-]?")
# page furniture: Fraktur headings and running heads, footnotes, signatures
STOP = re.compile(r"Dialeft|ialekt|Mitgetheilt|SHalett|Sialeft|ialeft|ialcft|District|Stftrift|itget|ittgct|\bvon\b|^\W*[1i]\)\s")


def luke15(v):
    out = {}
    with zipfile.ZipFile(BIBLE / f"{v}_vpl.zip") as z:
        for line in z.read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
            m = re.match(r"LUK 15:(\d+) (.*)", line)
            if m and int(m[1]) >= 11:
                out[int(m[1])] = re.sub(r"^(\W*)([^\W\d_]{2,})", lambda x: x[1] + (x[2].capitalize() if x[2].isupper()
                                        else x[2]), m[2].replace("[", "").replace("]", ""))
    return out


def opens(tok, n):
    """Does the token ("i3", "»4", "3g", "i3A") stand for verse number n?"""
    dot = tok[-1:] in '.,:"'
    tok = tok.rstrip('.,:;A-"')
    s = str(n)
    if len(tok) != 2 or tok == s[::-1] and tok != s:
        return False
    exact = sum(a == b for a, b in zip(tok, s))
    return (exact >= 1 or dot) and all(a == b or a in LOOK[b] for a, b in zip(tok, s))


def versions():
    text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read().replace("’", "'")
    lines = [" ".join(l.split()) for l in text.split("\n")]
    start = next(i for i, l in enumerate(lines) if re.match(r"IV\. .*(?:itali|SHalett)", l))
    starts = []
    for name, first in VERSIONS:
        i = next(i for i in range(start, len(lines)) if first in lines[i])
        starts.append((i, name))
    starts.append((next(i for i in range(starts[-1][0], len(lines)) if re.match(r"6\. ", lines[i])), None))
    for (a, name), (b, _) in zip(starts, starts[1:]):
        cur, nxt = {11: lines[a].split(" ", 1)[1]}, 12
        for l in lines[a + 1:b]:
            if not l:
                continue
            tok = l.split(" ", 1)
            if len(tok) == 2 and nxt <= 32 and NUM.fullmatch(tok[0]) and opens(tok[0], nxt):
                cur[nxt], nxt = tok[1], nxt + 1
            elif len(tok) == 2 and nxt <= 31 and NUM.fullmatch(tok[0]) and opens(tok[0], nxt + 1):
                cur[nxt] = "#"                 # verse nxt lost its number: it ran into nxt - 1, which is spoiled
                cur[nxt - 1] += " #"
                cur[nxt + 1], nxt = tok[1], nxt + 2
            elif re.fullmatch(r"[\d\W]+|.*[€£%&©®§$<>].*", l) or len(l) < 16 and re.search(r"\d", l) \
                    or STOP.search(l):
                cur[nxt - 1] += " #"          # page furniture or a Fraktur heading: the verse is spoiled
            else:
                cur[nxt - 1] += " " + l
        yield name, cur


it, en = luke15("ita1885"), luke15("eng-kjv")
rows = []
for name, vs in versions():
    kept = 0
    for k, t in vs.items():
        t = re.sub(r"(\w)- (\w)", r"\1\2", t)
        t = re.sub(r"\s+([,.;:!?])", r"\1", " ".join(t.split())).strip()
        t = re.sub(r"(?<!\S)F(?=[a-zè])(?!ieu|ieü|inal)", "l'", t)      # the OCR reads the apostrophe of l' as F ("Fha", "Fera")
        t = re.sub(r"(?<!\S)T(?=(?:ha|ba|eva|era|e)\b)", "l'", t)
        t = re.sub(r"'1\b", "'l", t)                    # and the article 'l as '1
        t = re.sub(r"(?<!\S)P(?=(?:era|e|è|ha|eva|aveva)\b)", "l'", t)          # and as P ("Pera", "Pe")
        if "#" in t or re.search(r"\d|[\\{}<>|*»«„$§@^~/£©®€()ß]|\w[A-Z]|[a-z]-\s", t) \
                or len(t) > 1.8 * len(it[k]) or len(t) < 0.4 * len(it[k]):
            continue
        kept += 1
        i, e = re.sub(r"^Disse ancora: ", "", it[k]), re.sub(r"^And he said, ", "", en[k])
        rows += [("lmo", t, "it", i, "", 0, name), ("lmo", t, "en", e, "", 0, name)]
    print(name, len(vs), kept, file=sys.stderr)
write(D, rows)
