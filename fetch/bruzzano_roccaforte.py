"""Tales and songs in the Greek of Roccaforte del Greco (mandamento of Bova, Calabria) from E. Capialbi and
L. Bruzzano, "Racconti greci di Roccaforte", fascicolo primo (Monteleone, Raho, 1885), with the editors'
Italian translation; OCR of the Google scan on the Internet Archive, public domain.

    python fetch/bruzzano_roccaforte.py <data> [--download]

Every page of the first fascicle prints the same passage three times: the dialect in Latin letters, the
same in Greek letters, and the Italian translation, separated by small ornaments. The Latin-letter and the
Italian parts of each page are kept (the Greek-letter part, which the OCR turns into noise, is dropped:
it is told apart by its OCR tokens such as "xat", "tou", "va"), joined across the pages of each tale or
song, and aligned by clauses with the length-based aligner, merged until both sides end a sentence.
The second fascicle (1886), bound in the same volume, has no translation and is left out.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import align_chunks, gale_church, sentences, LOOSE

d = data_dir() / "griko/bruzzano-roccaforte"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "raccontigrecidi00bruzgoog"
RAW = d / "raw" / f"{IA}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{IA}/{IA}_djvu.txt", headers=UA)
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(req).read()))

WORD = re.compile(r"[^\W\d_]+")
# function words of the Greek-letter text as the OCR reads it, and of the Italian
GROCR = set("xat xai tou tov ttjv tyj ty) va ta ra ss eyw eyo) yta yia ttco tco ot tt to) tw ro to; "
            "sva ty) tt) twv tyjv ttqv".split())
IT = set("il lo la gli le che di del della dei delle e non per una un con mi ti disse come era io mio sua "
         "suo allora quando poi perchè gli si ne al alla nel nella sono voi noi lui lei ed questo quella "
         "andò fece prese dove essi".split())
GR = set("ce tu ti to ta na pu ego de cini sto sti me tin tis ena mia eci ipe ecino ecini pos ja tu "
         "esu ode cala ton ito den ipai".split())


def greekish(line):
    """True for a line of the Greek-letter text as read by the OCR."""
    toks = line.split()
    if not toks:
        return False
    fw = sum(t.lower().strip(".,;:'") in GROCR for t in toks)
    odd = fw + sum(bool(re.search(r"[a-zà-ú][A-Z]|[{}<>\[\]\\|]|[A-Za-z]\d|\d[A-Za-z]|[(;][a-z]", t))
                   for t in toks)
    return odd / len(toks) >= 0.3 and (fw >= 1 or odd >= 2)


def ornament(line):
    s = line.strip()
    return (2 <= len(s) <= 12 and sum(c.isalpha() for c in s) <= 2 and not s.startswith("—")
            and not re.fullmatch(r"[\d\s.]+", s))


def score(text):
    w = WORD.findall(text.lower())
    return sum(x in IT for x in w), sum(x in GR for x in w)


def pages(text):
    text = text[:text.index("Avvenire Vibonvse")]          # the second fascicle has no translation
    return re.split(r"\n\s*Dig[iì]t[iì]zed by[^\n]*\n(?:\s*\n)*\s*(?:Go[^\n]*|VjOOQ[^\n]*)?\n", text)


def split_page(p):
    """(heading, dialect lines, italian lines) of a page of the parallel text, or None."""
    lines = [l.strip() for l in p.split("\n") if l.strip()]
    if len(lines) < 5:
        return None
    if len(lines[0]) <= 4:                                   # page number
        lines = lines[1:]
    head = None
    if re.fullmatch(r"[IVX]+[.-]?", lines[0]):               # number of a tale or a song
        head, lines = lines[0].strip(".-"), lines[1:]
    seps = [i for i, l in enumerate(lines) if ornament(l) and i > 0]
    gk = [greekish(l) for l in lines]
    # end of the dialect part: the first ornament, or the first two Greek-letter lines in a row
    end_l = next((i for i in range(len(lines)) if (i in seps) or (gk[i] and i + 1 < len(lines) and gk[i + 1])),
                 None)
    if end_l is None:
        return None
    # start of the Italian part: after the last ornament, or else after the last Greek-letter line
    later = [i for i in seps if i > end_l]
    rest = later or [i for i in range(end_l, len(lines)) if gk[i]]
    start_i = rest[-1] + 1 if rest else None
    if not start_i or start_i >= len(lines):
        return None
    dia, ita = lines[:end_l], lines[start_i:]
    i, g = score(" ".join(ita))
    if i <= g:
        return None
    return head, dia, ita


def join(lines):
    s = "\n".join(lines)
    s = re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", s)          # words cut at the end of a line
    s = s.replace("^", ",").replace("_", "")
    return re.sub(r"\s+", " ", s).strip()


def pieces(raw):
    """(group, pages) of each tale and song; a page is (dialect lines, italian lines), or None where
    the page could not be split."""
    out, group, pp = [], "racconto I", []
    for p in pages(raw):
        if p.strip().startswith("CANTI"):
            out.append((group, pp))
            group, pp = "canto I", []
            continue
        r = split_page(p)
        if r and r[0]:
            out.append((group, pp))
            group, pp = group.split()[0] + " " + r[0], []
        pp.append(r[1:] if r else None)
    out.append((group, pp))
    return [(g, pp) for g, pp in out if any(pp)]


END = re.compile(r"[.!?][»”\"')]*\s")


def cut(s):
    """(text up to the last sentence end, the rest)."""
    m = list(END.finditer(s + " "))
    if not m:
        return "", s
    return s[:m[-1].end()].strip(), s[m[-1].end():].strip()


def clean(s):
    s = re.sub(r"\(\d\)|\(\w\)", "", s)                      # footnote calls
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    return re.sub(r"\s+", " ", s).strip(" -—")


def good(dia, ita):
    if greekish(dia) or re.search(r"[{}<>\[\]\\|*■♦•]", dia + ita):
        return False
    i, g = score(ita)
    di, dg = score(dia)
    return i > g and dg >= di


def turns(s):
    return [t.strip() for t in re.split(r"(?=(?<!\S)[—-]{1,3}\s?(?=\S))", s) if len(t.strip(" —-")) > 1]


def align_page(ta, tb):
    """The turns of the dialogues (opened by a dash) correspond one to one: when both sides have as many
    turns, they are paired in order and aligned by sentences inside; otherwise the page is aligned by
    clauses."""
    a, b = turns(ta), turns(tb)
    ratio = lambda x, y: len(x) / max(len(y), 1)
    if len(a) == len(b) and all(0.45 <= ratio(x, y) <= 2.2 for x, y in zip(a, b)):
        for x, y in zip(a, b):
            sa, sb = sentences(x), sentences(y)
            if len(sa) == len(sb) and all(0.5 <= ratio(u, v) <= 2 for u, v in zip(sa, sb)):
                yield from zip(sa, sb)
            elif 0.6 <= ratio(x, y) <= 1.6:
                yield x, y
    else:
        for x, y in align_chunks(ta, tb, max_len=250):
            if 0.7 <= ratio(x, y) <= 1.4:
                yield x, y


raw = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
rows = []
for group, pp in pieces(raw):
    if group.startswith("canto"):
        # one verse per line on both sides: align the verses, then merge them into units of at most
        # two verses that end a clause in the Italian
        a = [clean(x) for p in pp if p for x in p[0] if len(clean(x)) > 3]
        b = [clean(x) for p in pp if p for x in p[1] if len(clean(x)) > 3]
        xa, xb = [], []
        for ga, gb, cost in gale_church(a, b, LOOSE):
            if not ga or not gb or cost > 8:
                xa, xb = [], []
                continue
            xa, xb = xa + ga, xb + gb
            if re.search(r"[.;:!?]$", xb[-1]) or len(xa) >= 2:
                x, y = " ".join(xa), " ".join(xb)
                xa, xb = [], []
                if good(x, y):
                    rows.append(("grk", x, "it", y, "", 0, group))
        continue
    # the three versions are set page by page, so a page break falls at the same point of the text on
    # both sides: each page is aligned on its own, and the unfinished sentence at its foot is carried
    # over to the next page; a page that could not be split drops the carry
    ca = cb = ""
    for p in pp:
        if not p:
            ca = cb = ""
            continue
        ta, ca = cut((ca + " " + join(p[0])).strip())
        tb, cb = cut((cb + " " + join(p[1])).strip())
        if not ta or not tb:
            ca, cb = (ta + " " + ca).strip(), (tb + " " + cb).strip()
            continue
        for x, y in align_page(ta, tb):
            x, y = clean(x), clean(y)
            if good(x, y):
                rows.append(("grk", x, "it", y, "", 0, group))

print(len(rows), "pairs", file=sys.stderr)
write(d, rows)
