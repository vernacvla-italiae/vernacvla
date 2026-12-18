"""Headwords and phrases of the Vocabolario cremasco-italiano of Bonifacio Samarani (Crema, 1852, public domain),
from the hOCR of the Google scan on the Internet Archive.

    python fetch/samarani_cremasco.py <data> [--download]

The book is set in two columns, which the plain OCR text of the Archive mixes line by line; the converter reads
the hOCR instead, cuts every page at the gutter (the vertical line crossed by the fewest words) and rebuilds each
column top to bottom. An entry is "Cremasco = Italian" ("Balòta = pallottola"), and the phrases of an entry are
indented under it in the same form ("Vec balòta = vecchio barbogio", "Andà de balì = rovinare, fallire"); a
headword or phrase runs until the "=" and its Italian until the first ":", ";", "." or dash, of which only the
first rendering (up to the comma) is kept. Cross references ("V. Pasòt"), grammatical and subject labels
("(t. di giuoco)", "agg.", "fig.") are dropped. The scan is poor, so a pair is kept only if every Italian word
of three letters or more is known, i.e. it occurs on the Italian side of the Lombard, Emilian, Venetian or
Piedmontese dictionaries already in data/ (read at run time) or at least twice on the Italian side of this
book, and if every Cremasco word is read at least twice in the book or occurs on the dialect side of the Lombard
folders; pairs with stray marks of the OCR are left out. clean=0, lang lmo_east, group = the page image
("samarani-cremasco-p<n>").
"""
import collections, glob, gzip, html, os, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID, NAME = "vocabolario-cremasco-italiano", "Vocabolario_cremasco_italiano_hocr.html"
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.U)
W_BOX = re.compile(r'class="ocrx_word"[^>]*title="bbox (\d+) (\d+) (\d+) (\d+);[^"]*">([^<]*)<')


def columns(src):
    """Lines of the book, column by column, each with its indent and the image number of its page."""
    out = []
    for pno, page in enumerate(re.split(r'<div class="ocr_page"', src)[1:]):
        lines = [[(int(a), int(b), int(c), int(d), html.unescape(t)) for a, b, c, d, t in W_BOX.findall(l)]
                 for l in re.split(r'class="ocr_line"', page)[1:]]
        words = [w for l in lines for w in l]
        if len(words) < 50:
            continue
        xs, xe = sorted(w[0] for w in words), sorted(w[2] for w in words)
        x0, x1 = xs[len(xs) // 50], xe[-(len(xe) // 50) - 1]
        lo, hi = x0 + (x1 - x0) * 2 // 5, x0 + (x1 - x0) * 3 // 5 + 11
        gut = min(range(lo, hi, 10), key=lambda x: sum(1 for w in words if w[0] < x < w[2]))
        for col in (0, 1):
            rows = []
            for l in lines:
                ws = [w for w in l if ((w[0] + w[2]) / 2 < gut) == (col == 0)]
                if ws:
                    rows.append((min(w[1] for w in ws), min(w[0] for w in ws), " ".join(w[4] for w in ws)))
            rows.sort()
            left = sorted(x for _, x, _ in rows)[len(rows) // 10] if rows else 0
            out += [(x - left, t, pno) for _, x, t in rows]
    return out


LABEL = re.compile(r"\((?:[^()]{0,25})\)|\b(?:sost|agg|avv|fig|met|prov|scherz|t|v|n|s|m|f|pl|dim|accr|pegg)\.\s*", re.I)


def entries(lines):
    """Blocks "Cremasco = Italian ..." rebuilt from the column lines: a block starts at a line whose first
    word is capitalised and which has "=" in it (or on the next line)."""
    blocks, cur = [], None
    for i, (ind, t, pno) in enumerate(lines):
        t = re.sub(r"^[^\wÀ-ÿ]*(?:[a-zà-ù]{1,8}[|\[\]{}/])?[|\[\]{}/'‘’\"“”.,\s-]*", "", t).strip()
        if not t:
            continue
        nxt = lines[i + 1][1] if i + 1 < len(lines) else ""
        if re.match(r"[A-ZÀ-Ü][a-zà-ù'’]", t) and ("=" in t[:60] or re.match(r"\W*=", nxt)):
            if cur:
                blocks.append(cur)
            cur = [pno, t]
        elif cur:
            cur[1] = re.sub(r"(\w)[-¬]$", r"\1", cur[1]) + ("" if cur[1].endswith(("-", "¬")) else " ") + t
    if cur:
        blocks.append(cur)
    return blocks


def main():
    data = data_dir()
    d = data / "lombardo" / "samarani-cremasco"
    raw = d / "raw" / (NAME + ".gz")
    if "--download" in sys.argv:
        raw.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(f"https://archive.org/download/{ID}/{NAME}", headers=UA)
        raw.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=300).read()))
    blocks = entries(columns(gzip.open(raw, "rt", encoding="utf-8").read()))

    known_it, known_lmo = collections.Counter(), set()
    for f in glob.glob(str(data / "*" / "*" / "pairs.tsv")):
        folder = pathlib.Path(f).parent
        if folder == d or "pacimt-kimi" in str(folder):
            continue
        dic = folder.parent.name in ("lombardo", "emiliano", "veneto") or folder.name == "santalbino"
        if not dic and folder.parent.name != "lombardo":
            continue
        for line in open(f, encoding="utf-8"):
            p = line.rstrip("\n").split("\t")
            if len(p) < 4:
                continue
            if dic and p[2] == "it":
                known_it.update(w.lower() for w in WORD.findall(p[3]))
            if folder.parent.name == "lombardo":
                known_lmo.update(w.lower() for w in WORD.findall(p[1]))

    pairs = []
    for pno, b in blocks:
        b = b.replace("==", "=").replace("—", " — ")
        m = re.match(r"([^=]{2,70}?)\s*=\s*(.+)", b)
        if not m:
            continue
        cre, it = m.group(1), m.group(2)
        it = LABEL.sub(" ", it)
        it = re.split(r"[:;]|\.\s|\s—|\s-\s|\s=|\bV\.", it)[0]
        it = it.split(",")[0].strip(" .,'’")
        cre = re.sub(r"\s*\([^)]*\)\s*", " ", cre).strip(" .,'’")
        if "," in cre:
            cre = cre.split(",")[0].strip()                 # "Balòs, balosèt, balosù": first form
        pairs.append((pno, cre, it))

    book_it = collections.Counter(w.lower() for _, _, it in pairs for w in WORD.findall(it))
    book_cre = collections.Counter(w.lower() for _, cre, _ in pairs for w in WORD.findall(cre))
    book_all = collections.Counter(w.lower() for _, b in blocks for w in WORD.findall(b))

    rows = []
    for pno, cre, it in pairs:
        if not cre or not it or re.search(r"[^\w\s'’!?àèéìòóùÀ-Ü-]", cre + " " + it) or re.search(r"\d|_", cre + it):
            continue
        cw, iw = WORD.findall(cre), WORD.findall(it)
        if not (1 <= len(cw) <= 12 and 1 <= len(iw) <= 12) or not re.match(r"[A-ZÀ-Ü]", cre):
            continue
        if any(len(w) >= 3 and known_it[w.lower()] + (book_it[w.lower()] >= 2) == 0 for w in iw):
            continue
        if any(len(w) >= 3 and book_all[w.lower()] < 2 and w.lower() not in known_lmo for w in cw):
            continue
        if re.search(r"[a-zà-ù][A-ZÀ-Ü]", cre + it) or re.search(r"(.)\1\1|\b[b-df-hj-np-tv-z]{4,}", cre + " " + it, re.I):
            continue
        if "-" in cre + it or re.search(r"(?i)\b(?:toscana|lombardia|dicesi|vale|detto di|sorta di|specie di)\b", it):
            continue                                        # a word cut by the OCR, an explanation
        if cre.lower() == it.lower() and len(cw) == 1:
            continue                                        # "Nom = nome" is kept, "Oca = oca" is not
        rows.append(("lmo_east", cre, "it", it, "", 0, f"samarani-cremasco-p{pno}"))
    print(len(blocks), "entries,", len(pairs), "candidate pairs", file=sys.stderr)
    write(d, rows)


if __name__ == "__main__":
    main()
