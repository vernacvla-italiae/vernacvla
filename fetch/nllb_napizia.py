"""English-Sicilian pairs of the NLLB mined bitext (Meta, 2022) rescored by Project Napizia (HF
Napizia/Good-Sicilian-in-NLLB, ODC-BY): the 50,000 pairs with the best Napizia score, of which only
those with score below MAX_SCORE are kept (the score is the negative log probability of the Sicilian
given the English under a Napizia model, so lower is better; below 1 about one pair in 15 is loose or
wrong, between 1 and 1.75 about one in five, between 1.75 and 2 one in four, between 2 and 2.5 two in
five). A Sicilian sentence mined many times keeps only
the English with the best score. Pairs whose "Sicilian" side is Corsican (hè, sò, cù, nantu, "di i") are dropped, and so
are pairs whose numbers differ and pairs whose English starts with a quote or a lowercase connective
("and", "but") while the Sicilian does not (a fragment of another sentence). A word repeated by the
mining ("Fu fu funnatu", "The the result") is written once, and dropped are the category labels with a
count ("Arti marziali (17)") and the texts of 1 or 2 words whose English starts lowercase or ends in
"into", "of", "the" (pieces of a longer sentence), and the Sicilian sides with an Italian function word
("il", "del", "per", "con", "che", "sono", "questo") and no Sicilian one ("lu", "nun", "cchiù", "dû", "pi").

    python fetch/nllb_napizia.py <data> [--download]
"""
import csv, gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = ("https://huggingface.co/datasets/Napizia/Good-Sicilian-in-NLLB/resolve/main/"
       "Napizia-scored-NLLB.en-scn/Napizia-scored-NLLB-en-scn_50k-w-scores.csv.gz")
D = data_dir() / "siciliano" / "nllb-napizia"
RAW = D / "raw" / "top50k.csv.gz"
MAX_SCORE = 1.0
CORSICAN = re.compile(r"\b(?:hè|hà|sò|cù|nantu|chì|ghjè|ùn|di i)\b", re.I)
ITALIAN = re.compile(r"(?i)(?<![\w'’])(?:il|del|della|dello|degli|delle|dei|per|con|che|sono|questo|questa|questi|gli|nel|"
                     r"nella|nei|alla|dalla|anche|essere)(?![\w'’])")
SICILIAN = re.compile(r"(?i)(?<![\w'’])(?:lu|nun|cchiù|chiù|dû|dî|dâ|ntô|ntâ|ntê|nta|ntra|sunnu|sunu|chistu|chista|chisti|"
                      r"iddu|idda|iddi|pi|li|ccà|accussì|unni|cu|comu|picchì|nenti|ca)(?![\w'’])")
NUM = re.compile(r"\d+")
QUOTE = "\"'“”«»‘’"
CONNECTIVE = re.compile(r"(?:and|but|or|so|then|which|that|because|who|when|where|of|to)\b")
DOUBLED = re.compile(r"(?<![\w'’-])(?!that |had )([^\W\d_]+) \1(?![\w'’-])", re.I)
COUNT = re.compile(r"\(\d+\)\W*$")
OPEN_END = re.compile(r"\b(?:into|of|the)\W*$", re.I)


def fragment(scn, en):
    """The English is a piece of another sentence: it opens with a quote or a lowercase connective."""
    if en[:1] in QUOTE and scn[:1] not in QUOTE:
        return True
    if CONNECTIVE.match(en) and scn[:1].isupper():
        return True
    return len(scn.split()) <= 2 and (en[:1].islower() or bool(OPEN_END.search(en)))

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read())

best = {}
with gzip.open(RAW, "rt", encoding="utf-8") as f:
    for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
        en, scn, score = r["English"].strip(), r["Sicilian"].strip(), float(r["napizia_score"])
        en, scn = DOUBLED.sub(r"\1", en.lstrip("> ")), DOUBLED.sub(r"\1", scn)
        if score >= MAX_SCORE or COUNT.search(scn) or CORSICAN.search(scn) or en.lower() == scn.lower():
            continue
        if ITALIAN.search(scn) and not SICILIAN.search(scn):
            continue
        if sorted(NUM.findall(scn)) != sorted(NUM.findall(en)) or fragment(scn, en):
            continue
        if scn not in best or score < best[scn][0]:
            best[scn] = (score, en)
write(D, [("scn", scn, "en", en, "", 0, "nllb-napizia") for scn, (score, en) in best.items()])
