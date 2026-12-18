"""Campidanese folk tales of Cagliari collected by Francesco Mango, Novelline popolari sarde (Palermo, Clausen, 1890;
Curiosità popolari tradizionali, vol. IX, ed. G. Pitrè), each sentence with Mango's literal Italian translation
printed after the tales, from the OCR of the Toronto scan on the Internet Archive -> sardo/mango-novelline.

    python fetch/mango_novelline.py <data> [--download]

The book prints the 26 tales in Campidanese (pp. 19-75) and then their Italian translation, "per voltare
letteralmente in italiano le novelline per chi non le intende" (preface), tale by tale with the same numbers and
titles. The OCR is cleaned of the page furniture (running heads, page numbers, the stray marks that the curved page
leaves at the line ends: ")", "^", "<", "|") and of the footnotes (lines opening with a note number), words cut at
the end of a line are joined, and each side is split at the tale headings, found in order by their titles (TITLES,
from the table of contents). Within a tale the sentences are aligned on their lengths (Gale-Church, _align.py), and
a bead is kept only if its two sides share enough letter trigrams for a literal translation (SIM), have
lengths within 1.3 times and the same number of sentence ends, and the Italian carries no footnote run into it
("errato. - Ellissi: erano."). Stray marks ("J", "')", a lone "-") are removed and "V ho" read "l'ho". Some OCR errors stay ("clii" for "chi" is fixed, others are not): clean=0, group = tale number.
--download fetches the OCR text (gzipped) into raw/.
"""
import gzip, re, sys, time, unicodedata, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import gale_church, sentences

ID = "curiositpopola09pitruoft"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "sardo" / "mango-novelline"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"
SIM = 0.2
TITLES = [  # (Campidanese, Italian), from the table of contents
    ("Su pilloni fuìu", "L'uccello fuggito"), ("S'Orcu e is duas gomais", "L'Orco e le due comari"),
    ("Su piscadori e su tiaulu", "Il pescatore e il diavolo"), ("Sa morti de su poburu", "La morte del povero"),
    ("Una borta ci fiat", "Una volta c'era"), ("Sa mamma e sa filla", "La madre e la figlia"),
    ("Su meri e su serbidori", "Il padrone e il servo"), ("Is dus fraris", "I due fratelli"),
    ("S'urzu e is tres sorris", "L'orso e le tre sorelle"), ("Sa folla de sa rosa", "La foglia della rosa"),
    ("Is cunzillus de Salamoni", "I consigli di Salamone"), ("Sa filla de sa pobara", "La figlia della povera"),
    ("Is tres stupidas", "Le tre stupide"), ("Sa picciocca nimiga de su fumu", "La ragazza nemica del fumo"),
    ("Sa picciocca gulosa", "La ragazza golosa"), ("Sa viura imbrogliona", "La vedova imbrogliona"),
    ("Su piccioccheddu e su suliru", "Il ragazzo e il fischietto"), ("Is dus goppais", "I due compari"),
    ("Su pastori tontu", "Il pastore tonto"), ("Su pilloni incantau", "L'uccello incantato"),
    ("Su prinzipi e sa mullori", "Il principe e la moglie"), ("Is tres sorris", "Le tre sorelle"),
    ("Is duas gomais", "Le due comari"), ("Su tiaulu", "Il diavolo"),
    ("Sa maistra e sa fillasta", "La maestra e la figliastra"), ("Is tresgi bandius", "I tredici banditi")]
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII",
         "XVIII", "XIX", "XX", "XXI", "XXII", "XXIII", "XXIV", "XXV", "XXVI"]


def download():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()))
    time.sleep(1)


def grams(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = " " + re.sub(r"[^a-z ]", "", s) + " "
    return {s[k:k + 3] for k in range(len(s) - 2)}


def sim(a, b):
    ga, gb = grams(a), grams(b)
    return 2 * len(ga & gb) / (len(ga) + len(gb) or 1)


EDGE = re.compile(r"^(?:[)(\\/^<>{}|;:'`,.■ìiIlj1]\s+)+|(?:\s+[)(\\/^<>{}|;'`■ìiIlj1])+\s*$")


def clean_lines(lines):
    out = []
    for l in lines:
        l = " ".join(l.split())
        l = EDGE.sub("", l).strip()
        l = re.sub(r"\bclii\b", "chi", l)
        l = re.sub(r"\beh'\s*", "ch'", l)
        l = re.sub(r"\be'\s*(?=er[ao]\b|è\b)", "c'", l)                    # "e' era" for "c'era"
        if sum(c.isalpha() for c in l) < 4 or re.fullmatch(r"[—–-]*\s*\d+\s*[—–-]*", l):
            continue
        if re.match(r"^\d\s+[A-ZÀ-Ú]", l) or re.match(r"^[*^]\s", l):     # a footnote
            continue
        if re.fullmatch(r"(?:NOVELLINE POPOLARI SARDE|TRADUZIONE)\.?", l.upper().replace("  ", " ")):
            continue
        out.append(l)
    return out


def heading(line, title, n):
    """Is line the heading "N. title"? The OCR garbles the numeral ("Vili.", "XX\\'I.", "l\\", "$ VII."), so the
    line is compared with the title also without its first one or two tokens."""
    if len(line) > len(title) + 14:
        return False
    toks = line.split()
    cands = [" ".join(toks[k:]) for k in range(min(3, len(toks)))]
    return any(len(c) <= len(title) + 6 and sim(c, title) >= 0.7 for c in cands)


def split_tales(lines, titles):
    """Text of each tale, the headings found in order; a tale whose heading is not found is merged with the one
    before, and both are dropped."""
    idx, k = [], 0
    for n, t in enumerate(titles):
        j = next((j for j in range(k, len(lines)) if heading(lines[j], t, n)), None)
        idx.append(j)
        if j is not None:
            k = j + 1
    tales = {}
    found = [(n, j) for n, j in enumerate(idx) if j is not None]
    for (n, j), nxt in zip(found, found[1:] + [(None, len(lines))]):
        if nxt[0] is not None and nxt[0] != n + 1:
            continue                                          # the next tale's heading was missed
        text = " ".join(lines[j + 1:nxt[1]])
        text = re.sub(r"(\w)- (\w)", r"\1\2", text)
        tales[n] = " ".join(text.split())
    return tales


def tidy(s):
    """The OCR's quotation marks and stray marks: "((" and "u" before a quotation are «, "]", "^", "$" are noise."""
    s = s.replace("((", "«").replace("))", "»").replace("—« ", "— « ")
    s = re.sub(r"[\]\[^$|{}\\■*]|(?<=\s)[;,:]\s(?=[;,:]?\s)", " ", s)
    s = re.sub(r"(?<=\w)\^", "", s)
    s = re.sub(r"(?<=\s)['’]?[();]+(?=\s)|(?<=\s)-['’]?(?=\s)|(?<=\s)[JS](?=\s[a-zà-ù])|(?<=\s)J(?=\s)",
               " ", " " + s + " ")                                              # stray marks
    s = re.sub(r"(\w)- +(\w)", r"\1\2", s)                               # a word cut at a line end
    s = re.sub(r"(?<=\s)[VYU] (?=[aeiouàèìòùh])", "l'", s)                 # "V ho" for "l'ho"
    s = re.sub(r"^\s*[A-Z] (?=[A-Z«—])", "", s)                            # a stray capital before the sentence
    s = re.sub(r"\s+([,;:.!?»])", r"\1", s)
    return " ".join(s.split())


def stops(s):
    """Number of sentence ends, to tell a bead whose two sides do not hold the same sentences."""
    return len(re.findall(r"[.?!»]+", s))


def main():
    if "--download" in sys.argv or not RAW.exists():
        download()
    L = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace").split("\n")
    start = next(k for k, l in enumerate(L) if re.match(r"\s*I\.\s+Su\s+pilloni", l))
    trad = next(k for k in range(start, len(L)) if L[k].strip().startswith("TRADUZIONE"))
    end = next(k for k in range(trad, len(L)) if L[k].strip().startswith("FiNH") or L[k].strip() == "INDICE")
    srd = split_tales(clean_lines(L[start:trad]), [t[0] for t in TITLES])
    ita = split_tales(clean_lines(L[trad + 1:end]), [t[1] for t in TITLES])
    rows = []
    for n in sorted(set(srd) & set(ita)):
        a, b = sentences(srd[n]), sentences(ita[n])
        for xa, xb, cost in gale_church(a, b):
            x, y = " ".join(xa), " ".join(xb)
            if re.search(r"\w\. - |Sottintendi|Ellissi", y):           # a footnote run into the text
                continue
            x, y = tidy(x), tidy(y)
            if not x or not y or sim(x, y) < SIM or not 1 / 1.3 <= len(x) / len(y) <= 1.3 or len(x) > 400:
                continue
            if stops(x) != stops(y):                                   # a sentence more on one side
                continue
            if re.search(r"\d|[a-zà-ù][A-Z]|[^\w\s.,;:!?'’«»()—-]", x + y):    # OCR debris left
                continue
            rows.append(("srd", x, "it", y, "", 0, f"mango-{ROMAN[n]}"))
    D.mkdir(parents=True, exist_ok=True)
    write(D, rows)


if __name__ == "__main__":
    main()
