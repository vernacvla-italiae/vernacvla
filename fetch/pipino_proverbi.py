"""Piedmontese proverbs and proverbial phrases of Maurizio Pipino's Gramatica piemontese (1783), with the Italian
that follows each of them, from the edition of Luigi Rocca (Grammatica piemontese, Torino, Tipografia della Gazzetta
del Popolo, 1875), which reprints Pipino's "Proverbi e modi proverbiali piemontesi", adds an Italian rendering to
those Pipino had left unexplained and appends "Altri proverbi" of its own; OCR of the scan on the Internet Archive.

    python fetch/pipino_proverbi.py <data> [--download]

The proverb section is read as one stream: page furniture (running heads, page numbers), the topic headings and
the cross-references ("V. Malinconia.", "V. Simili n. I, II.") are dropped, and the stream is cut into sentences.
A sentence is Piedmontese or Italian by the share of its words that end in a vowel (Italian words almost all do,
Piedmontese ones much less) and by function words ("nen", "l'è", "ch'" against "non", "il", "della"); a
Piedmontese sentence followed by an Italian one is a pair, the Italian cut at the first ";" or ":" that opens the
explanation ("Esser carne e ugna con alcuno; Essergli molto unito ..."), "Vale:" and "Cioè:" removed. Many
renderings are a Tuscan proverb of the same sense ("Chi sent e tas manten la pas." = "Silenzio sagace apporta la
pace."), so a pair is kept only when at least a third of the Piedmontese words share their first three letters with a
word of the Italian (and a quarter the other way). OCR errors are left: clean=0, group = Pipino's
topic heading (Rocca's additions have no heading in the OCR and fall under the last one, "Utilità").
"""
import gzip, re, sys, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "piemontese" / "pipino-proverbi"
ID = "grammaticapiemon00pipi"
RAW = D / "raw" / (ID + "_djvu.txt.gz")

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.txt", headers=UA)
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=120).read()))

PMS_W = set("nen l'è 'l ël el ii i ij 'd d' 'n 'nt 'ntla dla dël ant an pi ch' ch'a a s' 't t' 'l mai fé dì".split())
ITA_W = set("non il lo la gli della del delle dei di è si che chi ha ne per con nel nella un una".split())
VOWEL = re.compile(r"[aeiouàèéìòóù]$")


def plain(w):
    w = unicodedata.normalize("NFD", w.lower())
    return "".join(c for c in w if not unicodedata.combining(c))


def words(s):
    return re.findall(r"[^\W\d_]+(?:'[^\W\d_]*)?|'[^\W\d_]+", s)


def italian(s):
    ws = [w.lower() for w in words(s)]
    if len(ws) < 2:
        return None
    v = sum(bool(VOWEL.search(plain(w))) for w in ws) / len(ws)
    p = sum(w in PMS_W or w.startswith(("'", "ch'")) for w in ws)
    i = sum(w in ITA_W for w in ws)
    if v >= 0.8 and p == 0:
        return True
    if v <= 0.65 or p > i:
        return False
    return None


def vowels(s):
    ws = words(s)
    return sum(bool(VOWEL.search(plain(w))) for w in ws) / len(ws) if ws else 0.0


def overlap(pms, it):
    a = [plain(w)[:3] for w in words(pms) if len(w) >= 3]
    b = {plain(w)[:3] for w in words(it) if len(w) >= 3}
    return sum(x in b for x in a) / len(a) if a else 0.0


def stream():
    lines = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace").split("\n")
    start = next(i for i, l in enumerate(lines) if re.match(r"PROVERBI\s+E\s+MODI\s+PROVERBIALI\s+PIEMONTESI", l))
    group, out = "", []
    for l in lines[start + 2:]:
        l = " ".join(l.split())
        if re.match(r"A+[GaC]GIUNTA", l):
            break
        if not l or re.fullmatch(r"(?:\d+\s+)?(?:PRO\w+|E\s+MODI\s+PROVERBIALI)(?:\s+\d+)?|\d+|\W+", l):
            continue
        if re.match(r"ALTRI\s+PROVERBI", l):
            group = "altri"
            continue
        if re.fullmatch(r"[A-Z][a-zà-ù']+(?: [a-zà-ù']+){0,2}(?:,? +V\..*| +— +.*)?", l) and group != "altri":
            group = l.split(",")[0].split(" — ")[-1].strip()   # a topic heading ("Amore", "Andar a piedi")
            continue
        out.append((group, l))
    return out


def rows():
    text, groups = [], []
    for g, l in stream():
        text.append(l)
        groups.append(g)
    # join, keeping the group of the line where a sentence starts
    sents, cur, gcur = [], "", ""
    for g, l in zip(groups, text):
        l = re.sub(r"\bV\. [A-Z][\w']+(?: [\w']+)?(?: n\. [IVXl,\s]+)?\.?", " ", l)   # cross-references
        l = re.sub(r"^[IVXl]{1,4}\.\s+", "", l)                                       # "II. "
        if not cur:
            gcur = g
        cur = (cur[:-1] + l) if re.search(r"\w-$", cur) else (cur + " " + l)
        while True:
            m = re.search(r"(?<=[^\sIVX.][.!?])\s+(?=['«]?[A-ZÀ-Ý])", cur)
            if not m:
                break
            sents.append((gcur, cur[:m.start()].strip()))
            cur, gcur = cur[m.end():], g
    if cur.strip():
        sents.append((gcur, cur.strip()))
    k = 0
    while k < len(sents) - 1:
        (g, a), (_, b) = sents[k], sents[k + 1]
        k += 1
        a = re.sub(r"^(?:(?:[IVXHlJL1]{1,4}[.,]?|[A-Z][a-z]+ ?\.)\s+)+", "", a).strip(" .,\"'")   # "IL ", "Odio . "
        b = re.sub(r"^(?:Vale|E vale|Cioè|Cioe|Dicesi)\s*:?\s*", "", b)
        if ":" in a:
            continue                              # "V'ha chi risponde: ..."
        b = re.split(r"[;:]| cioè\b| vale\b|, per denotare\b", b)[0]
        b = re.sub(r"[\s,.]+(?:n|fll|[IVXl]{1,3})\.?$", "", b).strip(" .,")      # stray marks at the end
        if vowels(b) - vowels(a) < 0.15 or italian(a) is True or italian(b) is False:
            continue
        if re.search(r"[|{}\[\]<>\\^~#*_=%$@&•■»«()\d€]", a + b) or re.search(r"(?i)\b(?:usasi|dicesi|latino|lib)\b", a + b):
            continue
        if len(words(a)) < 2 or len(words(b)) < 2 or overlap(a, b) < 0.34 or overlap(b, a) < 0.25:
            continue
        if not 0.5 <= len(a) / len(b) <= 2:
            continue
        k += 1                                    # b is used up
        yield "pms", a + ".", "it", b + ".", "", 0, g


if __name__ == "__main__":
    if not RAW.exists():
        sys.exit("run with --download first")
    write(D, rows())
