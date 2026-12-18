"""Carlo Porta's Milanese version of Dante's Inferno (cantos I, II, III, V and VII, in octaves), from the
proofread transcription on it.wikisource of C. Porta, Poesie milanesi, where every page of Porta faces the
page of Dante it renders (Dante on the even pages 76-110 of the djvu, Porta on the odd ones 77-111).

    python fetch/porta_inferno.py <data> [--download]

Porta turns two tercets of Dante into one octave. A facing pair of pages is used only when the Dante page
starts at a tercet boundary of its canto and holds exactly twice as many tercets as Porta's page holds
octaves; then octave k is paired with tercets 2k-1 and 2k of the page. The other pages, where Porta
drifts by a tercet or Dante's tercets run across the page break (and canto III, a fragment), are left out.
Lines are joined with spaces; Porta's footnotes and the rows of dots standing for lines he left out
are dropped. clean=0, group = porta-inf<canto>-p<page>.
"""
import gzip, json, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "lombardo" / "porta-inferno"
RAW = D / "raw" / "pages.json.gz"
BOOK = "Pagina:Porta - Poesie milanesi.djvu/"
CANTOS = {1: range(76, 88, 2), 2: range(90, 96, 2), 3: range(96, 98, 2), 5: range(98, 104, 2), 7: range(104, 112, 2)}


def download():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    pages = {}
    for n in range(76, 112):
        q = dict(action="query", prop="revisions", rvprop="content", rvslots="main", titles=BOOK + str(n),
                 format="json", formatversion=2)
        url = "https://it.wikisource.org/w/api.php?" + urllib.parse.urlencode(q)
        p = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120))["query"]["pages"][0]
        pages[n] = p["revisions"][0]["slots"]["main"]["content"] if "revisions" in p else ""
        time.sleep(1)
    with gzip.open(RAW, "wt", encoding="utf-8") as f:
        json.dump(pages, f, ensure_ascii=False)


def lines(w):
    w = re.sub(r"<noinclude>.*?</noinclude>", "", w, flags=re.S)
    w = re.sub(r"<ref[^>]*>.*?</ref>|</?includeonly>|<section[^>]*/>", "", w, flags=re.S)
    out = []
    for p in re.findall(r"<poem[^>]*>(.*?)</poem>", w, re.S):
        for l in p.split("\n"):
            dotted = "{{Loop" in l                     # a row of dots for lines Porta left out
            l = re.sub(r"'{2,}", "", l)
            while re.search(r"\{\{[^{}]*\}\}", l):              # templates nest ({{Loop|7|.{{Spazi|4}}}})
                l = re.sub(r"\{\{[^{}]*\}\}", "", l)
            l = l.strip().lstrip(":").strip().replace("Fanima", "l’anima")   # OCR, Inf. V 7
            if l or dotted:
                out.append(l)
    return out


if "--download" in sys.argv:
    download()
pages = {int(k): v for k, v in json.load(gzip.open(RAW, "rt", encoding="utf-8")).items()}
rows = []
for canto, rng in CANTOS.items():
    before = 0                                         # Dante lines of the canto on earlier pages
    for n in rng:
        dante, porta = lines(pages[n]), lines(pages[n + 1])
        octs = len(porta) // 8
        if before % 3 == 0 and len(porta) == 8 * octs and len(dante) == 6 * octs > 0:
            for k in range(octs):
                rows.append(("lmo", " ".join(l for l in porta[8 * k:8 * k + 8] if l), "it", " ".join(dante[6 * k:6 * k + 6]),
                             "", 0, f"porta-inf{canto}-p{n + 1}"))
        before += len(dante)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", D / "pairs.tsv")
