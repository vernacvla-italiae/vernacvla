"""Albino Pierro, Selected Poems (tr. Luigi Bonaffini; Legas, Italian Poetry in Translation): poems in the
dialect of Tursi (Matera, Basilicata) with the English version on the following page, from the PDF that
Bonaffini put on his page of the Brooklyn College (pierropoems.pdf). The book has no Italian version.

    python fetch/bonaffini_pierro.py <data> [--download]

The text of the PDF (pdftotext, kept gzipped in raw/) is cut into pages; from page 22 (the introduction and
the notes before it are in English) a run of dialect pages followed by a run of English pages is one poem,
the English pages being those where common English words are more than 15% of the words. The page numbers,
the headings of the books ("from I 'nnammurète") and the poem titles are dropped. The stanzas of the two
sides (cut at the blank lines of the layout text) are paired, as whole stanzas, when they are as many,
and the English of every stanza has 0.6 to 1.8 times its words (one stanza off means a page break
has shifted them), else the poem is left out; the quotation marks, printed as "A...@", are dropped. The
English moves words across lines, so lines are not paired. Stanzas of more
than 90 words, and pairs whose length ratio is out of 1:3, are dropped. clean=0, group = dialect title.
--download fetches the PDF (one request) and keeps only its text.
"""
import gzip, re, subprocess, sys, tempfile, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://userhome.brooklyn.cuny.edu/bonaffini/DP/pierropoems.pdf"
EN = set("the and of my i you your in to is it that with like a an his her are was were me we".split())
FIRST = 22  # first page of the poems
MAXW = 90  # longer stanzas are left out


def download(raw):
    with tempfile.TemporaryDirectory() as t:
        pdf = pathlib.Path(t) / "p.pdf"
        req = urllib.request.Request(URL, headers=UA)
        pdf.write_bytes(urllib.request.urlopen(req, timeout=120).read())
        txt = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, check=True).stdout
    raw.parent.mkdir(parents=True, exist_ok=True)
    raw.write_bytes(gzip.compress(txt))


def english(page):
    w = re.findall(r"[a-z']+", page.lower())
    return len(w) > 0 and sum(x in EN for x in w) / len(w) > 0.15


def body(page):
    """The lines of a page without the page number and the book headings; blank lines kept."""
    lines = [l.rstrip() for l in page.split("\n")]
    lines = [l for l in lines if not re.fullmatch(r"\s*\d+\s*", l)]
    return [l for l in lines if not re.match(r"\s*[Ff]rom\s+\S", l) or len(l.split()) > 7]


def stanzas(lines):
    out, cur = [], []
    for l in lines + [""]:
        l = re.sub(r"(^|[\s(])A(?=[A-Z])", r"\1", l.strip().replace("@", ""))  # the PDF's quotes, A...@
        if l:
            cur.append(l)
        elif cur:
            out.append(cur)
            cur = []
    return out


def poems(text):
    pages = text.split("\f")[FIRST - 1:]
    runs = []  # [(is_english, [lines])]
    for p in pages:
        if not p.strip():
            continue
        b = body(p)
        if not any(l.strip() for l in b):
            continue
        e = english(p)
        if runs and runs[-1][0] == e:
            runs[-1][1].extend(b)
        else:
            runs.append((e, b))
    for (e1, a), (e2, b) in zip(runs, runs[1:]):
        if not e1 and e2:
            sa, sb = stanzas(a), stanzas(b)
            if not sa or not sb:
                continue
            title = sa[0][0]
            if len(sa[0]) == 1:
                sa = sa[1:]
            else:
                sa[0] = sa[0][1:]
            if len(sb[0]) == 1:
                sb = sb[1:]
            else:
                sb[0] = sb[0][1:]
            yield title, sa, sb


def pairs(sa, sb):
    """Stanza with stanza, when the two sides have as many; the English moves words across the lines
    (" like sheep bound / for the slaughterhouse"), so lines are not paired."""
    ratio = [len(" ".join(y).split()) / len(" ".join(x).split()) for x, y in zip(sa, sb)]
    if len(sa) == len(sb) and all(0.6 <= r <= 1.8 for r in ratio):  # one stanza off: the poem is shifted
        for x, y in zip(sa, sb):
            d, e = " ".join(x), " ".join(y)
            if len(d.split()) <= MAXW and len(e.split()) <= MAXW:
                yield d, e


if __name__ == "__main__":
    data = data_dir()
    out = data / "lucano" / "bonaffini-pierro"
    raw = out / "raw" / "pierropoems.txt.gz"
    if "--download" in sys.argv:
        download(raw)
    text = gzip.decompress(raw.read_bytes()).decode("utf-8")
    rows, left = [], []
    for title, sa, sb in poems(text):
        ps = list(pairs(sa, sb))
        if not ps:
            left.append(title)
        rows += [("luc", d, "en", e, "", 0, title) for d, e in ps]
    print("left out:", len(left), left, file=sys.stderr)
    write(out, rows)
