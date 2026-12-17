"""Example sentences, sayings and proverbs in the Greek of Calabria (Bova, Roghudi, Gallicianò,
Chorio di Roghudi...) with their Italian translation, from the lessons 1-3 of the online Greko course
of Pasquale Casile published by the Interdisziplinäres Zentrum ITZ of the University of Trier: each
lesson ends with entries of the Karanastasis lexicon translated by Casile, whose examples are given
as "Greek letters [Latin transcription] “Italian” (place)".

    python fetch/casile_greko_lezioni.py <data> [--download]

The Latin transcription is taken with the Italian; only items whose transcription starts with a
capital letter (sentences, not the single words of the etymologies) are kept. In the Italian, the
remarks "(=...)" are dropped, and the brackets around the words that the speakers left implied
are removed, keeping the words ("È (un) uomo come noi" -> "È un uomo come noi").
group = lesson. clean=0.

The text layer is read twice: pdftotext in its default mode puts a space after many accented
vowels ("sitá ri"), and with -raw it runs some words together; a space is kept where -raw has
one, or where the default mode has one that does not follow an accented vowel.

--download fetches the PDFs, keeps only their two texts gzipped in raw/, and deletes them.
"""
import gzip, os, re, subprocess, sys, tempfile, time, unicodedata, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "griko", "casile-greko-lezioni")
BASE = "https://www.uni-trier.de/fileadmin/forschung/ITZ/"
LESSONS = {"lezione-1": "IZT_GREKO_lezione_1_aktualisiert.pdf",
           "lezione-2": "IZT_GREKO_Lezione_2_-_Prima_declinazione.pdf",
           "lezione-3": "Lezione_3_pronomi_pers_ausiliari_II_declinazione.pdf"}
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.join(D, "raw"), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for name, f in LESSONS.items():
            pdf = os.path.join(tmp, f)
            with open(pdf, "wb") as out:
                out.write(urllib.request.urlopen(urllib.request.Request(BASE + f, headers=UA), timeout=300).read())
            for mode, opt in (("", []), (".raw", ["-raw"])):
                subprocess.run(["pdftotext"] + opt + [pdf, pdf + ".txt"], check=True)
                with open(pdf + ".txt", encoding="utf-8") as t, \
                        gzip.open(os.path.join(D, "raw", name + mode + ".txt.gz"), "wt", encoding="utf-8") as g:
                    g.write(t.read())
            time.sleep(1)

GREEK = re.compile(r"[Ͱ-Ͽἀ-῿]")


def nfc(s):
    return " ".join(unicodedata.normalize("NFC", s).replace("’", "'").replace("ʼ", "'").split())


def italian(s):
    s = re.sub(r"\(=[^()]*\)", " ", s)
    s = re.sub(r"[()]", "", s)
    s = re.sub(r"\s+([,.;:!?])", r"\1", " ".join(s.split()))
    return s.strip(" -")


ACCENT = set("\u0301\u0300\u0342")


def gaps(s):
    """The letters of s without spaces, and the set of letter indexes followed by a space."""
    out, sp = [], set()
    for c in s:
        if c.isspace():
            if out:
                sp.add(len(out) - 1)
        else:
            out.append(c)
    return "".join(out), sp


def respace(a, rawflat, rawsp):
    """The transcription a (default mode) with the spaces fixed against the -raw text."""
    a = unicodedata.normalize("NFD", a)
    flat, sp = gaps(a)
    k = rawflat.find(flat)
    if k < 0:
        return None
    keep = {i for i in sp if flat[i] not in ACCENT} | {i - k for i in rawsp if k <= i < k + len(flat) - 1}
    return "".join(c + (" " if i in keep else "") for i, c in enumerate(flat))


rows = []
for name in LESSONS:
    p = os.path.join(D, "raw", name + ".txt.gz")
    t = gzip.open(p, "rt", encoding="utf-8").read()
    t = re.sub(r"-\n(?=[a-zà-ù])", "", t).replace("\n", " ")
    r = gzip.open(os.path.join(D, "raw", name + ".raw.txt.gz"), "rt", encoding="utf-8").read()
    rawflat, rawsp = gaps(unicodedata.normalize("NFD", re.sub(r"-\n(?=[a-zà-ù])", "", r)))
    for tr, it in re.findall(r"\[([^\]\[]+)\]\s*“([^”“]*)”", t):
        tr = respace(tr, rawflat, rawsp)
        if tr is None:
            continue
        tr, it = nfc(tr), italian(nfc(it))
        if not re.match(r"['’]?[A-ZÁ-ÚΑ-ΩΓΔΘ]", tr) or GREEK.search(it) or not it:
            continue
        if max(len(w) for w in tr.split()) > 18:     # words run together in the text layer
            continue
        rows.append(("grk", tr, "it", it, "", 0, name))
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))
