"""Corsican voceri and songs with their facing French translation, from A. L. A. Fée, Voceri: chants
populaires de la Corse (Paris, Strasbourg, Veuve Berger-Levrault, 1850, public domain), in the BnF
copy (Gallica bpt6k65594533) uploaded to the Internet Archive, whose OCR is much better than that of
the two Google copies (see fetch/voceri.py) -> corso/voceri-fee.

    python fetch/voceri_fee.py <data> [--download]

The book prints the Corsican text on one page and a literal French translation, line for line, on
the next one, set so that each French line stands at the height of the Corsican line it translates.
The OCR word coordinates (djvu.xml) give the lines of each page; a page judged Corsican followed by a
page judged French is a spread. The verse lines (page numbers, running heads and titles in capitals
dropped) are cut into stanzas at the wider vertical gaps, as in fetch/voceri.py, and each Corsican
line is matched to the French line at its height (after the shift of the whole page). A stanza is
kept only when each of its lines has its French line and these make up one French stanza of the
same size; a stanza of 4 lines or more is then paired by couplets, a shorter one whole.
The OCR misreads some accents and letters ("iii" for "u", "rn" for "m"), so the pairs are not clean;
group is the page (scan index) of the Corsican text.
"""
import gzip, os, re, sys, time, urllib.request
import xml.etree.ElementTree as ET

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else os.path.join(os.path.dirname(__file__), "..", "..", "data")
IDENT, FOLDER = "bnf-bpt6k65594533", "voceri-fee"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
FR = set("le les et je mon ma vous pas ne qui est du des au mes ton il elle sur pour dans que nous tu "
         "ta ses sa son leur avec comme sont".split())
CO = set("lu li di chi nun me' u cun so mi ti vo' bogliu una quandu quillu tuttu ùn è i e' ghié chì "
         "cume tù to' nu".split())
RAW = os.path.join(DATA, "corso", FOLDER, "raw", IDENT + "_djvu.xml.gz")


def download():
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    if not os.path.exists(RAW):
        time.sleep(1)
        url = f"https://archive.org/download/{IDENT}/{IDENT}_djvu.xml"
        data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()
        with open(RAW, "wb") as f:
            f.write(gzip.compress(data))


def pages(path):
    root = ET.fromstring(gzip.open(path).read())
    for i, obj in enumerate(root.iter("OBJECT")):
        lines = []
        for ln in obj.iter("LINE"):
            words = [(w.text or "").strip() for w in ln.iter("WORD")]
            cs = [list(map(int, w.get("coords").split(","))) for w in ln.iter("WORD")]
            if cs:
                lines.append((" ".join(w for w in words if w), max(c[2] for c in cs) - min(c[0] for c in cs),
                              max(c[1] for c in cs)))
        yield i, lines


def lang(texts):
    ws = re.findall(r"[^\W\d_]+'?", " ".join(texts).lower())
    f, c = sum(w in FR for w in ws), sum(w in CO for w in ws)
    return "fr" if f > 1.5 * c and f > 2 else "co" if c > f and c > 2 else "?"


def verse(lines):
    """The stanzas (lists of (line, y), split at the wider vertical gaps) of a page and the line
    spacing, or None for prose."""
    out = []
    for text, w, y in lines:
        t = text.strip()
        if not re.search(r"[a-zà-ÿ]{2}", t) or re.fullmatch(r"[\W\dIVXLC]*(?:VOCERI|CHANTS|NOTES?)?[\W\dIVXLC]*", t):
            continue                                  # page numbers, running heads, titles in capitals
        if re.search(r"(?i)chants popul|voceri,?\s*\d|^\d+\s|\s\d+\.?$|google|dialett?[eo]", t):
            continue
        out.append((t, w, y))
    if len(out) < 2:
        return None
    top = max(w for _, w, _ in out)                   # justified lines of the same width are prose
    if sum(w > 0.96 * top for _, w, _ in out) > 3 or any(t.endswith(("¬", "-")) for t, _, _ in out):
        return None
    gaps = sorted(b[2] - a[2] for a, b in zip(out, out[1:]))
    step = gaps[len(gaps) // 4]                       # the spacing of two lines of one stanza
    stanzas = [[(out[0][0], out[0][2])]]
    for a, b in zip(out, out[1:]):
        if b[2] - a[2] > 1.45 * step:
            stanzas.append([])
        stanzas[-1].append((b[0], b[2]))
    return stanzas, step


def fix(s):
    s = s.replace("’", "'").replace("‘", "'").replace("£", "E")
    s = re.sub(r"\s+([,;:.!?])", r"\1", s)
    return re.sub(r"\s+", " ", s).strip(" ,;*")


def bad(s):
    return re.search(r"[\d\\^*%$#@<>{}\[\]|~=+/_»«■•]|[a-zà-ÿ][A-ZÀ-Ý]", s) or len(re.findall(r"[^\W\d_]+", s)) < 3


def main():
    if "--download" in sys.argv:
        download()
    pg = list(pages(RAW))
    rows, kept = [], 0
    for (i, a), (j, b) in zip(pg, pg[1:]):
        ta, tb = [l[0] for l in a], [l[0] for l in b]
        if lang(ta) != "co" or lang(tb) != "fr":
            continue
        ca, fb = verse(a), verse(b)
        if not ca or not fb:
            continue
        (ca, step), (fb, _) = ca, fb
        fy = [y for st in fb for _, y in st]
        near = lambda y: min(fy, key=lambda v: abs(v - y))
        d = sorted(near(y) - y for st in ca for _, y in st)
        off = d[len(d) // 2]                          # the shift of the French page against the Corsican one
        where = {y: k for k, st in enumerate(fb) for _, y in st}
        n0 = len(rows)
        for s in ca:
            ys = [near(y + off) for _, y in s]
            if any(abs(v - (y + off)) > 0.35 * step for v, (_, y) in zip(ys, s)) or len(set(ys)) < len(s):
                continue
            k = {where[v] for v in ys}
            if len(s) < 2 or len(k) != 1 or len(fb[k.pop()]) != len(s):
                continue
            t = sorted(fb[where[ys[0]]], key=lambda x: x[1])
            step2 = 2 if len(s) >= 4 else len(s)
            for q in range(0, len(s), step2):
                co = fix(" ".join(x for x, _ in s[q:q + step2]))
                fr = fix(" ".join(x for x, _ in t[q:q + step2]))
                if bad(co) or bad(fr) or not 1 / 2 <= len(co) / len(fr) <= 2 or lang([co]) == "fr":
                    continue
                rows.append(("cos", co, "fr", fr, "", "0", f"fee-p{i}"))
        kept += len(rows) > n0
    out = os.path.join(DATA, "corso", FOLDER)
    seen, n = set(), 0
    with open(os.path.join(out, "pairs.tsv"), "w", encoding="utf-8") as f:
        f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
        for r in rows:
            if r[1:4] not in seen:
                seen.add(r[1:4])
                n += 1
                f.write("\t".join(r) + "\n")
    print(kept, "spreads,", n, "pairs ->", out, file=sys.stderr)


if __name__ == "__main__":
    main()
