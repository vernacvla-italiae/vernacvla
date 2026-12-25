"""Headwords of the glossary "Vocaboli radicali" of Gabriele Rosa, Dialetti, costumi e tradizioni delle provincie di
Bergamo e di Brescia (3rd edition, Brescia, 1870), each Bergamasque, Brescian or Camunian word with its Italian
gloss, from the OCR of the Google scan on the Internet Archive (the proverbs of the same book are in rosa-proverbi).

    python fetch/rosa_vocaboli.py <data> [--download]

An entry is "Headword[, variant, place] - Italian gloss, etymology ..." ("Abrezias, V. Imagna - rattristarsi,
abbrechen ted. - abbattere"; "Brochèta - bulletta"), sometimes with an example "come <dialect> - <Italian>" ("Ak -
vi, come àk sif stat - vi siete stato"). The gloss is the text after the first dash up to the first comma, stop,
parenthesis or etymological label, and is kept only when all its words are Italian forms (napolux/paroleitaliane)
and it has at most 5 of them; the headword is the first word of the entry, and headwords with a capital or a sign
inside (OCR damage) are left out. Word-level glossary: clean=0, group = headword.
"""
import gzip, os, re, sys, unicodedata, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "lombardo", "rosa-vocaboli")
RAW = os.path.join(D, "raw")
ID = "dialetticostumi00rosagoog"
WORDS = "https://raw.githubusercontent.com/napolux/paroleitaliane/master/paroleitaliane/660000_parole_italiane.txt"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(RAW, exist_ok=True)
    for url, name in ((f"https://archive.org/download/{ID}/{ID}_djvu.txt", ID + "_djvu.txt.gz"),
                      (WORDS, "parole_italiane.txt.gz")):
        with gzip.open(os.path.join(RAW, name), "wb") as f:
            f.write(urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read())


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


WORD = re.compile(r"[^\W\d_]+", re.U)
ENTRY = re.compile(r"^([A-ZÀ-Ý][^\W\d_]+)(?:,[^-]{0,40})?\s+-\s*\S")
ETYM = re.compile(r"\s(?:lat|ted|celt|gr|greco|spagn|fr|frane|ingl|sanscr|got|ebr|arab|pers|ar|caldaico|illirico|"
                  r"albanese|irlandese|onde|da|dal|dalla|dallo|forse|quasi|cioè|come|detto|detta|che|il quale|"
                  r"ora|ma|in|nel|nella|sul|sulla|presso|per|V|berg|bres|bresc)\b\.?")


def entries():
    L = [" ".join(l.split()) for l in gzip.open(os.path.join(RAW, ID + "_djvu.txt.gz"), "rt", encoding="utf-8")]
    s = next(i for i, l in enumerate(L) if l.startswith("VOCABOLI RADICALI"))
    e = next(i for i, l in enumerate(L) if i > s and l.startswith("Zoe -"))
    cur = []
    for l in L[s + 1:e + 3]:
        if not l or re.fullmatch(r"[\W\d]*", l):
            continue
        if ENTRY.match(l):
            if cur:
                yield cur
            cur = []
        cur.append(l)
    if cur:
        yield cur


def gloss(t, ita):
    t = re.split(r"[,;.:(]|\s-\s", t)[0]
    t = ETYM.split(" " + t)[0].strip()
    words = WORD.findall(t)
    if 1 <= len(words) <= 5 and not re.search(r"[^\w\s']|\d", t) and all(fold(w) in ita for w in words):
        return t
    return None


def rows():
    ita = {fold(w.strip()) for w in gzip.open(os.path.join(RAW, "parole_italiane.txt.gz"), "rt", encoding="utf-8")}
    for en in entries():
        t = re.sub(r"(\w)[-¬]\s+(\w)", r"\1\2", " ".join(en)).replace("’", "'")
        head = ENTRY.match(t).group(1)
        if re.search(r"[A-ZÀ-Ý]", head[1:]):
            if re.fullmatch(r"[A-Z][a-zàèéìòù]*[ÀÈÉÌÒÙ][a-zàèéìòù]*", head):
                head = head[0] + head[1:].lower()         # "AÈs" for "Aès"
            else:
                continue
        q = gloss(t.split("-", 1)[1], ita)
        if q:
            yield "lmo_east", head, "it", q, "", 0, fold(head)
        for d, i in re.findall(r"\bcome ([^,;.()\-]{3,40}?) - ([^,;.()\-]{3,40})", t):
            q = gloss(i, ita)
            if q and not all(fold(w) in ita for w in WORD.findall(d)) and not re.search(r"\d|\w[A-Z]", d):
                yield "lmo_east", d.strip(), "it", q, "", 0, fold(head)


if __name__ == "__main__":
    print(write(D, rows()), "->", os.path.join(D, "pairs.tsv"))
