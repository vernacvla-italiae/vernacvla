"""Phrases of the Vocabolario parmigiano-italiano of Carlo Pariset (Parma, Battei, 1885-1892, public domain), volume
1 (A-L), the only one on the Internet Archive, from the OCR of the Google scan (Oxford copy).

    python fetch/pariset.py [<data>] [--download]

Pariset writes a phrase as a paragraph or a sentence of its own, the Parmesan phrase followed by its Italian
rendering in lower case after a comma, and then the comments ("Alzar i coren, alzar le corna. Minacciare, ...",
"Gnir il luzzi a l'occ, venire i luccioloni. Lacrimare."). The pair kept is a sentence of 2 to 20 Parmesan words
without a comma, with the Italian up to the next comma, full stop, semicolon, colon or bracket. Explanations in
Italian (a Parmesan side with a word of 4 letters or more ending in -o or -e, or with every word read at least 3
times in the Italian side of the other sources of data/ and none accented), cross references ("Vedi ...") and pairs
with misread or dialect words on the Italian side (a Parmesan word of 3 letters or more read fewer than 2 times in
the book, or an Italian word of 3 letters or more read fewer than 3 times in the Italian of the other sources) are
left out, as are Parmesan sides of 2 words or more all read at least 10 times in that Italian (an explanation),
Italian sides opening as a fragment of the next clause ("e ", "al ", "in t") and one-word renderings close to a
Parmesan word of a longer phrase (an Italian side cut short, "Cioma del Leon, chioma"). "V" and "f" before a word,
misreadings of "l'", "dia", of "dla", and "eh'", of "ch'", are corrected. The OCR has errors, so the pairs are not
clean; group is the headword.
"""
import collections, difflib, gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _periodvocab import italian_lexicon

ID = "vocabolarioparm00parigoog"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "pariset"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()))

WORD = re.compile(r"[^\W\d_]+")
ACC = re.compile(r"[àèéìòóùÀÈÉÌÒÓÙ]")
FUNC = set("del dla dil dal dla dl al il la el con per par che chi non una von".split())
NOT_IT = re.compile(r"(?:vedi|v|vale|cioè|detto|dicesi|si dice|lo stesso|sorta|specie|modo|term|fig|anche)\b", re.I)


def paragraphs(text):
    text = re.sub(r"(\w)[-¬^]\s*\n\s*(\w)", r"\1\2", text).replace("*", "'").replace("’", "'")
    for p in re.split(r"\n\s*\n", text):
        p = " ".join(p.split())
        if len(p) > 6 and not re.fullmatch(r"[\W\d]*\w{0,3}[\W\d]*", p):
            yield p


def pairs(text, lexicon):
    freq = collections.Counter(w.lower() for w in WORD.findall(text))
    head = ""
    for p in paragraphs(text[20000:]):                        # after Google's notice and the preface
        m = re.match(r"^([A-ZÀ-Ý][^\s,.]{1,20}),\s", p)
        if m:
            head = m[1]
        for s in re.split(r"(?<=[a-zàèéìòù])\.\s+(?=[A-ZÀ-Ý'])", p):
            m = re.match(r"^([A-ZÀ-Ý'][^,.;:()]{3,120}?),\s+([a-zàèéìòù][^.;:()]*)", s)
            if not m:
                continue
            d, it = m[1].strip(), m[2].split(",")[0].strip()
            d = re.sub(r"(?<=\s)[Vf]\s+(?=\w)", "l'", re.sub(r"\bdia\b", "dla", re.sub(r"\beh'", "ch'", d)))
            wd, wi = WORD.findall(d), WORD.findall(it)
            if not (2 <= len(wd) <= 20 and 1 <= len(wi) <= 20) or len(wi) == 1 and len(it) < 4:
                continue
            if NOT_IT.match(it) or re.search(r"[^\w\s'!?]|\d|\w[A-Z]", d + " " + it):
                continue
            if re.search(r"\s(?:in|di|a|da|con|per|il|la|lo|e|o|del|della|che|non|al|alla|alle|allo|ai|agli|dei|"
                         r"degli|nel|nella|sul|un|una)$", it):
                continue
            if any(len(w) >= 4 and w[-1] in "oe" for w in (x.lower() for x in wd)):
                continue
            if all(lexicon[w.lower()] >= 3 for w in wd) and not ACC.search(d):
                continue
            if not ACC.search(d) and sum(lexicon[w.lower()] >= 10 for w in wd) >= 2 and \
                    all(lexicon[w.lower()] >= 10 for w in wd if len(w) >= 3):
                continue                                      # an Italian explanation
            if re.match(r"(?:e|ed|al|in t)\b", it):
                continue                                      # a fragment of the next clause
            if any(freq[w.lower()] < 2 for w in wd if len(w) >= 3):
                continue
            if len(wi) == 1 and sum(len(w) >= 3 and w.lower() not in FUNC for w in wd) >= 2 and \
                    any(difflib.SequenceMatcher(None, w.lower(), wi[0].lower()).ratio() >= 0.6 for w in wd):
                continue                                      # an Italian side cut short ("Cioma del Leon, chioma")
            if len(wi) == 1 and any(w.lower()[:3] == wi[0].lower()[:3] for w in wd):
                continue                                      # an Italian side cut short ("Fazia antipatica, faccia")
            if any(lexicon[w.lower()] < 3 for w in wi if len(w) >= 3):
                continue                                      # a dialect or misread word on the Italian side
            yield d, it, head


if __name__ == "__main__":
    text = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
    write(D, (("eml", d, "it", i, "", 0, h) for d, i, h in pairs(text, italian_lexicon(DATA, [D]))))
