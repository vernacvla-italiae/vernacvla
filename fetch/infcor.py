"""Headwords of INFCOR, the Corsican dictionary database of the ADECEC (Associu per u Sviluppu di a Lingua Corsa,
Cervioni), with their Italian, French and English equivalents -> corso/infcor (lang cos).

    python fetch/infcor.py [<data>] [--download]

The public search page (https://www.adecec.net/infcor/) asks infcor/try/swift.php for the entries whose Corsican
headword or variant starts with what one types, and gets JSON with the fields TALIANU, FRANCESE, INGLESE (robots.txt
leaves infcor/ open). A query returns at most about 50 headwords, so --download walks the prefixes: a prefix that
returns 50 rows or more is split into its one-letter extensions (and a space, for multiword entries) whose last two
letters are read inside the words of the Corsican text already in data/corso (accents ignored), one query a
second. The answers are appended to raw/queries.jsonl.gz, so a run that stops is resumed by running it again.

A pair is the Corsican headword (the field def, without the spelling variants that INFCOR appends to it) and the
first equivalent of the Italian, French and English fields (up to a comma, semicolon or bracket; "micca rinsignatu",
i.e., not filled in, is skipped, and so are the equivalents that quote a locution in Corsican instead of translating
it). Most entries are single words, many are multiword ("casa di pensione" / "convitto", "esse strettu di bursellu"
/ "être dans la gêne"). clean=0 (lexical), group = infcor-<entry id>.
"""
import collections, gzip, json, re, sys, time, pathlib, unicodedata, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://www.adecec.net/infcor/try/swift.php?"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "corso" / "infcor"
RAW = D / "raw" / "queries.jsonl.gz"
LETTERS = "abcdefghijlmnopqrstuvz"          # Corsican spelling has no k, w, x, y; the search ignores accents
FULL = 50


def load():
    """The answers saved so far; a file cut by an interrupted run is rewritten with the records read before the cut."""
    done, cut = {}, False
    if RAW.exists():
        try:
            with gzip.open(RAW, "rt", encoding="utf-8") as f:
                for line in f:
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue
                    done[r["q"]] = r["rows"]
        except (EOFError, OSError):
            cut = True
    if cut:
        with gzip.open(RAW, "wt", encoding="utf-8") as f:
            for q, rows in done.items():
                f.write(json.dumps({"q": q, "rows": rows}, ensure_ascii=False) + "\n")
    return done


def query(prefix):
    q = dict(langue="mot_corse", param="FRANCESE TALIANU INGLESE VARIANTESD", mot=prefix, part="first")
    for attempt in range(4):
        try:
            time.sleep(1.1)
            url = URL + urllib.parse.urlencode(q, quote_via=urllib.parse.quote)
            body = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
            d = json.loads(body.decode("utf-8", "replace") or "[]")
            return list(d.values()) if isinstance(d, dict) else d
        except (OSError, ValueError):
            time.sleep(10 * (attempt + 1))
    return None


def plain(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))


def bigrams():
    """Letter pairs read at least 5 times inside the words of the Corsican side of data/corso/*/pairs.tsv (accents
    removed; the software strings of corso/weblate left out, as they carry English and French words)."""
    seen = collections.Counter()
    for f in (DATA / "corso").glob("*/pairs.tsv"):
        if f.parent in (D, DATA / "corso" / "weblate"):
            continue
        for line in open(f, encoding="utf-8", errors="replace"):
            for w in re.findall(r"[^\W\d_]+", plain(line.split("\t")[1] if "\t" in line else "")):
                seen.update(w[i:i + 2] for i in range(len(w) - 1))
    return {b for b, n in seen.items() if n >= 5}


def download():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    done, pairs = load(), bigrams()
    todo = list(LETTERS)
    with gzip.open(RAW, "at", encoding="utf-8") as out:
        while todo:
            p = todo.pop()
            rows = done.get(p)
            if rows is None:
                rows = query(p)
                if rows is None:
                    print("failed:", p, file=sys.stderr)
                    continue
                out.write(json.dumps({"q": p, "rows": rows}, ensure_ascii=False) + "\n")
                out.flush()
                done[p] = rows
            if len(rows) >= FULL and len(p) < 12:
                last = plain(p)[-1]
                todo += [p + c for c in LETTERS if last == " " or last + c in pairs]
                if not p.endswith(" "):
                    todo.append(p + " ")
    print(len(done), "queries", file=sys.stderr)


EMPTY = re.compile(r"micca rinsignat", re.I)


def first(s):
    s = (s or "").replace("\x92", "'").replace("’", "'")
    if not s or EMPTY.search(s):
        return ""
    s = re.split(r"[,;(\[/]|\s-\s", s)[0]
    return " ".join(s.split()).strip(" .:")


def headword(e):
    d = " ".join((e.get("def") or "").replace("\x92", "'").replace("’", "'").split())
    v = (e.get("VARIANTESD") or "").replace("\x92", "'").replace("’", "'")
    if v and not EMPTY.search(v):
        variants = [x for x in (" ".join(x.split()) for x in re.split(r"[,;]", v)) if x]
        cut = True
        while cut:                                     # the variants follow the headword, in their own order
            cut = False
            for var in variants:
                if d.endswith(" " + var):
                    d, cut = d[: -len(var) - 1].rstrip(), True
    return d


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    entries = {}
    for rows in load().values():
        for e in rows:
            entries[e.get("unique")] = e
    rows = []
    for uid in sorted(entries, key=lambda u: int(u or 0)):
        e = entries[uid]
        co = headword(e)
        if not co or re.search(r"\d", co):
            continue
        for field, pivot in (("TALIANU", "it"), ("FRANCESE", "fr"), ("INGLESE", "en")):
            ref = first(e.get(field))
            if ref and ref.lower() != co.lower() and not re.search(r"[\"«»“”]|\b(?:solu|lucuzione|vede)\b", ref):
                rows.append(("cos", co, pivot, ref, "", 0, f"infcor-{uid}"))
    n = write(D, rows)
    print(len(entries), "entries,", sum(n.values()), "pairs ->", D / "pairs.tsv")
