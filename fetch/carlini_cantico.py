"""The Song of Songs in modern Genoese by Rico Carlini ("O Càntico di Càntichi", lij.wikisource, reproduced
there with the translator's permission), aligned with the Italian Riveduta 1927 (ebible.org ita1927, public
domain). carlini_bibbia.py leaves this book out because the translation has no verse numbers; here each of
its 8 chapters (a line '''N''') is aligned with the verses of the same chapter clause by clause (Gale and
Church, fetch/_align.py), the clauses merged into chunks that end a sentence on both sides, and a chunk is
kept only if the two sides share enough character trigrams (as in lij_wikisource_varie.py) and the
Italian is 0.82 to 1.35 times as long as the Genoese (outside, a clause has slipped to the next chunk). The
translator's notes and section headings ("Dexidêio do spozòu.") are removed. clean=0, group = SNG-chapter.

    python fetch/carlini_cantico.py <data> [--download]
"""
import functools, gzip, html, io, json, re, sys, time, unicodedata, urllib.parse, urllib.request, zipfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import align_chunks

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "ligure" / "carlini-cantico"
RAW = D / "raw"
TITLE = "O Càntico di Càntichi"
MIN_DICE = 0.2
RATIO = (0.82, 1.35)     # len(ref)/len(text): the Riveduta runs ~1.1; outside, a clause is shifted


def get(url):
    time.sleep(1.1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    q = dict(action="parse", page=TITLE, prop="wikitext", format="json", formatversion=2)
    w = json.loads(get("https://lij.wikisource.org/w/api.php?" + urllib.parse.urlencode(q)))["parse"]["wikitext"]
    (RAW / "SNG.wiki.gz").write_bytes(gzip.compress(w.encode()))
    z = zipfile.ZipFile(io.BytesIO(get("https://ebible.org/Scriptures/ita1927_vpl.zip")))
    name = next(n for n in z.namelist() if n.endswith("_vpl.txt"))
    keep = [l for l in z.read(name).decode("utf-8-sig").splitlines() if l.startswith("SOL ")]
    (RAW / "ita1927_SOL.txt").write_text("\n".join(keep) + "\n", encoding="utf-8")


def chapters():
    """{chapter: Genoese text}."""
    w = gzip.decompress((RAW / "SNG.wiki.gz").read_bytes()).decode()
    w = w[w.find("}}", w.find("{{header")) + 2:]
    w = re.sub(r"<ref[^>]*/>|<ref.*?</ref>", "", w, flags=re.S)
    w = re.sub(r"\[\[Categor[^\]]*\]\]|</?poem>|</?div[^>]*>|<br\s*/?>|\{\{[^{}]*\}\}", "\n", w)
    out, c = {}, 0
    for line in w.splitlines():
        line = line.strip().lstrip(":").strip()
        m = re.fullmatch(r"'''(\d+)'''", line)
        if m:
            c = int(m[1])
            continue
        if not line or re.fullmatch(r"'''[^']*'''", line) or not c:
            continue                                   # section headings
        line = html.unescape(line.replace("'''", "").replace("''", "").replace("¬", ""))
        out[c] = out.get(c, "") + " " + line
    return {c: " ".join(t.split()) for c, t in out.items()}


def italian():
    out = {}
    for l in (RAW / "ita1927_SOL.txt").read_text(encoding="utf-8").splitlines():
        m = re.match(r"SOL (\d+):(\d+) (.*)", l)
        if m:
            out[int(m[1])] = out.get(int(m[1]), "") + " " + re.sub(r"\(H\d+-\d+\)\s*", "", m[3]).replace("[", "").replace("]", "").strip()
    return out


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = " ".join(re.sub(r"[^a-z ]", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())
    return {t[i:i + 3] for i in range(len(t) - 2)}


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    lij, it = chapters(), italian()
    print({c: (len(lij[c]), len(it.get(c, ""))) for c in lij}, file=sys.stderr)
    rows = []
    for c in sorted(lij):
        if c not in it:
            continue
        for x, y in align_chunks(lij[c], it[c], max_len=250):
            if dice(x, y) >= MIN_DICE and RATIO[0] <= len(y) / len(x) <= RATIO[1]:
                rows.append(("lij", x, "it", y, "", 0, f"SNG-{c}"))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")
