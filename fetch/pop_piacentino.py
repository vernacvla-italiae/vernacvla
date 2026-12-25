"""POP - Prontuario Ortografico Piacentino (Luigi Paraboschi, Andrea Bergonzi; Famiglia Piaśinteina, published by
the Banca di Piacenza): the Piacentine-Italian half of its repertory of about 2,000 words of basic vocabulary.
-> emiliano/pop-piacentino.

    python fetch/pop_piacentino.py [<data>] [--download]

The words of the PDF are read with their coordinates (pdftotext -bbox, kept gzipped in raw/). The repertory has
two columns a page; an entry opens at the left margin of its column with the Piacentine word and a comma
("daspiaśér, dispiacere.") and goes on in indented lines, whose hyphenated words are joined. The diagonal watermark of the bank
(www.bancadipiacenza.it, one or two letters a word in a large box) is dropped by the width of its letters. Only the
pages between the headings PIACENTINO-ITALIANO and ITALIANO-PIACENTINO are read; each entry gives its Piacentine
word (or phrase) with the first Italian sense. clean=0, group = pop-<page>.
"""
import gzip, html, re, subprocess, sys, tempfile, pathlib, urllib.request
from collections import defaultdict
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://www.bancadipiacenza.it/sites/default/files/documents_imported/11006741Prontuario.pdf"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "pop-piacentino"
BBOX = D / "raw" / "Prontuario.bbox.html.gz"   # pdftotext -bbox of the PDF (7.8 MB), which is not kept
WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')
MID = 205.0


def entries(page):
    cols = [defaultdict(list), defaultdict(list)]
    for x0, y0, x1, y1, w in WORD.findall(page):
        x0, y0, x1, y1, w = float(x0), float(y0), float(x1), float(y1), html.unescape(w)
        if (x1 - x0) / max(len(w), 1) > 18 or y1 - y0 > 19:     # the watermark
            continue
        cols[x0 >= MID][round(y0)].append((x0, w))
    for col in cols:
        if not col:
            continue
        margin = min(min(x for x, _ in ws) for ws in col.values())
        cur = None
        for y in sorted(col):
            ws = sorted(col[y])
            line = " ".join(w for _, w in ws)
            if ws[0][0] < margin + 4:
                if cur:
                    yield cur
                cur = line
            elif cur is not None:
                cur = cur[:-1] + line if re.search(r"\w-$", cur) else cur + " " + line
        if cur:
            yield cur


def main():
    if "--download" in sys.argv:
        BBOX.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            f.write(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read())
            f.flush()
            x = subprocess.run(["pdftotext", "-bbox", f.name, "-"], capture_output=True, text=True, check=True).stdout
        BBOX.write_bytes(gzip.compress(x.encode("utf-8")))
    x = gzip.decompress(BBOX.read_bytes()).decode("utf-8")
    pages = x.split("<page ")[1:]
    start = next(i for i, p in enumerate(pages) if ">PIACENTINO-ITALIANO<" in p and i > 4)
    end = next(i for i, p in enumerate(pages) if ">ITALIANO-PIACENTINO<" in p)
    rows = []
    for pn in range(start, end):
        for e in entries(pages[pn]):
            m = re.fullmatch(r"([^,]+?),\s+(.+?)\.?", e)
            if not m:
                continue
            pms, ita = m.group(1).strip(), re.split(r"[,;(]", m.group(2))[0].strip(" .")
            if re.search(r"\d|[A-Z]{3}", pms) or not ita:
                continue
            rows.append(("eml", pms, "it", ita, "", 0, f"pop-{pn + 1}"))
    write(D, rows)


if __name__ == "__main__":
    main()
