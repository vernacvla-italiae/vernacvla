"""Luigi Pirandello, Liolà: the comedy in the Sicilian of Agrigento (1916) and the author's own Italian translation,
printed facing it ("la traduzione della commedia in una lingua italiana che vuol serbare fin dove è possibile un
certo colore ... del vernacolo nativo", Avvertenza), from the transcription of Maschere nude II (Mondadori, 1965)
on it.wikisource, where each act is a page in Sicilian (Prim'attu ...) and one in Italian (Atto I ...).

    python fetch/pirandello_liola.py [<data>] [--download]

The lines of the two versions are aligned act by act with a dynamic programme that pairs only lines of the same
character (the names differ: Zâ Cruci is Zia Croce, Gnà Càrmina is La Moscardina, Nedda is Nela) and prefers
lines of similar length. The Italian is a free rendering, with lines added, cut or moved, so a pair is kept only
if the two lines share enough of their letter trigrams once the Sicilian vowels are mapped onto the Italian
(u -> o, i -> e, dd -> ll), and if their lengths are close. Stage directions in parentheses are removed.
clean=0; group = liola-<act>."""
import gzip, html, json, re, sys, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
ACTS = [("Prim'attu", "Atto I"), ("Secunn'attu", "Atto II"), ("Terz'attu", "Atto III")]
SPEAKER = {"zâ cruci": "croce", "zâ croci": "croce", "zia croce": "croce", "don simuni": "simone",
           "zio simone": "simone", "gnà càrmina": "moscardina", "la moscardina": "moscardina", "gnà gesa": "gesa",
           "nedda": "nela", "donna mita": "mita", "donna nita": "mita", "zâ ninfa": "ninfa", "zia ninfa": "ninfa",
           "paliddu": "pallino", "caliddu": "calicchio", "tiniddu": "tinino"}
MIN_SIM = 0.22
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "siciliano/pirandello-liola"
RAW = OUT / "raw"


def fname(title):
    return RAW / (re.sub(r"\W", "", title) + ".html.gz")


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for t in (t for pair in ACTS for t in pair):
        if fname(t).exists():
            continue
        time.sleep(1)
        url = "https://it.wikisource.org/w/api.php?" + urllib.parse.urlencode(
            {"action": "parse", "page": f"Liolà/{t}", "prop": "text", "format": "json", "formatversion": 2})
        data = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120).read())
        fname(t).write_bytes(gzip.compress(data["parse"]["text"].encode("utf-8")))


def turns(title):
    """[(character, line)] of one act."""
    t = gzip.decompress(fname(title).read_bytes()).decode("utf-8")
    t = re.sub(r"<style.*?</style>", "", t, flags=re.S)
    t = re.sub(r"<br ?/?>|</p>|</div>|</dd>|</dt>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    t = re.sub(r"\[p\.\s*\d+\s*modifica\]", " ", t.replace("\xa0", " "))
    out = []
    for line in t.split("\n"):
        m = re.match(r"^([A-ZÀ-Ü][\wàâûèéìíòóù’']*(?: [\wàâûèéìíòóù’']+){0,2})\s*(\([^)]*\))?\.\s+(.*)", line.strip())
        if m:
            sp = m[1].lower()
            text = re.sub(r"\s*\([^)]*\)\s*", " ", m[3])
            text = re.sub(r"\s+([.,!?;:])", r"\1", text)
            out.append((SPEAKER.get(sp, sp), re.sub(r"\s+", " ", text).strip(" .") + ("." if text.rstrip().endswith(".") else "")))
    return out


def ratio(a, b):
    la, lb = len(a) + 10, len(b) + 10
    return min(la, lb) / max(la, lb)


def align(A, B):
    """Pairs (i, j) of a monotone alignment that maximises the matched lines of the same character."""
    n, m = len(A), len(B)
    S = [[0.0] * (m + 1) for _ in range(n + 1)]
    P = [[None] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            if i == 0 and j == 0:
                continue
            best = (-1e9, None)
            if i and j and A[i - 1][0] == B[j - 1][0]:
                best = (S[i - 1][j - 1] + 1 + ratio(A[i - 1][1], B[j - 1][1]) + sim(A[i - 1][1], B[j - 1][1]), "d")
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


_G = {}


def grams(s):
    if s not in _G:
        t = unicodedata.normalize("NFD", s.lower())
        t = re.sub(r"[^a-z ]", " ", "".join(c for c in t if not unicodedata.combining(c)))
        t = t.replace("u", "o").replace("i", "e").replace("dd", "ll")
        _G[s] = {w[k:k + 3] for w in (f" {x} " for x in t.split()) for k in range(len(w) - 2)}
    return _G[s]


def sim(a, b):
    A, B = grams(a), grams(b)
    return len(A & B) / max(1, len(A | B))


def rows():
    for k, (scn, ita) in enumerate(ACTS, 1):
        A, B = turns(scn), turns(ita)
        n = 0
        for i, j in align(A, B):
            a, b = A[i][1], B[j][1]
            if sim(a, b) >= MIN_SIM and ratio(a, b) >= 0.6 and len(a.split()) >= 2:
                n += 1
                yield "scn", a, "it", b, "", 0, f"liola-{k}"
        print(scn, len(A), ita, len(B), "kept", n, file=sys.stderr)


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(OUT, rows())
