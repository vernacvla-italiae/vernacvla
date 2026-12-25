"""Words and phrases of the Vocabolario ladin-talian of Giovanni Alton, Stóries e chiántes ladines con
vocabolario ladin-talian (Innsbruck, Wagner, 1895; public domain), from the OCR of the University of
Toronto scan on the Internet Archive.

    python fetch/alton_vocabolario.py <data> [--download]

The glossary of the poems (Val Badia Ladin as written by Alton) gives for each headword its etymon in
parentheses, the part of speech, the places of the poems where it occurs (roman numeral of the poem
and verse numbers) and its Italian sense, then the phrases of the poems with their own places and
Italian sense, where the headword is shortened to its initial ("vóia ... voglia; èster de bona v. I 371
darsi bel tempo"). A pair is a headword with the Italian text after its first places, or a phrase
(the Ladin before a run of places, the shortened headword written out) with the Italian after it, up
to the next semicolon. The OCR mangles initials of headwords ("oìl" for "cìl"), so a pair is kept
only when every Ladin word occurs in the poems of the same book (the part of the OCR before the
glossary) and the Italian words are known Italian words (seen at least 5 times on the Italian side
of the other sources of data/), and phrases where an initial is left (the headword was misread) are
left out. clean=0; group = headword.
"""
import csv, gzip, os, re, sys, urllib.request
from collections import Counter
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "ladino", "alton-vocabolario")
ID = "striesechint00altouoft"
RAW = os.path.join(D, "raw", "alton1895.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    t = urllib.request.urlopen(urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.txt",
                                                      headers=UA), timeout=300).read()
    with gzip.open(RAW, "wb") as f:
        f.write(t)

W = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.U)
ROMAN = r"(?:[IVXL]|Vili|Vii|Xll|XlI|Xl|l)"
PLACES = re.compile(rf"(?<!\S)(?:{ROMAN}{{1,6}}\s+l?\d+(?:\s*,\s*\d+)*\s*,?\s*)+")
POS = re.compile(r"\b(?:s\.\s*[mf]\.|v\.\s*[anr]\.|agg\.|avv\.|aw\.|pron\.|prep\.|cong\.|num\.|partic\.|interj?\.)")


def text():
    with gzip.open(RAW, "rt", encoding="utf-8", errors="replace") as f:
        t = f.read()
    i = t.index("\nGlossario.")
    return t[:i], t[i:]


def italian_vocab():
    cnt = Counter()
    csv.field_size_limit(10 ** 7)
    for f in Path(D).parent.parent.glob("*/*/pairs.tsv"):
        if f.parent == Path(D):
            continue
        with open(f, encoding="utf-8") as fh:
            for r in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
                if r.get("pivot") == "it":
                    cnt.update(w.lower() for w in W.findall(r.get("ref") or ""))
    return {w for w, n in cnt.items() if n >= 5}


def entries(gloss):
    """(headword, entry text): an entry starts at a line opening with a lowercase word followed by its
    etymon in parentheses or by a part of speech."""
    gloss = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", gloss)
    head, buf = None, []
    for line in gloss.split("\n"):
        s = " ".join(line.split())
        if not s or re.fullmatch(r"[-—\s\d]+", s):
            continue
        m = re.match(r"^([a-zà-úë'][^\s,(]*)(?:,\s*[^(]{0,25})?\s*\(", s) or \
            re.match(r"^([a-zà-úë'][^\s,(]*),\s*(?=(?:pl\.|pi\.|s\.|v\.|agg\.|avv\.|aw\.))", s)
        if m:
            if head:
                yield head, " ".join(buf)
            head, buf = m.group(1), [s]
        elif head:
            buf.append(s)
    if head:
        yield head, " ".join(buf)


def clean_it(s):
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"\bqc\b\.?", "qualcosa", s)
    s = re.split(r"\s(?:cfr|vgl|v)\.\s|;|:", s)[0]
    return " ".join(s.split()).strip(" ,.")


def pairs():
    poems, gloss = text()
    lad = {w.lower() for w in W.findall(poems)}
    ita = italian_vocab()

    def ok_lad(s):
        ws = [w.lower() for w in W.findall(s)]
        return ws and all(w in lad for w in ws)

    def ok_it(s):
        ws = [w.lower() for w in W.findall(s)]
        return ws and all(w in ita for w in ws) and not re.search(r"\d|[|{}\[\]<>*=]", s)

    for head, e in entries(gloss):
        hw = head.split("-")[0].strip("'")
        body = re.sub(r"\((?:[^()]|\([^()]*\))*\)", " ", e[len(head):])   # etymons and remarks
        m = POS.search(body)
        if not m:
            continue
        body = body[m.end():]
        for k, seg in enumerate(body.split(";")):
            p = PLACES.search(seg)
            if not p:
                continue
            before, after = seg[:p.start()].strip(" ,."), clean_it(seg[p.end():])
            if k == 0 or not re.search(r"[^\W\d_]{2}", before):
                phrase = hw                                   # the headword's own sense
            else:
                phrase = re.sub(rf"(?<!\w){re.escape(hw[0])}\.", hw, before, flags=re.I)
                phrase = re.sub(r"^(?:pres|sg|pl|pi|fig|propr|sost|cong|forma)\.?\s.*", "", phrase).strip(" ,.")
            if re.search(r"\d|(?<!\w)eh\b|(?<!\w)\w{1,2}\.|(?<!\S)[^\W\d_](?:'|’)?$", phrase):
                continue                                      # an initial left unexpanded (mangled headword)
            if not phrase or not after or len(after.split()) > 8:
                continue
            if ok_lad(phrase) and ok_it(after) and phrase.lower() != after.lower():
                yield ["lld", phrase, "it", after, "", "0", hw]


if __name__ == "__main__":
    print(sum(write(D, pairs()).values()), "pairs ->", os.path.join(D, "pairs.tsv"))
