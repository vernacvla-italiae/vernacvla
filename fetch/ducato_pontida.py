"""Phrases of the online Bergamasque-Italian vocabulary of the Ducato di Piazza Pontida (Bergamo), in the current
Bergamasque spelling: inside an entry ("àbet sm. abito, vestito; àbet de la fèsta vestito domenicale; (prov.) lè
mia l'àbet che fà 'l frà non è l'abito che fa il monaco"), each phrase after the first ";" is a Bergamasque phrase
followed by its Italian rendering, with no sign between the two.

    python fetch/ducato_pontida.py <data> [--download]

--download stores the page of each letter (one request a second, gzipped in raw/). A letter page holds only its
first 100 entries; the others are loaded by the page's script through a server action, which this converter does
not call, so only about 2,000 of the entries are read.

The boundary between the two languages is found by scoring each cut: a word counts as Italian if it occurs in the
Italian of the Diodati Bible (the ebible.org file downloaded by bonaparte_matteo.py) or in the first gloss of an entry
and is not a Bergamasque headword, as Bergamasque if it is a headword not found in that Italian or has ö or ü. A cut is kept only if the Bergamasque side has no Italian-only word and at
least two words, one of them Bergamasque-only, the Italian side has no Bergamasque-only word and at least one
Italian-only word, and no other cut scores as well. Diminutive and feminine forms, cross references and the
explanations after the Italian rendering (after its first comma, unless the Bergamasque has one too) are left out, and
so are cuts that leave a Bergamasque word on the Italian side and Italian that explains rather than translates.
clean=0, group = headword.
"""
import collections, gzip, html, re, sys, time, urllib.request, zipfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = data_dir()
D = DATA / "lombardo" / "ducato-pontida"
URL = "https://www.ducatodipiazzapontida.it/en/vocabolario-bergamasco-italiano/{}"
LETTERS = "a b c d e f g i l m n o p q r s t u v z".split()
DIODATI = DATA / "lombardo" / "bonaparte-matteo" / "raw" / "ita1885_vpl.zip"

if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for l in LETTERS:
        f = D / "raw" / f"{l}.html.gz"
        if not f.exists():
            time.sleep(1.2)
            f.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(URL.format(l), headers=UA), timeout=120).read()))

entries = []
for l in LETTERS:
    s = gzip.decompress((D / "raw" / f"{l}.html.gz").read_bytes()).decode()
    for h, b in re.findall(r"<p><strong>(.*?)</strong>\s*(?:<!-- -->)?(.*?)</p>", s):
        entries.append((html.unescape(h).strip(), html.unescape(re.sub(r"<[^>]+>", "", b)).replace("\xa0", " ")))

WORD = re.compile(r"[\wàèéìòóùöü]+(?:['’‘])?|['’‘][\wàèéìòóùöü]+", re.I)


def words(s):
    return [w.lower().strip("'’‘") for w in WORD.findall(s)]


ITA = collections.Counter()
for line in zipfile.ZipFile(DIODATI).read("ita1885_vpl.txt").decode("utf-8-sig").splitlines():
    ITA.update(words(line[line.find(" ", 4):]))
for h, b in entries:
    ITA.update(words(re.sub(r"^\S+\.\s*", "", b.split(";")[0])))
BG = {w for h, _ in entries for w in words(re.sub(r"\(.*?\)", "", h))}
ITO = {w for w in ITA if w not in BG}


def side(w, raw):
    """+1 Bergamasque-only, -1 Italian-only, 0 either or unknown."""
    if re.search(r"[öü]", w) or (w in BG and w not in ITA):
        return 1
    return -1 if w in ITO else 0


def split(seg):
    toks = seg.split()
    best, cuts = None, []
    for k in range(2, len(toks)):
        left, right = toks[:k], toks[k:]
        lw = [side(w, t) for t in left for w in words(t)]
        rw = [side(w, t) for t in right for w in words(t)]
        if -1 in lw or 1 in rw or 1 not in lw or -1 not in rw:
            continue
        score = sum(x == 1 for x in lw) + sum(x == -1 for x in rw)
        cuts.append((score, k))
    if not cuts:
        return None
    cuts.sort(reverse=True)
    if len(cuts) > 1 and cuts[1][0] == cuts[0][0]:
        return None
    k = cuts[0][1]
    return " ".join(toks[:k]), " ".join(toks[k:])


# cuts that leave a Bergamasque word on the Italian side ("làder de | mar corsaro", "a caàl coi gambe | a piedi"),
# Italian that explains instead of translating, and proverbs whose Italian has a comma the Bergamasque lacks
BADCUT = re.compile(r"\s(?:de|di)$")
BADCUT_IT = re.compile(r"(?:ai|coi|mai) ")
EXPLAIN = re.compile(r"(?:modo ironico|modo di dire|quella in cui|quello in cui|si dice|detto di|scherzosamente|per indicare|parlando)\b")
WHOLE = {"paese che vai"}

rows = []
for h, b in entries:
    for seg in b.split(";")[1:]:
        seg = re.sub(r"^\s*(?:\((?:prov|fig|scherz|iron|spreg|euf|pop)\.\)|modo di dire:|prov\.)\s*", "", seg.strip())
        if not seg or re.match(r"\((?:dim|f|accr|pegg|rifl|pl|vezz)\.", seg) or re.search(r"\(v\.|\bv\. ", seg):
            continue
        seg = re.sub(r"\s*\([^)]*\)", "", seg)            # variants and notes in brackets
        if re.search(r"[()\[\]]", seg):
            continue                                       # a bracket opened in another phrase
        r = split(seg)
        if not r:
            continue
        bg, it = r
        if "," not in bg and it.split(",")[0] not in WHOLE:
            it = it.split(",")[0]
        it = it.strip(" .:")
        if BADCUT.search(bg) or BADCUT_IT.match(it) or EXPLAIN.match(it) or re.search(r"[öü]|gh['’]a", it):
            continue
        if len(it.split()) >= 1 and len(bg.split()) >= 2:
            rows.append(("lmo_east", bg.strip(" ,.:"), "it", it, "", 0, h.split(",")[0].split("(")[0].strip()))
print(len(entries), "entries", file=sys.stderr)
write(D, rows)
