"""Alfredo Carrella, Il Pentamerone Sarnese (2006): 62 folk tales recorded at Episcopio and Sarno (Salerno),
each printed in the dialect of Sarno ("Testo sarnese") and then in a mirror Italian translation ("Traduzione
italiana"), from the OCR (hOCR search text) of the copy on the Internet Archive (CC BY-ND 4.0).

    python fetch/pentamerone_sarnese.py <data> [--download]

A section runs from "Testo sarnese" to "Traduzione italiana" (the dialect) and from there to the heading of
the next tale or to the "Schede" that close the book (the Italian); the capitalised title of each side is
dropped. Lines are joined into paragraphs (a dialogue line "- ..." opens one, and a short line ending a
sentence closes one) and the two sides are aligned with the Gale-Church aligner of _align.py, paragraphs
first and then sentences; beads above the cost threshold are left out, and so are pairs that share too
few letter trigrams or word openings (near() and words()) or whose lengths differ by more than 1.6 times:
the translation often adds a clause, so many sentences are lost. Sarno speaks a Campanian dialect,
so lang = nap. clean=0, group = number and Italian title of the tale.
--download fetches the search text and the page index (two requests) into raw/ (gzipped).
"""
import gzip, json, re, sys, time, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import align_text

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://archive.org/download/pentamerone-sarnese/Pentamerone_Sarnese_"
FILES = {"searchtext.txt.gz": "hocr_searchtext.txt.gz", "pageindex.json.gz": "hocr_pageindex.json.gz"}
NEAR, WORDS = 0.45, 0.3  # below them the aligner has paired the wrong sentences (checked on samples)
TITLE = re.compile(r"^(?:(?:[A-ZÀ-Ú’'Ê]{2,}|[A-Z]|[a-z]\)|\([^)]*\))\s+){2,}(?=[A-Z][a-zà-ù])")
HEAD = re.compile(r"^(\d+)\. (.+)$")


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    for name, remote in FILES.items():
        req = urllib.request.Request(BASE + remote, headers=UA)
        (raw / name).write_bytes(urllib.request.urlopen(req, timeout=120).read())
        time.sleep(1)


def lines_of(raw):
    text = gzip.decompress((raw / "searchtext.txt.gz").read_bytes()).decode("utf-8")
    idx = json.loads(gzip.decompress((raw / "pageindex.json.gz").read_bytes()))
    out = []
    for a, b, _, _ in idx:
        for l in text[a:b].split("\n"):
            l = " ".join(l.replace("ﬁ", "fi").replace("ﬂ", "fl").replace("ﬀ", "ff").split())
            if l and not l.isdigit():
                out.append(l)
    return out


def paragraphs(lines):
    pars, cur = [], []
    for l in lines:
        core = re.sub(r"\([^)]*\)", "", re.sub(r"^[a-z]\)\s*", "", l))
        if core.upper() == core and re.search(r"[A-Z]", core):  # a title ("a) ’U TRONCO ’E NATALE")
            continue
        if cur and (re.match(r"^[-—–] ", l)):
            pars.append(" ".join(cur))
            cur = []
        cur.append(l)
        if len(l) < 55 and re.search(r"[.!?»:]$", l):
            pars.append(" ".join(cur))
            cur = []
    if cur:
        pars.append(" ".join(cur))
    pars = [re.sub(r"(\w)- (\w)", r"\1\2", p) for p in pars]
    return [TITLE.sub("", p) for p in pars]  # a title run into the first line of the tale


def sections(lines):
    """(group, dialect lines, Italian lines) of every tale."""
    i = 0
    while i < len(lines):
        if lines[i] == "Testo sarnese":
            title = lines[i - 1]
            j = lines.index("Traduzione italiana", i)
            k = j + 1
            while k < len(lines) and not lines[k].startswith("Schede") and not (
                    k + 1 < len(lines) and lines[k + 1] == "Testo sarnese"):
                k += 1
            yield title, lines[i + 1:j], lines[j + 1:k]
            i = k
        else:
            i += 1


def grams(s):
    """Letter trigrams with accents dropped, every vowel as "a" and doubled letters single."""
    s = unicodedata.normalize("NFD", s.lower())
    s = re.sub(r"[^a-z ]", " ", "".join(c for c in s if not unicodedata.combining(c)))
    s = " ".join(re.sub(r"(.)\1+", r"\1", re.sub(r"[aeiou]", "a", s)).split())
    return {s[i:i + 3] for i in range(len(s) - 2)}


def near(d, it):
    """Share of the trigrams of the shorter side found in the other one."""
    x, y = grams(d), grams(it)
    return len(x & y) / max(1, min(len(x), len(y)))


def words(d, it):
    """The lower of the two shares of words (4 letters or more) whose first two consonants, doubled letters
    single, open a word of the other side: the trigrams alone let long sentences of the same tale pass."""
    def sk(s):
        s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))
        return [re.sub(r"(.)\1+", r"\1", re.sub(r"[aeiou]", "", w))[:2] for w in re.findall(r"[a-z]{4,}", s)]
    a, b = sk(d), sk(it)
    if not a or not b:
        return 0.0
    return min(sum(w in set(a) for w in b) / len(b), sum(w in set(b) for w in a) / len(a))


if __name__ == "__main__":
    data = data_dir()
    out = data / "napoletano" / "pentamerone-sarnese"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    rows = []
    for title, a, b in sections(lines_of(raw)):
        group = title if HEAD.match(title) else "Introduzione"
        for d, it in align_text(paragraphs(a), paragraphs(b), max_cost=6.0):
            if near(d, it) >= NEAR and words(d, it) >= WORDS and 0.6 <= len(it) / len(d) <= 1.6:
                rows.append(("nap", d, "it", it, "", 0, group))
    write(out, rows)
