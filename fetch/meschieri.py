"""Phrases of the Vocabolario mirandolese-italiano of Eugenio Meschieri (Bologna, 1876, public
domain), from the OCR of the Google scan on the Internet Archive.

    python fetch/meschieri.py <data> [--download]

Each entry is "Headword — n./v./agg. Italian ...", followed by phrase sub-entries written
"Mirandolese phrase. — Italian rendering." ("Essar mal in arnés. — Essere in cattivo arnese"),
each on a new line or run on after the previous one. The pair kept is the phrase with the first
sentence of the rendering, up to the first ";" (of a list of short synonyms only the first);
headwords, single words, cross references, renderings that are explanations ("Dicesi di ...") and
pairs with words the OCR misread (read once in the book with unlikely letters, or stray capitals)
are left out. The OCR has errors, so the pairs are not clean; group is the headword.
"""
import collections, gzip, json, os, re, sys, time, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "emiliano", "meschieri-mirandolese")
ID = "vocabulariomira00mescgoog"
RAW = os.path.join(D, "raw", "meschieri.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read()


if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    files = json.loads(get(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    with open(RAW, "wb") as f:
        f.write(gzip.compress(get(f"https://archive.org/download/{ID}/{name}")))

WORD = re.compile(r"[^\W\d_]+", re.U)
POS = re.compile(r"^(?:n|v|agg|avv|prep|cong|pron|inter|interj|art|part|esci|escl|m)\b\.?", re.I)
UPPER = "A-ZÀ-ÝÈÉÒÓÙÌ"
# a phrase run on after the previous one: sentence end, then a capital and a " — " before the next stop
RUNON = re.compile(rf"(?<=[.!?])\s+(?=[{UPPER}][^.—]{{3,90}}?[.!?]?\s+[—–]\s)")
GLOSS = re.compile(r"^(?:Dicesi|Dicono|Si dice|Detto|Dett|Vale|Per |Lo stesso|Modo|Maniera|Locuz|"
                   r"Specie|Sorta|Così|Quando|Cioè|Esclam|Voce|Termine|Frase|Prov|Fig|V\.|Vedi)", re.I)
ODD = re.compile(r"[ywxk]|ii|[^aeiouàèéìòóùáíúj']{4}", re.I)
SHORT = r"il|lo|la|di|da|in|su|un|ai|al|del|per|con|non|me|te|se|ne|ci|mi|ti|che|chi|si|e|o|a|ad"


def fix(s):
    s = re.sub(r"\bV(?=\s?[aeiouàèéìòóùh])", "l'", s)          # "V orologio" = l'orologio
    s = re.sub(r"(?<=\s)r (?=[aeiouàèéìòóù])", "l'", s)       # "su r arloi"
    s = re.sub(r"\beh'", "ch'", s)
    s = re.sub(r"(?<=[a-zà-ù])-+\s+(?=[a-zà-ù])", "", s)      # "Te-- laio"
    s = re.sub(r"\b1'(?=\s?[^\W\d_])", "l'", s)
    s = re.sub(r"\s+([,;:.!?])", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
text = re.sub(r"(\w)[-¬]\s*\n\s*(?:\n\s*)*(\w)", r"\1\2", text)    # words split at line ends
FREQ = collections.Counter(w.lower() for w in WORD.findall(text))


def misread(s, italian=False):
    if re.search(r"(?<!\S)(?![aeiouàèéìòóùAEIOUÈ]\b)[^\W\d_](?!\S)(?!')|[a-zà-ý][A-ZÀ-Ý]|\b[A-ZÀ-Ý]{2}"
                 r"|\s[A-ZÀ-Ý]|[\\^*%$#@<>{}\[\]|~=+/_0-9]", s):
        return True
    return any(FREQ[w.lower()] <= 1 and (ODD.search(w) or italian and w[-1] not in "aeiouàèéìòóù")
               for w in WORD.findall(s) if len(w) >= 4)


def paragraphs(text):
    lines = text.splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("Abàooh"))
    end = next(i for i, l in enumerate(lines) if i > start and "COREIGE" in l)
    cur = []
    for l in lines[start:end] + [""]:
        l = l.strip()
        # page heads ("12 ARS'", "ARL"), page numbers and Google marks
        if re.fullmatch(r"[\d\W]*[A-ZÀ-Ý']{2,4}[\d\W]*|\W*\d+\W*|.*Google.*|.{0,3}", l):
            if cur:
                yield " ".join(cur)
            cur = []
            continue
        cur.append(l)


def units():
    head = ""
    for p in paragraphs(text):
        for u in RUNON.split(p):
            m = re.match(r"^(.+?)[.!?,]?\s+[—–]\s+(.+)$", u)
            if not m:
                continue
            dial, rest = m.group(1).strip(), m.group(2).strip()
            if POS.match(rest):                         # a headword
                head = re.split(r"[,\s]", dial)[0]
                continue
            yield head, dial, rest


rows, seen = [], set()
for head, dial, rest in units():
    dial = fix(dial).strip(" .,;:")
    it = re.sub(r"\b(ecc|ass|es|Es|tr|intr|trans|cfr|fig|pl|sing|agg|avv|T)\.", r"\1§", fix(rest) + " ")
    it = re.split(r"\.\s|;|\(|:|\s[—–]\s|!", it)[0].replace("§", ".")
    it = re.sub(r",?\s+(?:e\s+)?(?:ass|ecc|fig)\.?$", "", it.strip(" .,;:"))
    parts = [p.strip() for p in it.split(",")]
    if len(parts) > 1 and all(len(WORD.findall(p)) <= 2 for p in parts):
        it = parts[0]
    nd, ni = len(WORD.findall(dial)), len(WORD.findall(it))
    if not (2 <= nd <= 25 and 1 <= ni <= 30) or not dial[:1].isupper() or not it[:1].isupper():
        continue
    if GLOSS.match(it) or GLOSS.match(dial) or dial.lower() == it.lower():
        continue
    if re.search(r"\d|[\"()]|-$", dial + it) or not 1 / 3 <= len(dial) / len(it) <= 3:
        continue
    if re.search(rf"\s(?:{SHORT})$", it, re.I) or re.search(r"\b(?:V|Vedi|ecc|Es)\b\.?", dial):
        continue
    # Mirandolese drops final -o and -e: a phrase with such words is an Italian sense, not a phrase
    if sum(len(w) >= 4 and w[-1] in "oe" for w in WORD.findall(dial.lower())) >= 1:
        continue
    if misread(dial) or misread(it, True) or (dial, it) in seen:
        continue
    seen.add((dial, it))
    rows.append(["eml", dial, "it", it, "", "0", head])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))
