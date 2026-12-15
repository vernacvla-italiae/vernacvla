"""A. R. Mennonna, Un dialetto della Lucania. Studi su Muro Lucano, vol. 2, Vocabolario (Casoria, Polisud, 1977):
the headwords of the dictionary with the first Italian equivalent ("cannèl' sf. candela", "raricà tr.
radicare, mettere radici"), from the OCR text of the scan on the Internet Archive. Vol. 1 (grammar and
anthology) is fetch/mennonna.py.

    python fetch/mennonna_vocabolario.py <data> [--download]

An entry is a paragraph of the OCR that starts with a lowercase headword, optionally followed by its phonetic
spelling in parentheses, then a part of speech (sm. sf. agg. tr. intr. rifl. avv. f. avv. ...) and the
Italian; the Italian is cut at the first parenthesis, full stop or semicolon (the etymology and the notes
follow) and at the first comma. Glosses that are grammatical notes ("pl.", "e f.", "dimn.") or that hold
OCR debris are dropped. Single words and short locutions; the OCR misreads some letters of the headwords
(ntbaglià for mbaglià): clean=0, group = "menn2-<n>" (order in the book).
"""
import gzip, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "a.-r.-mennonna-un-dialetto-della-lucania-vol.-2-studi-su-muro-lucano-vocabolario-1977"
TXT = "A.R. Mennonna, Un dialetto della Lucania, vol. 2 - (Studi su Muro Lucano ) - Vocabolario, 1977_djvu.txt"
POS = r"(?:s\.?m\.|s\.?f\.|agg\.|tr\.|intr\.|rifl\.|avv\.|f\.\s?avv\.|prep\.|cong\.|inter\.|pron\.)"
ENTRY = re.compile(r"^([a-zàèéìòóù’'][\wàèéìòóù’' -]{1,40}?)\s+(?:\([^)]{1,40}\)\s+)?" + POS
                   + r"\s+([a-zàèéìòù][^().;]{1,60}?)\s*(?=[(.;]|$)")
NOTE = re.compile(r"^(e |o pp\b|ind\b|indef\b|al f\b|pl\b|dimn|di \W|come in it|accr|pegg|vezz|f\b|m\b)|[|{}\[\]<>#*^\d]")


def pairs(text):
    t = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
    for block in re.split(r"\n\s*\n", t):
        m = ENTRY.match(" ".join(block.split()))
        if not m:
            continue
        it = m.group(2).split(",")[0].strip()
        if NOTE.search(it) or len(it) < 3:
            continue
        yield m.group(1).strip(" -"), it


if __name__ == "__main__":
    data = data_dir()
    out = data / "lucano" / "mennonna-vocabolario"
    raw = out / "raw" / "mennonna2_djvu.txt.gz"
    if "--download" in sys.argv:
        raw.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://archive.org/download/{IA}/" + urllib.parse.quote(TXT)
        raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()))
        time.sleep(1)
    text = gzip.decompress(raw.read_bytes()).decode("utf-8")
    write(out, [("luc", d, "it", it, "", 0, f"menn2-{i}") for i, (d, it) in enumerate(pairs(text))])
