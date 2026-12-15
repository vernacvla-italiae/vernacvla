"""Ra Gerusalemme deliverâ (Genova, Tarigo, 1755): Tasso's poem translated into Genoese octave by octave by
Steva de Franchi, Ambrœuxo Conti, Gaitan Gallin and others, from lij.wikisource, aligned by stanza number with
Tasso's Italian from it.wikisource ("Gerusalemme liberata", Firenze 1823 edition); the argument printed before
each canto is a pair too. Run with --download first."""
import gzip, html, json, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

DATA = pathlib.Path(__file__).resolve().parents[2] / "data"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ROMAN = dict(I=1, V=5, X=10, L=50, C=100)
LIJ = ["Canto Primmo"] + [f"Canto {r}." for r in "II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX".split()]
IT = ("primo secondo terzo quarto quinto sesto settimo ottavo nono decimo undicesimo dodicesimo tredicesimo "
      "quattordicesimo quindicesimo sedicesimo diciassettesimo diciottesimo diciannovesimo ventesimo").split()


def get(url):
    time.sleep(1.1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def parse(wiki, page):
    q = dict(action="parse", page=page, prop="text", format="json", formatversion=2)
    return json.loads(get(f"https://{wiki}.wikisource.org/w/api.php?" + urllib.parse.urlencode(q)))["parse"]["text"]


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    for n, (a, b) in enumerate(zip(LIJ, IT), 1):
        for wiki, page in (("lij", f"Ra Gerusalemme deliverâ/{a}"), ("it", f"Gerusalemme liberata/Canto {b}")):
            fn = raw / f"{wiki}{n:02d}.html.gz"
            if not fn.exists():
                fn.write_bytes(gzip.compress(parse(wiki, page).encode("utf-8")))


def roman(s):
    n = 0
    for a, b in zip(s, s[1:] + " "):
        n += -ROMAN[a] if ROMAN.get(b, 0) > ROMAN[a] else ROMAN[a]
    return n


def lines(s):
    s = s[s.find("prp-pages-output"):]
    s = re.sub(r"<style.*?</style>|<link[^>]*>", "", s, flags=re.S)
    s = re.sub(r'<span class="numeropagina.*?</span></span></span>', "", s, flags=re.S)
    s = re.sub(r'<span class="numeroriga"[^>]*>\d+</span>', "", s)
    s = re.sub(r'<sup[^>]*class="reference".*?</sup>|<ol class="references".*?</ol>|<div class="reflist.*', "", s, flags=re.S)
    s = re.sub(r"<br\s*/?>|</?p>|</?div[^>]*>|</?t[dr][^>]*>|</?table[^>]*>", "\n", s)
    s = re.sub(r'(<span class="dropinitial"[^>]*>|<span style="font-size: xxx-large[^>]*>)(\w)</span>', r"\2", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")
    return [l.strip() for l in s.split("\n") if l.strip()]


def stanzas(fn):
    """{stanza: text}; 0 is the argument. Stanza 1 has no number: it is the last 8 verse lines before stanza 2."""
    out, head, cur = {}, [], None
    for l in lines(gzip.decompress(fn.read_bytes()).decode("utf-8")):
        m = re.fullmatch(r"(\d+)\.?|([IVXLC]+)\.", l)
        if m:
            cur = int(m[1]) if m[1] else roman(m[2])
            out[cur] = []
        elif re.fullmatch(r"(?i:argo?mento|canto\s+\w+)\.?|\W*|[A-ZÂÊÎÔÛ' .,]{3,}", l) or re.search(r"(?i)tradûto|lengua zeneize|arcadi", l):
            continue  # headings of the canto
        elif cur is None:
            head.append(l)
        else:
            out[cur].append(l)
    if len(head) >= 16:
        out[0], out[1] = head[-16:-8], head[-8:]
    return {k: " ".join(v) for k, v in out.items() if 7 <= len(v) <= 9}


def words(s):
    w = re.sub(r"[^a-zà-ÿ ]", " ", s.lower()).split()
    return {x for x in w if len(x) > 3} | {x[:4] for x in w if len(x) > 3}


def sim(a, b):
    A, B = words(a), words(b)
    return len(A & B) / max(1, min(len(A), len(B)))


def offsets(a, b):
    """{stanza: offset}: the translators sometimes merged or split a stanza, so the numbers drift (canto XVI).
    The offset of a stanza is the one most stanzas within 4 of it prefer by shared word stems, if 5 of 9 agree."""
    ks = sorted(a)
    best = {}
    for k in ks:
        sc = {d: sim(a[k], b[k + d]) for d in range(-3, 4) if k + d in b}
        best[k] = max(sc, key=lambda d: (sc[d], d == 0)) if sc else 0
    out = {}
    for i, k in enumerate(ks):
        votes = [best[j] for j in ks[max(0, i - 4):i + 5]]
        d = max(set(votes), key=votes.count)
        out[k] = d if votes.count(d) >= 5 else 0
    change = [k for i, k in enumerate(ks[1:], 1) if out[k] != out[ks[i - 1]]]
    return {k: d for k, d in out.items() if all(abs(k - c) > 4 for c in change)}  # the drift point is not exact


def main():
    d = DATA / "ligure/gerusalemme-zeneize"
    raw = d / "raw"
    if "--download" in sys.argv:
        download(raw)
        return
    rows = []
    for n in range(1, 21):
        a, b = stanzas(raw / f"lij{n:02d}.html.gz"), stanzas(raw / f"it{n:02d}.html.gz")
        off = offsets(a, b)
        pairs = [(k, k + off[k]) for k in sorted(a) if k in off and k + off[k] in b and (k == 0) == (k + off[k] == 0)]
        print("canto", n, "lij", len(a), "it", len(b), "paired", len(pairs), "shifted", sum(x != y for x, y in pairs), file=sys.stderr)
        rows += [("lij", a[x], "it", b[y], "", 0, f"canto{n:02d}-{y}") for x, y in pairs]
    write(d, rows)


if __name__ == "__main__":
    main()
