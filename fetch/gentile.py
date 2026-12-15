"""Phrases and proverbs of the Frasario piemontese-italiano of Lorenzo Gentile (Asti, Tipografia
Legatoria Popolare Astigiana, 1911), from the OCR of the University of Illinois scan on the Internet
Archive.

    python fetch/gentile.py <data> [--download]

Each entry is a paragraph "Piedmontese. - Italian. — explanation" ("Andé 'n bestia. - Andar in
bestia. — Incollerirsi forte."); the pair is the Piedmontese before the first spaced hyphen and the
Italian up to the long dash. Entries without the hyphen (a few, where the OCR lost it) are left out.
Gentile's Italian is the Italian phrase of the same sense, often word for word. The OCR misreads
some Piedmontese letters (ü as ii, ë as e): clean=0, group = initial letter of the entry.
"""
import gzip, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "frasariopiemonte00gent"
OUT = data_dir() / "piemontese" / "gentile"
RAW = OUT / "raw" / "gentile.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()))

PAGE = re.compile(r"^[—\-–\s]*\d+\s*[—\-–]*\s*$|^[A-Z]$|^\(\d\)")
COMMENT = re.compile(r"^(Cos[iì]|Dicesi|Si dice|Vedi|Lo stesso|Es\.)", re.I)


def paragraphs():
    lines = gzip.open(RAW, "rt", encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("A andègiù"))
    end = next(i for i, l in enumerate(lines) if l.strip() == "FINE.")
    paras, cur, foot = [], [], False
    for l in lines[start:end]:
        l = " ".join(l.split())
        if l.startswith("(1)") or l.startswith("N. B."):
            foot = True                      # a footnote runs to the end of its page
        if PAGE.match(l) or l.startswith("FRASI E PROVERBI") or l in ("che potrebbero essere accolti",
                                                                       "nella Lingua Italiana (i)"):
            if re.match(r"^[—\-–\s]*\d+", l):
                foot = False
            if cur:
                paras.append(cur); cur = []
            continue
        if foot:
            continue
        if not l:
            if cur:
                paras.append(cur); cur = []
            continue
        cur.append(l)
    if cur:
        paras.append(cur)
    out = []
    for p in paras:
        text = ""
        for l in p:
            if re.search(r"\w-$", text):     # a word broken at the end of the line
                text = text[:-1] + l
            else:
                text = (text + " " + l).strip()
        if out and text[:1].islower():     # a paragraph broken by a page break
            out[-1] += " " + text
        else:
            out.append(text)
    return out


rows = []
for p in paragraphs():
    p = p.replace(" ■ ", " - ")
    m = re.match(r"(.+?)\s[-–]\s(.+)$", p)
    if not m:
        continue
    pms, rest = m.group(1).strip(), m.group(2).strip()
    if "—" not in rest and not re.search(r"[.!?)»]$", rest):
        continue                           # cut by a footnote or a page break
    it = re.split(r"\s—\s?|\s—$", rest)[0].strip()
    it = re.sub(r"\s*\be\.\s?g\..*$", "", it).strip(" ,;")
    it = re.split(r"\s[-–]\s", it)[0]
    tag = re.compile(r"\s+(?:[MP]|Prov)\.\s?(?:\w{1,4}\.\s?)*t\.$")   # "M. t.", "P. agr. t.": Tuscan
    it, pms = tag.sub("", it).strip(" ,;"), tag.sub("", pms)
    pms = re.sub(r"^\(\w\)\s*", "", pms)
    pms = re.sub(r"[’'`]\s?[Z7]\b|(?<=\s)7(?=\s)", "’l", pms).replace("^", "").strip(" ,;")
    it = it.replace("^", "")
    if "—" in pms or COMMENT.match(it) or not it[:1].isupper():
        continue
    if not 1 <= len(pms.split()) <= 30 or not 1 <= len(it.split()) <= 35:
        continue
    rows.append(("pms", pms, "it", it, "", 0, pms[:1].upper()))
write(OUT, rows)
