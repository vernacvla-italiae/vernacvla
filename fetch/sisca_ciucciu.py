"""Lu ciucciu, poem in the Calabrian of the Cosenza area by Francesco Sisca, with the Italian version, line by
line, of his son Riccardo Cordiferro (Alessandro Sisca) (New York, Tipografia Sisca & Sons, 1913), from the OCR
of the University of Toronto scan on the Internet Archive.

    python fetch/sisca_ciucciu.py <data> [--download]

The poem (7 cantos in ottava rima) and its Italian version are printed one after the other: the verse lines
of each are taken between the title and "FINE", dropping page numbers, canto headings, footnote marks and
the OCR's decorative noise. The two lists of lines are aligned by dynamic programming on a similarity of
letter trigrams (the version follows the poem line by line and shares many words with it), allowing an
omitted or split line on either side; runs of one-to-one links are then cut into couplets, and a couplet is
kept only if both its links are similar enough. The OCR has errors, so the pairs are marked as not clean.
"""
import gzip, json, re, sys, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "luciucciupoemain00sisc"
MIN_SIM = 0.12  # trigram Dice of a line link, below which the couplet is dropped


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def verses(lines):
    out = []
    for l in lines:
        l = " ".join(l.split())
        if not l or re.fullmatch(r"[—–\-\s\d.]*", l) or re.fullmatch(r"[IVXLl1]+\.", l):
            continue
        if re.fullmatch(r"(CANTO|FINE).*", l) or sum(c.islower() for c in l) < 0.5 * sum(c.isalpha() for c in l):
            continue  # headings and decorative noise ("E5E5H5...") are mostly capitals
        l = re.sub(r"\s*\(\s*[\dl;'>]{1,3}\s*\)\s*", " ", l).strip()  # footnote marks "(12)"
        if sum(c.isalpha() for c in l) >= 12:
            out.append(l)
    return out


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z ]", "", "".join(c for c in s if not unicodedata.combining(c)))


def grams(s):
    s = " " + norm(s) + " "
    return {s[i:i + 3] for i in range(len(s) - 2)}


def sim(a, b):
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def align(a, b):
    """Monotone alignment of lines a and b; returns [(i, j)] of the one-to-one links."""
    ga, gb = [grams(x) for x in a], [grams(x) for x in b]
    n, m, skip = len(a), len(b), -0.05
    D = [[float("-inf")] * (m + 1) for _ in range(n + 1)]
    B = [[None] * (m + 1) for _ in range(n + 1)]
    D[0][0] = 0.0
    for i in range(n + 1):
        for j in range(max(0, i * m // n - 120), min(m, i * m // n + 120) + 1):  # band around the diagonal
            if i == j == 0:
                continue
            cands = []
            if i and j:
                cands.append((D[i - 1][j - 1] + sim(ga[i - 1], gb[j - 1]), (1, 1)))
            if i:
                cands.append((D[i - 1][j] + skip, (1, 0)))
            if j:
                cands.append((D[i][j - 1] + skip, (0, 1)))
            D[i][j], B[i][j] = max(cands)
    links, i, j = [], n, m
    while i or j:
        di, dj = B[i][j]
        if (di, dj) == (1, 1):
            links.append((i - 1, j - 1))
        i, j = i - di, j - dj
    return links[::-1]


if __name__ == "__main__":
    data = data_dir()
    out = data / "calabrese" / "sisca-ciucciu"
    raw = out / "raw" / f"{ID}_djvu.txt.gz"
    if "--download" in sys.argv:
        raw.parent.mkdir(parents=True, exist_ok=True)
        files = json.loads(get(f"https://archive.org/metadata/{ID}/files"))["result"]
        name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
        raw.write_bytes(gzip.compress(get(f"https://archive.org/download/{ID}/{name}")))
    text = gzip.decompress(raw.read_bytes()).decode("utf-8").split("\n")
    start_d = next(i for i, l in enumerate(text) if l.strip().startswith("LU  CIUCCIU"))
    end_d = next(i for i, l in enumerate(text) if l.strip().startswith("FINE   DEL"))
    start_i = next(i for i, l in enumerate(text) if "RICCARDO  CORDIFERRO)" in l)
    end_i = next(i for i, l in enumerate(text) if i > start_i and l.strip() == "FINE")
    cal, ita = verses(text[start_d + 1:end_d]), verses(text[start_i + 1:end_i])
    links = align(cal, ita)
    rows, run = [], []
    for k, (i, j) in enumerate(links):
        if run and (i, j) != (run[-1][0] + 1, run[-1][1] + 1):
            run = []
        run.append((i, j))
        if len(run) == 2:
            if min(sim(grams(cal[x]), grams(ita[y])) for x, y in run) >= MIN_SIM:
                rows.append(("cal", " / ".join(cal[x] for x, _ in run), "it", " / ".join(ita[y] for _, y in run),
                             "", 0, f"verse {run[0][0] + 1}"))
            run = []
    print(len(cal), "dialect lines,", len(ita), "Italian lines,", len(links), "links", file=sys.stderr)
    write(out, rows)
