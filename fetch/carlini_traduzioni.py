"""Genoese translations by Rico Carlini on lij.wikisource ("riproduçion aotorizâ"), aligned with the Italian
originals on it.wikisource: Pirandello's "Sei personaggi in cerca d'autore" (the revised text, "Sei personaggi in
cerca d'autore (1965)/Atto unico"; Carlini's title "Sei personaggi che çercan 'n aotô"), and chapters I and VIII of
Manzoni's "I promessi sposi (1840)" ("I Spozoéi Inpromìssi (1840)"; the other chapters are not on the wiki).

The play is aligned turn by turn: each speech is read with its speaker, the two sequences of speakers are matched
(difflib), and only speeches of the same speaker in a matched run are paired; a long speech is then cut into
sentences (Gale and Church, fetch/_align.py). Stage directions (in parentheses in the Genoese, in their own blocks
or in parentheses in the Italian) are removed. The novel is aligned clause by clause into chunks ending a sentence
on both sides (align_chunks). Every pair must share enough character trigrams with its Italian (the two languages
have many cognates, so this checks the alignment).

    python fetch/carlini_traduzioni.py [<data>] [--download]

--download stores the rendered HTML of each page (one request a second) in raw/, gzipped. clean=0, group =
work-chapter.
"""
import difflib, functools, gzip, html, json, re, sys, time, pathlib, unicodedata, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _align import align_chunks, align_text

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
_args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = pathlib.Path(_args[0] if _args else pathlib.Path(__file__).resolve().parents[2] / "data") / "ligure" / "carlini-traduzioni"
PAGES = {"personaggi": ("Sei personaggi che çercan 'n aotô", "Sei personaggi in cerca d'autore (1965)/Atto unico"),
         "spozoei-1": ("I Spozoéi Inpromìssi (1840)/Capìtolo I", "I promessi sposi (1840)/Capitolo I"),
         "spozoei-8": ("I Spozoéi Inpromìssi (1840)/Capìtolo VIII", "I promessi sposi (1840)/Capitolo VIII")}
MIN_DICE = 0.25


def get(wiki, title):
    q = urllib.parse.urlencode({"action": "parse", "page": title, "prop": "text", "format": "json", "formatversion": 2})
    req = urllib.request.Request(f"https://{wiki}.wikisource.org/w/api.php?" + q, headers=UA)
    time.sleep(1.1)
    return json.loads(urllib.request.urlopen(req, timeout=120).read())["parse"]["text"]


def load(name, side):
    return gzip.decompress((D / "raw" / f"{name}-{side}.html.gz").read_bytes()).decode()


def clean(s):
    s = re.sub(r"<style.*?</style>|<sup[^>]*class=\"reference\".*?</sup>|<ol class=\"references\".*?</ol>"
               r"|<span[^>]*numeropagina.*?</span></span>", "", s, flags=re.S)
    return s


def text(s):
    t = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ").replace("​", "").replace("⇔", " ")
    t = re.sub(r"\[p\.\s*\d+\s*\w*\]|\[\d+\]", " ", t)
    return " ".join(t.split())


def novel(s):
    s = clean(s)
    s = re.sub(r"<br\s*/?>", " ", s)
    out = []
    for p in re.findall(r"<p>(.*?)</p>", s, flags=re.S):
        t = text(p)
        if not t or re.fullmatch(r"(?i)(cap[iì]tolo)\s*[IVXL]+\.?|[\W\d]*", t) or "dc:" in t:
            continue
        out.append(t)
    return " ".join(out)


def nopar(t):
    return " ".join(re.sub(r"\([^)]*\)", " ", t).split()).strip(" .-–—")


# speaker -> key, by the first word that tells the role (Genoese and Italian)
ROLES = [("capoc", "capocomico"), ("direttore di scena", "dirscena"), ("diretô de", "dirscena"),
         ("dirretô de", "dirscena"), ("diret", "capocomico"), ("figliastr", "figliastra"), ("figiàstr", "figliastra"),
         ("padre", "padre"), ("poæ", "padre"), ("madre", "madre"), ("moæ", "madre"), ("figlio", "figlio"),
         ("fìggio", "figlio"), ("primo att", "primoatt"), ("prìmmo at", "primoatt"), ("prima att", "primaatt"),
         ("prìmma at", "primaatt"), ("attor giov", "attgiov"), ("atô zóv", "attgiov"), ("attrice giov", "attrgiov"),
         ("atôa zóv", "attrgiov"), ("suggerit", "suggeritore"), ("sugerit", "suggeritore"), ("pace", "pace"),
         ("pâxe", "pace"), ("macchin", "macchinista"), ("machin", "macchinista"), ("trovarob", "trovarobe"),
         ("atresìst", "trovarobe"), ("uscere", "uscere"), ("uscêre", "uscere"), ("segret", "segretario")]


def role(sp):
    sp = sp.lower().replace("ilpadre", "il padre").replace("lamadre", "la madre")
    for k, v in ROLES:
        if k in sp:
            return v
    return "other:" + sp


def play_lij(s):
    s = clean(s)
    s = re.sub(r"<br\s*/?>|</?p>", "\n", s)
    turns = []
    for line in text_lines(s):
        m = re.match(r"^((?:[A-ZÀ-ÜÆÂÊÎÔÛ’'\-]+ ){0,4}[A-ZÀ-ÜÆÂÊÎÔÛ’'\-]{2,})(?=\s|\(|$)(.*)", line)
        if m and m[1].isupper() and len(m[1]) > 2 and turns is not None:
            turns.append([role(m[1]), m[2]])
        elif turns:
            turns[-1][1] += " " + line
    return [(r, nopar(t)) for r, t in turns]


def text_lines(s):
    return [l for l in (" ".join(html.unescape(re.sub(r"<[^>]+>", "", x)).replace("\xa0", " ").split())
                        for x in s.split("\n")) if l]


def play_it(s):
    s = clean(s)
    s = re.sub(r'<div class="block is">.*?</div>', " ", s, flags=re.S)  # stage directions
    parts = re.split(r'<span style="font-variant:small-caps">([^<]+)</span>', s)
    turns = []
    for sp, body in zip(parts[1::2], parts[2::2]):
        turns.append((role(html.unescape(sp).strip(" .")), nopar(text(body))))
    return turns


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = " ".join(re.sub(r"[^a-z ]", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())
    return {t[i:i + 3] for i in range(len(t) - 2)}


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def keep(x, y):
    return x and y and dice(x, y) >= MIN_DICE and 0.5 <= len(x) / len(y) <= 2


def main():
    if "--download" in sys.argv:
        (D / "raw").mkdir(parents=True, exist_ok=True)
        for name, (tl, to) in PAGES.items():
            for side, wiki, t in (("lij", "lij", tl), ("it", "it", to)):
                f = D / "raw" / f"{name}-{side}.html.gz"
                if not f.exists():
                    f.write_bytes(gzip.compress(get(wiki, t).encode()))
        return
    rows = []
    a, b = play_lij(load("personaggi", "lij")), play_it(load("personaggi", "it"))
    sm = difflib.SequenceMatcher(None, [r for r, _ in a], [r for r, _ in b], autojunk=False)
    for i, j, n in sm.get_matching_blocks():
        for k in range(n):
            x, y = a[i + k][1], b[j + k][1]
            if len(x) < 250 and len(y) < 250:
                if keep(x, y):
                    rows.append(("lij", x, "it", y, "", 0, "personaggi"))
                continue
            for xs, ys in align_text([x], [y], max_cost=6.0):
                if keep(xs, ys):
                    rows.append(("lij", xs, "it", ys, "", 0, "personaggi"))
    for name in ("spozoei-1", "spozoei-8"):
        for x, y in align_chunks(novel(load(name, "lij")), novel(load(name, "it"))):
            if keep(x, y):
                rows.append(("lij", x, "it", y, "", 0, name))
    write(D, rows)


main()
