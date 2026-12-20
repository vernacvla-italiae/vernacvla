"""Predu Mura (Isili 1906-1966), Sas poesias d'una bida, the poems in the Sardinian of Isili with the Italian version
printed after each of them, from the PDF with text of the edition by Nicola Tanda with Raffaella Lai (Centro di
Studi Filologici Sardi, Scrittori sardi, Cagliari, CUEC, 2004) on filologiasarda.eu.

    python fetch/predumura_poesias.py <data> [--download]

The text is read with pdftotext; running heads and page numbers are removed and the rest is cut into blocks at the
blank lines, up to the critical apparatus. Blocks of three lines or more are told Sardinian or Italian by their
function words, shorter blocks (titles, dedications) go with the block after them, and the runs of one language
make the poems: each Sardinian poem is paired with the Italian one that follows it. The first lines (the title,
unless it is a section heading in capitals or shares no letters with its Italian) and the dedications in brackets
are paired as they are; the other lines of the poem are aligned on their lengths (Gale-Church, _align.py) and
joined into chunks that end a clause on both sides (at most 6 lines a side), kept only if the two sides share
enough letter trigrams. The Italian is a translation close to
the line, sometimes splitting or joining lines: clean=0, group = predumura-<title>.
--download fetches the PDF and keeps its text gzipped in raw/.
"""
import gzip, os, re, subprocess, sys, tempfile, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import gale_church

URL = "http://www.filologiasarda.eu/pubblicazioni/pdf/cfspredumura/02edizione.pdf"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "sardo" / "predumura-poesias"
RAW = D / "raw" / "02edizione.txt.gz"
SIM = 0.2

if "--download" in sys.argv:
    os.makedirs(RAW.parent, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "p.pdf")
        open(pdf, "wb").write(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read())
        txt = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True).stdout
    with gzip.open(RAW, "wt", encoding="utf-8") as f:
        f.write(txt)

SRD = {"su", "sa", "sos", "sas", "chin", "de", "chi", "est", "s'", "in", "e", "pro", "ite", "comente", "ca", "unu",
       "una", "dae", "nde", "issu", "tue", "deo", "mi", "ti", "no", "hat", "fit", "cun", "isse"}
ITA = {"il", "la", "le", "lo", "gli", "di", "del", "della", "che", "è", "per", "con", "non", "un", "una", "e", "in",
       "come", "dei", "nel", "nella", "sono", "io", "tu", "mi", "ti", "ha", "era"}


def lang(lines):
    w = re.findall(r"[a-zàèéìíòóù']+", " ".join(lines).lower().replace("’", "'"))
    s = sum(x in SRD - ITA for x in w) + sum(x.endswith(("os", "as", "u")) for x in w) / 2
    i = sum(x in ITA - SRD for x in w) + sum(x.endswith(("o", "i")) for x in w) / 4
    return "srd" if s > i else "ita"


blocks, cur = [], []
text = gzip.open(RAW, "rt", encoding="utf-8").read()
text = text[:re.search(r"(?m)^\f*APPARATO$", text).start()]  # the critical apparatus follows the poems
for ln in text.replace("\f", "\n").split("\n"):
    st = ln.strip()
    if re.fullmatch(r"\d{1,3}|(\d{1,3}\s+)?PREDU MURA|Sas poesias d.una bida(\s+\d{1,3})?", st):
        continue
    if not st:
        if cur:
            blocks.append(cur)
        cur = []
    else:
        cur.append(st.replace("’", "'"))
if cur:
    blocks.append(cur)

# languages: long blocks by their words, short ones with the next long block
langs = [lang(b) if len(b) >= 3 else None for b in blocks]
nxt = None
for k in range(len(blocks) - 1, -1, -1):
    if langs[k] is None:
        langs[k] = nxt
    nxt = langs[k]

runs = []   # [lang, [blocks]]
for b, l in zip(blocks, langs):
    if l is None:
        continue
    if runs and runs[-1][0] == l:
        runs[-1][1].append(b)
    else:
        runs.append([l, [b]])


def tri(x):
    x = re.sub(r"[^a-zà-ü]", "", x.lower())
    return {x[i:i + 3] for i in range(len(x) - 2)}


def sim(a, b):
    A, B = tri(a), tri(b)
    return len(A & B) / max(1, min(len(A), len(B)))


FINAL = re.compile(r"[.;:!?][»”\"']*$")
rows = []
for k in range(len(runs) - 1):
    (la, ba), (lb, bb) = runs[k], runs[k + 1]
    if la != "srd" or lb != "ita":
        continue
    a = [l for b in ba for l in b]
    b = [l for b in bb for l in b]
    ta, tb = a[0], b[0]  # titles, often repeated as the first line
    grp = f"predumura-{ta}"
    if not ta.isupper() and sim(ta, tb) >= 0.1:  # not a section heading
        rows.append(("srd", ta, "it", tb, "", 0, grp))
    a, b = a[1:], b[1:]
    if a and b and a[0].startswith("(") and b[0].startswith("("):  # dedications
        rows.append(("srd", a[0], "it", b[0], "", 0, grp))
        a, b = a[1:], b[1:]
    if not a or not b or not 0.5 <= len(a) / len(b) <= 2:
        continue
    xa, xb = [], []
    for sa, sb, cost in gale_church(a, b):
        xa += sa
        xb += sb
        if not xa or not xb:
            continue
        if FINAL.search(xa[-1]) and FINAL.search(xb[-1]) or len(xa) >= 6 or len(xb) >= 6:
            ja, jb = " ".join(xa), " ".join(xb)
            if len(xa) <= 6 and len(xb) <= 6 and sim(ja, jb) >= SIM:
                rows.append(("srd", ja, "it", jb, "", 0, grp))
            xa, xb = [], []
write(D, rows)
