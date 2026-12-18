"""Glosses of the notes of Meo Patacca er greve e Marco Pepe la crapetta, azione storica in prosa e musica in dialetto
romanesco con note di Filippo Tacconi (Roma, 1865, public domain), from the OCR of the Google scan on the Internet
Archive -> comuni/tacconi-meo-patacca (lang cit).

    python fetch/tacconi_meo_patacca.py <data> [--download]

The list of notes at the end of the play ("NOTE", 178 notes) gives each Romanesco phrase of the text with its Italian
meaning after a dash ("8 Che me fa sbarelà - Che mi fa travedere", "136 Nun me sta più a scoccia - Non mi state più a
seccare"), as in tacconi_didone.py for the Didone of the same author. A note is the lines from its number to the next
number (numbers misread by the OCR are accepted when they are not lower than the previous one minus 70, which lets
"164" for 146 through); the pair is the text before the first " - " and the gloss after it up to the next dash.
Notes that explain rather than translate (a place, a statue, "Modo di ...", "Termine ...", "Si allude ...") and the
garbled notes of one OCR page (no " - " separator, or brackets, digits, carets in the text) are left out. The pairs
are not clean; group = tacconi-meo-<note>.
"""
import gzip, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "bub_gb_WvBMmlaS96oC"
D = data_dir() / "comuni" / "tacconi-meo-patacca"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"
EXPLAIN = re.compile(r"(?i)^(si allude|sì allude|modo di|termine|frase|proverbio|esclamazione|si parla|volendo|questa "
                     r"frase|s'intende|in lingua|si riferisce|l'arma|è un|e un'esortazione|£ un|canzona|pasquino|"
                     r"bruscotto|gattello|la passatella|la colonna|la piramide|il monte|del colosseo)")
BADCHARS = re.compile(r"[\d^\[\](){}<>|*/\\£»«■•“”\"&]|[.!?] [A-Z]|\b(oo|due Guerrieri)\b")


def notes():
    L = gzip.open(RAW, "rt", encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(L) if l.strip() == "NOTE")
    out, cur = [], None
    for l in L[start + 1:]:
        s = l.strip().lstrip(".•■ ")
        if not s or re.fullmatch(r"\d{1,3}|Digitized by Google", s):
            continue
        if s.startswith("REIMPRIMATUR"):
            break
        m = re.match(r"(\d{1,3})\s+(.*)", s)
        if m and int(m[1]) <= 200 and m[2][:1].isalpha():
            cur = [int(m[1]), m[2]]
            out.append(cur)
        elif cur:
            cur[1] = cur[1][:-1] + s if re.search(r"\w-$", cur[1]) else cur[1] + " " + s
    return out


def rows():
    for n, t in notes():
        t = t.replace("’", "'").replace("*", "").strip(" '.,;")
        parts = re.split(r"\s+-\s+", t)
        if len(parts) < 2:
            continue
        dia, it = parts[0].strip(" .,;!"), parts[1].strip(" .,;'")
        if EXPLAIN.match(it) or BADCHARS.search(dia + it) or len(dia.split()) > 14 or len(it.split()) > 16:
            continue
        if len(it.split()) == 1 and len(dia.split()) >= 4:
            continue
        yield "cit", dia, "it", it, "", 0, f"tacconi-meo-{n}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        RAW.parent.mkdir(parents=True, exist_ok=True)
        time.sleep(1)
        url = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
        RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()))
    write(D, rows())
