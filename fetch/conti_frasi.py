"""Phrases, adverbial locutions, sayings and proverbs of the Venetian dialect with their Tuscan equivalents, from
Giovanni Conti, Dizionario di alcune frasi, modi avverbiali, detti e proverbi più comuni usati generalmente nel
dialetto veneto coi termini corrispondenti toscani (1871), Google scan on the Internet Archive (public domain mark).

    python fetch/conti_frasi.py <data> [--download]

The book prints the Venetian phrase in the left column and the Tuscan one in the right column, on the same line.
--download fetches the word coordinates of the OCR (_djvu.xml) into raw/ (gzipped). Each line of the right column
is attached to the last left line that starts at most 25 pixels below it, so that a Tuscan rendering running over
two lines is joined ("convincere; mettere in sacco al- / cuno"); left lines without a right partner (letter
headings, page numbers) are dropped. Glosses in brackets are removed from the Venetian; pairs with a side ending
on a function word or a broken word (wraps not joined) and pairs of 4 or more words on both sides that share no
word beginning (a Tuscan proverb of the same meaning, not a translation) are dropped. OCR errors are left in.
clean=0, group = page.
"""
import gzip, html, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "bub_gb_gCG6E5Zv6ckC"
D = data_dir() / "veneto" / "conti-frasi"
RAW = D / "raw" / (ID + "_djvu.xml.gz")
WORD = re.compile(r'<WORD coords="(\d+),(\d+),(\d+),(\d+)[^"]*"[^>]*>([^<]*)</WORD>')


def download():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    url = "https://archive.org/download/%s/%s_djvu.xml" % (ID, ID)
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()))


FUNC = set("el la chi che di e a de per il i al da in con ad un una le lo o".split())


def cut(s):
    """A side whose line wrap was not joined: it ends on a function word or on a word broken by a hyphen."""
    w = re.findall(r"[\w']+", s.lower())
    return not w or w[-1] in FUNC or re.search(r"\w-$", s)


def stems(s):
    return {w[:3] for w in re.findall(r"[a-zàèéìòù]{3,}", s.lower())}


def join(parts):
    s = ""
    for p in parts:
        s = s[:-1] + p if re.search(r"\w-$", s) else (s + " " + p).strip()
    return s


def rows():
    xml = gzip.decompress(RAW.read_bytes()).decode("utf-8")
    for n, page in enumerate(re.findall(r"(?s)<OBJECT.*?</OBJECT>", xml)):
        lines = []
        for line in re.findall(r"(?s)<LINE>(.*?)</LINE>", page):
            ws = WORD.findall(line)
            if ws:
                x, y = int(ws[0][0]), int(ws[0][3])  # left edge of the first word, its baseline
                t = re.sub(r"\s*(?:FINE\.?\s*)?\S*(?:itiz|igiti|ilized|itized)\S*\s+(?:by|b\w|ti/?)\s+\S*o\S*gle\S*", "", html.unescape(" ".join(w[4] for w in ws)))
                if t.strip():
                    lines.append((x, y, t))
        if not lines:
            continue
        xs = sorted(x for x, _, _ in lines)
        mid = (xs[0] + xs[-1]) / 2
        left = sorted((y, t) for x, y, t in lines if x < mid)
        right = sorted((y, t) for x, y, t in lines if x >= mid)
        pairs = {}
        for y, t in right:
            cand = [i for i, (ly, _) in enumerate(left) if ly <= y + 25]
            if cand:
                pairs.setdefault(cand[-1], []).append(t)
        for i, ts in sorted(pairs.items()):
            v, it = left[i][1].strip(" .;,"), re.sub(r"\s*FINE$", "", join(ts).strip(" .;,"))
            v = re.sub(r"\s*[(\[][^)\]]*[)\]]?", "", v).strip(" .;,")  # editorial glosses ("( modo averbiale)")
            it = re.sub(r"\s+-$", "", it)
            if cut(v) or cut(it):
                continue
            if len(v.split()) >= 4 and len(it.split()) >= 4 and not stems(v) & stems(it):
                continue  # a Tuscan proverb of the same meaning, not a translation
            if re.search(r"[a-z]", v) and not re.fullmatch(r"[\W\d]+", it):
                yield "vec", v, "it", it, "", 0, "p%02d" % n


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    else:
        write(D, rows())
