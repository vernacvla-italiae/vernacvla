"""Steva de Franchi, Commedie trasportæ da ro françeize in lengua zeneize (Genova, Carniglia, 1830):
the Genoese versions of three comedies of Molière (Le Médecin malgré lui, Le Mariage forcé, Les
Fourberies de Scapin), from the transcription on lij.wikisource
(Index:Comeddie.DeFranchi.1830.djvu, CC BY-SA), aligned speech by speech with the French originals
on fr.wikisource (Molière, édition Louandre 1910).

    python fetch/defranchi_moliere.py <data> [--download]

De Franchi (1702-1785) translates scene by scene and nearly speech by speech, renaming the characters
(Sganarelle is Tiburçio, Scapin is Monodda). The speeches of a play are aligned with those of the
French by dynamic programming over the whole play (beads 1-1, 1-2, 2-1, 1-0, 0-1), with a length cost
and, in a second pass, a cost for the speaker: the Genoese name of each French character is learnt
from the 1-1 beads of the first pass (the most frequent partner, if it is at least half of them).
Only 1-1 beads whose two speakers correspond and whose lengths are compatible are kept. Stage
directions in parentheses are removed on both sides, and speeches that De Franchi left in Italian
(a few characters speak Tuscan) are skipped.
--download fetches the 709 pages of the Genoese (one request per 50 pages, one a second) and the
French acts (one request a second) into raw/.
"""
import gzip, html, json, math, os, re, sys, time, urllib.parse, urllib.request
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "ligure", "defranchi-moliere")
LIJ, FR = os.path.join(D, "raw", "lij-pages.json.gz"), os.path.join(D, "raw", "fr-acts.json.gz")
MED = "Le Médecin malgré lui/Acte "
SCA = "Les Fourberies de Scapin/Édition Louandre, 1910/Acte "
PLAYS = {   # group: (djvu pages of the Genoese play, French pages)
    "mego-per-forsa": (range(11, 70), [MED + a for a in ("I", "II", "III")]),
    "mariezzo-per-forsa": (range(217, 266), ["Le Mariage forcé/Édition Louandre, 1910"]),
    "furbarie-de-monodda": (range(267, 350), [SCA + a for a in ("I", "II", "III")]),
}
# L'Avaro (pages 131-215) condenses L'Avare into three acts; aligned, about half of the pairs are
# wrong, so it is not used either.
# Ro ritorno non previsto (Regnard, pages 351-394) and Re preçiose ridicole (pages 396-438) are free
# adaptations with characters who speak Italian: aligned, they give too many wrong pairs, so not used.


def get(url):
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60))


if "--download" in sys.argv:
    os.makedirs(os.path.dirname(LIJ), exist_ok=True)
    pages = {}
    for a in range(1, 760, 50):
        titles = "|".join(f"Pagina:Comeddie.DeFranchi.1830.djvu/{i}" for i in range(a, a + 50))
        for p in get("https://lij.wikisource.org/w/api.php?action=query&prop=revisions&rvprop=content"
                     "&rvslots=main&format=json&formatversion=2&titles=" + urllib.parse.quote(titles))["query"]["pages"]:
            if "revisions" in p:
                pages[int(p["title"].rsplit("/", 1)[1])] = p["revisions"][0]["slots"]["main"]["content"]
        time.sleep(1)
    json.dump(pages, gzip.open(LIJ, "wt", encoding="utf-8"), ensure_ascii=False)
    acts = {}
    for t in sorted({t for _, fr in PLAYS.values() for t in fr}):
        acts[t] = get("https://fr.wikisource.org/w/api.php?action=parse&prop=text&format=json&redirects=1&page="
                      + urllib.parse.quote(t))["parse"]["text"]["*"]
        time.sleep(1)
    json.dump(acts, gzip.open(FR, "wt", encoding="utf-8"), ensure_ascii=False)

PAGES = {int(k): v for k, v in json.load(gzip.open(LIJ, "rt", encoding="utf-8")).items()}
ACTS = json.load(gzip.open(FR, "rt", encoding="utf-8"))


def tidy(s):
    s = re.sub(r"\([^()]*\)", " ", s)                     # stage directions
    s = s.replace("’", "'").replace("\u00a0", " ")
    s = re.sub(r"\s+", " ", s).strip(" -")
    return re.sub(r"\s+([,.;:!?])", r"\1", s)


def lij_speeches(rng):
    text = "\n".join(PAGES.get(i, "") for i in rng)
    text = re.sub(r"<noinclude>.*?</noinclude>|<ref[^>]*>.*?</ref>|<ref[^>]*/>", "", text, flags=re.S)
    text = re.sub(r"\[\[[^\]]*\]\]|<center>.*?</center>|<section[^>]*/>", "\n", text, flags=re.S)
    text = re.sub(r"\{\{Ec\|[^|}]*\|([^}]*)\}\}", r"\1", text)
    text = re.sub(r"\{\{(?:Sc|sc|Pt\|[^|}]*)\|([^}]*)\}\}", r"\1", text)
    text = re.sub(r"\{\{[^{}]*\}\}|<[^>]+>", " ", text)
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)    # words cut at a line end
    out = []
    for m in re.finditer(r"''\s*([A-ZÀ-Ý][\wçæœ'. ]{0,15}?)\.?\s*''\s*\.?(.*?)(?=''\s*[A-ZÀ-Ý][\wçæœ'. ]{0,15}?\.?\s*''|\Z)",
                         text, flags=re.S):
        who, said = m.group(1).strip(" ."), m.group(2)
        said = re.sub(r"''", "", said)
        said = re.sub(r"\b(?:ATTO|SCENA)\b.*", "", said, flags=re.S) if re.search(r"\bSCENA\b", said) else said
        out.append((who.lower()[:4], tidy(said)))
    return out


def fr_speeches(pages):
    out = []
    for t in pages:
        h = ACTS[t]
        h = re.sub(r'<span class="pagenum.*?</span>|<sup.*?</sup>|<style.*?</style>', "", h, flags=re.S)
        h = re.sub(r'<(span|div)[^>]*class="didascalie"[^>]*>.*?</\1>', " ", h, flags=re.S)
        h = re.sub(r'<h[1-6].*?</h[1-6]>', '<p class="cut">', h, flags=re.S)
        parts = re.split(r'<span class="personnage"[^>]*>(.*?)</span>', h)
        for who, body in zip(parts[1::2], parts[2::2]):
            body = body.split('<p class="cut">')[0]
            body = html.unescape(re.sub(r"<[^>]+>", " ", body))
            out.append((re.sub(r"\W+", " ", html.unescape(who)).strip().lower(), tidy(body)))
    return out


GEN = re.compile(r"[æœçâêîôû]|n-n|\b(?:ro|ra|ri|dro|dra|ninte|scì|sciô|ciù|l'è|mæ|tò|sò)\b", re.I)
ITA = re.compile(r"\b(?:il|della|dello|degli|delle|nel|nella|sono|questo|questa|quella|io|voglio|signore|"
                 r"egli|ella|siete|sei|lo|gli|una|uno|non è)\b", re.I)


def genoese(s):
    g, i = len(GEN.findall(s)), len(ITA.findall(s))
    return i == 0 if len(s) < 40 else g >= 1 and g >= i


def align(a, b, spk=None):
    """a, b: lists of (speaker, text); returns the 1-1 beads (i, j)."""
    la = [len(t) for _, t in a]
    lb = [len(t) for _, t in b]
    n, m = len(a), len(b)
    INF = float("inf")
    cost = [[INF] * (m + 1) for _ in range(n + 1)]
    back = [[None] * (m + 1) for _ in range(n + 1)]
    cost[0][0] = 0.0

    def lc(x, y):
        return 2.0 * abs(math.log((x + 15) / (y + 15)))

    def sc(i, j):
        if spk is None:
            return 0.0
        g = spk.get(b[j][0])
        return 0.0 if g is None else (-0.6 if g == a[i][0] else 1.5)

    for i in range(n + 1):
        for j in range(m + 1):
            c = cost[i][j]
            if c == INF:
                continue
            steps = []
            if i < n and j < m:
                steps.append((1, 1, lc(la[i], lb[j]) + sc(i, j)))
            if i < n:
                steps.append((1, 0, 2.2))
            if j < m:
                steps.append((0, 1, 2.2))
            if i + 1 < n and j < m:
                steps.append((2, 1, 0.9 + lc(la[i] + la[i + 1], lb[j])))
            if i < n and j + 1 < m:
                steps.append((1, 2, 0.9 + lc(la[i], lb[j] + lb[j + 1])))
            for di, dj, s in steps:
                if c + s < cost[i + di][j + dj]:
                    cost[i + di][j + dj] = c + s
                    back[i + di][j + dj] = (di, dj)
    beads, i, j = [], n, m
    while i or j:
        di, dj = back[i][j]
        i, j = i - di, j - dj
        if (di, dj) == (1, 1):
            beads.append((i, j))
    return beads[::-1]


rows = []
for group, (rng, frp) in PLAYS.items():
    a, b = lij_speeches(rng), fr_speeches(frp)
    first = align(a, b)
    pairs = defaultdict(Counter)
    for i, j in first:
        pairs[b[j][0]][a[i][0]] += 1
    spk = {}
    for f, c in pairs.items():
        g, k = c.most_common(1)[0]
        if k >= 3 and k >= sum(c.values()) / 2:
            spk[f] = g
    beads = align(a, b, spk)
    kept = 0
    for i, j in beads:
        (ga, ta), (fb, tb) = a[i], b[j]
        if spk.get(fb) != ga or not ta or not tb or not genoese(ta):
            continue
        r = (len(ta) + 10) / (len(tb) + 10)
        if not 0.5 <= r <= 2.0:
            continue
        rows.append(("lij", ta.lstrip(" .,;:)"), "fr", tb.lstrip(" .,;:)"), "", 0, group))
        kept += 1
    print(group, len(a), len(b), len(beads), kept, dict(spk), file=sys.stderr)
write(D, rows)
