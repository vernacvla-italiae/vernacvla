"""Pinocchio in Venetian ("Le aventure de Pinochio", Collodi voltae in dialeto venessian da Lele Brunini, 2005),
the Word file that the translator put on Internet Archive (item LeAvventureDiPinocchio-InDialettoVeneziano),
aligned with Collodi's Italian (Le avventure di Pinocchio, 1883, from it.wikisource) chapter by chapter, then
sentence by sentence (each line of dialogue apart). License: none stated; research use only, not redistributed;
permission to be requested from Lele Brunini (the uploader, lele.4000@gmail.com), to be removed if refused.

    python fetch/pinochio_venessian.py <data> [--download]

--download fetches the .doc (17 MB, mostly illustrations), turns it into text with LibreOffice (the footnotes
are left out), keeps only the gzipped text in raw/ and deletes the .doc; it also stores the rendered HTML of
the 36 Italian chapters (one request a second). The footnote calls glued to the words ("marangon1") are
removed. Sentences are aligned by the Dice coefficient of their character trigrams, as in
fetch/pinochio_anpezan.py; a bead is kept if that coefficient is at least 0.3, the lengths differ by at most
a factor 1.5 and neither side is longer than 400 characters. clean=0, group = chapter.
"""
import functools, gzip, html, json, re, subprocess, sys, time, pathlib, unicodedata, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write  # noqa: E402
from _align import sentences  # noqa: E402

MIN, RATIO, LONG = 0.3, 1.5, 400
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DOC = ("https://archive.org/download/LeAvventureDiPinocchio-InDialettoVeneziano/"
       "Collodi-Brunini-LeAventureDePinochioInVenessian.doc")
D = data_dir() / "veneto" / "pinochio-venessian"
R = D / "raw"
ROMAN = {r: i for i, r in enumerate("I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX XXI "
                                    "XXII XXIII XXIV XXV XXVI XXVII XXVIII XXIX XXX XXXI XXXII XXXIII XXXIV XXXV "
                                    "XXXVI".split(), 1)}


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()


def download():
    R.mkdir(parents=True, exist_ok=True)
    txt = R / "venessian.txt.gz"
    if not txt.exists():
        doc = R / "pinochio.doc"
        doc.write_bytes(get(DOC))
        subprocess.run(["libreoffice", "--headless", "--convert-to", "txt:Text (encoded):UTF8", "--outdir",
                        str(R), str(doc)], check=True, capture_output=True)
        out = R / "pinochio.txt"
        txt.write_bytes(gzip.compress(out.read_bytes()))
        out.unlink()
        doc.unlink()
    for c in range(1, 37):
        f = R / f"it-{c:02d}.html.gz"
        if not f.exists():
            q = urllib.parse.urlencode({"action": "parse", "page": f"Le avventure di Pinocchio/Capitolo {c}",
                                        "prop": "text", "format": "json", "formatversion": 2})
            s = json.loads(get("https://it.wikisource.org/w/api.php?" + q))["parse"]["text"]
            f.write_bytes(gzip.compress(s.encode()))


def venetian():
    """{chapter: paragraphs}; the summary under each heading is skipped, as in the Italian."""
    chap, out = None, {}
    for line in gzip.decompress((R / "venessian.txt.gz").read_bytes()).decode("utf-8-sig").splitlines():
        m = re.fullmatch(r"\s*Capitolo\s+([IVXL]+|\d+)\s*", line)
        if m:
            chap = ROMAN.get(m[1]) or int(m[1])
            out[chap] = []
            continue
        if re.fullmatch(r"\s*F\s+I\s+N\s+E\s*", line):
            break
        t = re.sub(r"(?<=[^\W\d_]|[.,;:!?…’'»”)])\d+", "", line)   # footnote calls
        t = " ".join(t.split())
        if chap and t:
            out[chap].append(t)
    return {c: ps[1:] for c, ps in out.items()}


def italian(c):
    s = gzip.decompress((R / f"it-{c:02d}.html.gz").read_bytes()).decode()
    s = re.sub(r"<style.*?</style>|<sup[^>]*class=\"reference\".*?</sup>|<ol class=\"references\".*?</ol>", "", s,
               flags=re.S)
    s = re.sub(r'<span[^>]*class="[^"]*numeropagina[^"]*".*?\]</span>', "", s, flags=re.S)
    out = []
    for p in re.findall(r"<p>(.*?)</p>", s, flags=re.S):
        t = html.unescape(re.sub(r"<[^>]+>", "", p)).replace("\xa0", " ")
        t = " ".join(re.sub(r"\[p\.\s*\d+\s*modifica\]|\[\d+\]|\[sic\]|^[IVXL]+\.\s+", " ", t).split())
        if t and "dc:" not in t and not re.fullmatch(r"(?i)cap(itolo)?\.?\s*[IVXL\d]+\.?|[\W\d]*", t):
            out.append(t)
    return out[1:]   # the chapter summary


TURN = re.compile(r"(?<=[.!?…:])\s*[-–—―]\s*(?=[«“\"A-ZÀ-ÚÈÉÌÒÙ])")


def units(p):
    return [y.strip(" —-–―") for x in sentences(p) for y in TURN.split(x) if y.strip(" —-–―")]


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = " ".join(re.sub(r"[^a-z ]", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())
    return {t[i:i + 3] for i in range(len(t) - 2)}


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def lexalign(a, b, gain=0.2):
    """Monotone alignment maximising the sum of (Dice - gain) over 1-1, 1-2 and 2-1 beads; skips cost nothing."""
    n, m = len(a), len(b)
    S = [[0.0] * (m + 1) for _ in range(n + 1)]
    B = [[None] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            best, arg = -1.0, None
            if i and S[i - 1][j] > best:
                best, arg = S[i - 1][j], (1, 0)
            if j and S[i][j - 1] > best:
                best, arg = S[i][j - 1], (0, 1)
            for di, dj in ((1, 1), (1, 2), (2, 1)):
                if i >= di and j >= dj and abs(i / max(n, 1) - j / max(m, 1)) <= 0.35:
                    v = S[i - di][j - dj] + dice(" ".join(a[i - di:i]), " ".join(b[j - dj:j])) - gain
                    if v > best:
                        best, arg = v, (di, dj)
            if arg:
                S[i][j], B[i][j] = best, arg
    out, i, j = [], n, m
    while i or j:
        di, dj = B[i][j]
        if di and dj:
            out.append((" ".join(a[i - di:i]), " ".join(b[j - dj:j])))
        i, j = i - di, j - dj
    return out[::-1]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    vec, rows = venetian(), []
    for c in range(1, 37):
        a, b = vec.get(c, []), italian(c)
        sa = [x for p in a for x in units(p)]
        sb = [x for p in b for x in units(p)]
        for x, y in lexalign(sa, sb):
            if dice(x, y) >= MIN and 1 / RATIO <= len(x) / len(y) <= RATIO and max(len(x), len(y)) <= LONG:
                rows.append(("vec", x.strip(" —-―"), "it", y.strip(" —-―"), "", 0, f"cap-{c}"))
    write(D, rows)
