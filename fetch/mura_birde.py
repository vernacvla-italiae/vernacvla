"""The bilingual poems of Antonio Mura (Nuoro 1925-1972), Su birde. Sas erbas. Lingua e dialetto.
Poesie sommerse, in the Nuorese of Mura (his own spelling with k, y and the doubled consonants of
sandhi: "M'ispanta' ssu ridere"), each poem with the Italian version that Mura himself wrote facing
it line by line, from the PDF with text of the Ilisso edition (Bibliotheca sarda 36, Nuoro, 1998,
edited by Maurizio Virdis) that the Regione Sardegna published on SardegnaCultura.

    python fetch/mura_birde.py <data> [--download]

Each PDF page holds two book pages, the Sardinian on the left and the Italian on the right, line
facing line at the same height. The words of each page are grouped into lines by height and split
at the middle of the page; the line pairs of a poem are joined into chunks that end a sentence on
both sides (at most 6 lines; a chunk with a pair of lines of very different length, the sign of
lines out of step, is dropped), and each title in capitals is paired with its Italian title. The
Italian is the poet's own, close to the line but free within it: clean=0, group = mura-<title>.
"""
import gzip, json, os, re, subprocess, sys, tempfile, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "sardo", "mura-birde")
RAW = os.path.join(D, "raw", "mura.jsonl.gz")
NAME = "7_26_20060401172236.pdf"
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
PAGES = (33, 96)
MID = 340
WORDB = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>')
PAGEB = re.compile(r"<page [^>]*>(.*?)</page>", re.S)


def unescape(s):
    return (s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
            .replace("&apos;", "'"))


if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    cdx = urllib.request.Request(f"https://web.archive.org/cdx/search/cdx?url=sardegnacultura.it/documenti/"
                                 f"{NAME}&filter=statuscode:200&limit=1&fl=timestamp", headers={"User-Agent": UA})
    ts = urllib.request.urlopen(cdx, timeout=120).read().decode().split()[0]
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "m.pdf")
        req = urllib.request.Request(f"https://web.archive.org/web/{ts}id_/http://www.sardegnacultura.it/"
                                     f"documenti/{NAME}", headers={"User-Agent": UA})
        open(pdf, "wb").write(urllib.request.urlopen(req, timeout=300).read())
        h = subprocess.run(["pdftotext", "-f", str(PAGES[0]), "-l", str(PAGES[1]), "-bbox", pdf, "-"],
                           capture_output=True, text=True).stdout
        with gzip.open(RAW, "wt", encoding="utf-8") as out:
            for p, page in enumerate(PAGEB.findall(h), PAGES[0]):
                for x0, y0, x1, y1, w in WORDB.findall(page):
                    out.write(json.dumps([p, round(float(x0), 1), round(float(y0), 1),
                                          round(float(y1) - float(y0), 1), unescape(w)], ensure_ascii=False) + "\n")

FINAL = re.compile(r"[.!?;:][»”)\"']*$")


def is_title(t):
    letters = [c for c in t if c.isalpha()]
    return len(letters) >= 3 and all(c.isupper() for c in letters)


def line_pairs():
    """(page, left, right) for each height of each page, top to bottom; running heads dropped."""
    words = {}
    for l in gzip.open(RAW, "rt", encoding="utf-8"):
        p, x, y, h, w = json.loads(l)
        words.setdefault(p, []).append((y, x, w))
    for p in sorted(words):
        lines = {}
        for y, x, w in words[p]:
            key = next((k for k in lines if abs(k - y) < 2.5), y)
            lines.setdefault(key, []).append((x, w))
        for y in sorted(lines):
            ws = sorted(lines[y])
            left = " ".join(w for x, w in ws if x < MID)
            right = " ".join(w for x, w in ws if x >= MID)
            if y < 30 or re.fullmatch(r"[\d\s]*", left + right):
                continue                                         # running head, page numbers
            yield p, left, right


def rows():
    title, cur = None, []

    def flush():
        if cur:
            a = " ".join(x for x, _ in cur)
            b = " ".join(y for _, y in cur)
            yield "srd", a, "ita", b, "", 0, f"mura-{title}"
        cur.clear()

    for p, a, b in line_pairs():
        if is_title(a) and (not b or is_title(b)):
            yield from flush()
            title = a.title()
            if b:
                yield "srd", a.capitalize(), "ita", b.capitalize(), "", 0, f"mura-{title}"
            continue
        if not a or not b:                                       # a line without its facing line
            yield from flush()
            continue
        if not 0.5 <= len(a) / len(b) <= 2:                      # lines out of step: drop the chunk
            cur.clear()
            continue
        cur.append((a, b))
        if (FINAL.search(a) and FINAL.search(b)) or len(cur) >= 6:
            yield from flush()
    yield from flush()


if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    write(D, rows())
