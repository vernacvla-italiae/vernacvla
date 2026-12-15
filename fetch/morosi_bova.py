"""Proverbs, sayings and similes in the Greek of Bova from G. Morosi, "I dialetti romaici del mandamento di
Bova in Calabria" (Archivio glottologico italiano IV, 1878), with Morosi's Italian translation; OCR of the
Internet Archive scan, public domain.

    python fetch/morosi_bova.py <data> [--download]

Sections B (Proverbj), C (Scherzi e motti) and D (Similitudini): each item is a numbered paragraph in
Greek of Bova (Latin letters) followed by its Italian translation. The songs of section A, printed in two
columns that the OCR interleaves, are left out. Morosi's remarks in brackets and his glosses in
parentheses starting with "cioè" or "dicesi" are dropped from the Italian.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

d = data_dir() / "griko/morosi-bova"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "archivioglottolo04fireuoft"
NUM = re.compile(r"^\d(?: ?\d){0,2} ?[.,]?\s+(?=\S)")
PLACE = re.compile(r"^\d\.\s+(Bova|Rochudi|Condofuri|Roccaforte|Gallicianò|Amendolea|Africo)\.?$")
IT = set("il la le lo gli che di del della dei delle non per chi come un una con è ha al nella sono si da "
         "quando se ma ti mi mio tua suo sua alla nel".split())
GR = set("to ce en na ton tin pu den ta tus ine éne ìne sa mmia 's an ka azze ja mu su o i tis".split())


def italian(par):
    words = re.findall(r"[\w'’]+", par.lower())
    return sum(w in IT for w in words) > sum(w in GR for w in words)


def clean(s):
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\[[^\]]*\]?|\((?:cioè|dicesi|dice)[^)]*\)", "", s)
    return re.sub(r"\s+([,.;:!?])", r"\1", s).strip(" -")


def items(text):
    start, end = text.index("B.  Proverbj."), text.index("A.  Fonologia.")
    lines = []
    for l in text[start:end].splitlines():
        l = re.sub(r"\s+", " ", l).strip()
        if re.match(r"^Dial\. romaic", l) or l and not re.search(r"[A-Za-zÀ-ú]{2}", l):
            continue  # running heads, page numbers, OCR specks
        if PLACE.match(l) or re.match(r"^[A-D]\. ", l) or l == "Bova.":
            l = ""  # section and village headings close the item
        lines.append(l)
    pars, cur = [], []
    for l in lines + [""]:
        if l and NUM.match(l) and cur:  # a numbered line opens a new item even without a blank line
            pars.append(cur)
            cur = []
        if not l:
            if cur:
                pars.append(cur)
            cur = []
        else:
            cur.append(l)
    gr, it, state = [], [], None
    for p in pars:
        par = re.sub(r"(\w)- (\w)", r"\1\2", " ".join(p))  # words cut at the end of a line
        if NUM.match(par):
            if gr and it:
                yield " ".join(gr), " ".join(it)
            gr, it, state = [NUM.sub("", par)], [], "gr"
        elif par.startswith("*") or state is None:
            if gr and it:
                yield " ".join(gr), " ".join(it)
            gr, it, state = [], [], None  # footnote: nothing until the next item
        elif italian(par):
            it.append(par)
            state = "it"
        elif state == "gr":
            gr.append(par)
        else:  # Greek after the translation: not an item we can place
            gr, it, state = [], [], None
    if gr and it:
        yield " ".join(gr), " ".join(it)


def rows():
    text = gzip.open(d / "raw" / (IA + "_djvu.txt.gz"), "rt", encoding="utf-8").read()
    for g, i in items(text):
        g, i = clean(g), clean(i)
        # the article O read as 0, I as /, 'S as '5, Il as II
        g = re.sub(r"^0 ", "O ", re.sub(r"^/ ", "I ", re.sub(r"^'5 ", "'S ", g)))
        i = re.sub(r"^II ", "Il ", i).rstrip("*,")
        # an item whose number the OCR garbled runs into the one before it: such pairs are dropped
        if italian(g) or italian(" ".join(g.split()[-6:])) or not italian(i) or not re.match(r"[\"«]?[A-ZÀ-Ú]", i) \
                or re.search(r"\S\s*\b[\dIlJGO'’]{1,2}[A-Za-z]?\. [A-Z0'’]", i):
            continue
        yield "grk", g, "it", i, "", 0, "Morosi 1878"


if __name__ == "__main__":
    if "--download" in sys.argv:
        (d / "raw").mkdir(parents=True, exist_ok=True)
        url = "https://archive.org/download/%s/%s_djvu.txt" % (IA, IA)
        gzip.open(d / "raw" / (IA + "_djvu.txt.gz"), "wb").write(
            urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read())
    write(d, rows())
