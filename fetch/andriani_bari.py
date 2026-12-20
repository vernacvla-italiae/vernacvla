"""Barese example sentences with their English translation from the PhD thesis of Luigi Andriani, The Syntax of the
Dialect of Bari (University of Cambridge, 2017) -> pugliese/andriani-bari.

    python fetch/andriani_bari.py <data> [--download]

--download fetches the PDF from the Wayback Machine copy of the Cambridge repository (the repository answers 503 and
CORE sits behind a browser check), converts it with `pdftotext -layout` and keeps only the text, gzipped, as
raw/andriani-2017.txt.gz (the PDF is not kept).

The examples are interlinear: a numbered label "(n)" (or "i." in the footnotes), optional sub-labels "a.", "b.", the
Barese line, the English gloss line under it and the free translation in single quotes. For each translation the
lines gathered since the previous one are read as Barese and gloss lines in turn; when a sub-example "b." is printed
in a second column beside "a." only the "a." part is kept. An example is taken only if: (i) it is Barese, i.e. it
cites no source or one of the Barese texts the thesis quotes (Lacalendola, Solfato, Maurogiovanni, ...), and its
Barese side has a schwa (examples of Italian, Neapolitan, Spanish, Altamurano... cite their source and are left out);
(ii) it is not marked ungrammatical or infelicitous (*, #, ?) and gives no alternatives (/); (iii) it has no IPA.
Context questions in square brackets are dropped. clean=0, group = example number.
"""
import gzip, re, subprocess, sys, tempfile, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "pugliese" / "andriani-bari"
RAW = D / "raw" / "andriani-2017.txt.gz"
URL = ("https://web.archive.org/web/20220611092214id_/"
       "https://www.repository.cam.ac.uk/bitstream/handle/1810/269405/Andriani-2017-PhD.pdf")
# Barese texts and authors quoted in the thesis (the other cited sources are about other varieties)
BARESE = re.compile(r"^\(?(Lacalendola|Solfato|Maurogiovanni|Abbatescianni|Savelli|Panza|Dell.Era|Sada|Santoro|"
                    r"Caratù|Barracano|Giovine|Andriani|Lopez|Abbrescia|Nitti|Romito|Laterza|Trani)")
LABEL = re.compile(r"^\s{0,8}(?:\((\d{1,3})\)|([ivx]{1,4})\.)\s+(.*)$")
SUB = re.compile(r"^\s*[a-h]\.\s+")
CITE = re.compile(r"\s{2,}(\([^()]*(?:\d{4}|\[\d{4}\])[^()]*\))\s*$")
TRANS = re.compile(r"^\s*[‘'](.*)$")
IPA = re.compile(r"[ˈˌʧʤʃʒɲʎŋɛɔʊɪɟʝːθðβɣχɐʲ]")


def download():
    (D / "raw").mkdir(parents=True, exist_ok=True)
    pdf = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=600).read()
    with tempfile.TemporaryDirectory() as tmp:
        p = pathlib.Path(tmp) / "a.pdf"
        p.write_bytes(pdf)
        txt = subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, check=True).stdout
    gzip.open(RAW, "wb").write(txt)


def blocks(lines):
    """Yield (label, citation, [content lines], translation) for every translation line inside an example."""
    label, cite, buf = None, None, []
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        m = LABEL.match(line)
        if m:
            label, buf = m.group(1) or m.group(2), []
            rest = m.group(3)
            c = CITE.search(rest)
            cite = c.group(1) if c else None
            rest = CITE.sub("", rest)
            if rest.strip():
                buf.append(rest)
        elif label is None:
            pass
        elif not line.strip():
            pass
        elif not line.startswith("   ") and not SUB.match(line):  # prose: the example is over
            label, buf = None, []
        elif TRANS.match(line):
            t = TRANS.match(line).group(1).strip()
            while "’" not in t and i + 1 < len(lines) and lines[i + 1].startswith("   ") and not TRANS.match(lines[i + 1]):
                i += 1
                t += " " + lines[i].strip()
            yield label, cite, buf, t
            buf = []
        else:
            c = CITE.search(line)
            if c:
                cite = c.group(1)
                line = CITE.sub("", line)
            buf.append(line)
        i += 1


def rows():
    lines = gzip.open(RAW, "rt", encoding="utf-8").read().splitlines()
    for label, cite, buf, t in blocks(lines):
        c = CITE.search(t)  # the source may also be printed after the translation
        if c:
            cite, t = c.group(1), CITE.sub("", t)
        if cite and not BARESE.match(re.sub(r"^\(", "", cite)):
            continue
        content = [l for l in buf if not re.match(r"^\s*\[", l.strip()) and l.strip()]
        if not content or len(content) % 2:
            continue
        bari = []
        for l in content[0::2]:
            l = re.split(r"\s{3,}[b-h]\.\s", l)[0]  # a second column "b." beside "a."
            bari.append(SUB.sub("", l.strip()))
        text = re.sub(r"\s+", " ", " ".join(bari)).strip()
        text = re.sub(r"^[AB]:\s*", "", text)  # speakers of a dialogue
        text = re.sub(r"\s*\(/?\s*[*?#][^()]*\)|\s*\([^()]*\d{4}[^()]*\)|\s+(?:SVO|VSO|OVS|SOV|VOS|OSV)\b", "", text)
        m = re.match(r"(.*?)’\s*\)?\s*[.?!]?\s*$", t.strip())
        if not m or re.search(r"’\s*‘", t):
            continue
        en = m.group(1).strip()
        en = re.sub(r"\s*\((?:lit\.|i\.e\.|cf\.)[^()]*\)|\s*;?\s*\blit\.\s.*$", "", en)
        if not text or re.search(r"^[*#?]|[*#/_Ø]|\[|\]", text) or IPA.search(text) or "ə" not in text:
            continue
        if re.search(r"[/*_]|\?\?|\[|\]", en) or len(en.split()) < 2:
            continue
        text = re.sub(r"[()]", "", text).replace(" ,", ",")
        en = re.sub(r"[()]", "", en)
        yield "apu", text, "en", en, "", 0, "ex%s" % label


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(D, rows())
