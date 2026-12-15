"""Lullabies (ninnios) and laments (attitidos) of Bitti (Nuoro) collected by Antonio Camboni and published by
Giuseppe Ferraro, Canti popolari sardi in dialetto logudorese (Torino, Paravia, 1892), with Ferraro's Italian
translation on the facing page, "più letterale che è stato possibile", line by line ("Coro de mama bella!" /
"Cuore di mamma bello!"), from the OCR of the Internet Archive scan.

    python fetch/ferraro_bitti.py <data> [--download]

The text is cut into blocks at the headings (titles, roman numerals, page numbers) and each block is told
Sardinian or Italian by its share of words ending in -u or -s. The Sardinian blocks of a spread are followed by
as many Italian blocks, and the k-th of the one run is paired with the k-th of the other; footnotes (from a
line opening with "(*)" or "( )") and the long prose lines that end a page are cut off, and a pair of blocks is
kept only if both have the same number of lines, which are then paired one to one. OCR errors are left in
(clean=0); group = the first line of the Sardinian block.
"""
import gzip, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://archive.org/download/FerraroCantiPopolariSardi/FerraroCantiPopolariSardi_djvu.txt"
FOOT = re.compile(r"^\(\s*[^\w\s]{0,3}\s*\)|^\(\s*'?\s*\)")
WORD = re.compile(r"[^\W\d_]+")


def heading(l):
    if re.fullmatch(r"[\dIVXLHil!|:.,\s]{1,6}", l) or re.fullmatch(r"[ivx]{1,4}\.?", l):
        return True                                  # page number or roman numeral
    if re.match(r"(?:PO|Po|PER|Per)\s+(?:SA|Sa|sa|LA|La|la|SU|su|IL|il)\b", l):
        return True                                  # titles "Po sa morte ..." / "Per la morte ..."
    letters = [c for c in l if c.isalpha()]
    return len(letters) >= 4 and sum(c.isupper() for c in letters) / len(letters) > 0.7


def sardinian(block):
    words = [w.lower() for l in block for w in WORD.findall(l)]
    return bool(words) and sum(w[-1] in "us" for w in words) / len(words) > 0.15


def blocks(text):
    out, cur = [], []
    for l in text.split("\n"):
        l = " ".join(l.split())
        if sum(c.isalpha() for c in l) < 2:
            continue
        if heading(l):
            if cur:
                out.append(cur)
            cur = []
        else:
            cur.append(l)
    if cur:
        out.append(cur)
    return [trim(b) for b in out]


def trim(b):
    for i, l in enumerate(b):
        if FOOT.match(l):
            b = b[:i]
            break
    tail = [i for i in range(max(0, len(b) - 6), len(b)) if len(b[i]) > 44 or b[i].endswith(("¬", "-"))]
    return b[:tail[0]] if tail else b                 # tail of a footnote carried to the next page


def clean(l, sard):
    l = re.sub(r"^[—–_-]\s*|\s*[—–_-]\s*$", "", l.strip())
    l = re.sub(r"\(\s*[*•■'\"]+\s*\)", "", l)
    l = re.sub(r"\(([^()\s]*)\)", r"\1", l)                # "anno(s)", "(sei) rondinella": the word stays
    l = re.sub(r"\s*\([^()]*\)", "", l)                     # longer glosses of the translator go
    if l.count("(") != l.count(")"):
        l = l.replace("(", "").replace(")", "")
    if sard:
        l = re.sub(r"\bmarna\b", "mama", l)                  # OCR of "mama"
    return " ".join(l.replace("’", "'").split()).strip(" ,;.'\\")


def pairs(text):
    bs = [b for b in blocks(text) if b]
    i = 0
    while i < len(bs):
        srd = []
        while i < len(bs) and sardinian(bs[i]):
            srd.append(bs[i])
            i += 1
        ita = []
        while i < len(bs) and not sardinian(bs[i]):
            ita.append(bs[i])
            i += 1
        if len(srd) != len(ita):
            continue
        spread = list(zip(srd, ita))
        s, t = spread[-1]
        rest = t[len(s):]                             # a last Sardinian and Italian stanza with no heading
        h = len(rest) // 2
        if rest and len(rest) % 2 == 0 and sardinian(rest[:h]) and not sardinian(rest[h:]):
            spread[-1] = (s, t[:len(s)])
            spread.append((rest[:h], rest[h:]))
        for s, t in spread:
            if len(s) != len(t):
                continue
            g = clean(s[0], True)
            for a, b in zip(s, t):
                a, b = clean(a, True), clean(b, False)
                if a and b and not FOOT.match(a):
                    yield a, b, g


if __name__ == "__main__":
    out = data_dir() / "sardo" / "ferraro-bitti"
    raw = out / "raw" / "FerraroCantiPopolariSardi_djvu.txt.gz"
    if "--download" in sys.argv and not raw.exists():
        raw.parent.mkdir(parents=True, exist_ok=True)
        raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=60).read()))
        time.sleep(1)
    text = gzip.decompress(raw.read_bytes()).decode("utf-8")
    write(out, [("srd", a, "it", b, "", 0, g) for a, b, g in pairs(text)])
