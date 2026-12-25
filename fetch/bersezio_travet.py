"""Vittorio Bersezio's comedy "Le miserie 'd monsù Travet" (1863) in Piedmontese, from the pms.wikisource transcription,
aligned by speech with the author's own Italian version, "Le miserie del signor Travetti" (Milano, Barbini, 1876),
from the OCR of the University of Toronto scan on the Internet Archive. Bersezio (1828-1900) wrote both; public
domain, transcription CC BY-SA 4.0 (pms.wikisource contributors).

    python fetch/bersezio_travet.py <data> [--download]

Both texts are cut into acts and into speeches (the speaker in capitals on the Piedmontese side, abbreviated on
the Italian one: "BARBAROT" / "Barb."; the OCR variants of the abbreviations are mapped to the cast by a table).
The speeches of an act are aligned by dynamic programming on their lengths (fetch/_align.py), with a heavy penalty
when two linked speeches have different speakers; the Italian version adds, drops and merges lines (Barbarotti's
"Ho ventidue anni ed un corsivo inglese superbo"), so a link is kept only when it is one speech to one speech of
the same speaker, inside a run of three such links, and, for long speeches, when the two sides share at least one
4-letter word stem. Stage directions in parentheses are removed (the asides of the Piedmontese, which carry "!",
"?" or "...", keep their words), and pairs with digits or OCR traces ("IoV", "signore l") are left out. Act 5 gives
few pairs because Bersezio rewrote its ending in the Italian. About 1 pair in 15 is a free rendering rather than a
translation. clean=0, group = act.
--download fetches the pms wikitext of the 58 pages and the Italian OCR into raw/.
"""
import gzip, json, re, sys, time, pathlib, unicodedata, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "piemontese" / "bersezio-travet"
RAW_PMS = D / "raw" / "pms_pages.json.gz"
IA = "lemiseriedelsign00bersuoft"
RAW_IT = D / "raw" / (IA + "_djvu.txt.gz")
TITLE = "Vittorio Bersezio/Le miserie 'd monsú Travet"


def get(url):
    time.sleep(1.1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()


def download():
    RAW_PMS.parent.mkdir(parents=True, exist_ok=True)
    q = urllib.parse.urlencode({"action": "query", "list": "allpages", "apprefix": TITLE + "/", "aplimit": 500,
                                "format": "json", "formatversion": 2})
    titles = [p["title"] for p in json.loads(get("https://pms.wikisource.org/w/api.php?" + q))["query"]["allpages"]]
    pages = {}
    for i in range(0, len(titles), 40):
        q = urllib.parse.urlencode({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                                    "titles": "|".join(titles[i:i + 40]), "format": "json", "formatversion": 2})
        for p in json.loads(get("https://pms.wikisource.org/w/api.php?" + q))["query"]["pages"]:
            pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
    RAW_PMS.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))
    RAW_IT.write_bytes(gzip.compress(get(f"https://archive.org/download/{IA}/{IA}_djvu.txt")))
    print(len(pages), "pms pages", file=sys.stderr)


if "--download" in sys.argv:
    download()

PAREN = re.compile(r"[({][^(){}]{0,300}[)}]")
ASIDE = re.compile(r"[!?…]|\.\.")


def strip_pms(s):
    """Stage directions out; an aside in parentheses ("(O diao! 'l panaté)") keeps its words."""
    return PAREN.sub(lambda m: (" " + m.group(0)[1:-1] + " ") if ASIDE.search(m.group(0)) else " ", s)


def strip_it(s):
    return PAREN.sub(" ", s)


PMS_SPK = re.compile(r"(MADAMA TRAVET|TRAVET|BRIGIDA|GIACHËTTA|GIACIIBTTA|BARBAROT|'L COMENDATOR|MARIANIN|"
                     r"'L CAP ?SE ?SSION|MOTON|PAOLIN|RUSCA|CARLIN|L'USSIÉ)\b(?!')")


def speeches_pms():
    pages = json.loads(gzip.decompress(RAW_PMS.read_bytes()))
    text = "\n".join(re.sub(r"(?s)\{\{header.*?\}\}", "", pages[k]) for k in sorted(pages))
    text = text.replace("'''", "")
    acts, cur = [], None
    for line in text.split("\n"):
        line = " ".join(line.split())
        if re.fullmatch(r"(?:AT PRIM|SCOND AT|TERSS AT|QUART AT|QUINT AT)", line):
            cur = []
            acts.append(cur)
            continue
        if cur is None or not line or re.match(r"(?i)Fin d'l|Sena \w+$|<", line):
            continue
        m = PMS_SPK.match(line)
        if m:
            cur.append([re.sub(r"[\s']", "", m.group(1)).replace("GIACIIBTTA", "GIACHËTTA"), line[m.end():]])
        # other lines are scene headings and the stage settings under them
    return acts


def speeches_it():
    lines = gzip.decompress(RAW_IT.read_bytes()).decode("utf-8", "replace").split("\n")
    acts, cur, sp = [], None, None
    SPK = re.compile(r"^(S\.\s*T[rbe]\.|[A-Z][A-Za-z.]{1,6}\.|[A-Z][A-Za-z]{1,4},|(?:Capo|Gapo|Paolo|Carlo|"
                     r"[RB]us[cCgG][aA]|Rusca)[.,]?)\s+(?=\S)")
    for raw in lines:
        line = " ".join(raw.split())
        if cur is None and re.fullmatch(r"ATTO [^\d]*", line):
            cur = []
            acts.append(cur)
            sp = None
            continue
        if cur is None:
            continue
        if re.match(r"(?i)fine +dell", line):
            cur = None
            continue
        if (not line or re.match(r"ATTO\s", line) or re.match(r"S[CG]E[JN]*NA\b", line)
                or "MISERIE" in line or re.fullmatch(r"[\W\d]{1,6}", line)):
            if re.match(r"S[CG]E[JN]*NA\b", line):
                sp = None            # the list of the characters under a scene heading is not a speech
            continue
        m = SPK.match(raw.strip())
        if m:
            cur.append([re.sub(r"\W", "", m.group(1)).lower(), " ".join(raw.strip()[m.end():].split())])
            sp = True
        elif sp and cur:
            cur[-1][1] += "\n" + line
    return acts


def clean_it(s):
    s = re.sub(r"(\w)[-¬]\n(\w)", r"\1\2", s).replace("\n", " ")
    s = strip_it(s)
    s = re.sub(r"(?<=\w) ?1(?= |$)", "!", s)          # "qui 1" for "qui!"
    s = re.sub(r"(?<!\S)V(?= )", "l'", s)              # "permesso V..." is rarely right; "V" for "l'"
    s = s.replace(" ;", ";").replace(" :", ":").replace(" !", "!").replace(" ?", "?").replace(" ,", ",")
    return " ".join(s.split())


def clean_pms(s):
    s = strip_pms(s)
    s = s.replace(" ;", ";").replace(" :", ":").replace(" !", "!").replace(" ?", "?").replace(" ,", ",")
    return " ".join(s.split())


# the speakers of the two versions; the Italian abbreviations are matched to these by closeness (OCR variants)
CAST = {"TRAVET": "trav", "MADAMATRAVET": "str", "BRIGIDA": "brig", "LCOMENDATOR": "comm", "MARIANIN": "mar",
        "LCAPSESSION": "capo", "BARBAROT": "barb", "GIACHËTTA": "giacc", "MOTON": "mont", "PAOLIN": "paolo",
        "RUSCA": "rusca", "CARLIN": "carlo", "LUSSIÉ": "use"}
OCR_SPK = {"gomm": "comm", "coum": "comm", "bare": "barb", "babb": "barb", "bapb": "barb", "batb": "barb",
           "bart": "barb", "bakt": "barb", "giaco": "giacc", "giacg": "giacc", "giagc": "giacc", "giag": "giacc",
           "giac": "giacc", "stb": "str", "ste": "str", "busca": "rusca", "rusga": "rusca", "rusc": "rusca",
           "gapo": "capo", "cablo": "carlo", "iniont": "mont", "momt": "mont", "mab": "mar", "mah": "mar",
           "mak": "mar"}


def it_speaker(a):
    if a in OCR_SPK:
        return OCR_SPK[a]
    if a in CAST.values():
        return a
    if len(a) == 4 and a[0] in "tT" and a[2:] in ("av", "aw") or a in ("trw", "trat"):
        return "trav"
    if len(a) == 4 and a[0] in "bB" and a[1] in "bhpreiantg" and a[2:] in ("ig", "ng", "tg", "io"):
        return "brig"
    if a in ("brio", "rrig"):
        return "brig"
    return None                                  # "dica", "scusi", "suo", "via", "detti": not a speaker


def align(sa, sb):
    """Dynamic programming over the two speech lists, each speech (speaker, text): a 1-1 link costs the length
    mismatch (Gale and Church) plus a heavy penalty when the speakers differ; a speech may be skipped (the Italian
    version adds and drops lines) or two speeches of one speaker may face one. Returns the links in order."""
    from _align import _cost, BEADS
    la, lb = [len(t) for _, t in sa], [len(t) for _, t in sb]
    c = sum(lb) / sum(la)
    n, m, inf = len(sa), len(sb), float("inf")
    Dp = [[inf] * (m + 1) for _ in range(n + 1)]
    Bk = [[None] * (m + 1) for _ in range(n + 1)]
    Dp[0][0] = 0.0
    for i in range(n + 1):
        for j in range(m + 1):
            if i == j == 0:
                continue
            for di, dj in BEADS:
                if i < di or j < dj or Dp[i - di][j - dj] == inf:
                    continue
                spk = {sa[k][0] for k in range(i - di, i)} | {sb[k][0] for k in range(j - dj, j)}
                pen = 0.0 if len(spk) <= 1 or not (di and dj) else 12.0
                v = Dp[i - di][j - dj] + _cost(sum(la[i - di:i]), sum(lb[j - dj:j]), c, (di, dj), BEADS) + pen
                if v < Dp[i][j]:
                    Dp[i][j], Bk[i][j] = v, (di, dj)
    out, i, j = [], n, m
    while i or j:
        di, dj = Bk[i][j]
        out.append((list(range(i - di, i)), list(range(j - dj, j)), Dp[i][j] - Dp[i - di][j - dj]))
        i, j = i - di, j - dj
    return out[::-1]


def good(link, sa, sb):
    ia, ib, cost = link
    if len(ia) != 1 or len(ib) != 1:
        return False
    s = sa[ia[0]][0]
    return s is not None and s == sb[ib[0]][0] and cost <= 5.0


OCR_IT = re.compile(r"[^\W\dA-Z][A-Z]|(?<![\w'])[^\W\daeiouAEIOUèéàòùì](?![\w'])")   # "IoV", "signore l"


def stems(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return {w[:4] for w in re.findall(r"[a-z]{4,}", s)}


def rows():
    for k, (xa, xb) in enumerate(zip(speeches_pms(), speeches_it()), 1):
        sa = [x for x in ((CAST.get(s), clean_pms(t)) for s, t in xa) if x[1]]
        sb = [x for x in ((it_speaker(s), clean_it(t)) for s, t in xb) if x[1]]
        links = align(sa, sb)
        for n, link in enumerate(links):
            # a 1-1 link between speeches of the same speaker, inside a run of three such links
            if not (good(link, sa, sb) and 0 < n < len(links) - 1
                    and good(links[n - 1], sa, sb) and good(links[n + 1], sa, sb)):
                continue
            pms, it = sa[link[0][0]][1], sb[link[1][0]][1]
            if re.search(r"[{}<>|\[\]=_*#^%$@~()\\•]|\d", pms + it) or OCR_IT.search(it):
                continue                          # OCR noise, a stage direction or page furniture left in
            sp, si = stems(pms), stems(it)
            if min(len(sp), len(si)) >= 5 and not sp & si:
                continue                          # long speeches with no stem in common: a free rewriting
            yield "pms", pms, "it", it, "", 0, f"atto{k}"


if __name__ == "__main__":
    if not RAW_PMS.exists() or not RAW_IT.exists():
        sys.exit("run with --download first")
    write(D, rows())
