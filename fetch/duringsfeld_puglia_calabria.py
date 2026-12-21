"""Apulian (Bari, Lecce) and Calabrian proverbs with their German translation, from I. and O. von Reinsberg-Düringsfeld,
Sprichwörter der germanischen und romanischen Sprachen vergleichend zusammengestellt (Leipzig, Fries, 1872-1875,
2 volumes, public domain), from the OCR already downloaded by duringsfeld_proverbi.py -> comuni/duringsfeld-puglia-calabria.

    python fetch/duringsfeld_puglia_calabria.py [<data>]

The entries are read as in duringsfeld_proverbi.py (whose pairing and filters this converter reuses): a dialect
proverb, the dialect's tag in brackets, a literal German translation. The book's key (vol. 1, p. XIV) reads
"Apulische Mundart (ap.) in Bari (B.) und Lecce (L.); Mundart in Calabrien (cal.)": ap. L. gives `sal`, ap. B. and
the bare ap. give `apu`, cal. gives `cal`. The OCR reads the dotted "dd" of the Lecce spelling as "dö" ("cadöu",
"caddu") and the grave accents as umlauts ("peccä"); both are restored. Under the bare tag ap. the book also prints
proverbs in Italian ("Morto il cane, è morta la rabbia."), which are left out (ITALIAN below), and so is the one pair
whose German is the translation of another proverb. The 6 proverbs too garbled by the OCR to restore are left out
and the misread words of the others are corrected (GARBLED and OCR below). clean=0; group = volume/tag.
"""
import gzip, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import duringsfeld_proverbi as dp
from _tsvout import write

D = dp.DATA / "comuni" / "duringsfeld-puglia-calabria"
dp.TAG = re.compile(r"\((ap\.(?:\s*[LBli]{1,2}\.)?|cal\.)\)")
TAGS = {"ap": "apu", "ap. B": "apu", "ap. L": "sal", "ap. li": "sal", "cal": "cal"}
dp.TAGS = TAGS


ITALIAN = ("Chi minestra d'altri", "Chi cade in bassa", "Quando la cosa esce", "La gata per la fretta",
           "Figlio di gatta", "Chi va adagio", "E andato per", "Non dire quanto", "Morto il cane",
           "Da piccoli e da", "Il mondo", "L' apparenza")


# The OCR is poor here. Proverbs whose dialect is too garbled to restore with confidence are left out (GARBLED); the
# words read wrongly but legible in the scan are corrected one by one (OCR, applied to both sides), and so is the
# "Tre" that dp.pairs takes for a word of the line before ("Tre SU li putenti").
GARBLED = ("Tuerei inchitie", "La casaado", "Tatt cit", "Discc la cald", "Ci prima n", "A juini cittu")
OCR = (("Su li putenti", "Tre su li putenti"), ("Su li suttili", "Tre su li suttili"),
       ("sape cesi. lassa e uu sape", "sape ce lassa e nu sape"), ("caniniina »i ricogli cn", "camina si ricogli cu"),
       ("Qnann u", "Quann u"), ("ebiangene", "chiangene"), ("AUi santi", "Alli santi"), ("toma all'", "torna all'"),
       ("cami'na", "camina"), ("loird", "wird"), ("savivielt", "sammelt"), ("viit", "mit"), ("uvi Wege", "am Wege"),
       ("Frauken", "Frauen"), ("Mari isst", "Man isst"), ("Chri stus", "Christus"), ("er'a hat", "er's hat"),
       ("und: von", "und von"), ("fiiriusu", "furiusu"), ("Tutti r amici", "Tutti l'amici"),
       ("Ungi r assu", "Ungi l'assu"), ("la ursa mia", "la bursa mia"))


def ocr(s):
    for a, b in OCR:
        s = s.replace(a, b)
    return s


def tidy(d):
    d = re.sub(r"(?<=d)[òÒ](?=[aeiouàèìòù])", "d", d)  # Lecce's dotted dd, read "dö" and made "dò" by dp
    d = re.sub(r"^SU\b", "Su", d.replace("■", " "))
    d = re.sub(r"\s*»?\s*\b[Ss]i\.?$", "", d) if re.search(r"(»\s*Si\.|\. si)$", d) else d
    d = re.sub(r"\s+([,;:.!?])", r"\1", d)
    return " ".join(d.split())


if __name__ == "__main__":
    rows = []
    for k, i in enumerate(dp.IDS, 1):
        text = gzip.decompress((dp.RAW / f"{i}_djvu.txt.gz").read_bytes()).decode("utf-8", "replace")
        text = re.sub(r"\(ap\.\s+", "(ap. ", text)
        for lang, d, pv, g, sp, cl, grp in dp.pairs(text, f"vol{k}"):
            vol, tag = grp.split("/", 1)
            tag = tag.replace("ap. li", "ap. L")
            if d.startswith(ITALIAN) or d.startswith(GARBLED):
                continue
            rows.append((lang, ocr(tidy(d)), pv, ocr(g), sp, cl, f"{vol}/{tag}"))
    D.mkdir(parents=True, exist_ok=True)
    print(write(D, rows))
