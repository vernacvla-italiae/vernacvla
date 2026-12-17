"""Phrases and proverbs of Gaetano Frisoni, Dizionario moderno genovese-italiano e italiano-genovese
arricchito di una raccolta di mille proverbi liguri (Genova, Donath, 1910), from the OCR of the scan
on the Internet Archive.

    python fetch/frisoni.py <data> [--download]

In the Genoese-Italian part the senses of an entry are separated by "||" (which the OCR reads as
"|j", "jj", "[|", ...), and a phrase is a sense written "Genoese phrase, Italian phrase", where a
long dash stands for the headword ("Alsà ... || — o gommio, alzare il gomito"); the pair kept is the
phrase with the first Italian rendering, after the Genoese variants that may come first ("— de forca,
de galea, scampaforca"). Senses without the dash (definitions), phrases of one word,
plurals ("— i") and grammatical notes are left out. The collection of proverbs at the end prints each
Genoese proverb followed by its Italian equivalent, under a heading word ("Aegua."); a proverb is
paired with the sentence after it when the first reads as Genoese and the second as Italian (their
function words, and the letters x, æ, ù that Italian does not have). The OCR has errors, more in the
Genoese printed in italics, so the pairs are marked as not clean; group = headword or heading.
"""
import gzip, json, os, re, sys, urllib.parse, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "ligure", "frisoni")
ID = "Dizionario-moderno-genovese-italiano-e-italiano-genovese-Arricchito-di-una-raccol-PHAIDRA_o_78919"
RAW = os.path.join(D, "raw", "frisoni.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()


if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    files = json.loads(get(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    with gzip.open(RAW, "wb") as f:
        f.write(get(f"https://archive.org/download/{ID}/{urllib.parse.quote(name)}"))

WORD = re.compile(r"[^\W\d_]+", re.U)
LINES = [" ".join(l.split()) for l in gzip.open(RAW, "rt", encoding="utf-8", errors="replace")]
START = next(i for i, l in enumerate(LINES) if l.startswith("A, art."))
END = next(i for i, l in enumerate(LINES) if l.startswith("NOMI PROPRI"))
PSTART = next(i for i, l in enumerate(LINES) if i > END and l == "Accatta.")
PEND = next(i for i, l in enumerate(LINES) if i > PSTART and l.startswith("AVVERTENZE"))
FURNITURE = re.compile(r"^(?:[A-Z]{2,4}|\W*\d*\W*|[—–-]?\s*[T\d]+\s*[—–-]?|.{1,2})$")
rows = []

# ---- the dictionary: entries, senses, phrases with the dash
HEAD = re.compile(r"^([A-ZÀ-ÝÆ][^\s,.]*)\s*,\s*(?:\S{1,4}\s?\.|n\.\s?p\.|p\.\s?p\.)")
SEP = re.compile(r"(?<!\S)(?:[|\[\]jJ1l!\\)(]{2,3}|\||Il|W|\\\\)(?=\s)")
POS = re.compile(r"\b(?:v|s|agg|avv|p|r|n|a|f|m|pl|plur|cong|prep|pron)\s?\.\s")
BAD = re.compile(r"\bV\.|\bvedi\b|\(|\)|\d|[■|{}\[\]<>^*«»\"%$&#@~\\/=]|\bfig\b|\bmetaf")


LIJ = re.compile(r"[^\W\d_]-[aoei]\b|nn-[ae]|x|éu|èu|ëu|æ", re.I)
ITAW = {"è", "un", "che", "ma", "se", "si", "non", "il", "per"}
FIRST = {"de", "do", "o", "ùn", "ûn", "ùnn-a", "co", "e", "pe", "in sciò", "in scià"}


def variant(it, lij):
    """A Genoese variant of the phrase instead of its Italian: Genoese letters, a Genoese article or
    preposition at the start, or a short first word that the phrase has after its own first word
    ("Caccia a minestra, a pasta")."""
    ws = [w.lower() for w in re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)?", lij)]
    w = (re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)?", it.lower()) or [""])[0]
    return bool(LIJ.search(it) or w in FIRST or re.match(r"(?i)in sci[òà]\b|co-", it)
                or (len(w) <= 3 and w not in ITAW and w in ws[1:]))


def entries():
    head, body = None, []
    for l in LINES[START:END]:
        if not l or FURNITURE.match(l):
            continue
        m = HEAD.match(l)
        if m:
            if head:
                yield head, " ".join(body)
            head, body = m.group(1), [l[m.end(1):]]
        elif head:
            if body and body[-1].endswith(("¬", "-")) and l[:1].islower():
                body[-1] = body[-1][:-1] + l
                continue
            body.append(l)
    if head:
        yield head, " ".join(body)


for head, text in entries():
    if not re.fullmatch(r"[^\W\d_][^\W\d_'’-]*", head) or re.search(r".[A-ZÀ-ÝÆ]", head):
        continue                                       # headword garbled by the OCR ("È$8", "BaQssou")
    hw = head.lower()
    for sense in SEP.split(text)[1:]:
        sense = sense.strip(" .;")
        if "—" not in sense or "," not in sense:
            continue
        lij, rest = sense.split(",", 1)
        if "—" not in lij or re.search(r"—\s*i\b|\bq[cd]\b", lij) or POS.search(lij + " ") or BAD.search(lij):
            continue
        lij = re.sub(r"\s*—\s*", f" {hw} ", lij).strip()
        lij = " ".join(lij.split())
        # the OCR reads a final "à" (infinitives, "andà") as "d"; Genoese words do not end in "d"
        lij = re.sub(r"(?<=[^\W\d_])d\b", "à", lij)
        it = re.split(r"[;:(]|\|| [VX]\.| — |\bcioè\b|\bossia\b|\bo sia\b", rest)[0]
        # Frisoni often lists Genoese variants before the Italian ("— de forca, de galea, scampaforca"):
        # the Italian is the first piece that is not a variant
        it = next((x for x in (x.strip(" .»'") for x in re.split(r",|\. ", it)) if not variant(x, lij)), "")
        it = re.sub(r"(?<=\w) I (?=\w)", " ", it)          # "||" read as "I"
        if not it or BAD.search(it) or POS.search(it + " ") or "—" in it or re.match(r"[Vv]\b", it) \
                or re.search(r"\bq[cdu]\b", it) or sum(c.isalpha() for c in it) < 4:
            continue
        nl, ni = len(WORD.findall(lij)), len(WORD.findall(it))
        if not (2 <= nl <= 15 and 1 <= ni <= 20) or lij.lower() == it.lower() or (nl >= 5 and ni == 1):
            continue
        if not it[:1].isalpha():
            continue
        rows.append(["lij", lij[0].upper() + lij[1:], "it", it[0].upper() + it[1:], "", "0", head])

# ---- the proverbs: Genoese paragraph, then its Italian equivalent
ITA = set("il lo gli che non del della dello dei delle degli nel nella nei per sono di ed quel quello "
          "questo con è al alla dal dalla più vuol".split())
GEN = set("o 0 v no ghe xe de pe ciù ascì ùn ûn a-o da-o de-o in-a co-o pe-o son l'ha a-a da-a do da-i "
          "a-i ti mi lê ëu ou chi l'è".split())


def lang(t):
    """Genoese minus Italian evidence: function words, and letters that Italian does not have."""
    t = t.lower()
    ws = re.findall(r"[^\W_]+(?:-[oaie]\b|'[^\W\d_]+)?", t)
    g = sum(w in GEN for w in ws) + len(re.findall(r"x|æ|ù|nn-|[eè]u|ëu|óu\b|[^\W\d_]à\b", t))
    i = sum(w in ITA for w in ws) + len(re.findall(r"[^\W\d_]{2}(?:are|ere|ire|mente)\b|\bgl", t))
    return g - i


# paragraphs (separated by blank lines); a paragraph cut by a page is joined again, and one that
# holds two sentences on separate lines is split
paras, cur = [], []
for l in LINES[PSTART:PEND] + [""]:
    if l and (FURNITURE.match(l) or not WORD.findall(l)):
        continue
    if l:
        if cur and re.search(r"[.!?]\W{0,3}$", cur[-1]) and re.match(r"\W{0,2}[A-ZÀ-ÝÆ]", l):
            paras.append(cur)
            cur = []
        cur.append(l)
    elif cur:
        paras.append(cur)
        cur = []
units = []
for p in paras:
    t = re.sub(r"(\w)[¬-]\s+(\w)", r"\1\2", " ".join(p))
    if units and not re.search(r"[.!?]\W{0,3}$", units[-1]) and t[:1].islower():
        units[-1] += " " + t
    else:
        units.append(t)

NPHRASE = len(rows)
heading, i = None, 0
while i < len(units) - 1:
    g, it = units[i], units[i + 1]
    if re.fullmatch(r"\W*[A-ZÀ-ÝÆ][^\s.]*\.\W*", g):            # heading word
        heading = g.strip(" .•,'\"/")
        i += 1
        continue
    if re.fullmatch(r"\W*[A-ZÀ-ÝÆ][^\s.]*\.\W*", it):
        i += 1
        continue
    if lang(g) - lang(it) >= 2 and lang(it) <= 0 and lang(g) >= 0:
        g = re.sub(r"\s+([,.;:!?])", r"\1", g).strip(" •,'\"")
        it = re.sub(r"\s+([,.;:!?])", r"\1", it).strip(" •,'\"")
        it = re.sub(r"\s*\([^()]*\)", "", it)
        g, it = (re.sub(r"(?:\s+(?:[^\w\s]+|[a-z]))+$", "", x) for x in (g, it))   # stray marks
        g = re.sub(r"\s*\((?:pop|lett)[^()]*\)", "", g)
        ng, ni = len(WORD.findall(g)), len(WORD.findall(it))
        if (2 <= ng <= 50 and 2 <= ni <= 60 and not re.search(r"[■{}\[\]<>^*%$&#@~\\|()]|\d", g + it)
                and 0.5 <= ni / ng <= 2 and g[:1].isupper() and it[:1].isupper()):
            rows.append(["lij", g, "it", it, "", "0", heading or ""])
        i += 2
    else:
        i += 1

PROVERB = {id(r) for r in rows[NPHRASE:]}
# the OCR reads the elided article l' as "V " or "T " ("Piggià V àudio"); an Italian side with OCR marks,
# a word broken at a line end ("Chie- E dere", "Lettiera- J") or a fragment of under 4 letters is dropped
# (and à as d also before an enclitic, "Torndse", "Ddghe"; "Avef" is "Avei"); a leading bullet is
# stripped, and a Genoese side with a word the OCR garbled beyond repair (no vowel, q without u, four
# consonants in a row, a capital inside the word) is dropped, as is an Italian side with Genoese letters
for r in rows:
    r[1] = re.sub(r"(?<!\S)[VT] (?=[aeiouàèéìòóùAEIOUÀÈÉÌÒÙ])", "l'", r[1])
    for k in (1, 6):                                   # the phrase and its headword
        r[k] = re.sub(r"(?<=[^\W\d_])d(?=(?:se|ghe|gbe|lo|la|li|le|ne|ghe|sela|selo|seghe|ghelo)\b|\b)", "à", r[k])
        r[k] = re.sub(r"\b([Aa])vef\b", r"\1vei", r[k])
    r[1] = re.sub(r"^[^\w«]+", "", r[1])
    r[1] = r[1][0].upper() + r[1][1:]
V = "aeiouàèéìòóùâêîôûäëïöüæyAEIOUÀÈÉÌÒÙÂÊÎÔÛÄËÏÖÜÆY"
GARBLED = re.compile(rf"\b[^\W\d_{V}]{{2,}}\b(?<!\b[cgCG]h)|[qQ](?!u)|[^\W\d_{V}]{{4,}}|[a-zà-ÿ][A-ZÀ-Ý]")
BROKEN = re.compile(r"[®©™|\[\]{}]|[^\W\d_]- |-\W*$")
rows = [r for r in rows if r[1] and not BROKEN.search(r[3]) and not re.search(r"[®©™|\[\]{}]", r[1])
        and (len(r[3].split()) > 1 or len(r[3]) >= 4) and not GARBLED.search(r[1]) and not LIJ.search(r[3])]

seen, out = set(), []
for r in rows:
    if (r[1], r[3]) not in seen:
        seen.add((r[1], r[3]))
        out.append(r)
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in out:
        f.write("\t".join(r) + "\n")
np = sum(id(r) in PROVERB for r in out)
print(len(out), "pairs (%d phrases, %d proverbs) ->" % (len(out) - np, np), os.path.join(D, "pairs.tsv"))
