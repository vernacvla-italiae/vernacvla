"""Gargano dialect poems with the poet's Italian version from the e-books of poetidelparco.it (Edizioni
Cofine, Rome): Francesco Granatiero, Scúerzele (dialect of Mattinata), and Vincenzo Luciani,
Straloche/Traslochi and Vincenzo Luciani poeta ed editore (dialect of Ischitella).

    python fetch/poetidelparco_ebook.py <data> [--download]

--download fetches the PDFs (one request a second) into raw/. The text is read with `pdftotext -layout`.
In these books each dialect poem is printed with its lines indented and followed by the Italian
version as one paragraph at the left margin, with "/" between lines and "//" between stanzas, opened
by the title in capitals and a dash or by the number of the part ("I. Fasci di sarmenti, / fastelli
di legna, sterpi, ..."). The indented lines since the last left-margin paragraph are the poem (a first
title or dedication line is dropped when the poem has one line more than the version); the version is
cut at "/" (hyphenation at line ends undone) and the poem is paired line by line with it only when both
have the same number of lines and every "//" of the version falls on a blank line of the poem, and not when it
pairs better with the version moved by one line (letter trigrams); poems in Italian (without a version), versions that do
not match and quotations in the prefaces (a paragraph in brackets) are left out. Dialect of the
Gargano (Foggia): apu, clean=0, group = book.poem number.
"""
import re, subprocess, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BOOKS = {  # file: (short name for group, author, place)
    "Scuerzele.pdf": ("scuerzele", "Francesco Granatiero", "Mattinata"),
    "Straloche-Traslochi-ebook.pdf": ("straloche", "Vincenzo Luciani", "Ischitella"),
    "VincenzoLuciani-poeta-editore.pdf": ("luciani", "Vincenzo Luciani", "Ischitella"),
}


def dehyphen(s):
    return re.sub(r"(\w)-\n(\w)", r"\1\2", s)


def tri(s):
    s = " " + re.sub(r"[^a-z]+", " ", s.lower().translate(str.maketrans("àáâèéêìíîòóôùúû", "aaaeeeiiiooouuu"))) + " "
    return {s[i:i + 3] for i in range(len(s) - 2)}


def score(a, b):
    """Mean letter-trigram overlap of the pairs (a[i], b[i])."""
    v = [len(tri(x) & tri(y)) / max(1, len(tri(x) | tri(y))) for x, y in zip(a, b)]
    return sum(v) / max(1, len(v))


def shifted(lines, tr):
    """True when the poem pairs better with its version moved by one line (a dedication kept, a line lost)."""
    if len(lines) < 4:
        return False
    s0 = score(lines, tr)
    return max(score(lines[1:], tr[:-1]), score(lines[:-1], tr[1:])) > s0


def poems(txt):
    """[(dialect lines, Italian lines)] of one book."""
    out, buf, para, closed = [], [], [], False

    def flush_para():
        nonlocal buf, para
        if not para:
            return
        p = dehyphen("\n".join(para)).replace("\n", " ")
        p = " ".join(p.split())
        para = []
        if " / " not in p or p.startswith("("):
            buf = []
            return
        p = re.sub(r"^(?:[IVXLC]+\.\s*|[^a-z]{3,}?\s+[-–]\s+|[A-ZÀ-Ú’' ]{3,}\.\s+)", "", p)  # part number, TITLE -
        p = re.sub(r"\s*\*+", "", p)
        tr, vbreaks = [], set()
        for st in re.split(r"\s*//\s*", p):
            tr += [x.strip() for x in st.split("/") if x.strip()]
            vbreaks.add(len(tr))
        lines, pbreaks = [], set()
        for l in buf:
            if l is None:
                pbreaks.add(len(lines))
            else:
                lines.append(l)
        if len(lines) == len(tr) + 1:                   # title or dedication line of the poem
            lines = lines[1:]
            pbreaks = {b - 1 for b in pbreaks}
        pbreaks.add(len(lines))
        # the stanza breaks of the version must fall on blank lines of the poem
        if lines and len(lines) == len(tr) and vbreaks <= pbreaks and not shifted(lines, tr):
            out.append(list(zip(lines, tr)))
        buf = []

    for raw in txt.replace("\f", "\n").split("\n"):
        line = raw.rstrip()
        if not line.strip():
            closed = True
            if buf and buf[-1] is not None:
                buf.append(None)
            continue
        indent = len(line) - len(line.lstrip())
        s = line.strip()
        if re.fullmatch(r"\d+|[IVXLC]+", s):             # page numbers, part numbers
            continue
        if closed and not (indent < 4 and para and re.match(r"[a-zàèéìòù/]", s)):
            flush_para()                                 # a version goes on after a page break
        closed = False
        if indent < 4:
            para.append(s)
        else:
            flush_para()
            buf.append(re.sub(r"\s*\*+$", "", s))
    flush_para()
    return out


if __name__ == "__main__":
    data = data_dir()
    out = data / "pugliese" / "poetidelparco-ebook"
    raw = out / "raw"
    if "--download" in sys.argv:
        raw.mkdir(parents=True, exist_ok=True)
        for f in BOOKS:
            if not (raw / f).exists():
                req = urllib.request.Request(f"https://poetidelparco.it/pdf/{f}", headers=UA)
                (raw / f).write_bytes(urllib.request.urlopen(req, timeout=120).read())
                time.sleep(1)
    rows = []
    for f, (name, _, _) in BOOKS.items():
        txt = subprocess.run(["pdftotext", "-layout", str(raw / f), "-"], capture_output=True, text=True).stdout
        for k, poem in enumerate(poems(txt), 1):
            rows += [("apu", d, "it", i, "", 0, f"{name}.{k}") for d, i in poem]
    write(out, rows)
