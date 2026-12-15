"""Gospel of Matthew in Genoese by Giuseppe Olivieri (London, 1860, printed for L.-L. Bonaparte), from the
lij.wikisource transcription "L'Evangeliu segundu Mattê", aligned by verse with the Italian Diodati 1885 and the
English KJV (ebible.org, public domain). Run with --download first."""
import html, json, re, sys, time, urllib.parse, urllib.request, zipfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

DATA = pathlib.Path(__file__).resolve().parents[2] / "data"

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
PREFIX = "L'Evangeliu segundu Mattê/cap. "
VPL = ("ita1885", "eng-kjv")
ROMAN = dict(I=1, V=5, X=10, L=50)


def get(url):
    time.sleep(1.1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def api(**q):
    return json.loads(get("https://lij.wikisource.org/w/api.php?" + urllib.parse.urlencode(dict(q, format="json", formatversion=2))))


def roman(s):
    n = 0
    for a, b in zip(s, s[1:] + " "):
        n += -ROMAN[a] if ROMAN.get(b, 0) > ROMAN[a] else ROMAN[a]
    return n


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    for v in VPL:
        if not (raw / f"{v}_vpl.zip").exists():
            (raw / f"{v}_vpl.zip").write_bytes(get(f"https://ebible.org/Scriptures/{v}_vpl.zip"))
    pages = api(action="query", list="allpages", apprefix=PREFIX, aplimit=500)["query"]["allpages"]
    (raw / "chapters").mkdir(exist_ok=True)
    for p in pages:
        c = roman(p["title"][len(PREFIX):].strip(" ."))
        fn = raw / "chapters" / f"{c:02d}.html"
        if not fn.exists():
            fn.write_text(api(action="parse", page=p["title"], prop="text")["parse"]["text"], encoding="utf-8")
    print(len(pages), "chapters", file=sys.stderr)


def bible(raw, v):
    out = {}
    for line in zipfile.ZipFile(raw / f"{v}_vpl.zip").read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
        m = re.match(r"MAT (\d+):(\d+) (.*)", line)
        if m:
            out[int(m[1]), int(m[2])] = recase(m[3].replace("[", "").replace("]", ""))
    return out


def recase(s):
    return re.sub(r"^(\W*)([^\W\d_]{2,})", lambda m: m[1] + (m[2].capitalize() if m[2].isupper() else m[2]), s.strip())


def diodati_keys(c, v):
    """The version follows the Vulgate: its Matthew 17:14 is 17:14-15 of the Diodati and the KJV."""
    if c != 17 or v < 14:
        return [(c, v)]
    return [(17, 14), (17, 15)] if v == 14 else [(17, v + 1)]


def lines(s):
    s = re.sub(r"<style.*?</style>|<link[^>]*>", "", s, flags=re.S)
    s = s[s.find("prp-pages-output"):]
    s = re.sub(r'<span class="numeropagina.*?</span></span>', "", s, flags=re.S)
    s = re.sub(r'<sup[^>]*class="reference".*?</sup>|<ol class="references".*?</ol>', "", s, flags=re.S)
    s = re.sub(r"<br\s*/?>|</?p>|</?div[^>]*>|</?center>|</?t[dr][^>]*>|</?table[^>]*>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")
    s = re.sub(r"\[p\.\s*\d+\s*modifica\]", " ", s)
    return [l.strip() for l in s.split("\n") if l.strip()]


CYR = str.maketrans("АВЕКМНОРСТХаеорсхуІіЁё", "ABEKMHOPCTXaeopcxyIiEe")  # Cyrillic look-alikes in the transcription


def chapter(fn):
    """{verse: text}; a verse number may also stand inside a line ("Davidde. 6 U re Davidde"); a verse whose
    number was lost in the transcription is left out with the verse before it."""
    L = [l.translate(CYR) for l in lines(open(fn, encoding="utf-8").read())]
    i = next(k for k, l in enumerate(L) if re.fullmatch(r"(?i)cap\.?\s+[IVXL]+\.?", l))
    text = " ".join(L[i + 1:])
    out, v, pos = {1: ""}, 1, 0
    for m in re.finditer(r"(?<![\w,])(\d{1,3})\s+(?=[^\W\d])", text):
        n = int(m[1])
        if v < n <= v + 3:
            out[v] += text[pos:m.start()]
            v, pos = n, m.end()
            out[v] = ""
    out[v] += text[pos:]
    out = {k: re.sub(r"\s+", " ", t).strip() for k, t in out.items()}
    for k in [k for k in range(2, max(out)) if k not in out]:
        out.pop(k - 1, None)
    return out


def main():
    d = DATA / "ligure/bonaparte-matteo"
    raw = d / "raw"
    if "--download" in sys.argv:
        download(raw)
        return
    it, en = bible(raw, "ita1885"), bible(raw, "eng-kjv")
    rows = []
    for fn in sorted((raw / "chapters").glob("*.html")):
        c = int(fn.stem)
        ch = chapter(fn)
        print(c, len(ch), "verses", file=sys.stderr)
        for v, t in sorted(ch.items()):
            ks = diodati_keys(c, v)
            if not t or not all(k in it for k in ks):
                continue
            t = recase(t)
            r = len(t) / len(" ".join(it[k] for k in ks))
            if not 0.5 <= r <= 2:  # a verse boundary placed elsewhere
                continue
            for pivot, ref in (("it", it), ("en", en)):
                if all(k in ref for k in ks):
                    rows.append(("lij", t, pivot, " ".join(ref[k] for k in ks), "", 0, f"MAT-{c}"))
    write(d, rows)


main()
