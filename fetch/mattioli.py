"""Phrases of the Vocabolario romagnolo-italiano of Antonio Mattioli (Imola, Galeati, 1879, public domain), from the
OCR of the Google scan on the Internet Archive (the hOCR search text, one paragraph to a line; the plain-text OCR
of the item is not served).

    python fetch/mattioli.py [<data>] [--download]

An entry opens with the Romagnol headword and the Italian one in capitals ("Léngua. LINGUA, sf. ...") and gives its
phrases inline as sentences, the Romagnol phrase followed by its Italian rendering ("Ste ben la léngua in bóca.
Avere buona parlantina, Essere bravo parlatore."). The pair kept is a sentence that contains the headword (its
first 3 or 4 letters, accents included) with the first rendering of the sentence that follows it, up to the first
comma; sentences are split at full stops that do not close an abbreviation (sm., agg., fig., V., ...). For a
headword without an accent the phrase must also hold an accented or non-Italian word. Phrases with Italian words
(ending in -o, or infinitives in -are, -ere, -ire), labels on the Italian side and pairs with misread words (a
Romagnol word of 3 letters or more read only once in the book, "eh'" for "ch'", an Italian word never found in the
Italian side of the other sources of data/ or read fewer than 3 times in the book and there, "che che") are left
out, and so are phrases with the Italian "il", "della", "nella", "qualche", "gli". The OCR has errors, so the pairs are not clean; group is the headword.
"""
import collections, gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _periodvocab import italian_lexicon

ID = "vocabolarioroma00mattgoog"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "mattioli"
RAW = D / "raw" / f"{ID}_hocr_searchtext.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_hocr_searchtext.txt.gz"
    RAW.write_bytes(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read())

WORD = re.compile(r"[^\W\d_]+")
ABBR = (r"(?:sm|sf|s|m|f|agg|ag|vn|va|vr|v|dim|pegg|accr|fig|V|ecc|aw|avv|superl|locuz|pl|prov|met|esc|term|cong|"
        r"prep|interj|vo|si|ara|elllt|ellitt|part|pass|pres|lat|gr|fr|T|d|es|p|n|cioè)")
LABEL = re.compile(r"(?:V|Vale|Vedi|Si dice|Dicesi|Detto|Lo stesso|Cioè|Per|Modo|Fig|Prov|Locuz|Specie|Sorta)\b")
HEAD = re.compile(r"^([A-ZÀ-Ý][^\s.]{1,20})\.\s+([A-Z ,]{3,})[,.]")      # "Léngua. LINGUA, sf."
ACC = re.compile(r"[àèéìòóù]")
ITFUNC = re.compile(r"\b(?:il|della|nella|qualche|gli|che che)\b", re.I)


def entries(text):
    cur = ""
    for l in text.splitlines()[200:]:                       # after Google's notice and the front matter
        l = " ".join(l.split())
        if re.fullmatch(r"\W*\d*\W*|[A-Z]{2,4}|[—\-\s\d]+", l):     # page numbers and running heads
            continue
        if re.match(r"^[A-ZÀ-Ý][^\s.]{1,20}\.\s+(?:[A-Z]{2,}|V\.)", l):
            if cur:
                yield cur
            cur = l
        else:
            cur = (cur + " " + l).strip()
    if cur:
        yield cur


def sentences(body):
    out, cur = [], ""
    for tok in re.split(r"(?<=\.)\s+|\s+—\s+|\s*;\s*", body):
        cur = (cur + " " + tok).strip()
        if cur.endswith(".") and not re.search(r"\b" + ABBR + r"\.$", cur, re.I):
            out.append(cur[:-1].strip())
            cur = ""
        elif not cur.endswith("."):
            out.append(cur)
            cur = ""
    if cur:
        out.append(cur.rstrip("."))
    return [s.strip(" ,—«»") for s in out if s.strip(" ,—«»")]


def pairs(text, lexicon):
    text = re.sub(r"(\w)- (\w)", r"\1\2", text)                # words cut at the end of a line
    freq = collections.Counter(w.lower() for w in WORD.findall(text))
    for e in entries(text):
        m = HEAD.match(e)
        if not m:
            continue
        head = m[1]
        pre = head.lower()[:4] if len(head) >= 5 else head.lower()[:3]
        accented = bool(ACC.search(pre))
        ss = sentences(e[m.end():])
        for a, b in zip(ss, ss[1:]):
            if not a[:1].isupper() or not b[:1].isupper() or not any(w.lower().startswith(pre) for w in a.split()):
                continue
            if not accented and not any(ACC.search(w) and not w.lower().endswith(("à", "è", "ì", "ò", "ù"))
                                        or lexicon[w.lower()] < 3 for w in WORD.findall(a)):
                continue
            if "," in a and not all(any(w.lower().startswith(pre) for w in x.split()) for x in a.split(",")):
                continue
            b = re.split(r",\s*" + ABBR + r"\b", b)[0]
            b = re.split(r"\s*\(|:", b)[0].split(",")[0].strip()
            na, nb = len(WORD.findall(a)), len(WORD.findall(b))
            if not (2 <= na <= 20 and 1 <= nb <= 20) or nb == 1 and len(b) < 4:
                continue
            if re.search(r"[^\w\s'’!?,]|\d|\w[A-Z]", a + " " + b) or LABEL.match(b):
                continue
            if any(len(w) >= 4 and w[-1] == "o" or len(w) >= 5 and w[-3:] in ("are", "ere", "ire")
                   for w in WORD.findall(a.lower())):
                continue
            if any(freq[w.lower()] < 2 for w in WORD.findall(a) if len(w) >= 3):
                continue
            ws = [w.lower() for w in WORD.findall(b) if len(w) >= 3]
            if sum(freq[w] < 3 and lexicon[w] < 3 for w in ws) > (1 if len(ws) >= 4 else 0):
                continue
            if any(lexicon[w] == 0 for w in ws) or re.search(r"\bche che\b", b):
                continue                                        # a misread or non-Italian word in the rendering
            if ITFUNC.search(a) or re.search(r"\beh'", a):
                continue                                        # Italian words or misread "ch'" in the phrase
            yield a, b, head


if __name__ == "__main__":
    text = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
    write(D, (("eml", a, "it", b, "", 0, h) for a, b, h in pairs(text, italian_lexicon(DATA, [D]))))
