"""Phrases of the Vocabolario bolognese italiano of Carolina Coronedi Berti (Bologna, 1869-1874,
2 volumes, public domain), from the OCR of the Google scans on the Internet Archive.

    python fetch/coronedi_berti.py <data> [--download]

Each paragraph of the OCR is an entry or a phrase; a phrase is written "Bolognese phrase — literal
Italian rendering = meaning" ("Meters a lét — Cadere a letto = Ammalarsi"), and the pair kept is the
Bolognese phrase with the literal rendering, which follows its words. Headwords (with their part of
speech), cross references ("— V. ...") and paragraphs that continue a previous one are left out,
and so are the pairs the OCR damaged (digits or stray marks in the Bolognese, the next headword
in the Italian), explanations instead of renderings ("dicesi", "vale", "cioè"), Italian sides of
one word (after cutting the Italian at the first ", " before a capital, which opens a synonym),
Italian sides more than 3 times longer than the phrase, pairs whose sides differ in length more
than 4 times and pairs with a word read only once in the book (and, for the Italian, fewer than 3
times in the other sources of data/), which is most often misread. The misreadings that recur
("dia" for "dla", "eh'" for "ch'", "air" for "all'", "dì" for "di", "Slare" for "Stare") are
corrected. The OCR still has errors, so the pairs are marked as not clean.
"""
import collections, json, os, re, sys, urllib.request

from _periodvocab import italian_lexicon

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "emiliano", "coronedi-berti")
VOLS = ["vocabolariobolo03bertgoog", "vocabolariobolo01bertgoog"]

if "--download" in sys.argv:
    os.makedirs(os.path.join(D, "raw"), exist_ok=True)
    for v in VOLS:
        files = json.load(urllib.request.urlopen(f"https://archive.org/metadata/{v}/files"))["result"]
        name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
        urllib.request.urlretrieve(f"https://archive.org/download/{v}/{name}", os.path.join(D, "raw", v + ".txt"))

POS = re.compile(r"[,.]\s*(?:s\s*[.,]|v\.\s*[an]|[aà]dd\.|avv\.|prep\.|cong\.|inter\w*\.|pron\.|part\.)")
WORD = re.compile(r"[^\W\d_]+", re.U)
HEAD = re.compile(r", [svamf5]\. |, V\. ")                      # a headword with its part of speech
BADTEXT = re.compile(r"[\d^/»*~€<>()%•\\&\"-]|\bff?\b| [A-ZÈÉ]| \w$|^\w ")  # OCR marks, stray letters
MIXED = re.compile(r"[a-zà-ú][A-Z]|[A-Z]{2}")                       # OCR: capitals inside a word
BADREF = re.compile(                                               # OCR, next headword, labels, explanations
    r"[\d*=^~€•<>%\\&\"]|\w- |\b[A-Z]\b|\bff?\b|\bij\b|^[a-z]|, s\. [mf]|\b(?:prov|mod|avv|add|fig|sost)\b|"
    r"\bmetaf|signif|avverb|[Ee]sclamazione|[Ll]ocuzione|[Ff]rase|[Dd]iciamo|suol|dic[eè]si|si dice|si usa|\bvale\b|"
    r"\bcioè\b|, è\b")


def paragraphs(text):
    for p in re.split(r"\n\s*\n", text):
        p = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", p)        # words cut at the end of a line
        p = re.sub(r"(\w)- (\w)", r"\1\2", p)
        yield " ".join(p.split())


def pairs(text):
    for p in paragraphs(text):
        p = p.lstrip("*^' ").strip()
        if not p or p.startswith("—") or " — " not in p:
            continue
        left, right = p.split(" — ", 1)
        if POS.search(left) or re.match(r"[VK]\.|metaf|In |Detto|E in|Lo stesso|Vale|Si dice", right):
            continue
        right = re.sub(r"^(?:[»'\s]|[Pp]rov\.|[Mm]etaf[.,]|[Ff]ig\.|[Pp]er metaf\.)+", "", right)
        right = re.split(r" — | = |\(|;|\. (?=[A-Z])|:|\s*,\s+(?=[A-ZÈÉ])", right)[0].strip(" .,:»'")
        left = left.strip(" .,:")
        nl, nr = len(WORD.findall(left)), len(WORD.findall(right))
        if not (2 <= nl <= 30 and 1 <= nr <= 40) or not left[:1].isupper() or left.isupper():
            continue
        if sum(c.isdigit() or c in "^*|{}[]<>" for c in left + right) > 1:
            continue
        if HEAD.search(left) or BADTEXT.search(left) or BADREF.search(right) or MIXED.search(left + " " + right):
            continue
        if nr < 2 or max(nl, nr) > 4 * min(nl, nr) or len(right) > 3 * len(left) or right.endswith("-"):
            continue
        yield left, right


texts = [open(os.path.join(D, "raw", v + ".txt"), encoding="utf-8", errors="replace").read() for v in VOLS]
freq = collections.Counter(w.lower() for t in texts for p in paragraphs(t) for w in WORD.findall(p))
lexicon = italian_lexicon(os.path.dirname(os.path.dirname(D)), [D])


def misread(s, italian=False):
    """A word of 3 letters or more read once in the book (in the other sources too, for the Italian)."""
    ws = [w.lower() for w in WORD.findall(s) if len(w) >= 3]
    return any(freq[w] < 2 and (not italian or lexicon[w] < 3) for w in ws)


# phrases whose Italian is cut or belongs to another phrase (found by reading a sample)
MISALIGNED = {"Meters la bócca in savóur", "Deint longh e dar", "Tgnir d' oc' on"}


def mend(a, b):
    """Systematic OCR misreadings: "dla" read "dia", "ch'" read "eh'", "all'" read "air", "di" read "dì"."""
    a = re.sub(r"\bdia\b", "dla", a)
    a, b = (re.sub(r"\b([Ee])h'", lambda m: "Ch'" if m.group(1) == "E" else "ch'", s) for s in (a, b))
    b = re.sub(r"\b([Aa])ir ", r"\1ll'", b)
    a, b = (re.sub(r"\bSla(re?)\b", r"Sta\1", s) for s in (a, b))
    b = re.sub(r"(?<!\bil )(?<!\bun )(?<!\bbuon )(?<!\bogni )(?<!\bal )(?<!\bin )\bdì\b", "di", b)
    return a, b


seen, rows = set(), []
for v, t in zip(VOLS, texts):
    for a, b in pairs(t):
        if misread(a) or misread(b, True):
            continue
        a, b = mend(a, b)
        if a in MISALIGNED:
            continue
        if (a, b) not in seen and a.lower() != b.lower():
            seen.add((a, b))
            rows.append(["eml", a, "it", b, "", "0", v])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))
