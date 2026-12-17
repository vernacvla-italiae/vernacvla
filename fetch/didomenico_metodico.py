"""Entries of F. Di Domenico, Vocabolario metodico, filologico, comparato del dialetto napolitano colla lingua
italiana (Napoli, 1905), each Neapolitan word or phrase with the Italian printed beside it.

    python fetch/didomenico_metodico.py <data> [--download]

The book is a nomenclature by subject (the sky, time, the body, the house, the church, trades ...): each page has
the Neapolitan in the left column and the Italian in the right one, an entry a line or more with the next lines
indented. The converter reads the word coordinates of the OCR of the Google scan on the Internet Archive
(djvu.xml), splits each page at the middle, drops the lines that cross it (headings, preface and footnotes),
cuts the Italian column into entries at the lines that start at its margin and gives each Neapolitan line to the
Italian entry that starts at the same height (a line just below the previous one, with no Italian entry there,
continues it). The OCR often loses the article 'O at the start of a Neapolitan line: when the Neapolitan starts
in lower case the Italian article is dropped too ("curaggio", "coraggio"). Alternatives after "ovvero" are cut on both sides.
Di Domenico writes the unstressed vowels with marks (tiempé, fèléppinè) that the OCR reads at random: é ê ë
become e, ô o, î i, and è stays only at the end of a word of 3 letters or fewer; the stress marks of the
Italian (bonàccia, scôglio) are dropped inside the word. An Italian side is kept when its words are known to
the Italian side of the other sources (one unknown word allowed in 4 or more), a Neapolitan side when its
words are well formed and at most one of 3 letters or more (accents ignored) is unknown to the Neapolitan of
the other sources (none in a side of one or two words is required to be known). clean=0, group = page.
--download fetches the djvu.xml into raw/ (gzipped).
"""
import collections, csv, gzip, re, sys, time, pathlib, unicodedata, urllib.request
import xml.etree.ElementTree as ET
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _periodvocab import WORD, italian_lexicon

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "vocabolariometo00domegoog"
ART = re.compile(r"^(?:Il|Lo|La|L'|L’|I|Gli|Le)\s+|^(?:L'|L’)", re.I)


def load(path):
    """Per page, (width, lines), each line a list of words (x0, x1, y0, text)."""
    pages = []
    for obj in ET.parse(gzip.open(path)).getroot().iter("OBJECT"):
        lines = []
        for ln in obj.iter("LINE"):
            ws = []
            for w in ln.iter("WORD"):
                x0, y1, x1, y0 = map(int, w.get("coords").split(",")[:4])
                if (w.text or "").strip():
                    ws.append((x0, x1, y0, w.text.strip()))
            if ws:
                lines.append(ws)
        pages.append((int(obj.get("width")), lines))
    return pages


def join(parts):
    s = ""
    for p in parts:
        s = s[:-1] + p if re.search(r"\w-$", s) else (s + " " + p).strip()
    return s


def page_pairs(width, lines, split=0.5, q=5):
    """(Neapolitan, Italian, lost article) of a page; split = the gutter as a fraction of the width, the margin
    of a column = the 1/q quantile of the starts of its lines (indents scale with the width of the scan)."""
    mid = width * split
    ind = 45 * width / 2742
    cols = ([], [])
    for ws in lines:
        side = {(w[0] + w[1]) / 2 >= mid for w in ws}
        if len(side) == 2:          # a line across the gutter: heading, prose, footnote
            continue
        c = side.pop()
        cols[c].append((min(w[0] for w in ws), min(w[2] for w in ws), " ".join(w[3] for w in ws)))
    left, right = (sorted(c, key=lambda l: l[1]) for c in cols)
    if len(right) < 3 or len(left) < 3:
        return []
    margin = sorted(x for x, _, _ in right)[len(right) // q]
    gaps = sorted(b[1] - a[1] for a, b in zip(right, right[1:]))
    step = gaps[len(gaps) // 3] if gaps else 80
    ents = []                       # [y, italian parts, neapolitan parts]
    prev_y = None
    for x, y, t in right:
        if x <= margin + ind or not ents or y - prev_y > 1.7 * step:
            ents.append([y, [t], [], x > margin + ind])
        else:
            ents[-1][1].append(t)
        prev_y = y
    cur, prev_y = None, None
    for x, y, t in left:
        e = min(ents, key=lambda e: abs(e[0] - y))
        if abs(e[0] - y) <= 0.45 * step and not e[2]:
            cur = e
            e[2].append((x, t))
        elif cur is not None and y - prev_y <= 1.6 * step and not any(prev_y < f[0] <= y for f in ents):
            cur[2].append((x, t))
        else:
            cur = None
        prev_y = y
    lmargin = sorted(x for x, _, _ in left)[len(left) // q]
    out = []
    for y, it, nap, cont in ents:
        if not nap or cont:
            continue
        out.append((join(t for _, t in nap), join(it), nap[0][0] > lmargin + ind))
    return out


def tidy(s):
    s = s.replace("’", "'").replace("‘", "'")
    s = re.sub(r"[*^°•■»«]|\s\d{1,2}\b|(?<=[a-zà-ÿ.,])\d{1,2}\b", " ", s)
    s = re.sub(r"\s+([,.;:])", r"\1", s)
    s = re.sub(r"\s*\bovvero\b.*", "", s)
    s = re.sub(r"(^|\s)'\s+", r"\1", s)
    return " ".join(s.split()).strip(" .,;:-'")


def first(nap, it):
    """The first of the synonyms: "A o B" of single words, and the first comma piece of the Italian (of both
    sides when the Neapolitan has commas too), unless the Neapolitan has 3 words or more and the piece one."""
    nap, it = (re.sub(r"^(\S+) o \S+$", r"\1", x) for x in (nap, it))
    if "," in it:
        piece = it.split(",")[0].strip()
        if "," in nap:
            nap = nap.split(",")[0].strip()
        if not (len(nap.split()) >= 3 and len(piece.split()) == 1):
            it = piece
    return nap, it


def nap_norm(s):
    s = s.translate(str.maketrans("éêëôîûÉÊËÔÎÛ", "eeeoiuEEEOIU"))
    return re.sub(r"\w+", lambda m: m.group(0) if len(m.group(0)) <= 3 and m.group(0).endswith("è")
                  else m.group(0).replace("è", "e"), s)


def it_norm(s):
    def word(m):
        w = m.group(0)
        body = "".join(unicodedata.normalize("NFD", c)[0] for c in w[:-1])
        last = w[-1]
        if last in "ëêôîû":
            last = unicodedata.normalize("NFD", last)[0]
        return body + last
    return re.sub(r"\w+", word, s)


def plain(w):
    return "".join(c for c in unicodedata.normalize("NFD", w.lower()) if unicodedata.category(c) != "Mn")


def nap_lexicon(data, exclude):
    c = collections.Counter()
    for f in pathlib.Path(data).glob("*/*/pairs.tsv"):
        if f.parent.resolve() == pathlib.Path(exclude).resolve():
            continue
        with open(f, encoding="utf-8", errors="replace") as h:
            next(h, None)
            for line in h:
                p = line.split("\t")
                if p[0] == "nap":
                    c.update(plain(w) for w in WORD.findall(p[1]))
    return c


def trigrams(w):
    w = f"<{plain(w)}>"
    return {w[i:i + 3] for i in range(len(w) - 2)}


def good_nap(s, lex, tri):
    if re.search(r"[^a-zA-Zàèìòùáíóú' ,!?()-]", s) or re.search(r"\w[A-Z]", s):
        return False
    ws = WORD.findall(s)
    if not ws or any(not re.search(r"[aeiouàèìòùáíóú]", w, re.I) and len(w) > 1 for w in ws):
        return False
    for w in ws:            # a word unknown to the other sources must end in a vowel and have no rare trigram
        if len(w) >= 3 and lex[plain(w)] < 2 and (not re.search(r"[aeiouàèìòù]$", w, re.I)
                                                   or any(tri[t] < 3 for t in trigrams(w))):
            return False
    long = [plain(w) for w in ws if len(w) >= 3]
    return len(ws) <= 2 or sum(lex[w] < 2 for w in long) <= 1


def good_it(s, lex):
    if re.search(r"[^a-zA-Zàèéìòóù' ,!?()-]", s) or re.search(r"\w[A-Z]", s):
        return False
    ws = [w.lower() for w in WORD.findall(s)]
    if any(len(w) == 1 and w not in "aeio" for w in ws):
        return False
    unk = sum(lex[w] < 3 for w in ws if len(w) >= 2)
    return unk <= (1 if len(ws) >= 4 else 0)


if __name__ == "__main__":
    data = data_dir()
    out = data / "napoletano" / "didomenico-metodico"
    raw = out / "raw" / f"{IA}_djvu.xml.gz"
    if "--download" in sys.argv:
        raw.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(f"https://archive.org/download/{IA}/{IA}_djvu.xml", headers=UA)
        raw.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=300).read()))
        time.sleep(1)
    itlex = italian_lexicon(data, exclude=[out])
    naplex = nap_lexicon(data, out)
    tri = collections.Counter(t for w, n in naplex.items() if n >= 2 for t in trigrams(w))
    rows = []
    for n, (width, lines) in enumerate(load(raw)):
        for nap, it, lost_art in page_pairs(width, lines):
            nap, it = first(nap_norm(tidy(nap)), it_norm(tidy(it)))
            if nap[:1].islower():
                it = ART.sub("", it)
            if nap[:1].isupper() and it[:1].islower() or len(nap) < 3:
                continue
            if good_nap(nap, naplex, tri) and good_it(it, itlex):
                rows.append(("nap", nap, "it", it, "", 0, f"p{n}"))
    write(out, rows)
