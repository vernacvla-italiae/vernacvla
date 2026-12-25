"""Phrases and proverbs of the Fraseologia sicolo-toscana of Michele Castagnola (Catania, 1863, public
domain), from the OCR of the Google scan on the Internet Archive.

    python fetch/castagnola_fraseologia.py <data> [--download]

An entry is "Headword. Sicilian phrase. = Italian explanation. — Tuscan phrase of the same sense", the
further phrases of a headword being numbered ("2. Nesciri d'affanni. = uscir di intrighi. — Uscir dal
fango"); when the phrase needs a comment instead of a gloss, the comment follows the phrase ("Si dice a
chi...", "Dicesi quando...") and there is no "=". Paragraphs are joined across column and page breaks
when the next one does not open with a number or a headword in small capitals. The Tuscan side is an
idiomatic equivalent of the time, not a translation, so the phrases are not pairs: each phrase with its first
Tuscan phrase after the dash (up to the first ";" or ":") and, as its meaning, the explanation after "="
(unless that is a comment, "si dice", "vale", ...) goes to idioms.tsv (lang, saying, literal_it,
equivalent_it, meaning, source = headword.n), which fetch/equivalenti_rivisti.py merges into the sayings
of the site. Cross references ("V. Àscia N. 1.") and phrases that keep a comment are left out. The OCR has
errors, so every word of 3+ letters of the Italian side, and 80% of those of the Sicilian side, must occur
in the same side of the other Sicilian sources of data/ (Italian also of the Sardinian ones).
"""
import glob, gzip, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "siciliano", "castagnola-fraseologia")
ID = "fraseologiasico00castgoog"
RAW = os.path.join(D, "raw", ID + "_djvu.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.txt", headers=UA)
    gzip.open(RAW, "wb").write(urllib.request.urlopen(req, timeout=300).read())

text = gzip.open(RAW, "rt", encoding="utf-8").read()
start = text.find("AL LETTORE")
text = text[start:]
# the dictionary starts at the first entry of A
m = re.search(r"\n\s*A(?:BBA|bba)\w*\. ", text)
text = text[m.start():] if m else text

# paragraphs, with hyphenated line ends joined
paras = []
for p in re.split(r"\n\s*\n", text):
    lines = [l.strip() for l in p.split("\n") if l.strip()]
    if not lines:
        continue
    s = ""
    for l in lines:
        if s.endswith("-"):
            s = s[:-1] + l
        else:
            s = (s + " " + l).strip()
    paras.append(s)

NUM = re.compile(r"^(\d{1,2}|d)\s*[.,]\s+")
# a headword in small capitals: a capital, then a word with some capitals inside, then a full stop
HEAD = re.compile(r"^([A-ZÀ-Ý][\wÀ-ÿ'’]*(?:\s[\wÀ-ÿ'’]+)?)\s?\.\s+")


def is_head(p):
    m = HEAD.match(p)
    if not m:
        return False
    w = m.group(1)
    return len(w) <= 22 and (sum(c.isupper() for c in w[1:]) >= 1 or len(p) > 25)


def is_noise(p):
    return len(p) < 12 and not ("=" in p or "—" in p)


entries, head = [], None
for p in paras:
    if is_noise(p):
        continue
    if NUM.match(p):
        entries.append([head, NUM.sub("", p)])
    elif is_head(p) and (not entries or "—" in entries[-1][1] or "V." in entries[-1][1]
                         or sum(c.isupper() for c in HEAD.match(p).group(1)[1:]) >= 2):
        m = HEAD.match(p)
        head = m.group(1)
        entries.append([head, p[m.end():]])
    elif entries:
        entries[-1][1] += " " + p
    else:
        m = HEAD.match(p)
        if m:
            head = m.group(1)
            entries.append([head, p[m.end():]])

COMMENT = re.compile(r"\b(Si dice|Dicesi|Suol dirsi|Si suol|Diccsi|Dicono|Usasi|Detto|Vale|Si usa|Modo|"
                     r"Esclamazione|Maniera|Parole|Dicons|Per |Fig\.|Prov\.|Blet\.|Met\.?$|Met\.|Iron\.|fam\.|m\. b\.|Scherz\.|ig$)", re.I)
BAD_GLOSS = re.compile(r"^(si |dicesi|vale|detto|dice|modo|maniera|voce|usasi|suol|e vale|lo stesso|v\. )", re.I)


def clean(s):
    s = re.sub(r"(\w)- (\w)", r"\1\2", s)
    s = re.sub(r"[•\^%$|{}\[\]<>~*_]", "", s)
    s = re.sub(r"\s+([,;:.!?])", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip(" .,;:-–")
    return s


def plausible(s):
    """No digits, no stray symbols, no word with a capital inside it (OCR of small capitals or noise)."""
    if sum(c.isalpha() for c in s) < 3 or re.search(r"[\d«»£?§¬]|\w[^\w\s'’,;:.!-]\w", s):
        return False
    return not any(re.search(r"[a-zà-ÿ][A-ZÀ-Ý]", w) for w in s.split())


def italian_looking(s):
    """Words of 3+ letters ending in -o or -e are rare in Sicilian and common in Italian comments."""
    ws = [w.lower().strip(".,;:!'’") for w in s.split()]
    ws = [w for w in ws if len(w) >= 3]
    it = [w for w in ws if w[-1] in "oe" and w not in ("chè", "poi")]
    return len(it) >= 2 and len(it) >= 0.3 * len(ws)


# known words: the Italian side and the Sicilian side of the other Sicilian sources of data/ (and the
# Italian side of the Sardinian ones); a side with OCR-garbled words is left out
ITW, SCW = set(), set()
for f in glob.glob(os.path.join(os.path.dirname(os.path.dirname(D)), "s*", "*", "pairs.tsv")):
    if os.path.dirname(f) == D:
        continue
    for line in open(f, encoding="utf-8"):
        c = line.split("\t")
        if len(c) > 3 and c[2] == "it":
            ITW.update(re.findall(r"[a-zà-ÿ]+", c[3].lower()))
            if c[0] == "scn":
                SCW.update(re.findall(r"[a-zà-ÿ]+", c[1].lower()))


def known(s, vocab, share):
    ws = [w for w in re.findall(r"[a-zà-ÿ]+", s.lower()) if len(w) > 2]
    return bool(ws) and sum(w in vocab for w in ws) >= share * len(ws)


rows, n = [], {}
for head, body in entries:
    body = body.replace("—", " — ").replace("-^", " — ").replace("•— ", " — ")
    body = re.sub(r"\s+", " ", body)
    # the "=" is often read as "rr", "rrr", "ss", "sss" glued to the next word
    body = re.sub(r"\.\s?(?:rrr?|sss?)(?=[a-zà-ÿ])", ". = ", body)
    body = re.sub(r"[.,]?\s(?:rrr?|sss?)\s(?=[a-zà-ÿ])", " = ", body)
    if re.search(r"\bV\.\s*[A-ZÀ-Ý]", body.split("—")[0]):
        continue
    if "—" not in body:
        continue
    left, right = body.split("—", 1)
    if "=" in left:
        sic, gloss = left.split("=", 1)
    else:
        sic, gloss = left, ""
    # a comment after the phrase ends the Sicilian side
    c = COMMENT.search(sic)
    if c:
        sic = sic[:c.start()]
    sic = re.sub(r"\.\s?(?:[sr]|Fi\w{0,2})\s*$", "", clean(sic))
    gloss = re.sub(r"^[sr]\s+", "", clean(gloss.split("=")[0]))
    equiv = clean(re.split(r"[;:]|\s=|\bo\b\s+(?=[a-z]+re\b)", right)[0])
    equiv = re.sub(r"^(fam|m\. b|Prov|Fig|scherz)\.\s*", "", equiv, flags=re.I)
    if sic.startswith(("»", "«")) or not plausible(sic) or italian_looking(sic) or len(sic.split()) > 25 \
            or not known(sic, SCW, 0.8):
        continue
    key = (head or "").strip()
    n[key] = n.get(key, 0) + 1
    if not (gloss and not BAD_GLOSS.match(gloss) and plausible(gloss) and len(gloss.split()) <= 25
            and known(gloss, ITW, 1)):
        gloss = ""
    if equiv and plausible(equiv) and len(equiv.split()) <= 25 and known(equiv, ITW, 1):
        rows.append(("scn", sic, "", equiv, gloss, f"{key}.{n[key]}"))

# the sayings of the site are shown to the reader: only sides made of letters and plain punctuation, without
# stray single letters (OCR debris such as "Fi(", "tare", "a man. univa"), and sayings of 3+ words
SAFE = re.compile(r"^[A-Za-zÀ-ÿ'’ ,;.!-]+$")
DEBRIS = re.compile(r"(?:^|\s)(?![aeioèàòùìAEIO]\b)[A-Za-zÀ-ÿ]\b(?!')")
rows = [r for r in rows if len(r[1].split()) >= 3 and all(SAFE.match(x) and not DEBRIS.search(x) for x in (r[1], r[3]))
        and not COMMENT.search(r[1])]
seen = set()
with open(os.path.join(D, "idioms.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\tsaying\tliteral_it\tequivalent_it\tmeaning\tsource\n")
    for r in rows:
        if r[1:4] not in seen:
            seen.add(r[1:4])
            f.write("\t".join(r) + "\n")
print(len(seen), "sayings ->", os.path.join(D, "idioms.tsv"))
