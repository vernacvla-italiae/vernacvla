"""Usage examples and locutions of the Grant Dizionari Bilengâl Talian-Furlan (GDBTF, ARLeF), as published on
SuperDizionari (superdizionari.arlef.it), each Italian example with its Friulian translation ("bere un bicchiere
d'acqua = bevi une tace di aghe"); research use only, permission to be requested from ARLeF.

    python fetch/superdizionari.py <data> [--download] [--hours H]

--download works in two resumable steps, one request a second: (1) the wildcard lists of Italian headwords
(lista?term=a* ... z*, 100 entries a page) give the link /lemma/<headword>/<id> of every entry, kept in
raw/lemmas.tsv; (2) the page of every entry is read and only what is needed is kept, appended to
raw/entries.jsonl.gz: the headword, the Friulian translations of each sense (the h4 lines) and the examples of the
"translation" blocks. A page already in entries.jsonl.gz is not fetched again; --hours stops the run after H hours
(the full crawl is about 70,000 pages, i.e. some 20 hours).

pairs.tsv: every example "Italian = Friulian" (an "oppure" alternative gives one pair per Friulian variant), and
every multiword headword (a locution such as "a bocca aperta") with each Friulian translation of its senses;
lexicon.tsv: the one-word headwords with each Friulian translation. clean=0, group = entry id.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SITE = "https://superdizionari.arlef.it"
D = data_dir() / "friulano" / "superdizionari-gdbtf"
RAW = D / "raw"
LEMMAS, ENTRIES = RAW / "lemmas.tsv", RAW / "entries.jsonl.gz"
PREFIXES = list("abcdefghijklmnopqrstuvwxyz")


def get(url):
    time.sleep(1)
    for k in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8")
        except Exception as e:  # network hiccup: wait and retry
            print("retry", url, e, file=sys.stderr, flush=True)
            time.sleep(30 * (k + 1))
    return ""


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def list_lemmas():
    """Step 1: (id, headword) of every entry from the wildcard lists; resumes on the prefixes already listed."""
    RAW.mkdir(parents=True, exist_ok=True)
    done = set()
    if LEMMAS.exists():
        done = {l.split("\t")[0] for l in open(LEMMAS, encoding="utf-8") if l.startswith("#")}
    with open(LEMMAS, "a", encoding="utf-8") as out:
        for p in PREFIXES:
            if "#" + p in done:
                continue
            page = 1
            while True:
                s = get(SITE + "/lista?" + urllib.parse.urlencode(
                    {"term": p + "*", "language": "it", "gui": "it", "page": page}))
                links = dict.fromkeys(re.findall(r'href="' + SITE + r'/lemma/([^"?]+)/(\d+)\?language=it', s))
                for name, i in links:
                    out.write("%s\t%s\n" % (i, urllib.parse.unquote(html.unescape(name))))
                last = max([int(x) for x in re.findall(r"[?&;]page=(\d+)", s)] or [1])
                print(p, page, last, len(links), file=sys.stderr, flush=True)
                if page >= last or not links:
                    break
                page += 1
            out.write("#%s\tdone\n" % p)
            out.flush()


def parse(s):
    """Senses (Friulian h4 translations) and examples of a bilingual entry page."""
    s = s.split('id=peraule', 1)[-1]
    s = re.split(r'<section id=(?!peraule)', s, 1)[0]  # the bilingual section only
    fur = [clean(re.sub(r"(?s)<span class=\"sd:text-xs\">.*?</span>|<img[^>]*>", "", h))
           for h in re.findall(r"(?s)<h4>(.*?)</h4>", s)]
    ex = []
    for block in re.findall(r'(?s)<div class="translation">(.*?)</div>', s):
        for line in re.split(r"<br\s*/?>", block):
            if " = " in line:
                a, b = line.split(" = ", 1)
                ex.append((clean(a), clean(b)))
    return fur, ex


def fetch_entries(hours):
    lemmas = [l.rstrip("\n").split("\t") for l in open(LEMMAS, encoding="utf-8") if not l.startswith("#")]
    lemmas = list(dict.fromkeys((i, n) for i, n in lemmas))
    done = set()
    if ENTRIES.exists():
        try:
            for l in gzip.open(ENTRIES, "rt", encoding="utf-8"):
                done.add(json.loads(l)["id"])
        except (EOFError, json.JSONDecodeError):  # a run killed while writing: keep what was read
            pass
    stop = time.time() + hours * 3600
    todo = [(i, n) for i, n in lemmas if i not in done]
    print(len(lemmas), "entries,", len(done), "done,", len(todo), "to fetch", file=sys.stderr, flush=True)
    for k, (i, n) in enumerate(todo):
        if time.time() > stop:
            break
        s = get(SITE + "/lemma/%s/%s?language=it&gui=it" % (urllib.parse.quote(n), i))
        if not s:
            continue
        fur, ex = parse(s)
        with gzip.open(ENTRIES, "at", encoding="utf-8") as f:
            f.write(json.dumps({"id": i, "it": n, "fur": fur, "ex": ex}, ensure_ascii=False) + "\n")
        if k % 500 == 0:
            print(k, i, n, len(fur), len(ex), file=sys.stderr, flush=True)


def variants(fur):
    """'aghe potabile oppure aghe di bevi' -> both."""
    return [v.strip(" ,;") for v in re.split(r"\s+oppure\s+", fur) if v.strip(" ,;")]


def entries():
    seen = set()
    for l in gzip.open(ENTRIES, "rt", encoding="utf-8"):
        try:
            e = json.loads(l)
        except json.JSONDecodeError:
            continue
        if e["id"] not in seen:
            seen.add(e["id"])
            yield e


def rows(multi):
    for e in entries():
        g = "gdbtf-" + e["id"]
        if multi:
            for a, b in e["ex"]:
                for v in variants(b):
                    yield "fur", v, "it", a, "", 0, g
        if (" " in e["it"].strip()) == multi:
            for h in e["fur"]:
                for t in re.split(r",\s*", h):
                    for v in variants(t):
                        yield "fur", v, "it", e["it"], "", 0, g


if __name__ == "__main__":
    if "--download" in sys.argv:
        h = float(sys.argv[sys.argv.index("--hours") + 1]) if "--hours" in sys.argv else 1e9
        list_lemmas()
        fetch_entries(h)
    else:
        write(D, rows(True))
        lex = D / "lexicon"
        lex.mkdir(exist_ok=True)
        write(lex, rows(False))
        (lex / "pairs.tsv").replace(D / "lexicon.tsv")
        lex.rmdir()
