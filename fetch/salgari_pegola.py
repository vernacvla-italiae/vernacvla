"""Salgari's Le novelle marinaresche di Mastro Catrame (1894) in Venetian, "Łe novełe marinare de Mastro Pégoła",
a free translation by the vec.wikisource user Penełón (GIVM/DECA spelling, CC BY-SA 4.0), aligned with Salgari's
Italian on it.wikisource. Only the frame story and the first tale are translated so far (2 of 13 chapters); the
script takes every chapter that exists on both sides, so a later run picks up new ones.

The translation follows the original paragraph by paragraph but is free inside the paragraph, so the sentences
are aligned by the Dice coefficient of their character trigrams (accents removed), as in fetch/pinochio_anpezan.py,
and a bead is kept only if that coefficient is at least 0.3 and the lengths differ by less than a factor 2.

    python fetch/salgari_pegola.py <data> [--download]

--download stores the rendered HTML of each chapter (one request a second) in raw/, gzipped.
clean=0, group = chapter.
"""
import functools, gzip, html, json, re, sys, time, pathlib, unicodedata, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import sentences

MIN = 0.3
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
VEC = "Tradusión: Łe novełe marinare de Mastro Pegoła/"
ITA = "Le novelle marinaresche di Mastro Catrame/"
CHAPTERS = [  # (Venetian subpage, Italian subpage)
    ("Un lóvo de mar", "Un lupo di mare"), ("El vaseło małedeto", "Il vascello maledetto"),
    ("El pasajo de ła łinia", "Il passaggio della linea"), ("Ła canpana de ł'ingleze", "La campana dell'inglese"),
    ("Ła croze de Sałomón", "La croce di Salomone"), ("I fantazmi de i mari de'l nord", "I fantasmi dei mari del Nord"),
    ("I foghi misteriozi", "I fuochi misteriosi"), ("El vaseło de i sorze", "Il vascello dei topi"),
    ("Łe sirene", "Le sirene"), ("El biso marìn", "Il serpente marino"), ("I bisati indevizà", "Le murene"),
    ("Ła nave-tonba so'l mar de bronsa", "La nave-feretro sul mare ardente"),
    ("Ł'aparisión de'l naufrago", "L'apparizione del naufrago"),
]
D = data_dir() / "veneto" / "salgari-pegola"


def get(site, title):
    q = urllib.parse.urlencode({"action": "parse", "page": title, "prop": "text", "format": "json", "formatversion": 2})
    req = urllib.request.Request(f"https://{site}/w/api.php?" + q, headers=UA)
    time.sleep(1)
    d = json.loads(urllib.request.urlopen(req, timeout=120).read())
    return d["parse"]["text"] if "parse" in d else None


if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for c, (v, i) in enumerate(CHAPTERS):
        for k, site, t in (("vec", "vec.wikisource.org", VEC + v), ("it", "it.wikisource.org", ITA + i)):
            f = D / "raw" / f"{k}-{c:02d}.html.gz"
            if not f.exists():
                s = get(site, t)
                if not s:  # not translated yet: no need for the Italian
                    break
                f.write_bytes(gzip.compress(s.encode()))


def paragraphs(f):
    s = gzip.decompress(f.read_bytes()).decode()
    s = re.sub(r"<style.*?</style>|<sup[^>]*class=\"reference\".*?</sup>|<ol class=\"references\".*?</ol>", "", s, flags=re.S)
    s = re.sub(r'<span[^>]*class="[^"]*numeropagina[^"]*".*?</span>', "", s, flags=re.S)
    s = re.sub(r'<div[^>]*(?:id="box_intestazione"|class="[^"]*(?:intestazion|quality)[^"]*").*?</div>', "", s, flags=re.S)
    out = []
    for p in re.findall(r"<p>(.*?)</p>", s, flags=re.S):
        t = html.unescape(re.sub(r"<[^>]+>", "", p)).replace("\xa0", " ")
        t = re.sub(r"\[p\.\s*\d+\s*modifica\]|\[\d+\]", " ", t)
        t = " ".join(t.split())
        if t and "dc:" not in t and not re.fullmatch(r"[\W\d]*", t):
            out.append(t)
    return out


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower().replace("ł", "l"))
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


rows = []
for c, (v, _) in enumerate(CHAPTERS):
    fa, fb = D / "raw" / f"vec-{c:02d}.html.gz", D / "raw" / f"it-{c:02d}.html.gz"
    if not (fa.exists() and fb.exists()):
        continue
    sa = [x for p in paragraphs(fa) for x in sentences(p)]
    sb = [x for p in paragraphs(fb) for x in sentences(p)]
    for x, y in lexalign(sa, sb):
        if dice(x, y) >= MIN and 0.5 <= len(x) / len(y) <= 2:
            rows.append(("vec", x.strip(" —-―"), "it", y.strip(" —-―"), "", 0, f"cap-{c + 1}"))
write(D, rows)
