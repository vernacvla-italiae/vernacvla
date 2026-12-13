"""Phrases of the Vocabolario bolognese italiano of Carolina Coronedi Berti (Bologna, 1869-1874,
2 volumes, public domain), from the OCR of the Google scans on the Internet Archive.

    python fetch/coronedi_berti.py <data> [--download]

Each paragraph of the OCR is an entry or a phrase; a phrase is written "Bolognese phrase — literal
Italian rendering = meaning" ("Meters a lét — Cadere a letto = Ammalarsi"), and the pair kept is the
Bolognese phrase with the literal rendering, which follows its words. Headwords (with their part of
speech), cross references ("— V. ...") and paragraphs that continue a previous one are left out.
The OCR has errors, so the pairs are marked as not clean.
"""
import os, re, sys, urllib.request, json

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "emiliano", "coronedi-berti")
VOLS = ["vocabolariobolo03bertgoog", "vocabolariobolo01bertgoog"]

if "--download" in sys.argv:
    os.makedirs(os.path.join(D, "raw"), exist_ok=True)
    for v in VOLS:
        files = json.load(urllib.request.urlopen(f"https://archive.org/metadata/{v}/files"))["result"]
        name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
        urllib.request.urlretrieve(f"https://archive.org/download/{v}/{name}", os.path.join(D, "raw", v + ".txt"))

POS = re.compile(r"[,.]\s*(?:s\s*[.,]|v\.\s*[an]|[aà]dd\.|avv\.|prep\.|cong\.|inter\w*\.|pron\.|part\.)")
WORD = re.compile(r"[^\W\d_]+", re.U)


def paragraphs(text):
    for p in re.split(r"\n\s*\n", text):
        p = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", p)        # words cut at the end of a line
        p = re.sub(r"(\w)- (\w)", r"\1\2", p)
        yield " ".join(p.split())


def pairs(text):
    for p in paragraphs(text):
        p = p.lstrip("*^' ").strip()
        if not p or p.startswith("—") or " — " not in p:
            continue
        left, right = p.split(" — ", 1)
        if POS.search(left) or re.match(r"[VK]\.|metaf|In |Detto|E in|Lo stesso|Vale|Si dice", right):
            continue
        right = re.sub(r"^(?:[»'\s]|[Pp]rov\.|[Mm]etaf[.,]|[Ff]ig\.|[Pp]er metaf\.)+", "", right)
        right = re.split(r" — | = |\(|;|\. (?=[A-Z])|:", right)[0].strip(" .,:»'")
        left = left.strip(" .,:")
        nl, nr = len(WORD.findall(left)), len(WORD.findall(right))
        if not (2 <= nl <= 30 and 1 <= nr <= 40) or not left[:1].isupper() or left.isupper():
            continue
        if sum(c.isdigit() or c in "^*|{}[]<>" for c in left + right) > 1:
            continue
        yield left, right


seen, rows = set(), []
for v in VOLS:
    for a, b in pairs(open(os.path.join(D, "raw", v + ".txt"), encoding="utf-8", errors="replace").read()):
        if (a, b) not in seen and a.lower() != b.lower():
            seen.add((a, b))
            rows.append(["eml", a, "it", b, "", "0", v])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))
