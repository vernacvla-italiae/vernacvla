"""Augusto Ponzio, "Qohélet o quiddru ca parla a mmienzu a lla chiazza e tte cunta comu ete la vita. Versione
in idioma salentino": a partial version of Ecclesiastes in the Salentine of San Pietro Vernotico (Lecce),
numbered by chapter and verse, paired verse by verse with the Italian Diodati 1885 and the English KJV
(ebible.org, public domain; the copies already in data/emiliano/bonaparte-matteo/raw).

    python fetch/ponzio_qohelet.py <data> [--download]

The PDF is read with pdftotext -layout: a chapter starts at a short indented line with its number and the
verses it keeps ("2, 1-17"), a verse at a line that starts with its number; page numbers (deep indent) and
the author's preface are skipped. The verse lines are joined with a space, and the capital at the start of
each line is lowered unless the word is a name or the line before ends a sentence. The numbering is the
KJV's, which the Diodati shifts at the end (its 12:1-2 are 11:9-10). The version is free ("versione di
versioni", in the author's words) and leaves out parts of some verses, so clean=0; group = "qohelet <c>".
"""
import gzip, os, re, subprocess, sys, tempfile, pathlib, urllib.request, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://augustoponzio.com/files/qohelet_ultimo.pdf"
OUT = data_dir() / "salentino" / "ponzio-qohelet"
RAW = OUT / "raw" / "qohelet_layout.txt.gz"
BIBLES = data_dir() / "emiliano" / "bonaparte-matteo" / "raw"
NAMES = {"Qohélet", "Qohèlet", "Signore", "Diu", "Ddiu", "Gerusalemme"}


def bible(v):
    out = {}
    for line in zipfile.ZipFile(BIBLES / f"{v}_vpl.zip").read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
        m = re.match(r"ECC (\d+):(\d+) (.*)", line)
        if m:
            t = m[3].replace("[", "").replace("]", "")
            w = t.split(" ", 1)
            if w[0].isupper() and len(w[0]) > 1:   # "VANITÀ delle vanità"
                t = w[0].capitalize() + (" " + w[1] if len(w) > 1 else "")
            out[int(m[1]), int(m[2])] = t
    return out


def diodati(c, v):
    """The Diodati verse for a verse numbered as the KJV: the Diodati counts Ecclesiastes 11:9-10 as 12:1-2."""
    if c == 11 and v > 8:
        return 12, v - 8
    return (12, v + 2) if c == 12 else (c, v)


def verses(text):
    chap, verse, cur, out = None, None, [], {}

    def flush():
        if chap and verse and cur:
            out[chap, verse] = cur[:]

    for line in text.splitlines():
        if not line.strip() or re.match(r"\s{15,}\d+\s*$", line):
            continue
        m = re.match(r"\s{2,12}(\d+)(?:,[\d\s,\-]*)?\s*$", line)
        if m:
            flush()
            chap, verse, cur = int(m[1]), None, []
            continue
        if chap is None:
            continue
        m = re.match(r"(\d+)\.?\s+(\S.*)", line)
        if m:
            flush()
            verse, cur = int(m[1]), [m[2].strip()]
        elif verse:
            cur.append(line.strip())
    flush()
    res = {}
    for k, lines in out.items():
        parts = [lines[0]]
        for l in lines[1:]:
            w = l.split(" ", 1)[0]
            if w not in NAMES and l[:1].isupper() and not re.search(r"[.!?]['\u2019\u201d\u00bb]?$", parts[-1]):
                l = l[0].lower() + l[1:]
            parts.append(l)
        res[k] = re.sub(r"\s+", " ", " ".join(parts)).replace("‘", "'").replace("’", "'").strip()
    return res


def main():
    if "--download" in sys.argv:
        os.makedirs(RAW.parent, exist_ok=True)
        pdf = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=120).read()
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "q.pdf"
            p.write_bytes(pdf)
            txt = subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, check=True).stdout
        with gzip.open(RAW, "wb") as f:
            f.write(txt)
    sal = verses(gzip.open(RAW, "rt", encoding="utf-8").read())
    it, en = bible("ita1885"), bible("eng-kjv")
    rows = []
    for (c, v), s in sorted(sal.items()):
        for pivot, ref in (("it", it.get(diodati(c, v))), ("en", en.get((c, v)))):
            if ref:
                rows.append(("sal", s, pivot, ref, "", 0, f"qohelet {c}"))
    print(len(sal), "verses", file=sys.stderr)
    write(OUT, rows)


if __name__ == "__main__":
    main()
