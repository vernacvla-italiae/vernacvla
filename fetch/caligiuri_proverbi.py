"""Calabrian proverbs of Mario Caligiuri, Proverbi calabresi (Roma, Newton Compton, "Italia tascabile",
1995), from the OCR of the scan that the Biblioteca Pubblica di Davoli put on the Internet Archive.

    python fetch/caligiuri_proverbi.py <data> [--download]

Each proverb is a paragraph "Calabrian. / Italian." (the OCR reads some slashes as "|"), often followed
by an explanation in brackets on its own line, which is dropped. The Calabrian is mostly that of the
province of Cosenza. Words cut at the end of a line are joined again; bracketed additions inside the
Italian ("Per (il giorno di) Sant'Andrea"), which have nothing in the Calabrian, are dropped; the OCR
reads "lla", "llu", "lli" as "Ila", "Ilu", "Ili", which is undone. Paragraphs with no slash
(introduction, footnotes, captions) give nothing.
"""
import gzip, os, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "proverbi-calabresi"
URL = f"https://archive.org/download/{ID}/proverbi%20calabresi_djvu.txt"
D = data_dir() / "calabrese" / "caligiuri-proverbi"
RAW = D / "raw" / "caligiuri_djvu.txt.gz"

if "--download" in sys.argv:
    os.makedirs(RAW.parent, exist_ok=True)
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=120).read()))

HEADER = re.compile(r"^(?:\d+\s+)?[A-Z][A-Z &'’,.]+(?:\s+\d+)?$")    # running heads "NEI MESI E NEI CAMPI 15"
SLASH = re.compile(r"\s*(?:/|(?<=[.!?:;»)]) ?\| ?|(?<=\s)\|\s)")


def paragraphs():
    """Paragraphs, joined again across page breaks (a paragraph with no final stop and a next one that
    starts in lowercase)."""
    out = []
    for p in raw_paragraphs():
        if out and not re.search(r"[.!?»)]\s*\d*$", out[-1][-1]) and re.match(r"[a-zà-ý(]", p[0]):
            out[-1] += p
        else:
            out.append(p)
    return out


def raw_paragraphs():
    para = []
    for line in gzip.open(RAW, "rt", encoding="utf-8", errors="replace"):
        line = line.strip()
        if not line or HEADER.match(line):
            if para and not line:
                yield para
                para = []
            continue
        para.append(line)
    if para:
        yield para


def join(lines):
    s = ""
    for l in lines:
        if s.endswith("-") and not s.endswith(" -"):
            s = s[:-1] + l
        else:
            s = (s + " " + l).strip()
    return s


def fix(s):
    s = re.sub(r"(?<![\w’'])I(l[aeiu])\b", r"l\1", s)                # Ila, Ilu -> lla, llu
    s = re.sub(r"(?<![\w’'])Ii\b", "li", s).replace("°", "")
    s = s.replace("’", "'").replace("‘", "'")
    return " ".join(s.split())


def pairs():
    for para in paragraphs():
        # the explanation is the bracketed line(s) after the translation
        keep = []
        for l in para:
            j = " ".join(keep)
            if l.startswith("(") and ("/" in j or "|" in j) and re.search(r"[.!?»)]\s*\d*$", j):
                break
            keep.append(l)
        s = join(keep)
        if s.startswith("(") or s[:1].isdigit() or s.startswith("!"):
            continue
        m = SLASH.search(s)
        if not m:
            continue
        cal, ita = s[:m.start()], s[m.end():]
        if "/" in ita or "|" in ita or "/" in cal:
            continue
        ita = re.sub(r"\s*\([^()]*\)", "", ita).replace(")", "").replace("(", "")
        ita = re.sub(r"[!*+:;,.\s]*(?:\d+)?$", "", ita).strip(" '\"")
        cal = cal.strip(" .;:")
        if re.search(r"[a-z][A-Z]|\w\.\w|\d", cal + " " + ita):     # captions and OCR of pictures
            continue
        if len(cal.split()) < 2 or not re.match(r"[A-ZÀ-Ý'‘’«\"]", ita[:1] or "x"):
            continue
        yield fix(cal), fix(ita)


if __name__ == "__main__":
    rows = [("cal", c, "it", i, "", 0, "") for c, i in pairs()]
    n = write(D, rows)
    print(sum(n.values()), "pairs", file=sys.stderr)
