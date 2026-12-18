"""Benvenuto Lobina (Villanova Tulo 1914-1993), Po cantu Biddanoa (1987), a novel in the
Campidanese of the Sarcidano, with the author's own Italian translation printed facing it, aligned
by paragraph and then by sentence (Gale-Church on lengths), from the PDF with text of the Ilisso
edition (Bibliotheca sarda 99, Nuoro, 2004, with the translation as revised by the author) that the
Regione Sardegna published on SardegnaCultura.

    python fetch/lobina_biddanoa.py <data> [--download]

Each PDF page holds two book pages, the Sardinian on the left and the Italian on the right, so the
two halves are read apart and joined into two streams of paragraphs (a paragraph starts with an
indented line). The novel is bilingual: the characters often speak Italian inside the Sardinian
text ("Riposo, riposo. Dammi il vestito di borghese"), so pairs whose two sides share most of their
words are dropped. The translation is literal, "a tratti" free: clean=0, group = lobina-<page>.
"""
import gzip, json, os, re, subprocess, sys, tempfile, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write
from _align import align_text

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "sardo", "lobina-biddanoa")
RAW = os.path.join(D, "raw", "biddanoa.jsonl.gz")
NAME = "7_49_20060420153549.pdf"
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
PAGES = (19, 257)

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    cdx = urllib.request.Request(f"https://web.archive.org/cdx/search/cdx?url=sardegnacultura.it/documenti/"
                                 f"{NAME}&filter=statuscode:200&limit=1&fl=timestamp", headers={"User-Agent": UA})
    ts = urllib.request.urlopen(cdx, timeout=120).read().decode().split()[0]
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "l.pdf")
        req = urllib.request.Request(f"https://web.archive.org/web/{ts}id_/http://www.sardegnacultura.it/"
                                     f"documenti/{NAME}", headers={"User-Agent": UA})
        open(pdf, "wb").write(urllib.request.urlopen(req, timeout=300).read())
        with gzip.open(RAW, "wt", encoding="utf-8") as out:
            for p in range(PAGES[0], PAGES[1] + 1):
                for side, x in (("srd", 0), ("ita", 340)):
                    t = subprocess.run(["pdftotext", "-layout", "-f", str(p), "-l", str(p), "-x", str(x), "-y",
                                        "0", "-W", "341", "-H", "474", pdf, "-"], capture_output=True,
                                       text=True).stdout
                    out.write(json.dumps({"p": p, "side": side, "text": t}, ensure_ascii=False) + "\n")

WORD = re.compile(r"[^\W\d_]+")


def paragraphs(side):
    """[(page, paragraph)] of one side, in order."""
    pars, indent0 = [], None
    for l in gzip.open(RAW, "rt", encoding="utf-8"):
        r = json.loads(l)
        if r["side"] != side:
            continue
        lines = [x.rstrip() for x in r["text"].splitlines()]
        lines = [x for x in lines if x.strip() and x.strip() != "PO CANTU BIDDANOA"
                 and not re.fullmatch(r"\s*\d+\s*", x)]
        if not lines:
            continue
        base = min(len(x) - len(x.lstrip()) for x in lines)
        for x in lines:
            ind = len(x) - len(x.lstrip()) - base
            t = x.strip()
            t = re.sub(r"([^\W\d_][.,;:!?»”’]?)\d{1,2}(?=[\s.,;:!?»”]|$)", r"\1", t)   # note calls
            if ind >= 3 or not pars:
                pars.append([r["p"], t])
            elif pars[-1][1].endswith("-") and t[:1].isalpha():
                pars[-1][1] = pars[-1][1][:-1] + t
            else:
                pars[-1][1] += " " + t
    return pars


def same(a, b):
    wa, wb = set(w.lower() for w in WORD.findall(a)), set(w.lower() for w in WORD.findall(b))
    return len(wa & wb) / max(1, min(len(wa), len(wb))) > 0.7


def rows():
    pa, pb = paragraphs("srd"), paragraphs("ita")
    i, last = 0, PAGES[0]
    for a, b in align_text([t for _, t in pa], [t for _, t in pb]):
        while i < len(pa) and a[:20] not in pa[i][1]:      # the paragraph the chunk comes from
            i += 1
        if i < len(pa):
            last = pa[i][0]
        else:
            i = 0
        p = last
        if same(a, b):
            continue
        yield "srd", a, "ita", b, "", 0, f"lobina-{p}"


if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    write(D, rows())
