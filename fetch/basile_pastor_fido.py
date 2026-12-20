"""Battista Guarini, Il pastor fido (1590), in the Neapolitan of Domenico Basile, Il pastor fido in lingua
napolitana (Napoli, 1628), from the Project Gutenberg transcription (eBook 17835, from the Gallica scan), aligned
with Guarini's Italian in the Laterza edition (ed. G. Brognoligo, 1914) transcribed on it.wikisource.

    python fetch/basile_pastor_fido.py [<data>] [--download]

The two versions have the same acts and scenes, and the speeches of a scene are aligned with a dynamic programme
that pairs only speeches of the same character (Basile writes Siruio for Silvio, Mertillo for Mirtillo, Argasto
for Ergasto, and abbreviates the names in many ways) and prefers speeches of similar length. Basile says he has
"agghiunto, e mancato" (added and cut), so a long speech is split into clause chunks that end a sentence on both
sides (_align.align_chunks), and a pair is kept only if the two sides share enough letter trigrams once the
Neapolitan spelling is brought near the Italian (u for v, the old "nc"/"ng" clitics, final vowels dropped) and if
their lengths are close. Spelling is the 1628 one (u for v, "nge", "chiù"), as in the edition.
clean=0; group = pastorfido-<act>-<scene>."""
import gzip, html, json, re, sys, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402
from _align import align_chunks  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
GUTENBERG = "https://www.gutenberg.org/cache/epub/17835/pg17835.txt"
ACTS = ["primo", "secondo", "terzo", "quarto", "quinto"]
WS = "Il pastor fido (Laterza, 1914)/Atto {}"
# Neapolitan speaker label (lowercase, without the dot) -> Italian character
NAP = {"sir": "silvio", "si": "silvio", "siruio": "silvio", "lin": "linco", "mer": "mirtillo", "mert": "mirtillo",
       "mir": "mirtillo", "erg": "ergasto", "er": "ergasto", "arg": "ergasto", "ar": "ergasto", "cor": "corisca",
       "corisca": "corisca", "co": "corisca", "tit": "titiro", "ti": "titiro", "mo": "montano", "mon": "montano",
       "sat": "satiro", "satero": "satiro", "dor": "dorinda", "do": "dorinda", "lup": "lupino", "lu": "lupino",
       "lupino": "lupino", "am": "amarilli", "ch": "coro", "nic": "nicandro", "car": "carino", "ca": "carino",
       "mes": "messo", "mis": "messo", "dam": "dameta", "da": "dameta", "tir": "tirenio", "vra": "uranio"}
MIN_SIM = 0.12
MAX_SPEECH = 350
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "napoletano/basile-pastor-fido"
RAW = OUT / "raw"


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120).read()


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    if not (RAW / "pg17835.txt.gz").exists():
        (RAW / "pg17835.txt.gz").write_bytes(gzip.compress(get(GUTENBERG)))
    for a in ACTS:
        f = RAW / f"atto-{a}.html.gz"
        if not f.exists():
            url = "https://it.wikisource.org/w/api.php?" + urllib.parse.urlencode(
                {"action": "parse", "page": WS.format(a), "prop": "text", "format": "json", "formatversion": 2})
            f.write_bytes(gzip.compress(json.loads(get(url))["parse"]["text"].encode("utf-8")))


SCENE = re.compile(r"^\s*SCENA\s+[A-ZÀ-Ü]+\.?\s*$")
ACT = re.compile(r"^\s*ATTO\s+[A-ZÀ-Ü]+\.?\s*$")


def speeches(lines, label, names):
    """[[(speaker, text)] per scene] of one act; label is the regex of a speech head, names maps its speaker."""
    scenes, cur = [], None
    for line in lines:
        if SCENE.match(line):
            scenes.append([])
            cur = None
            continue
        if not scenes or not line.strip():
            continue
        m = label.match(line)
        if m:
            sp = names(m[1])
            cur = [sp, m[2].strip()] if sp else None
            if cur:
                scenes[-1].append(cur)
        elif cur is not None:
            cur[1] += " " + line.strip()
    return [[(s, re.sub(r"\s+", " ", t).strip()) for s, t in sc if t.strip()] for sc in scenes]


def nap_acts():
    t = gzip.decompress((RAW / "pg17835.txt.gz").read_bytes()).decode("utf-8").replace("\r", "")
    t = t[t.index("ATTO PRIMMO"):t.index("*** END")]
    acts, cur = [], None
    for line in t.split("\n"):
        if ACT.match(line):
            acts.append([])
            continue
        acts[-1].append(line)
    label = re.compile(r"^([A-Z][a-z]{0,6})\.\s+(.*)")
    return [speeches(a, label, lambda s: NAP.get(s.lower())) for a in acts]


def it_act(a):
    t = gzip.decompress((RAW / f"atto-{a}.html.gz").read_bytes()).decode("utf-8")
    t = re.sub(r"<style.*?</style>", "", t, flags=re.S)
    t = re.sub(r'<span class="pagenum.*?</span>', "", t, flags=re.S)
    t = re.sub(r"<br ?/?>|</p>|</div>|</dd>|</dt>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")
    t = re.sub(r"\[p\.\s*\d+\s*modifica\]|\{\{|\}\}", " ", t)
    label = re.compile(r"^\s*([A-Z][a-zà-ü]+(?: [a-z]+)?)\.\s+(.*)")
    known = set(NAP.values())
    return speeches(t.split("\n"), label, lambda s: (s.lower().split()[0] if s.lower().split()[0] in known else None))


def ratio(a, b):
    la, lb = len(a) + 10, len(b) + 10
    return min(la, lb) / max(la, lb)


_G = {}


def grams(s):
    if s not in _G:
        t = unicodedata.normalize("NFD", s.lower())
        t = re.sub(r"[^a-z ]", " ", "".join(c for c in t if not unicodedata.combining(c)))
        t = re.sub(r"\bn(?=[bcdfgmpstvz])", "in", t).replace("v", "u").replace("j", "i").replace("chi", "pi")
        t = re.sub(r"([bcdfglmnprstvz])\1", r"\1", t)
        words = [re.sub(r"[aeiou]$", "", w) if len(w) > 3 else w for w in t.split()]
        _G[s] = {w[k:k + 3] for w in (f" {x} " for x in words) for k in range(len(w) - 2)}
    return _G[s]


def sim(a, b):
    A, B = grams(a), grams(b)
    return len(A & B) / max(1, len(A | B))


def align(A, B):
    """Pairs (i, j) of a monotone alignment of the speeches of one scene, same character only."""
    n, m = len(A), len(B)
    S = [[0.0] * (m + 1) for _ in range(n + 1)]
    P = [[None] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            if i == 0 and j == 0:
                continue
            best = (-1e9, None)
            if i and j and A[i - 1][0] == B[j - 1][0]:
                best = (S[i - 1][j - 1] + 1 + ratio(A[i - 1][1], B[j - 1][1]) + 2 * sim(A[i - 1][1], B[j - 1][1]), "d")
            if i and S[i - 1][j] - 0.2 > best[0]:
                best = (S[i - 1][j] - 0.2, "u")
            if j and S[i][j - 1] - 0.2 > best[0]:
                best = (S[i][j - 1] - 0.2, "l")
            S[i][j], P[i][j] = best
    i, j, out = n, m, []
    while i or j:
        p = P[i][j]
        if p == "d":
            out.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif p == "u":
            i -= 1
        else:
            j -= 1
    return out[::-1]


def keep(a, b):
    return sim(a, b) >= MIN_SIM and ratio(a, b) >= 0.55 and len(a.split()) >= 3


def rows():
    nap = nap_acts()
    for k, a in enumerate(ACTS):
        N, I = nap[k], it_act(a)
        if len(N) != len(I):
            print(f"act {a}: {len(N)} Neapolitan scenes, {len(I)} Italian; skipped", file=sys.stderr)
            continue
        kept = 0
        for s, (A, B) in enumerate(zip(N, I), 1):
            for i, j in align(A, B):
                x, y = A[i][1], B[j][1]
                chunks = [(x, y)] if max(len(x), len(y)) <= MAX_SPEECH else align_chunks(x, y, 250)
                for cx, cy in chunks:
                    if keep(cx, cy):
                        kept += 1
                        yield "nap", cx, "it", cy, "", 0, f"pastorfido-{k + 1}-{s}"
        print(f"act {a}: {len(N)} scenes, {sum(map(len, N))}/{sum(map(len, I))} speeches, kept {kept}", file=sys.stderr)


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(OUT, rows())
