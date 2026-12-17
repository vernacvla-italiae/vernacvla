"""Vittorio Pepe, Piccolo vocabolario metodico del dialetto della provincia di Lecce tradotto in lingua
italiana per uso delle scuole elementari (Brindisi, Mealli, 1896): the words and short phrases of the
dialect column with the Italian of the facing column ("Chiavi fimminili" / "Chiave femmina", "Rumpiri li
lastri" / "Spezzare i vetri"), from the word coordinates of the OCR (djvu.xml) of the University of
Illinois scan on the Internet Archive.

    python fetch/pepe_metodico.py <data> [--download]

Each page has a dialect column on the left and an Italian column on the right, one item per line; a
left line is paired with the right line at the same height (mutual nearest within a third of a line).
A pair is dropped when either line is followed or preceded at line distance by an unmatched line of its
own column (a wrapped item, so possibly cut), when a side holds OCR debris (digits, brackets, stray
signs) or is a column heading. Mostly single words and noun phrases; the OCR misreads some letters
(Fiinmineddi): clean=0, group = "pepe-p<page>".
"""
import gzip, html, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "piccolovocabolar00pepe"
BAD = re.compile(r"[\d|{}\[\]<>#*^~=@$%&/\\•■»«]|^\W|\b(?:dialetto|italiano)\b", re.I)


def lines(page):
    """(left, right, bottom, text) of each OCR line of a page."""
    out = []
    for line in re.findall(r"<LINE>(.*?)</LINE>", page, re.S):
        ws = re.findall(r'coords="(\d+),(\d+),(\d+),(\d+)"[^>]*>([^<]*)<', line)
        if ws:
            out.append((min(int(w[0]) for w in ws), max(int(w[2]) for w in ws), max(int(w[1]) for w in ws),
                        " ".join(html.unescape(w[4]) for w in ws)))
    return out


def clean(s):
    s = s.replace("’", "'").replace(" ,", ",")
    s = re.sub(r"\s*[-—–.,;:]+\s*$", "", " ".join(s.split()))
    return s.strip()


def pairs(xml):
    for n, page in enumerate(xml.split("<OBJECT")[1:], 1):
        w = int(re.search(r'width="(\d+)"', page).group(1))
        ls = lines(page)
        left = sorted((b, t) for l, r, b, t in ls if l < 0.35 * w and r < 0.55 * w)
        right = sorted((b, t) for l, r, b, t in ls if 0.38 * w < l < 0.62 * w)
        if len(left) < 4 or len(right) < 4:
            continue
        gaps = [b2 - b1 for (b1, _), (b2, _) in zip(left, left[1:]) if b2 - b1 > 40]
        step = sorted(gaps)[len(gaps) // 2] if gaps else 105
        tol = step / 3

        def nearest(b, col):
            return min(range(len(col)), key=lambda k: abs(col[k][0] - b))

        match = {}
        for i, (b, _) in enumerate(left):
            j = nearest(b, right)
            if abs(right[j][0] - b) <= tol and nearest(right[j][0], left) == i:
                match[i] = j
        used_r = set(match.values())

        def wrapped(col, k, used):
            # an unmatched line of the same column right above or below: the item may be cut
            return any(m not in used and 0 < abs(col[m][0] - col[k][0]) < 0.8 * step for m in range(len(col)))

        for i, j in match.items():
            if wrapped(left, i, match) or wrapped(right, j, used_r):
                continue
            d, it = clean(left[i][1]), clean(right[j][1])
            if BAD.search(d) or BAD.search(it) or len(d) < 3 or len(it) < 3:
                continue
            if not (d[0].isupper() and it[0].isupper()):     # each item opens with a capital
                continue
            yield n, d, it


if __name__ == "__main__":
    data = data_dir()
    out = data / "salentino" / "pepe-metodico"
    raw = out / "raw" / f"{IA}_djvu.xml.gz"
    if "--download" in sys.argv:
        raw.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://archive.org/download/{IA}/{IA}_djvu.xml"
        raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()))
        time.sleep(1)
    xml = gzip.decompress(raw.read_bytes()).decode("utf-8")
    write(out, [("sal", d, "it", it, "", 0, f"pepe-p{n}") for n, d, it in pairs(xml)])
