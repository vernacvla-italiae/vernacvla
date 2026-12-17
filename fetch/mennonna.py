"""A. R. Mennonna, Un dialetto della Lucania. Studi su Muro Lucano, vol. 1, Grammatica e antologia (1977): the
dialogues of the grammar ("sciuri grammaticali", the letters of the alphabet talking to each other) and the
anthology (stories, fables, songs) are printed with the Italian translation on facing columns or pages. From
the hOCR of the scan on the Internet Archive, where every leaf is a two-page spread.

    python fetch/mennonna.py <data> [--download]

--download streams the hOCR (18 MB, not kept) and stores the text blocks of every leaf with their position
in raw/areas.json.gz. On each leaf the blocks are grouped in columns by their left edge and each column is
labelled dialect or Italian by counting function words of the two (il, che, non, della... against ri, ru,
nun, cchiù, ca... and the elided forms in an apostrophe); leaves with both, of comparable length, have the
paragraphs of the dialect columns aligned with those of the Italian columns (Gale-Church, paragraphs then
sentences, fetch/_align.py). A pair is kept when at least a quarter of the 3-letter word prefixes of the
shorter side recur on the other side (dialect and Italian share most stems; misaligned pairs do not), the
lengths in characters are within 0.7-1.4, neither side ends in a hyphen (cut at a column end), the Italian
ends in a sentence mark and neither side has 3 or more stray OCR tokens (1’, r°, #). Where the book gives a second, phonetic transcription of the dialect it is
used only if there is no ordinary one, and blocks whose lines alternate the two
spellings are dropped. The OCR keeps some noise; clean=0, group = leaf.
"""
import gzip, json, re, sys, urllib.parse, urllib.request, pathlib
from xml.etree import ElementTree as ET
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import align_text

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "a.-r.-mennonna-un-dialetto-della-lucania-vol.-1-studi-su-muro-lucano-grammatica-e-antologia-1977"
HOCR = "A.R. Mennonna, Un dialetto della Lucania, vol. 1 - (Studi su Muro Lucano ) - Grammatica e antologia, 1977_hocr.html"
NS = "{http://www.w3.org/1999/xhtml}"
IT = set("il che non di del della delle dei degli gli per più sono questo questa quello quella anche perché "
         "nel nella alla al come uno ho ha abbiamo era molto".split())
DI = set("ri ru nun cchiù ca accussì pecché pecchè quanno nu na mo' gi g'è sìte simo pure sempe quiggio quìggio "
         "quéggia ricìno".split())


def bbox(el):
    return tuple(map(int, re.search(r"bbox (\d+) (\d+) (\d+) (\d+)", el.get("title", "")).groups()))


def download(raw):
    url = f"https://archive.org/download/{IA}/" + urllib.parse.quote(HOCR)
    leaves = []
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as f:
        for _, el in ET.iterparse(f):
            if el.tag != NS + "div" or el.get("class") != "ocr_page":
                continue
            areas = []
            for ca in el.iter(NS + "div"):
                if ca.get("class") == "ocr_carea":
                    pars = [[" ".join(w.text or "" for w in ln.iter(NS + "span") if w.get("class") == "ocrx_word")
                             for ln in p.iter(NS + "span") if ln.get("class") == "ocr_line"] for p in ca.iter(NS + "p")]
                    areas.append(dict(box=bbox(ca), pars=pars))
            leaves.append(dict(W=bbox(el)[2], areas=areas))
            el.clear()
    raw.mkdir(parents=True, exist_ok=True)
    (raw / "areas.json.gz").write_bytes(gzip.compress(json.dumps(leaves, ensure_ascii=False).encode("utf-8")))


def clean(lines):
    s = re.sub(r"(\w)- (\w)", r"\1\2", " ".join(lines))
    return re.sub(r"^[^\w«\"'‘—–-]+", "", " ".join(s.split()))


def label(text):
    w = re.findall(r"[\w'’]+", text.lower())
    if len(w) < 15:
        return None
    it = sum(x in IT for x in w)
    di = sum(x in DI or (x.endswith(("’", "'")) and len(x) > 2) for x in w)
    if it >= 2 * di + 2:
        return "I"
    if di >= 2 * it + 2:
        return "P" if sum(x.endswith(("’", "'")) for x in w) / len(w) > 0.15 else "D"
    return None


END = tuple(".!?»:;…")


def noise(t):
    """Stray OCR tokens (1’, r°, 1°, I, #, €) between words: left by the interleaved phonetic lines."""
    return len(re.findall(r"(?<=\s)(?:\d+[’'°]?|\w°|[A-HJ-Z]|I(?=\s+[a-zà-ú])|[^\w\s«»\"'’‘“”(),.;:!?…—–-]+)(?=\s)", t))


def prefixes(t):
    return {w[:3] for w in re.findall(r"\w+", t.lower()) if len(w) >= 3}


def interleaved(area):
    """A block whose lines alternate the ordinary and the phonetic spelling (or a table of forms)."""
    def ap(s):
        w = re.findall(r"[\w'’]+", s)
        return sum(x.endswith(("’", "'")) for x in w) / len(w) if w else 0
    r = [ap(l) for p in area["pars"] for l in p if len(l) > 15]
    if len(r) < 6:
        return False
    return sum((x > 0.25 and y < 0.12) or (y > 0.25 and x < 0.12) for x, y in zip(r, r[1:])) / (len(r) - 1) > 0.5


def pairs(leaves):
    for n, leaf in enumerate(leaves):
        cols = {}
        for a in leaf["areas"]:
            if interleaved(a):
                continue
            cols.setdefault(round(a["box"][0] / 250), []).append(a)
        labs = {}
        for k, arr in cols.items():
            arr.sort(key=lambda a: a["box"][1])
            labs[k] = label(" ".join(clean(p) for a in arr for p in a["pars"]))
        dial = "D" if "D" in labs.values() else "P"
        if dial not in labs.values() or "I" not in labs.values():
            continue
        side = {x: [clean(p) for k in sorted(cols) if labs[k] == x for a in cols[k] for p in a["pars"]] for x in (dial, "I")}
        d, i = ([p for p in side[x] if len(p) > 3] for x in (dial, "I"))
        if not 0.5 < sum(map(len, d)) / sum(map(len, i)) < 2:
            continue
        for a, b in align_text(d, i):
            pa, pb = prefixes(a), prefixes(b)
            if len(pa) >= 2 and len(pb) >= 2 and len(pa & pb) / min(len(pa), len(pb)) >= 0.25 \
                    and 0.7 <= len(a) / len(b) <= 1.4 and not a.endswith("-") and not b.endswith("-") \
                    and b.rstrip("”\"’')").endswith(END) and noise(a) < 3 and noise(b) < 3:
                yield n, a, b


if __name__ == "__main__":
    data = data_dir()
    out = data / "lucano" / "mennonna"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    leaves = json.loads(gzip.decompress((raw / "areas.json.gz").read_bytes()))
    write(out, [("luc", a, "it", b, "", 0, f"leaf{n}") for n, a, b in pairs(leaves)])
