"""Tommaso Urgese, Studi sul dialetto salentino settentrionale. Costrutti paratattici che continuano preposizioni
latine unite con la congiunzione (Montanaro, 2011): the northern Salentine examples of the essay (Grottaglie
and the surrounding area), each followed by the author's Italian rendering in single quotes ("si firmàu cu
ccogghi 'si fermò per raccogliere (*si fermò affinché raccoglie)'"), from the OCR of the copy on the
Internet Archive.

    python fetch/urgese_salentino.py <data> [--download]

An example is the stretch before an opening quote, back to the previous comma, colon or semicolon; the
rendering runs to the closing quote, and the literal gloss in parentheses that starts with "*" or "#" is
dropped. Stretches that are the author's prose (Italian function words such as "il", "per", "quando",
"struttura") or longer than 8 words are left out, and so are renderings with a slash (alternatives). The OCR
reads š as "$" (put back); FIX corrects the OCR errors found by eye and DROP the examples whose start the
OCR or the cut by comma lost. clean=0, group = "urgese".
"""
import gzip, json, os, re, sys, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "tommasourgesecostruttiparatattici"
OUT = data_dir() / "salentino" / "urgese-paratattici"
RAW = OUT / "raw" / "urgese_djvu.txt.gz"
PAIR = re.compile(r"(?:(?<=[:,;])\s|^)([^\u2018\u2019\u201c\u201d:,;()\"]{3,70}?)\s\u2018\s*"
                  r"([^\u2018\u2019\u201c\u201d(]{3,90}?)\s*(?:\(\s*[*#][^)]*\)?\s*)?[\u2019\u201d\"]")
PROSE = re.compile(r"(?i)(?<!\w)(?:il|per|quando|struttura|verbo|verbi|usa|usati|forma|dire|che|può|significa|"
                   r"tanto|espressione|troviamo|esempio|italiana|italiano|dopo|non|nessuna|documentata|"
                   r"appendice|articolo|noi|della|delle|del|con|sono|essere|taranto)(?!\w)|[0-9{}\[\]=]")
FIX = {"sci Jatiàumu": "sci fatiàumu", "andavamo a lavorate": "andavamo a lavorare",
       "ece ha vinùtu a ffattu": "ce ha vinùtu a ffattu", "Sta Sciucàva": "sta sciucàva",
       "Sciàmu e Scià ccugghìmu": "sciàmu e scià ccugghìmu"}
DROP = {"ccasa cu llassa", "a ccasa", "a r Scinni", "fasiu cu ccatta", "ògghiu vinùtu a fciòcu"}


def paragraphs(text):
    out, cur = [], []
    for l in text.split("\n"):
        l = " ".join(l.split())
        if not l:
            if cur:
                out.append(" ".join(cur))
            cur = []
            continue
        if cur and cur[-1].endswith("-"):
            cur[-1] = cur[-1][:-1] + l
            continue
        cur.append(l)
    if cur:
        out.append(" ".join(cur))
    return out


def main():
    if "--download" in sys.argv:
        os.makedirs(RAW.parent, exist_ok=True)
        files = json.load(urllib.request.urlopen(urllib.request.Request(
            f"https://archive.org/metadata/{IA}/files", headers=UA)))["result"]
        name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
        data = urllib.request.urlopen(urllib.request.Request(
            f"https://archive.org/download/{IA}/{urllib.parse.quote(name)}", headers=UA)).read()
        with gzip.open(RAW, "wb") as f:
            f.write(data)
    text = gzip.open(RAW, "rt", encoding="utf-8").read()
    rows = []
    for p in paragraphs(text):
        for m in PAIR.finditer(p):
            src, it = m[1].strip(" .-\u0259"), m[2].strip(" ,.")
            src = src.replace("$", "š")
            if src in DROP:
                continue
            src, it = FIX.get(src, src), FIX.get(it, it)
            if PROSE.search(src) or len(src.split()) > 8 or "/" in it or not re.search(r"[a-zà-ù]", src):
                continue
            if src[:1].isupper() and not it[:1].isupper():
                src = src[0].lower() + src[1:]
            rows.append(("sal", src, "it", it, "", 0, "urgese"))
    write(OUT, rows)


if __name__ == "__main__":
    main()
