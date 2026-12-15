"""Raffaele D'Ambra, Vocabolario napolitano-toscano domestico di arti e mestieri (Napoli, 1873): the phrases marked
"fras." in the entries, each a Neapolitan locution followed by its Tuscan rendering ("fras. Guastare lo
matremmonio. Rompere il parentado."), from the OCR of the Google Books scan on the Internet Archive. Public
domain (D'Ambra, 1801-1892).

    python fetch/dambra.py <data> [--download]

The phrase runs from "fras." to the first full stop, the rendering from there to the next full stop or dash;
of renderings separated by commas the first is kept. The OCR of this scan is poor, so a pair is dropped when
either side holds OCR debris (^ « * digits, a capital inside a word, a stray comma) or when the "phrase" is a
list of capitalized Italian synonyms or the "rendering" looks Neapolitan (a quotation). About 1 in 8 of the
kept pairs still has a misread letter or a truncated rendering: clean=0, group = "fras-<n>" (order in the book).
"""
import gzip, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://archive.org/download/vocabolarionapo01ambrgoog/vocabolarionapo01ambrgoog_djvu.txt"
BAD = re.compile(r"[\^«»<>*&\d@#$%|\\/_=~•?!]|[a-z][A-Z]|\s[,;]|—")
NAP = re.compile(r"\b(mme|cchiù|nce|nc|no|na|lo|li|de|nne|chesto|chillo|ncopp)\b", re.I)


def pairs(text):
    t = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
    t = " ".join(t.split())
    for m in re.finditer(r"fras\.\s+([A-Z][^.]{2,90}?)\.\s+([A-Z][^.—]{2,150}?)\s*(?=[.—;]|\s\d)", t):
        d, it = m.group(1).strip(), re.split(r",\s*(?=[A-Z])", m.group(2).strip())[0].strip()
        if BAD.search(d) or BAD.search(it) or re.search(r",\s*[A-Z]", d) or len(NAP.findall(it)) >= 2:
            continue
        if it.split()[0] == d.split()[0] and len(it.split()) == 1:
            continue
        yield d, it


if __name__ == "__main__":
    data = data_dir()
    out = data / "napoletano" / "dambra"
    raw = out / "raw" / "dambra_djvu.txt.gz"
    if "--download" in sys.argv:
        raw.parent.mkdir(parents=True, exist_ok=True)
        raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read()))
        time.sleep(1)
    text = gzip.decompress(raw.read_bytes()).decode("utf-8")
    write(out, [("nap", d, "it", it, "", 0, f"fras-{i}") for i, (d, it) in enumerate(pairs(text))])
