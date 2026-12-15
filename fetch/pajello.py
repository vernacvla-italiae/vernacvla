"""Phrases of the Dizionario vicentino-italiano of Luigi Pajello (Vicenza, Brunello e Pastorio, 1896),
from the OCR of two scans on the Internet Archive (University of Illinois and Google).

    python fetch/pajello.py <data> [--download]

The phrases of an entry follow its Italian equivalents after "=" ("Cafè, caffè = brusare el cafè,
tostare il caffè - fare el cafè, preparare il caffè"), or open a paragraph marked "F." (frase),
"M. d. d." (modo di dire) or "P." (proverbio); each is written "Vicentino phrase, Italian phrase",
and the phrases of a paragraph are separated by hyphens. Remarks in parentheses are dropped, and
examples ("Es: ...") and phrases with more than one comma are left out, since there the boundary
is unclear. The Italian side is set in italics, which the OCR of either scan misreads often, but
seldom in the same place: a pair is kept only if each of its words is also read in the other scan.
The OCR has errors, so the pairs are marked as not clean; group is the headword of the entry.
"""
import gzip, json, os, re, sys, time, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "veneto", "pajello")
IDS = ["dizionariovicent00paje", "dizionariovicen00pajegoog"]
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read()


if "--download" in sys.argv:
    os.makedirs(os.path.join(D, "raw"), exist_ok=True)
    for i in IDS:
        files = json.loads(get(f"https://archive.org/metadata/{i}/files"))["result"]
        name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
        with open(os.path.join(D, "raw", i + ".txt.gz"), "wb") as f:
            f.write(gzip.compress(get(f"https://archive.org/download/{i}/{name}")))

WORD = re.compile(r"[^\W\d_]+", re.U)
MARK = re.compile(r"^(?:M\s*[.,]\s*d\s*[.,]\s*d\s*[.,]|F\s*\.|P\s*\.)\s*")
HEAD = re.compile(r"^([A-ZÀ-Ý][^\W\d_]+)\s*[,(]")
ITA = re.compile(r"(?i)\b(?:il|della|dello|degli|gli|essere|uno|del|nel|nella|di|che si)\b")
END = re.compile(r"\s(?:il|lo|la|le|gli|i|di|da|de|in|a|e|o|è|ad|per|con|su|un|una|del|della)$")


def fix(s):
    s = s.replace("’", "'")
    s = re.sub(r"(?<=\s)0(?=\s)", "o", s)                # "o" read as "0"
    s = re.sub(r"(?<!\S)V(?= )", "l'", s)                 # the italic "l'" read as "V"
    s = re.sub(r"\bair(?= [aeiou])", "all'", s)
    s = re.sub(r"\bdie\b", "che", s)
    return re.sub(r"\s+([,.;:])", r"\1", " ".join(s.split()))


def read(i):
    text = gzip.open(os.path.join(D, "raw", i + ".txt.gz"), "rt", encoding="utf-8", errors="replace").read()
    return fix(re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", text).replace("\n\n", "\n\n\x00"))


def pairs(text):
    head = ""
    for p in text.split("\x00"):
        p = " ".join(p.split())
        m = MARK.match(p)
        if m:
            body = p[m.end():]
        elif "=" in p:
            if HEAD.match(p):
                head = HEAD.match(p).group(1)
            body = p.split("=", 1)[1]
        else:
            if HEAD.match(p):
                head = HEAD.match(p).group(1)
            continue
        body = re.split(r"\bEs\s*[:.]", body)[0]           # examples
        body = re.sub(r"\([^()]*\)", " ", body)              # remarks
        if "(" in body or ")" in body:
            continue
        for item in re.split(r"\s[-–—]\s|\s=\s", body):
            item = item.strip(" .;:,|")
            if item.count(",") == 1:
                ven, it = (" ".join(s.split()).strip(" .;:") for s in item.split(","))
                yield head, ven, it


texts = [read(i) for i in IDS]
words = [set(WORD.findall(t.lower())) for t in texts]
seen, rows = set(), []
for k, text in enumerate(texts):
    other = words[1 - k]
    for head, ven, it in pairs(text):
        key = (ven.lower(), it.lower())
        nv, ni = len(WORD.findall(ven)), len(WORD.findall(it))
        if key in seen or not (2 <= nv <= 30 and 1 <= ni <= 35) or key[0] == key[1]:
            continue
        if re.search(r"[^\w\s'!?]|\d|_", ven + it) or not 1 / 3 <= len(ven) / len(it) <= 3:
            continue
        if not re.search(r"\w{4}", ven) or not re.search(r"\w{4}", it) or END.search(it) or ITA.search(ven):
            continue
        if re.search(r"(?<!\S)(?![aeiouàèéìòóù]\b)[^\W\d_](?!\S)|[a-zà-ý][A-ZÀ-Ý]|\s[A-ZÀ-Ý]", ven + " " + it):
            continue                                          # stray letters and capitals
        if re.match(r"(?i)(?:de|del|dal|da|se)\b", ven) and ni == 1:
            continue                                          # the end of a phrase cut in two
        if not all(w in other for w in WORD.findall(key[0] + " " + key[1])):
            continue                                          # read differently in the other scan
        seen.add(key)
        rows.append(["vec", ven[0].upper() + ven[1:], "it", it[0].upper() + it[1:], "", "0", head])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))
