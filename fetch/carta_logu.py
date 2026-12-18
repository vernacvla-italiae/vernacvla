"""Carta de Logu of Eleonora d'Arborea (14th century, Sardinian of Arborea) in the edition of Giovanni Maria Mameli de'
Mannelli, Le costituzioni di Eleonora giudicessa d'Arborea intitolate Carta de Logu, colla traduzione letterale dalla
sarda nell'italiana favella (Roma, 1805): each page of Sardinian is followed by a page with the literal Italian
translation of the same text, chapter by chapter ("Ordinamus, chi ssi alcuna persona trattarit ..." / "Ordiniamo,
che, se alcuna persona trattasse ..."), from the OCR with character coordinates of the Internet Archive scan of the
facsimile reprint (Editrice Archivio Fotografico Sardo, 2003).

    python fetch/carta_logu.py [<data>] [--download]

The body text of a page is in long justified lines at the top, the editor's notes below it in two narrow columns
in a smaller type: a page is read from the top until the first line that is a note (a narrow line that is not
centred, a wide line with the gutter of the two columns inside it, or a line in the small type). The running head is
dropped, a chapter heading ("CAP. IV.") starts a new paragraph and its rubric is a paragraph of its own. Each
Sardinian page is paired with the Italian page after it (the translation follows the original page by page) and
the two texts are aligned by clauses with the length-based aligner, merged into chunks that end a sentence on both
sides. Pages where the OCR has merged the whole text into a few scrambled lines are lost. OCR junk before the first
word, note calls and chapter headings read into the text are cut, drop capitals read as lost are put back
("olemus" -> "Volemus"), and a chunk is dropped when the lengths of its sides differ by more than 25%, when its first
or last 5 words share no trigram with the other side (a clause more on one side) or when it is over 150 words. The
language is 14th century Sardinian in Mameli's spelling and the other OCR errors stay: clean=0;
group = carta-de-logu-p<page>.
--download keeps only the lines with their boxes (raw/lines.json.gz).
"""
import gzip, html, json, re, sys, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _align import align_chunks  # noqa: E402
from _tsvout import write  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "carta-de-logu-eleonora-d-arborea-editrice-archivio-fotografico-sardo-2003-ocr"
NAME = "Carta De Logu, Eleonora D'Arborea - Editrice Archivio Fotografico Sardo, 2003 [OCR]_chocr.html.gz"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "sardo" / "carta-de-logu"
RAW = OUT / "raw" / "lines.json.gz"


def download():
    """Pages as lists of lines [x0, y0, x1, y1, x_size, [[centre, width] of the gaps of 45 px or more], text]."""
    RAW.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://archive.org/download/{ID}/" + urllib.parse.quote(NAME)
    s = gzip.decompress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600).read()).decode()
    pages = []
    for pg in re.split(r'<div class="ocr_page"', s)[1:]:
        L = []
        for ln in re.split(r'<span class="ocr_line"', pg)[1:]:
            m = re.match(r'[^>]*title="bbox (\d+) (\d+) (\d+) (\d+)[^"]*?x_size ([\d.]+)', ln)
            if not m:
                continue
            ws = []
            for w in re.split(r'<span class="ocrx_word"', ln)[1:]:
                b = re.match(r'[^>]*title="bbox (\d+) \d+ (\d+)', w)
                t = "".join(html.unescape(c) for c in re.findall(r'class="ocrx_cinfo"[^>]*>([^<]*)<', w)).strip()
                if b and t:
                    ws.append((int(b[1]), int(b[2]), t))
            if ws:
                k0 = 1 if len(ws[0][2]) <= 3 else 0  # the space after a drop capital does not count
                gaps = [[(ws[k + 1][0] + ws[k][1]) // 2, ws[k + 1][0] - ws[k][1]] for k in range(k0, len(ws) - 1)]
                L.append([*map(int, m.groups()[:4]), round(float(m[5])), [g for g in gaps if g[1] >= 45],
                          " ".join(w[2] for w in ws)])
        pages.append(L)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False, separators=(",", ":")).encode()))


HEAD = re.compile(r"^\W{0,3}(CAP|GAP|CA ?P|CAI)\w*[\s.,:]")


def body(L):
    """Paragraphs of the body text of one page (list of lists of lines)."""
    wide = [l for l in L if l[2] - l[0] > 1500 and all(g < 60 for c, g in l[5])]
    if len(wide) < 4:
        return []
    left = sorted(l[0] for l in wide)[len(wide) // 5]
    right = sorted(l[2] for l in wide)[-len(wide) // 5 - 1]
    W, mid = right - left, (left + right) / 2
    size = sorted(l[4] for l in wide)[len(wide) // 2]
    def gutter(gaps):  # the gap between the two columns of the notes, or the space between two words of a heading
        return any(abs(c - mid) < 0.07 * W and g >= 55 for c, g in gaps) or any(g >= 100 for c, g in gaps)

    def bodylike(nxt):
        for x0, y0, x1, y1, sz, gap, t in nxt:
            if x1 - x0 < 0.15 * W:
                continue
            return (x1 - x0 >= 0.6 * W and not gutter(gap) and sz >= 0.8 * size) or abs((x0 + x1) / 2 - mid) < 0.12 * W
        return False

    pars, cur, started = [], [], False
    for k, (x0, y0, x1, y1, sz, gap, t) in enumerate(L):
        w = x1 - x0
        if k == 0 and w < 0.8 * W:
            continue  # running head
        if w < 0.15 * W and x0 > left + 0.8 * W:
            if cur:
                cur.append(t)  # the end of a word broken at the last line ("mi-")
            continue
        centred = abs((x0 + x1) / 2 - mid) < 0.12 * W and x0 > left + 0.1 * W
        if sz < 0.5 * size:
            continue  # marks of the scan
        if not started and (gutter(gap) or sz > 1.3 * size or sz < 0.8 * size):
            continue  # running head, page number, marks of the scan
        if w >= 0.6 * W:
            if gutter(gap) or sz < 0.8 * size:
                break  # notes, two columns read as one line, or the small type
            cur.append(t)
            started = True
        elif centred and sz >= 0.8 * size:
            if cur:
                pars.append(cur)
            cur = []
            if not HEAD.match(t) and not re.fullmatch(r"[\W\dIVXLC]*", t):
                pars.append([t])  # rubric of a chapter
        elif started and w > 0.15 * W and not centred and not (sz >= 0.9 * size or bodylike(L[k + 1:k + 3])):
            break  # first line of the notes in two columns (the last line of a paragraph is followed by text)
        elif not started:
            continue  # noise above the text
        else:
            cur.append(t)  # last short line of a paragraph
    if cur:
        pars.append(cur)
    return [join(p) for p in pars]


def join(lines):
    s = " ".join(lines)
    s = re.sub(r"(\w)[-¬]\s+(\w)", r"\1\2", s)
    s = re.sub(r"\s+\d{1,3}(?=[\s.,:;])", "", s)  # note calls ("Armentario 7 nostro")
    s = re.sub(r"[*‘'\"]{1,3}(?=\s*[,.:;])", "", s)
    return re.sub(r"\s+([,.;:])", r"\1", re.sub(r"\s+", " ", s)).strip()


def lang(text):
    w = re.findall(r"[a-zàèéìòù]+", text.lower())
    srd = sum(x in ("su", "sa", "sos", "sas", "dessu", "dessa", "dessos", "dessas", "chi", "assu", "assa", "over",
                    "siat", "issu", "cussu", "nostru", "alcunu") for x in w)
    it = sum(x in ("il", "la", "lo", "gli", "del", "della", "che", "al", "alla", "ovvero", "sia", "nostro",
                   "alcuno", "detto", "di") for x in w)
    return "srd" if srd > it else "it" if it > srd else ""


def tri(s):
    s = re.sub(r"\s+", " ", re.sub(r"[^a-zàèéìòù ]", "", s.lower()))
    return {s[i:i + 3] for i in range(len(s) - 2)}


def dice(x, y):
    """Letter trigrams shared by the two sides: the literal translation keeps most cognates (homini / uomo), and
    a chunk paired with the wrong one shares few of them."""
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b) or 1)


CAP = re.compile(r"\s*\b(?:CAP\w*|GAP|G?CA ?[PRB]\w*|C\. ?A ?P)\b[\s.,:;\-\w]{0,14}$|^[CXLVI]{2,}[.,]?\s+(?=[A-Z])")
TAIL = re.compile(r"[\s,;]+(?:\S{0,3}\s?A ?P\b\.*[\s.,]*[CXLVIG]*\.?|[A-Z][A-Z@o]?\.?)\s*$")  # "C AP. XIX.", ", C"
DROPCAP = [(r"olemus", "V"), (r"ogliamo", "V"), (r"onstitu\w*", "C"), (r"onsider\w*", "C"), (r"onciossia\w*", "C"),
           (r"rdin\w*", "O"), (r"tem", "I"), (r"noltre", "I"), (r"tendat\w*", "In"), (r"upra", "S"), (r"erchè", "P")]


def junky(tok):
    return len(tok) <= 5 or not re.search(r"[a-zà-ù]", tok) or re.search(r"[^\w’',.;:]", tok)


def head(t):
    """Drop the OCR junk before the first word ("RESTA |", "B.FIL", "LUZS)") and put back a drop capital read as
    lost ("olemus" -> "Volemus", "noltre" -> "Inoltre")."""
    t = re.sub(r"^(.{0,12}?)\bsem(?= ordinamus)", r"\1tem", t)
    t = re.sub(r"^oltre(?= ordin)", "noltre", t)
    t = re.sub(r"(?<=[.,;:] )(?:[A-Z]{1,3} )?(olemus|ogliamo|onstitu\w+|noltre)\b",
               lambda m: ("C" if m[1][:3] == "ons" else "I" if m[1][0] == "n" else "V") + m[1], t)  # in the text
    ws = t.split()
    for k, w in enumerate(ws[:4]):
        for frag, cap in DROPCAP:
            m = re.search(frag + r"[,;.:]?$", w)
            if not m:
                continue
            pre = w[:m.start()]
            if pre[-len(cap):].lower() == cap.lower():
                return t  # the word is whole ("Item", "Inoltre")
            if all(junky(x) for x in ws[:k]) and (not pre or re.search(r"[^a-zà-ù]", pre)):
                return " ".join([cap + w[m.start():]] + ws[k + 1:])
            return t
    k = 0
    while k < len(ws) - 1 and not ws[k].startswith("ORDINAMENT") and (
            not re.search(r"[a-zà-ù]", ws[k]) or re.search(r"[\d|=%()»<>+*]", ws[k])):
        k += 1
    return " ".join(ws[k:])


def tidy(t):
    """Junk and drop capitals at the start, chapter numbers and headings read into the text at either end, note
    calls and digits read inside the words."""
    t = CAP.sub("", head(t.strip()))
    t = re.sub(r"(?<=[^\W\d])0(?=[^\W\d])|\b0(?=[a-z])", "o", t)  # "0ver", "v0lemus"
    t = re.sub(r"[!?*+=»>°#%]+[\d°'\"’”*!?]*|(?<=\w)[:,]?\d{1,3}(?=[\s,.;:]|$)", "", t)  # "!7", "*!", "?°", "saltu*5"
    t = re.sub(r"\s+[*'‘“\"]*\d{1,4}[’”'\"%]?(?=[\s,.;:]|$)", "", t)  # note calls ("berlina '8", "7”")
    t = re.sub(r"\s+['‘’\"]+(?=\s)", "", t)
    t = TAIL.sub("", t)
    return re.sub(r"\s+", " ", re.sub(r"\s+([,.:;])", r"\1", t)).strip(" |")


def edges(x, y, n=5):
    """The first and the last n words of the two sides share 2 trigrams within words (no clause more on one side)."""
    a, b = x.split(), y.split()
    def common(u, v):
        return len({g for g in tri(" ".join(u)) & tri(" ".join(v)) if " " not in g})
    return common(a[:n], b[:n]) >= 1 and common(a[-n:], b[-n:]) >= 1


def rows():
    pages = json.loads(gzip.decompress(RAW.read_bytes()))
    texts = [(n, body(L)) for n, L in enumerate(pages)]
    texts = [(n, ps, lang(" ".join(ps))) for n, ps in texts if ps]
    for (n, a, la), (m, b, lb) in zip(texts, texts[1:]):
        if la != "srd" or lb != "it" or m != n + 1:
            continue
        ta, tb = "\n".join(a), "\n".join(b)
        if not 0.6 < len(tb) / len(ta) < 1.7:
            continue  # one of the two pages has lost part of its text
        for x, y in align_chunks(ta, tb, max_len=160):
            x, y = tidy(x), tidy(y)
            d = dice(x, y)
            if not (0.8 <= len(y) / max(len(x), 1) <= 1.25 and edges(x, y) and len(x.split()) <= 150):
                continue  # a clause more on one side, or an overlong chunk
            if d >= (0.37 if min(len(x), len(y)) >= 150 else 0.3 if min(len(x), len(y)) >= 80 else 0.15):
                yield "srd", x, "it", y, "", 0, f"carta-de-logu-p{n}"


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    write(OUT, rows())
