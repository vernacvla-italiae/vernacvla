"""Two bilingual booklets of the Comunità Montana del Pinerolese in Italian and in the Occitan of the
Chisone and Germanasca valleys (local spelling of the Escolo dóu Po kind, "lâ lënga dë minouranso"),
from the "testi" section of the portal of the historical linguistic minorities of the Regione
Piemonte: "Nomi, storie e leggende delle Valli Chisone e Germanasca" (2013; the origin of the
place names and the legends of each comune, each paragraph in Italian and then in Occitan) and
"Parloummo ousitan ëntër noû... / Parliamo occitano tra di noi" (2008; a brochure on the Occitan
language and the law 482/99, each section in both languages).

    python fetch/pinerolese_occitano.py <data> [--download]

--download fetches the two PDFs (one request per 1.1 s), keeps only their text (pdftotext, reading
order) in raw/<name>.txt.gz and deletes the PDFs. Each line of the text is labelled Italian or
Occitan by its function words and by the letters ë, â, ê, ô of the Occitan spelling; unlabelled
lines and single lines labelled against both neighbours take the label around them, and page
furniture (page numbers, the InDesign slug, short headings) is dropped. Consecutive runs of the two
languages are paired when their word stems overlap (the brochure does not always put the Italian
first), then aligned by sentence (Gale and Church); a pair is kept if its sides share a fifth of their
stems and differ in length by at most a factor 1.6, or share an eighth and differ by at most 1.25 (the
local spelling hides many cognates). The fact boxes of the comuni (inhabitants, distance from Turin)
glued to a side are stripped, and pairs are dropped when the two sides end a different number of
sentences (one side carries a sentence more), when a side does not start and end a sentence (cut by
the column layout), or when they contain a bullet, a "Superficie" box or a "(o <Name>)"
heading (text from the next entry). clean=0, group = booklet.
"""
import gzip, os, re, subprocess, sys, tempfile, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import align_text
from chambradoc import overlap

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://minoranzelinguistiche.regione.piemonte.it/sites/default/files/media/file/"
BOOKS = {"nomi-storie-leggende": "libretto_toponimi%202013.pdf", "parloummo-ousitan": "parloummo_ousitan.pdf"}
OUT = data_dir() / "comuni" / "pinerolese-occitano"

IT = set("il della delle dello degli dei che di del sono è gli nel nella per una questo questa come anche con alla "
         "al da dal dalla più era erano fu loro suo sua non si in le lo i un uno quando dove ancora essere stato "
         "stata perché ha hanno".split())
OC = set("lâ dâ dë quë ël eun lh lou lî â ê ëd ën abou aboù oou ooub ou soun l’ê l'ê lh’ èrë èe ëmbè pâ moc parélh "
         "ëncaro dount qu’ noû nouz la’ quëtto quëtta".split())
FACTBOX = re.compile(r"Abitanti al censimento \d+\s*/?\s*Abita\w*\s*:\s*\d+\s+Distanza da Torino Distans\S* da Turin:\s*km \d+\s*")
SIGNED = re.compile(r"(?:Responsabile Area Ambiente e Cultura|Assessore alla Cultura) della Comunità Montana del Pinerolese\s*")
JUNK = re.compile(r"•|Superficie|Supërficche|Cadraturë|\((?:o|ou) [A-Z]")   # brochure lists, fact boxes, headings
STOP = re.compile(r"(?<!\s[A-Z])[.!?…](?=[»”\"]?\s+[«“\"(]?[A-ZÀ-ÚÈÉ]|[»”\"]?\s*$)")   # end of a sentence


def tidy(t):
    """Strip the signatures and the comune fact box (with the heading left behind it) from one side."""
    t = SIGNED.sub("", t)
    u = FACTBOX.sub("", t)
    if u == t:
        return t
    m = re.search(r"(?:^|\s)([A-Z]\S*\s+[a-zà-ù])", u)     # the heading before the first real sentence
    return u[m.start(1):] if m else u


def whole(t):
    """A side that starts and ends a sentence (not cut by the column layout or by an abbreviation)."""
    return bool(re.match(r"[«“\"‘(]?[A-ZÀ-ÚÈÉË\d]", t) and re.search(r"[.!?…][»”\"’)]?$", t)
                and not re.search(r"\b(?:sec|siec|S)\.$", t))


FURNITURE = re.compile(r"^(\d+|Brochure\.indd.*|\d\d-\d\d-\d{4}.*|Pag\.|INDICE)$")


def download():
    (OUT / "raw").mkdir(parents=True, exist_ok=True)
    for name, f in BOOKS.items():
        time.sleep(1.1)
        data = urllib.request.urlopen(urllib.request.Request(BASE + f, headers=UA), timeout=120).read()
        with tempfile.TemporaryDirectory() as tmp:
            pdf = os.path.join(tmp, "in.pdf")
            open(pdf, "wb").write(data)
            text = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, check=True).stdout
        (OUT / "raw" / f"{name}.txt.gz").write_bytes(gzip.compress(text))


def label(line):
    w = re.findall(r"[^\W\d_]+’?", line.lower())
    ci = sum(x in IT for x in w)
    co = sum(x in OC for x in w) + 2 * len(re.findall(r"[ëâôê]", line.lower()))
    if ci > co and ci >= 1:
        return "it"
    if co > ci and co >= 2:
        return "oc"
    return None


def runs(text):
    lines = [" ".join(l.split()) for l in text.split("\n")]
    lines = [l for l in lines if l and not FURNITURE.match(l) and not re.search(r"\.{5,}", l)]
    lines = [l for l in lines if not (len(l) < 45 and (l.startswith("•") or l.isupper()))]   # headings
    labs = [label(l) for l in lines]
    for i in range(1, len(labs) - 1):                    # a line against both neighbours
        if labs[i] and labs[i - 1] == labs[i + 1] and labs[i - 1] and labs[i] != labs[i - 1]:
            labs[i] = labs[i - 1]
    for i, x in enumerate(labs):                         # unlabelled: the label before, if the next agrees
        if x is None:
            prev = next((labs[j] for j in range(i - 1, -1, -1) if labs[j]), None)
            nxt = next((labs[j] for j in range(i + 1, len(labs)) if labs[j]), None)
            labs[i] = prev if prev == nxt else None
    out = []
    for l, x in zip(lines, labs):
        if x is None:
            continue
        if out and out[-1][0] == x:
            out[-1][1].append(l)
        else:
            out.append((x, [l]))
    return [(x, re.sub(r"(\w)-\s+(\w)", r"\1\2", " ".join(ls))) for x, ls in out]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    rows = []
    for name in BOOKS:
        rs = runs(gzip.decompress((OUT / "raw" / f"{name}.txt.gz").read_bytes()).decode("utf-8"))
        i = 0
        while i < len(rs) - 1:
            (la, a), (lb, b) = rs[i], rs[i + 1]
            if la != lb and overlap(a, b) >= 0.15:
                it, oc = (a, b) if la == "it" else (b, a)
                for t, ref in align_text([oc], [it]):
                    t, ref = tidy(t), tidy(ref)
                    if JUNK.search(t + " " + ref) or not whole(t) or not whole(ref) or len(STOP.findall(t)) != len(STOP.findall(ref)):
                        continue
                    ov, r = overlap(t, ref), len(ref) / len(t)
                    if (ov >= 0.2 and 0.6 <= r <= 1.6) or (ov >= 0.12 and 0.8 <= r <= 1.25):
                        rows.append(("oci_alp", t, "it", ref, "", 0, name))
                i += 2
            else:
                i += 1
    write(OUT, rows)
