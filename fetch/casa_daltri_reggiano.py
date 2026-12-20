"""Silvio D'Arzo, Casa d'altri (1952), with the Reggiano translation of Denis Ferretti (Cà d chj êter, 2021), from the
PDF on lenguamedra.it that prints the Italian on the left half of each page and the Reggiano on the right.
-> emiliano/casa-daltri-reggiano.

    python fetch/casa_daltri_reggiano.py [<data>] [--download]

The words of the PDF are read with their coordinates (pdftotext -bbox); a word left of x = 419 pt is Italian, right
of it Reggiano. A paragraph opens with an indented line (or a centred heading) and the translation opens each
paragraph on the same line as the Italian, so the paragraphs of the two halves are paired by page and height;
a page that opens without indent continues the paragraph of the page before. Paired paragraphs are cut into
sentences and aligned with _align.py (Gale and Church); beads with a high cost, and beads where one side ends a
sentence and the other does not, are left out. clean=0,
group = casa-daltri-<page>.
"""
import html, re, subprocess, sys, pathlib, urllib.request
from collections import defaultdict
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _align import align_text

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://lenguamedra.it/wp-content/uploads/2022/08/Casa-daltri-Testo-Italiano-Reggiano.pdf"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "casa-daltri-reggiano"
PDF = D / "raw" / "Casa-daltri-Testo-Italiano-Reggiano.pdf"
MID = 419.0
SIDES = {"it": (0.0, MID, 36.0), "eml": (MID, 1e9, 424.4)}   # x range and left margin of each half
END = re.compile(r"[.!?…:;»”\"]\W*$")
WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)"[^>]*>(.*?)</word>')


def paragraphs(pages, side):
    """{(page, y of the first line): paragraph} of one half; continuations are glued to the paragraph before."""
    lo, hi, margin = SIDES[side]
    out, last = {}, None
    for pn, page in enumerate(pages):
        lines = defaultdict(list)
        for x, y, w in WORD.findall(page):
            x, y = float(x), float(y)
            if lo <= x < hi and y < 560:
                lines[round(y)].append((x, html.unescape(w)))
        for y in sorted(lines):
            ws = sorted(lines[y])
            line = " ".join(w for _, w in ws)
            if re.fullmatch(r"[-–\d\s]+", line):     # page numbers, chapter numbers
                continue
            indented = ws[0][0] > margin + 8
            if indented or last is None:
                last = (pn, y)
                out[last] = line
            elif out[last].endswith("-") and not out[last].endswith(" -"):
                out[last] = out[last][:-1] + line
            else:
                out[last] += " " + line
    return out


def main():
    if "--download" in sys.argv:
        PDF.parent.mkdir(parents=True, exist_ok=True)
        PDF.write_bytes(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=120).read())
    x = subprocess.run(["pdftotext", "-bbox", str(PDF), "-"], capture_output=True, text=True, check=True).stdout
    pages = x.split("<page ")[1:]
    it, eml = paragraphs(pages, "it"), paragraphs(pages, "eml")
    rows = []
    for key in sorted(set(it) & set(eml)):
        for a, b in align_text([it[key]], [eml[key]], max_cost=6.0):
            a, b = (re.sub(r"\s+(?:(?:PRIMA|SECONDA|TERZA)\s+)?PARTE$", "", x) for x in (a, b))
            if bool(END.search(a)) != bool(END.search(b)):   # a sentence cut by a page or a bad bead
                continue
            rows.append(("eml", b, "it", a, "", 0, f"casa-daltri-{key[0] + 1}"))
    write(D, rows)


if __name__ == "__main__":
    main()
