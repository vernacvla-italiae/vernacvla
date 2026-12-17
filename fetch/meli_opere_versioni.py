"""Giovanni Meli, Opere con versioni greche, latine e italiane di vari autori (Palermo, Salvatore Di Marzo, 1857):
the Sicilian poems printed in two columns, the Sicilian on the left and a verse translation on the right, line
against line (the Fata galanti and the Favuli morali in the Italian of Giuseppe Gazzino, the odes and canzonette in
that of Giovanni Rosini, and others), from the OCR with word coordinates of the Internet Archive scan (Google
Books).

    python fetch/meli_opere_versioni.py <data> [--download]

On every page the lines left of the middle and right of it are the two columns (lines across the middle, i.e.,
running heads and full-width notes, are dropped), and a column ends at its first footnote ("(1) ..."). A Sicilian
line is paired with the right-hand line at the same height, since the edition sets the translation line by line;
paired lines are joined into a stanza (a gap in the column or a short line, i.e., a stanza number, closes it, and so
does a full stop once 4 lines are reached) and a stanza is kept when every line is paired, the left side reads as
Sicilian and the right as Italian (pages of Latin and Greek versions are skipped), and the two sides share enough
letter trigrams. The Don Chisciotti, which has no translation here, is left out by the same test. OCR errors stay on
both sides and the translation is in verse: clean=0; group = page of the scan.
--download stores only the lines with their coordinates (raw/lines.tsv.gz), not the 32 MB XML.
"""
import gzip, html, os, re, sys, unicodedata, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import data_dir, write  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "bub_gb_JvHCvIUjLaUC"
OUT = data_dir() / "siciliano" / "meli-opere-versioni"
RAW = OUT / "raw" / "lines.tsv.gz"


def download():
    OUT.joinpath("raw").mkdir(parents=True, exist_ok=True)
    url = f"https://archive.org/download/{ID}/{ID}_djvu.xml"
    x = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600).read().decode("utf-8")
    rows = []
    for n, page in enumerate(x.split("<OBJECT")[1:]):
        w = re.search(r'width="(\d+)"', page)[1]
        for line in re.findall(r"<LINE>(.*?)</LINE>", page, re.S):
            ws = re.findall(r'<WORD coords="(\d+),(\d+),(\d+),(\d+)[^"]*"[^>]*>(.*?)</WORD>', line, re.S)
            if ws:
                text = " ".join(html.unescape(t).strip() for *_, t in ws)
                rows.append(f"{n}\t{w}\t{min(int(a[0]) for a in ws)}\t{max(int(a[2]) for a in ws)}\t"
                            f"{min(int(a[3]) for a in ws)}\t{max(int(a[1]) for a in ws)}\t{' '.join(text.split())}")
    RAW.write_bytes(gzip.compress("\n".join(rows).encode("utf-8")))


def words(s):
    return re.findall(r"[a-zàèéìòóùú']+", s.lower())


LATIN = set("et est ad cum sed nec vel jam qui quae quod mihi tibi sibi atque ac inter per sub dum ut ubi hic haec "
             "nunc tum".split())


def lang(lines, latin=0.065):
    """'scn', 'it', 'la' or '' for a block of text, from word endings and function words; a block is Latin when
    more than the share latin of its words look Latin (the OCR spoils most of them, hence the low share)."""
    w = words(" ".join(lines))
    if len(w) < 4:
        return ""
    la = sum(x.endswith(("us", "um", "que", "ae", "orum", "arum", "ibus", "em", "is")) or x in LATIN for x in w)
    sc = sum(x.endswith("u") or x in ("lu", "li", "nun", "cu", "pri", "ntra", "'ntra", "cchiù", "unni", "chiddu")
             for x in w)
    it = sum((x.endswith(("o", "e")) and len(x) > 2) or x in ("il", "del", "non", "della", "nel", "per", "più")
             for x in w)
    if la > latin * len(w):
        return "la"
    return "scn" if sc > it else "it" if it > sc * 1.5 else ""


def grams(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = re.sub(r"[^a-z ]", " ", "".join(c for c in s if not unicodedata.combining(c)))
    s = " ".join(re.sub(r"(.)\1+", r"\1", re.sub(r"[aeiouy]", "a", s)).split())
    return {s[i:i + 3] for i in range(len(s) - 2)}


def clean(s):
    s = re.sub(r"\(\s*[\dIlS*]\s*[)j]|[•■|^«»<>*]", " ", s)
    s = s.replace("’", "'").replace("‘", "'")
    return " ".join(s.split()).strip(" -—,.")


def columns(page):
    w = int(page[0][1])
    left = sorted((r for r in page if r[3] < 0.55 * w), key=lambda r: r[4])
    right = sorted((r for r in page if r[2] > 0.45 * w), key=lambda r: r[4])
    out = []
    for col in (left, right):
        keep = []
        for r in col:
            if re.match(r"\s*\(\s*[\dIl]\s*\)", r[6]) and len(r[6]) > 8:
                break                                   # footnotes to the end of the column
            keep.append(r)
        out.append(keep)
    return out


def stanzas(left, right):
    """Pairs of stanzas of a page, each a list of (Sicilian line, translation line)."""
    if len(left) < 4 or len(right) < 4:
        return []
    gaps = sorted(b[4] - a[4] for a, b in zip(left, left[1:]))
    step = gaps[len(gaps) // 2] or 30
    out, cur, prev_y, broken = [], [], None, False

    def close():
        nonlocal cur, broken
        if cur and not broken:
            out.append(cur)
        cur, broken = [], False
    for r in left:
        t = r[6]
        short = len(re.sub(r"[^A-Za-zàèìòù]", "", t)) < 4
        if prev_y is not None and r[4] - prev_y > 1.6 * step or short:
            close()
        prev_y = r[4]
        if short:
            continue
        match = [q for q in right if abs(q[4] - r[4]) < 0.45 * step]
        if len(match) != 1 or len(re.sub(r"[^A-Za-z]", "", match[0][6])) < 4:
            broken = True
            continue
        cur.append((clean(t), clean(match[0][6])))
        if len(cur) >= 4 and re.search(r"[.!?]$", t.strip()):
            close()
        if len(cur) >= 8:
            close()
    close()
    return out


def rows():
    pages = {}
    for line in gzip.decompress(RAW.read_bytes()).decode("utf-8").split("\n"):
        f = line.split("\t")
        f[0], f[2], f[3], f[4], f[5] = map(int, (f[0], f[2], f[3], f[4], f[5]))
        pages.setdefault(f[0], []).append(f)
    for n in sorted(pages):
        left, right = columns(pages[n])
        if lang([r[6] for r in left]) != "scn" or lang([r[6] for r in right]) != "it":
            continue
        for st in stanzas(left, right):
            scn, it = [a for a, _ in st], [b for _, b in st]
            if len(st) < 2 or lang(scn) != "scn" or lang(it, 0.12) != "it":
                continue
            short = [len(x) <= 2 for x in words(" ".join(scn + it))]
            if sum(short) > 0.4 * len(short):              # OCR too broken
                continue
            g1, g2 = grams(" ".join(scn)), grams(" ".join(it))
            if len(g1 & g2) / max(1, min(len(g1), len(g2))) < 0.35:
                continue
            yield "scn", " / ".join(scn), "it", " / ".join(it), "", 0, f"p{n}"


if "--download" in sys.argv:
    download()
write(OUT, list(rows()))
