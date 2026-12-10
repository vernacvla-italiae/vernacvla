"""Manzoni's "miracolo delle noci" (Promessi sposi, ch. III) in 18 dialect versions, from C. Trabalza, Dal dialetto
alla lingua (1917, it.wikisource, public domain; transcription CC BY-SA), aligned with the Italian by sentence chunks.
Run with --download first."""
import html, json, re, sys, time, unicodedata, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import LOOSE, _cost

BASE = "Dal dialetto alla lingua/Appendice"
LANG = {  # version: code (the footnote of each page names the town)
    "abruzzese": "abr", "calabrese": "cal", "corsa": "cos", "emiliano-romagnola": "eml", "friulana": "fur",
    "ligure": "lij", "lombarda": "lmo", "lombardo-alpina": "lmo", "marchigiana": "cit", "napoletana": "nap",
    "piemontese": "pms", "pugliese": "sal", "romanesca": "cit", "sarda": "srd", "siciliana": "scn",
    "triestina": "vec", "umbra": "cit", "veneta": "vec",
}


def get(url, tries=5):
    time.sleep(1)
    req = urllib.request.Request(url, headers={"User-Agent": "vernacvla/0.1 (https://github.com/vernacvla-italiae; research corpus)"})
    try:
        return urllib.request.urlopen(req, timeout=120).read()
    except urllib.error.HTTPError as e:
        if e.code != 429 or not tries:
            raise
        time.sleep(30)
        return get(url, tries - 1)


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    for name in ["italiano"] + list(LANG):
        fn = raw / f"{name}.html"
        if not fn.exists():
            page = BASE if name == "italiano" else f"{BASE}/Versione {name}"
            q = urllib.parse.urlencode(dict(action="parse", page=page, prop="text", format="json", formatversion=2))
            fn.write_text(json.loads(get("https://it.wikisource.org/w/api.php?" + q))["parse"]["text"], encoding="utf-8")


def text(fn):
    """The story, from the opening « to the closing », without page numbers and footnote calls."""
    s = open(fn, encoding="utf-8").read()
    s = re.sub(r"<style.*?</style>|<link[^>]*>", "", s, flags=re.S)
    s = s[s.find("prp-pages-output"):]
    s = re.sub(r'<sup[^>]*class="reference".*?</sup>|<ol class="references".*?</ol>', "", s, flags=re.S)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("\xa0", " ")
    s = re.sub(r"\[\s*p\.\s*\d+\s*modifica\s*\]", " ", s)
    s = s[s.index("«") + 1:s.rindex("»")]
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


# clauses end at . ! ? ; : and before a dialogue dash
CLAUSE = re.compile(r"(?<=[.!?;:])\s+|\s+(?=—)")
FINAL = re.compile(r"[.!?»”\"')]$")
SIM = 20  # weight of the cognate similarity against the length cost


def grams(s):
    """Letter trigrams of the text without accents and double consonants: dialect and Italian share many cognates."""
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if c.isalpha() or c == " ")
    s = re.sub(r"(.)\1", r"\1", s)
    return {s[i:i + 3] for i in range(len(s) - 2) if " " not in s[i:i + 3]}


def dice(a, b):
    A, B = grams(a), grams(b)
    return 2 * len(A & B) / (len(A) + len(B)) if A and B else 0.0


def align(a, b):
    """Gale-Church over clauses, with the length cost lowered by the trigram similarity of the two sides."""
    c = sum(map(len, b)) / sum(map(len, a))
    n, m, inf = len(a), len(b), float("inf")
    D = [[inf] * (m + 1) for _ in range(n + 1)]
    B = [[None] * (m + 1) for _ in range(n + 1)]
    D[0][0] = 0.0
    for i in range(n + 1):
        for j in range(m + 1):
            for di, dj in LOOSE:
                if (di or dj) and i >= di and j >= dj and D[i - di][j - dj] < inf:
                    xa, xb = " ".join(a[i - di:i]), " ".join(b[j - dj:j])
                    v = D[i - di][j - dj] + _cost(len(xa), len(xb), c, (di, dj), LOOSE)
                    v -= SIM * dice(xa, xb) if di and dj else 0
                    if v < D[i][j]:
                        D[i][j], B[i][j] = v, (di, dj)
    out, i, j = [], n, m
    while i or j:
        di, dj = B[i][j]
        out.append((a[i - di:i], b[j - dj:j]))
        i, j = i - di, j - dj
    return out[::-1]


def chunks(ta, tb):
    """Aligned clauses merged into chunks that end a sentence on both sides; an omission breaks the chunk."""
    xa, xb = [], []
    for ga, gb in align([x for x in CLAUSE.split(ta) if x], [x for x in CLAUSE.split(tb) if x]):
        if not ga or not gb:
            xa, xb = [], []
            continue
        xa, xb = xa + ga, xb + gb
        if FINAL.search(xa[-1]) and FINAL.search(xb[-1]):
            yield " ".join(xa), " ".join(xb)
            xa, xb = [], []
    if xa and xb:
        yield " ".join(xa), " ".join(xb)


def main():
    raw = data_dir() / "comuni/trabalza-noci/raw"
    if "--download" in sys.argv:
        download(raw)
        return
    it = text(raw / "italiano.html")
    rows = []
    for name, lang in LANG.items():
        pairs = list(chunks(text(raw / f"{name}.html"), it))
        rows += [(lang, a, "it", b, "", 1, name) for a, b in pairs]
        print(name, len(pairs), file=sys.stderr)
    write(raw.parent, rows)


if __name__ == "__main__":
    main()
