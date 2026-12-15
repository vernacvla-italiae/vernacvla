"""Luigi Anelli, Origine di alcuni modi di dire popolari nel dialetto vastese (Vasto, 1897): about 95 sayings of
Vasto (Chieti), each headed by a Roman numeral, written in the dialect and followed by the author's Italian
rendering, then by the story it comes from (not used). Text layer of the Google Books scan on Wikimedia
Commons (public domain).

    python fetch/anelli_vasto.py <data> [--download]

In `pdftotext -layout` the saying and its rendering start at column 0 and their continuation lines are
indented, while the story starts indented: the item is the block after the numeral, split where a second
line starts at column 0 (the third, for a couplet), or the first two blocks when the second also starts at column 0. Items in other
shapes (dialogues, the title of chapter I) are left out. clean=0, group = numeral.
"""
import gzip, re, subprocess, sys, tempfile, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://upload.wikimedia.org/wikipedia/commons/6/6d/Origine_di_alcuni_modi_di_dire_popolari_nel_dialetto_vastese.pdf"


def blocks(lines, i, n=2):
    """The first n blocks of non-empty lines from line i (lines kept raw)."""
    out, cur = [], []
    while i < len(lines) and len(out) < n:
        if lines[i].strip():
            cur.append(lines[i])
        elif cur:
            out.append(cur)
            cur = []
        i += 1
    return out + [cur] if cur and len(out) < n else out


def join(lines):
    s = " ".join(l.strip() for l in lines)
    s = re.sub(r"(\w)- (\w)", r"\1\2", s)  # hyphenated line ends
    s = s.replace("<<", "«").replace(">>", "»").translate(str.maketrans("аерсо", "aepco"))  # Cyrillic of the OCR
    s = re.sub(r"\(\s*\d\s*\)", "", s)  # footnote calls
    return re.sub(r"\s+([,;:!?.])", r"\1", " ".join(s.split())).strip(" -")


def pairs(text):
    lines = text.split("\n")
    for i, l in enumerate(lines):
        m = re.match(r"^\s+([IVXLC]+)\s*\.\s*$", l)
        if not m or m.group(1) == "I":
            continue
        b = blocks(lines, i + 1)
        if not b or b[0][0][:1].isspace():
            continue
        starts = [k for k, x in enumerate(b[0]) if not x[:1].isspace()]
        if len(b) > 1 and not b[1][0][:1].isspace() and len(b[1]) == len(b[0]) == 2:  # couplet, then rendering
            yield m.group(1), join(b[0]), join(b[1])
        elif len(starts) == 4:  # a couplet and its rendering
            yield m.group(1), join(b[0][:starts[2]]), join(b[0][starts[2]:])
        elif len(starts) >= 2:
            yield m.group(1), join(b[0][:starts[1]]), join(b[0][starts[1]:])
        elif len(starts) == 1 and len(b) > 1 and not b[1][0][:1].isspace() and len(b[1]) <= 3:
            yield m.group(1), join(b[0]), join(b[1])


if __name__ == "__main__":
    data = data_dir()
    out = data / "abruzzese" / "anelli-vasto"
    raw = out / "raw"
    txt = raw / "anelli_vasto.txt.gz"  # pdftotext -layout of the PDF (2 MB), which is not kept
    if "--download" in sys.argv:
        raw.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            f.write(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=120).read())
            f.flush()
            layout = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True).stdout
        txt.write_bytes(gzip.compress(layout.encode("utf-8")))
        time.sleep(1)
    text = gzip.decompress(txt.read_bytes()).decode("utf-8")
    write(out, [("abr", d, "it", it, "", 0, n) for n, d, it in pairs(text)])
