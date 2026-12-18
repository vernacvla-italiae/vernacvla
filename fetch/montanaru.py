"""The Sardinian poems of Montanaru (Antioco Casula, Desulo 1878-1957), Boghes de Barbagia (1904),
Cantigos d'Ennargentu (1922), Sos cantos de sa solitudine (1933), Sa lantia (1950), Sas ultimas
canzones and Cantigos de amargura (posthumous), in the Logudorese-Nuorese of Desulo, each poem
followed by the Italian prose translation of Duilio Caocci, from the PDFs with text of the three
Ilisso volumes (Bibliotheca sarda 24, 25 and 26, Nuoro, 1997-1998, edited by Giovanni Pirodda) that
the Regione Sardegna published on SardegnaCultura.

    python fetch/montanaru.py <data> [--download]

The poems are set in a larger type (about 9.3 points), the translations in a smaller one (8.4) and
the notes smaller still (7.9), so the lines of each PDF page (two book pages side by side) are told
apart by the height of their words; superscript note calls are dropped. A run of poem lines and the
run of translation lines that follows it are split into poems at the titles in capitals; when both
runs hold the same number of poems, each poem is aligned with its translation, otherwise the two
runs are aligned as a whole, by clauses with the length-based aligner of _align.py, merged into
chunks that end a sentence on both sides. The translation is in prose and close to the verse, but
free within the sentence: clean=0, group = montanaru-<volume>-<page>.
"""
import gzip, json, os, re, subprocess, sys, tempfile, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write
from _align import align_chunks

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "sardo", "montanaru")
RAW = os.path.join(D, "raw", "montanaru.jsonl.gz")
# (volume, Wayback timestamp, file, PDF pages of the poems)
VOLUMES = [("boghes", "20121114055057", "7_4_20060330171546.pdf", (21, 172)),
           ("solitudine", "20071203221301", "7_39_20060403154414.pdf", (20, 161)),
           ("ultimas", "20101123005026", "7_39_20060403172303.pdf", (18, 157))]
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
LINE = re.compile(r'<line xMin="([\d.]+)" yMin="([\d.]+)" xMax="[\d.]+" yMax="[\d.]+">(.*?)</line>', re.S)
WORDB = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)">([^<]*)</word>')


def unescape(s):
    return s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')


if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, gzip.open(RAW, "wt", encoding="utf-8") as out:
        for vol, ts, name, pages in VOLUMES:
            pdf, html = os.path.join(tmp, "m.pdf"), os.path.join(tmp, "m.html")
            req = urllib.request.Request(f"https://web.archive.org/web/{ts}id_/http://www.sardegnacultura.it/"
                                         f"documenti/{name}", headers={"User-Agent": UA})
            open(pdf, "wb").write(urllib.request.urlopen(req, timeout=300).read())
            subprocess.run(["pdftotext", "-f", str(pages[0]), "-l", str(pages[1]), "-bbox-layout", pdf, html],
                           check=True)
            t = open(html, encoding="utf-8").read()
            for p, page in enumerate(re.findall(r"<page [^>]*>(.*?)</page>", t, re.S), pages[0]):
                for x, y, body in LINE.findall(page):
                    words = [(round(float(b) - float(a), 1), unescape(w)) for _, a, b, w in WORDB.findall(body)]
                    out.write(json.dumps({"v": vol, "p": p, "x": round(float(x)), "y": round(float(y)),
                                          "w": words}, ensure_ascii=False) + "\n")
            time.sleep(5)


def lines():
    """(page, kind, text) in reading order; kind S (poem), I (translation)."""
    rows = [json.loads(l) for l in gzip.open(RAW, "rt", encoding="utf-8")]
    order = [v[0] for v in VOLUMES]
    rows.sort(key=lambda r: (order.index(r["v"]), r["p"], r["x"] >= 340, r["y"]))
    for r in rows:
        hs = sorted(h for h, _ in r["w"])
        h = hs[len(hs) // 2]
        text = " ".join(w for hw, w in r["w"] if hw >= 0.85 * h)
        if re.fullmatch(r"[\d\s]*", text):
            continue
        if h >= 9.0:
            yield f'{r["v"]}-{r["p"]}', "S", text
        elif 8.2 <= h < 8.8:
            yield f'{r["v"]}-{r["p"]}', "I", text


def is_title(t):
    letters = [c for c in t if c.isalpha()]
    return len(letters) >= 3 and all(c.isupper() for c in letters)


def runs():
    cur, kind, page = [], None, None
    for p, k, t in lines():
        if k != kind and cur:
            yield kind, page, cur
            cur = []
        if not cur:
            page = p
        kind = k
        cur.append(t)
    if cur:
        yield kind, page, cur


def poems(ls):
    """Split a run at the titles; each poem is its text joined (prose and verse alike)."""
    out = []
    for l in ls:
        if is_title(l):
            out.append([])
        elif out:
            out[-1].append(l)
        else:
            out.append([l])
    res = []
    for ps in out:
        text = ""
        for l in ps:
            if text.endswith("-") and l[:1].islower():
                text = text[:-1] + l
            else:
                text += " " + l
        if text.strip():
            res.append(text.strip())
    return res


def rows():
    rs = list(runs())
    for (k1, p1, a), (k2, _, b) in zip(rs, rs[1:]):
        if (k1, k2) != ("S", "I"):
            continue
        pa, pb = poems(a), poems(b)
        pairs = zip(pa, pb) if len(pa) == len(pb) else [(" ".join(pa), " ".join(pb))]
        for xa, xb in pairs:
            for sa, sb in align_chunks(xa, xb):
                sa = re.sub(r"\s+([,;:.!?])", r"\1", sa)       # space left by a dropped note call
                yield "srd", sa, "ita", sb, "", 0, f"montanaru-{p1}"


if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    write(D, rows())
