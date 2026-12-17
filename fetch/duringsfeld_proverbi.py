"""Proverbs of central Italy, Romagna, Emilia and Corsica with their German translation, from I. and O. von
Reinsberg-Düringsfeld, Sprichwörter der germanischen und romanischen Sprachen vergleichend zusammengestellt (Leipzig,
Fries, 1872-1875, 2 volumes, public domain), from the OCR of the Toronto scans on the Internet Archive.

    python fetch/duringsfeld_proverbi.py [<data>] [--download]

Each numbered entry gives a German proverb and its equivalents in the Germanic and Romance languages and dialects;
a dialect proverb is followed by the dialect's abbreviation in brackets and by a literal German translation ("Dove
roba non corre, amor non regna. (crs.) Wo kein Gut ist, herrscht nicht Liebe."). The tags taken are crs. (Corsican,
cos), Ro. (Rome), t., flr., luc. (Tuscan, Florence, Lucca), u. (Umbrian), all cit, rom. (Romagnol) and em. B., P., R.
(Bologna, Parma, Reggio), eml; the other Italian dialects of the book (v., l., piem., lig., frl., npl., s., sa., ap.,
cal.) are left to the converters of their areas. The proverb is the last sentence before the tag, the translation
the first sentence after it; the group labels of the margin ("mi.", "ni.") that the OCR puts inside the text are
removed. Pairs are left out when the translation only refers to another proverb ("S. Chi piglia u. s. w."), when a
bracketed run-over line of the typesetting ("[...") cuts into either side, when the proverb has a German function
word or the translation none, and when either side has OCR debris (digits, "^", "/", a capital inside a word). The
OCR misreads accents and some letters ("II" for "Il", "h" for "è", the grave accents of the Tuscan and Corsican
proverbs read as umlauts: all fixed), so clean=0; group = volume/tag.
"""
import gzip, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

IDS = ["sprichwrterder01druoft", "sprichwrterder02dr"]
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "comuni" / "duringsfeld-proverbi"
RAW = D / "raw"
TAGS = {"crs": "cos", "crs. m": "cos", "crs. s": "cos", "Ro": "cit", "t": "cit", "flr": "cit", "luc": "cit",
        "lue": "cit", "u": "cit", "rom": "eml", "em": "eml", "em. B": "eml", "em. P": "eml", "em. R": "eml"}
TAG = re.compile(r"\((crs\.(?:\s+[ms]\.)?|Ro\.|rom\.|t\.|flr\.|lu[ce]\.|u\.|em\.(?:\s+[BPR]\.)?)\)")
MARGIN = re.compile(r"\s(?:mi|ml|ni|nl|si|it|lt|fz|sf|nf|sw|lm|sp|pt|wl|cw|ld|dn|nd|e|ndl|engl|al)\.(?=\s)")
GERMAN = set("der die das und ist nicht ein eine einen dem den des sich wer man mit auf zu im wie als hat kann "
             "wird nur ihn sie er es noch auch von aus vom zum zur sein seine wenn dass daß nach nichts alle kein "
             "keine ohne bei".split())
ROMANCE = set("il la lo le li gli e è che chi di del della da non per un una u al el ogni ognun uomo suo sua ha "
              "si se mai più".split())
ACCENT = str.maketrans("äöüÄÖÜ", "àòùÀÒÙ")                    # in cit and cos the OCR reads the grave accents as umlauts


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for i in IDS:
        f = RAW / f"{i}_djvu.txt.gz"
        if not f.exists():
            time.sleep(1)
            u = f"https://archive.org/download/{i}/{i}_djvu.txt"
            f.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()))


def fix(s):
    s = re.sub(r"(\w)-\s+([a-zäöüß])", r"\1\2", s)            # a word cut at the end of a line
    s = re.sub(r"\bII\b", "Il", s)
    s = re.sub(r"^AI\b", "Al", s)
    return " ".join(s.split())


def words(s):
    return [w.lower() for w in re.findall(r"[^\W\d_]+", s)]


def pairs(text, vol):
    t = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
    t = re.sub(r"\[[^\]\n]{0,60}", "[", t)                     # run-over lines: mark them, so the pair is dropped
    t = re.sub(r"\(\s*(?:mi|ni)\.\s+", "(", " ".join(t.split()))
    for m in TAG.finditer(t):
        tag = re.sub(r"\s+", " ", m[1]).rstrip(".")
        before = MARGIN.sub(" ", t[max(0, m.start() - 300):m.start()]).strip()
        d = re.split(r"(?<=[.!?\]])\s+(?=[A-ZÀ-ÝÈ'’«])", before)[-1].strip()
        after = MARGIN.sub(" ", t[m.end():m.end() + 400])
        g = re.match(r"\s*(.+?[.!?])(?=\s+[A-ZÀ-Ý\d(]|\s+\S{1,4}\.(?:\s|$)|\s*$)", after)
        if not g:
            continue
        g = g[1].strip()
        if g.startswith("S.") or "u. s. w" in g + d or "[" in g + d or re.search(r"[()]|\w\.\w", d) \
                or re.search(r"\w\.\w|\b[a-zäöü]{2,}\.\s+[a-zäöü]", g):
            continue
        d, g = fix(re.sub(r"\s+h\s+", " è ", " " + d + " ")).rstrip(" ,;"), fix(re.sub(r"(?<=\.)(?:it|mi|ml|ni)\.$", "", g))
        m2 = re.match(r"([^\s,]+)\s+(?=[A-ZÀ-Ý])", d)             # a word of the line before ("Faire Ogni ...")
        if m2 and not d[:1].isupper() or m2 and len(m2[1]) <= 6 and d.split()[1][:1].isupper():
            d = d[m2.end():]
        if TAGS[tag] != "eml":
            d = d.translate(ACCENT)
        wd, wg = words(d), words(g)
        if not (1 <= len(wd) <= 30 and 1 <= len(wg) <= 40):
            continue
        if any(w in GERMAN for w in wd) or not any(w in GERMAN for w in wg) or any(w in ROMANCE for w in wg):
            continue
        if re.search(r"[\d^/|\\{}<>*_=]|[a-zàèéìòùäöüß][A-Z]", d + " " + g):
            continue
        yield TAGS[tag], d, "de", g, "", 0, f"{vol}/{tag}"


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    rows = []
    for k, i in enumerate(IDS, 1):
        rows += pairs(gzip.decompress((RAW / f"{i}_djvu.txt.gz").read_bytes()).decode("utf-8", "replace"), f"vol{k}")
    print(write(D, rows))
