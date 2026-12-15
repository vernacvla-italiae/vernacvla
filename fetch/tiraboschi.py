"""Phrases of the Vocabolario dei dialetti bergamaschi antichi e moderni of Antonio Tiraboschi
(Bergamo, Bolis, 1873, 2nd edition, public domain), from the OCR of the Oxford copy scanned by
Google on the Internet Archive.

    python fetch/tiraboschi.py <data> [--download]

The phrases of an entry are paragraphs of their own, written "Bergamasque phrase - Italian phrase,
synonym. explanation" ("Cargà 'l mut - Condurre le vacche o pecore sulla montagna"), where the dash
is also a long dash or "=" and the OCR adds stray marks to it ("=-", "-~"). The pair kept is the
phrase with the first Italian rendering, which ends at the first ".", ";", ":", "(" or capitalized
synonym. Headwords (a word and its Italian gloss), cross references ("Vedi ..."), explanations
("Nel linguaggio de' mandriani ..."), proverbs with variants ("e l'altro ...") and phrases with
words the OCR misread or split (read only once in the book, with unlikely letters) are left out; the group
is the headword the phrase stands under. The OCR often reads the ö and ü of the Bergamasque as o,
i, u or é, so the pairs are marked as not clean. The separate Raccolta di proverbi bergamaschi of
Tiraboschi on the Internet Archive (raccoltadiprove00tiragoog) is not used: it is the scan of a
1967 reprint, and its OCR garbles most of the Bergamasque, which is set in italics.
"""
import collections, gzip, json, os, re, sys, time, unicodedata, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "lombardo", "tiraboschi")
ID = "vocabolariodeid01tiragoog"
RAW = os.path.join(D, "raw", "tiraboschi.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    files = json.loads(get(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    with gzip.open(RAW, "wb") as f:
        f.write(get(f"https://archive.org/download/{ID}/{name}"))

WORD = re.compile(r"[^\W\d_]+", re.U)
SEP = re.compile(r"\s+(?:[-—–=~]\s*){1,3}(?=\s*\S)")
FURN = re.compile(r"[A-ZÀ-Ü][a-zà-ü]{0,2}\W*|[A-ZÀ-Ü\W\d]+|\W*\d+\W*|\W+")   # running heads, page numbers
NOT_IT = re.compile(r"(?:V\.|Ved|Lo stesso|La stessa|Lo dic|Si dic|Dicesi|Dicono|Detto|Dett|Nel |Nella |In senso"
                    r"|Si usa|Parland|L'Assonica|Vale|Modo|Maniera|Locuz|Espress|Così|Quando|Per |Termine|Sig\."
                    r"|Anche|Ed |E |\W)")
NOT_BG = re.compile(r"\b(?:ed|anche|comunemente|dicesi|dice|ovvero|oppure|vale|cioè|sig|Vedi|il|lo|della|dello"
                    r"|degli|gli|uno|altro|l'altro|più)\b|\w+issim[oaie]\b|\w{3,}mente\b"
                    r"|\w{3,}(?:are|ere|ire|arsi|ersi|irsi)\b|\bV\.", re.I)
# the start of an Italian word, else the OCR has split it
ONSET = re.compile(r"(?i)(?![bcdfgpt][rl]|s[bcdfglmnpqrtv]|[cgs]h|gn|qu|ps|[aeiouàèéìòù]"
                   r"|[bcdfgjlmnprstvz][aeiouàèéìòù])")
STOP = {"Vedi", "Lat", "Gr", "Noi", "Il", "La", "Lo", "Le", "Gli", "I", "E", "Ed", "Di", "Nel", "Nella", "In", "Per",
        "Quel", "Quei", "Quella", "Assonica", "Anche", "Così", "Si", "Ma", "Che", "Dicesi", "Detto", "Un", "Una"}
ODD = re.compile(r"[ywxk]|ii|é[oòó]|[aeiouàèéìòóöüù]{3}|[^\Waeiouàèéìòóöüù]{4}", re.I)

units, cur = [], None
for l in gzip.open(RAW, "rt", encoding="utf-8", errors="replace"):
    l = " ".join(l.split())
    l = re.sub(r"^[|‘'`.,:;_\-©»«\" ]+(?=\w)", "", l)
    if not l or FURN.fullmatch(l):
        if not l and cur is not None and re.search(r"[.!?»)]$", cur):    # else a page break or a gap
            units.append(cur)
            cur = None
        continue
    if cur is None or (l[:1].isupper() and re.search(r"[.!?»]$", cur)):
        if cur is not None:
            units.append(cur)
        cur = l
    else:
        cur += "\n" + l
if cur is not None:
    units.append(cur)


def text(u):
    u = re.sub(r"(\w)[¬-]\s*\n\s*(\w)", r"\1\2", u)    # words cut at the end of a line
    return " ".join(u.replace("’", "'").split())


units = [text(u) for u in units]
# a word read only once in the whole book is mostly an OCR misreading (the Bergamasque words recur)
FREQ = collections.Counter(w.lower() for u in units for w in WORD.findall(u))

def bare(w):
    return unicodedata.normalize("NFD", w.lower()).encode("ascii", "ignore").decode()


rows, seen, group = [], set(), ""
for u in units:
    m = SEP.search(u)
    h = re.match(r"([A-ZÀ-Ü][^\W\d_]+),?\s+[A-ZÀ-Ü]", u)
    if h and (not m or m.start() > 60) and h[1] not in STOP:
        group = h[1]                                    # a headword with its gloss
    if not m:
        continue
    bg, rest = u[:m.start()].strip(), u[m.end():].strip()
    bg = re.split(r",\s*(?=[A-ZÀ-Ü])", bg)[0].strip(" ,")    # alternative phrases: keep the first
    if re.search(r"(?<! o)(?<! e)\s[A-ZÀ-Ü]|-$", bg):
        continue                                        # a headword with its Italian gloss, a cut phrase
    rest = re.sub(r"^(?:\(\s*[^()]{0,40}\)\s*|(?:fig|met|prov|scherz|iron|fam)\.\s*)+", "", rest)
    if not bg[:1].isupper() or not rest[:1].isupper() or NOT_IT.match(rest):
        continue
    it = re.split(r"\.\s|\.$|;|:|\(|\s[-—–=~]|,\s*(?=[A-ZÀ-Ü])|,?\s(?:vale|cioè|dicesi|si dice|e si dice)\b", rest)[0]
    it = re.sub(r",?\s*ecc\W*$", "", it.strip(" ,.»"))
    if re.search(r"[.:;()\[\]{}\"]", bg) or re.search(r"[\d|^_«»*\\/■€$©%&#@<>~“”‘]|\.", bg + it):
        continue
    nb, ni = len(WORD.findall(bg)), len(WORD.findall(it))
    if not (2 <= nb <= 25 and 1 <= ni <= 20) or bg.lower() == it.lower():
        continue
    if not 0.2 <= len(bg) / len(it) <= 5 or NOT_BG.search(bg) or re.search(r"[xywkXYWK]|,\s*\w+\s*$|^\w+\s*,", bg):
        continue                                        # Italian on the Bergamasque side, a list of variants
    long_it = [w for w in WORD.findall(it) if len(w) > 3]
    if not long_it or sum(w[-1] in "aeiouàèéìòùr" for w in long_it) < len(long_it):
        continue                                        # Italian words end in a vowel (or "Far", "Aver")
    if re.search(r"\s(?:di|a|da|in|con|per|il|lo|la|e|o|del|della|un|una|che|ed|al|si)$", it):
        continue                                        # the Italian phrase is cut
    if re.search(r"[a-zà-ü][A-ZÀ-Ü]|\s\w$|^\w\s", bg + " " + it) or re.search(r"\s[A-ZÀ-Ü]", it):
        continue
    if any(FREQ[w.lower()] <= 1 and ODD.search(w) for w in WORD.findall(bg) if len(w) >= 4):
        continue
    if any(re.search(r"[kwxy]|[^\Waeiouàèéìòù]{4}", w) for w in long_it) or any(ONSET.match(w) for w in long_it):
        continue
    if any(FREQ[w.lower()] <= 1 for w in WORD.findall(it) if 2 <= len(w) <= 5):
        continue                                        # a piece of an Italian word the OCR has split
    if (bg, it) not in seen:
        seen.add((bg, it))
        stem = bare(group)[:3]
        under = any(bare(w).startswith(stem) for w in WORD.findall(bg))   # else the headword was lost
        rows.append(["lmo_east", bg, "it", it, "", "0", group if under else ""])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))
