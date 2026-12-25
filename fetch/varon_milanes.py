"""Varon Milanes de la lengua de Milan (Giovanni Capis, Milano 1606; reprint of 1750), the glossary of
Milanese words and phrases with their Italian meaning, from the transcription on it.wikisource
(Indice:Varon milanes.djvu, proofread level 4, CC BY-SA 3.0).

    python fetch/varon_milanes.py <data> [--download]

The glossary is a two-column table "Parol Milanes || Il loro significato" (pages 17-46 of the djvu).
An entry with a phrase after the headword ("Feta, feta de melon || Pezzo, pezzo di Mellone") gives
the headword and the phrase separately when both sides have the same number of comma parts; the
Milanese of two or more words goes to pairs.tsv, single words to lexicon.tsv (not read by the
pipeline). Italian sides that describe the use of a word instead of translating it ("Voce usata
da...", "Parola che si dice...") are left out. The Spiegazione de' vocaboli that follows repeats the
same words with their etymology and is not used.
--download fetches the wikitext of the pages (two API requests) into raw/pages.json.gz.
"""
import gzip, json, os, re, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "lombardo", "varon-milanes")
RAW = os.path.join(D, "raw", "pages.json.gz")
PAGES = range(17, 47)

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    out = []
    for chunk in (PAGES[:25], PAGES[25:]):
        titles = "|".join(f"Pagina:Varon milanes.djvu/{i}" for i in chunk)
        url = ("https://it.wikisource.org/w/api.php?action=query&prop=revisions&rvprop=content&rvslots=main"
               "&format=json&formatversion=2&titles=" + urllib.parse.quote(titles))
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        out += json.load(urllib.request.urlopen(req, timeout=60))["query"]["pages"]
        time.sleep(1)
    with gzip.open(RAW, "wt", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)

pages = {int(p["title"].rsplit("/", 1)[1]): p["revisions"][0]["slots"]["main"]["content"]
         for p in json.load(gzip.open(RAW, "rt", encoding="utf-8")) if "revisions" in p}
DESC = re.compile(r"(?i)^(?:voce|parola|parole|si dice|dicesi|detto|modo|termine|nome|sorta|specie|"
                  r"così|cosi|come|quando|uno che|una che|colui|colei|quello che|quella che|chi )")


def clean(s):
    s = re.sub(r"<ref[^>]*>.*?</ref>|<ref[^>]*/>|<br\s*/?>", " ", s, flags=re.S)
    s = re.sub(r"\{\{spazi\|\d+\}\}|&nbsp;|\)", " ", s)
    s = re.sub(r"\{\{Pt\|[^|}]*\|([^}]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}|'''|''", "", s)
    s = s.replace("’", "'")
    return re.sub(r"\s+", " ", s).strip(" .;")


phr, lex = [], []
for i in PAGES:
    text = re.sub(r"<noinclude>.*?</noinclude>", "", pages.get(i, ""), flags=re.S)
    for row in re.split(r"\n\|-", text):
        cells = re.match(r"\s*\|valign=top\|(.*?)\|\|(.*)", row, flags=re.S)
        if not cells:
            continue
        mil, ita = clean(cells.group(1)), clean(cells.group(2))
        if not mil or not ita or re.search(r"[\[\]{}|=<>]", mil + ita):
            continue
        mil = re.sub(r",? [òo] ", " ", mil)                   # "Bignon, o Bugnon": variants
        mp, ip = [x.strip() for x in mil.split(",")], [x.strip() for x in ita.split(",")]
        if len(mp) == 1:
            items = [(mil, ita)]
        elif len(mp) == len(ip) == 2 and not re.match(r"(?i)(?:e|ed|o|ò|ma|ovvero|cioè)\b", ip[1]):
            items = [(mp[0], ip[0]), (mp[1], ip[1])]         # headword, phrase || gloss, phrase
        else:
            continue                                         # the parts do not correspond
        for m, t in items:
            m = m[0].upper() + m[1:].lower() if m[:2].isupper() else m   # "AGgresgià"
            if not m or not t or DESC.match(t):
                continue
            t = t[0].upper() + t[1:]
            row = ("lmo", m, "it", t, "", 0, f"varon-{m[0].lower()}")
            w = m.lower().split()
            variants = len(w) == 2 and w[0][:3] == w[1][:3]   # "Tos Toson": two forms of a word
            (phr if len(w) >= 2 and not variants else lex).append(row)

write(D, phr)
os.replace(os.path.join(D, "pairs.tsv"), os.path.join(D, "pairs.tmp"))
write(D, lex)
os.replace(os.path.join(D, "pairs.tsv"), os.path.join(D, "lexicon.tsv"))
os.replace(os.path.join(D, "pairs.tmp"), os.path.join(D, "pairs.tsv"))
print(len(phr), "phrases", len(lex), "words", file=sys.stderr)
