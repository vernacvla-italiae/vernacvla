"""Animal names of Pietro Rolla, Fauna popolare sarda (Cagliari, 1895, public domain), each with the
Italian name Rolla gives ("Marragau de mari mannu — beccapesci maggiore", "Sizzigorru nieddu —
chiocciola vigliamola"), from the transcription on it.wikisource (CC BY-SA; most pages are at the
first proofreading level, i.e. close to the OCR).

    python fetch/rolla_fauna.py <data> [--download]

A name is a line (with its lowercase continuation lines joined) that opens with the Sardinian name
(1 to 5 words), optionally followed by notes in parentheses (the place, the etymon), then "—" or "=" and
the Italian name, up to the first full stop, comma or dash, of at most 5 words. Names marked as
Sassarese, Gallurese (Tempio), Algherese or Tabarchino, which have no code yet, are left out; the rest is
Logudorese and Campidanese (srd). Lines of prose (etymologies, quotations) do not match, and every word of the Italian
name must occur in the Italian side of the Sicilian and Sardinian sources of data/, while the Sardinian name
must not be all Italian (Rolla sometimes writes the Italian name first). Names of one
or two words: the pairs are glossary entries, clean=0; group = rolla:page.
--download fetches the wikitext of pages 4-40 of the Index (one request a second) into raw/pages.
"""
import gzip, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "sardo", "rolla-fauna")
RAW = os.path.join(D, "raw", "pages.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
PAGES = range(4, 41)

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    with gzip.open(RAW, "wt", encoding="utf-8") as out:
        for p in PAGES:
            t = urllib.parse.quote(f"Pagina:Fauna_popolare_sarda.djvu/{p}")
            req = urllib.request.Request(f"https://it.wikisource.org/w/index.php?title={t}&action=raw", headers=UA)
            try:
                text = urllib.request.urlopen(req, timeout=60).read().decode("utf-8")
            except urllib.error.HTTPError:
                text = ""
            out.write(f"=====PAGE {p}=====\n{text}\n")
            time.sleep(1)

NOT_SRD = re.compile(r"\b(Sass|Sassari|Tempio|Temp|Gallur|Gall|Algh|Alghero|Carlofort|Castelsardo|Sorso|"
                     r"Calasetta|Porto ?torres)\b", re.I)
ENTRY = re.compile(r"^([A-ZÀ-Ý][a-zà-ÿ'’]+(?:[ ,][a-zà-ÿ'’]+){0,4})\s*((?:\([^)]*\)\s*)*)(?:—|=|==)\s*(.+)$")
FUNC = {"de", "a", "e", "su", "sa", "sos", "sas", "is", "di", "de'", "'e"}


def lines_of(text):
    text = re.sub(r"<noinclude>.*?</noinclude>", "", text, flags=re.S)
    text = re.sub(r"\{\{Sc\|([^{}]*)\}\}", r"\1", text)
    text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    text = re.sub(r"''+", "", text)
    out = []
    for l in text.split("\n"):
        l = l.strip()
        if not l or re.fullmatch(r"[—\-\s\d]+", l):
            continue
        if out and (l[0].islower() or l[0] in "(«»") and not out[-1].endswith("."):
            out[-1] += " " + l
        elif out and out[-1].endswith("-"):
            out[-1] = out[-1][:-1] + l
        else:
            out.append(l)
    return out


# Italian words: those of the Italian side of the Sicilian and Sardinian sources of data/
ITW = set()
for f in __import__("glob").glob(os.path.join(os.path.dirname(os.path.dirname(D)), "s*", "*", "pairs.tsv")):
    if "rolla-fauna" in f:
        continue
    for line in open(f, encoding="utf-8"):
        c = line.split("\t")
        if len(c) > 3 and c[2] == "it":
            ITW.update(w.lower() for w in re.findall(r"[a-zà-ÿ]+", c[3].lower()))


def italian(s):
    ws = [w.lower() for w in re.findall(r"[A-Za-zÀ-ÿ]+", s) if len(w) > 2]
    return bool(ws) and all(w in ITW for w in ws)


raw = gzip.open(RAW, "rt", encoding="utf-8").read()
rows = []
for chunk in raw.split("=====PAGE ")[1:]:
    head, _, text = chunk.partition("=====\n")
    page = head.strip()
    for l in lines_of(text):
        l = re.sub(r"\s+", " ", l.replace("^", "(").replace("==", "="))
        m = ENTRY.match(l)
        if not m:
            continue
        name, notes, rest = m.group(1).strip(" ,"), m.group(2), m.group(3)
        if NOT_SRD.search(notes) or NOT_SRD.search(rest[:40]):
            continue
        it = re.split(r"[.,;:—=(]| \- ", rest)[0].strip()
        it = re.sub(r"\s+", " ", it)
        if not it or len(it.split()) > 5 or not re.fullmatch(r"[a-zà-ÿA-ZÀ-Ý' ’]+", it):
            continue
        if it.lower().startswith(("lo stesso", "vedi", "dal ", "dicesi", "così", "da ")):
            continue
        if not re.fullmatch(r"[A-Za-zÀ-ÿ'’ ]+", name) or name.split()[-1].lower() in FUNC:
            continue
        if re.search(r"\b(invece|lt|ad|che|cioè|si|è)\b", it):
            continue
        if not italian(it) or italian(name) or "’" in it or len(name.split()) > 4:
            continue
        rows.append(("srd", name, "it", it, "", 0, f"rolla:{page}"))

print(write(D, rows))
