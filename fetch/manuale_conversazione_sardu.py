"""Manuale di conversazione (Regione Sardegna, SardegnaCultura "cds" 14, 15 and 16): the dialogues of the units "In
domo", "In iscola" and "In sa sotziedade", each with its Italian translation, and the thematic glossaries
(Sardinian words with their Italian gloss), from the copies of the Wayback Machine -> sardo/manuale-conversazione.

    python fetch/manuale_conversazione_sardu.py <data> [--download]

Each unit page has the dialogue twice, in a div "sard" (Sardinian of the Limba Sarda Comuna kind, with
Logudorese traits) and in a div "traduz" (Italian), one speech per line ("<strong>Marta</strong>: Pesados bos nde
seis? Giai fiat ora!" / "Vi siete alzati? Finalmente!"). The lines are paired in order when both sides have the
same number of lines and at least half of the speakers agree (names compared without accents, "Giòrgia" = "Giorgia";
roles are translated, "Istranzu" / "Estraneo", "Totus" / "Tutti"); otherwise only the runs where the sequence of speakers agrees are kept (difflib on the speakers). The three CD-ROMs largely repeat
the same units: rows are deduped on the text. The glossary pages ("<strong>petenare</strong>: <em>pettinare</em>")
give one row per Sardinian synonym. clean=0 (the Italian is a free translation of the speech), group =
manuale-<cd>-<unit>, manuale-glossariu-<page>.
--download asks the Wayback CDX for the archived unit and glossary pages and keeps each page (latest capture with
status 200) in raw/pages.jsonl.gz; it is resumable (pages already kept are skipped) and waits 4.5 s between requests.
"""
import difflib, gzip, html, json, os, re, sys, time, unicodedata, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else os.path.join(os.path.dirname(__file__), "..", "..", "data")
D = os.path.join(DATA, "sardo", "manuale-conversazione")
RAW = os.path.join(D, "raw", "pages.jsonl.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
CDX = ("https://web.archive.org/cdx/search/cdx?url=www.sardegnacultura.it/cds/{}/&matchType=prefix&output=json"
       "&fl=original,timestamp&filter=statuscode:200")
PAGE = re.compile(r"/cds/(cd1[456])/(unidades/unidade_[\d.]+|glossariu/\w+)\.php$")


def get(url):
    req = urllib.request.Request(url, headers=UA)
    for k in range(4):
        try:
            return urllib.request.urlopen(req, timeout=120).read()
        except Exception as e:
            print("retry", url, e, file=sys.stderr)
            if getattr(e, "code", None) == 404:
                return None
            time.sleep(15 * (k + 1))
    return None


def download():
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    have = set()
    if os.path.exists(RAW):
        with gzip.open(RAW, "rt", encoding="utf-8") as f:
            have = {json.loads(l)["key"] for l in f}
    latest = {}
    for cd in ("cd14", "cd15", "cd16"):
        rows = json.loads(get(CDX.format(cd)) or b"[]")[1:]
        time.sleep(4.5)
        for orig, ts in rows:
            m = PAGE.search(orig.split("?")[0])
            if m:
                key = m.group(1) + "/" + m.group(2)
                if ts > latest.get(key, ("",))[0]:
                    latest[key] = (ts, orig)
    todo = sorted(k for k in latest if k not in have)
    print(len(latest), "pages,", len(todo), "to fetch", file=sys.stderr)
    for key in todo:
        ts, orig = latest[key]
        body = get(f"https://web.archive.org/web/{ts}id_/{orig}")
        time.sleep(4.5)
        if body is None:   # that capture is gone: let the Wayback pick the nearest one
            body = get(f"https://web.archive.org/web/2016id_/{orig}")
            time.sleep(4.5)
        if body is None:
            continue
        with gzip.open(RAW, "at", encoding="utf-8") as f:
            f.write(json.dumps({"key": key, "ts": ts, "html": body.decode("utf-8", "replace")}, ensure_ascii=False) + "\n")


def clean(s):
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def speaker_key(s):
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if c.isalpha())[:4]


def speeches(block):
    out = []
    for line in re.split(r"<br\s*/?>|</p>", block):
        m = re.match(r"\s*(?:<p[^>]*>)?\s*<strong>([^<]+)</strong>\s*:?(.*)", line, re.S)
        if m:
            out.append((speaker_key(m.group(1)), clean(m.group(2)).lstrip(": ").strip()))
        elif clean(line) and out:
            out[-1] = (out[-1][0], out[-1][1] + " " + clean(line))   # a speech that runs over a <br />
    return [(k, t) for k, t in out if t]


def div(page, ident):
    m = re.search(r'<div[^>]*id="%s"[^>]*>(.*?)</div>' % ident, page, re.S)
    return m.group(1) if m else ""


def dialogue_pairs(page):
    sc, it = speeches(div(page, "sard")), speeches(div(page, "traduz"))
    if not sc or not it:
        return []
    if len(sc) == len(it) and sum(a[0] == b[0] for a, b in zip(sc, it)) >= 0.5 * len(sc):
        return [(a[1], b[1]) for a, b in zip(sc, it)]   # roles translated ("Istranzu"/"Estraneo") or misspelled
    sm = difflib.SequenceMatcher(None, [k for k, _ in sc], [k for k, _ in it], autojunk=False)
    return [(sc[b.a + i][1], it[b.b + i][1]) for b in sm.get_matching_blocks() if b.size >= 3 for i in range(b.size)]


def glossary_pairs(page):
    for sc, it in re.findall(r"<strong>([^<]+)</strong>\s*:\s*<em>([^<]+)</em>", page):
        it = clean(it)
        for w in clean(sc).split(","):
            if w.strip():
                yield w.strip(), it


def rows():
    with gzip.open(RAW, "rt", encoding="utf-8") as f:
        pages = [json.loads(l) for l in f]
    seen = set()
    for p in sorted(pages, key=lambda p: p["key"]):
        cd, path = p["key"].split("/", 1)
        if path.startswith("unidades/"):
            group = "manuale-%s-%s" % (cd, path.split("_")[-1])
            pairs = dialogue_pairs(p["html"])
        else:
            group = "manuale-glossariu-" + path.split("/")[-1]
            pairs = list(glossary_pairs(p["html"]))
        for sc, it in pairs:
            if (sc, it) in seen:
                continue
            seen.add((sc, it))
            yield "srd", sc, "it", it, "", 0, group


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    counts = write(D, rows())
    print(counts, file=sys.stderr)
