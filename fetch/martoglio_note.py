"""Nino Martoglio, Centona (9th ed., Catania, Giannotta, 1948): the Catanese poems are followed by notes that gloss
their words and phrases in Italian ("Note. – Mischinu (meschino, poveretto) – Ciatu (fiato, sospiro) – A
cazzicaredda (a cavalcioni sul collo)"), as transcribed on the multilingual Wikisource (Category:Sicilianu).

    python fetch/martoglio_note.py [<data>] [--download]

--download fetches the wikitext of the pages of Category:Sicilianu on wikisource.org (40 pages a request) into
raw/pages.jsonl.gz; only the Centona pages have the notes. Each note entry "X (Y)" gives the pair X / Y, with Y
cut to its first clause (before ";" or ":"). Entries whose gloss explains instead of translating ("dicesi ...",
"moneta siciliana", "idiotismo: ...", "da ammucciari: ...", "esclamazione"), is longer than 8 words, or is cut to a
stub ("nel gergo", "nel senso di", "... cioè") are left out. A word noted with its infinitive ("Struppiati: da
struppiari") gives the infinitive, which is what the gloss translates.
lang scn, clean=0, group = centona-<section>.
"""
import gzip, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://wikisource.org/w/api.php?"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
D = DATA / "siciliano" / "martoglio-note"
RAW = D / "raw" / "pages.jsonl.gz"


def get(**q):
    time.sleep(1.05)
    q.update(format="json", formatversion=2)
    return json.loads(urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA),
                                             timeout=120).read())


def download():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    r = get(action="query", list="categorymembers", cmtitle="Category:Sicilianu", cmlimit=500, cmnamespace=0)
    titles = [m["title"] for m in r["query"]["categorymembers"]]
    with gzip.open(RAW, "wt", encoding="utf-8") as f:
        for i in range(0, len(titles), 40):
            d = get(action="query", prop="revisions", rvprop="content", rvslots="main", titles="|".join(titles[i:i + 40]))
            for p in d["query"]["pages"]:
                if "revisions" in p:
                    f.write(json.dumps({"title": p["title"], "text": p["revisions"][0]["slots"]["main"]["content"]},
                                       ensure_ascii=False) + "\n")


EXPLAIN = re.compile(r"^(?:dicesi|si dice|moneta|idiotismo|da |dal |dalla |esclamazione|interiezione|voce|nome|"
                     r"soprannome|specie|sorta|modo|frase|allude|allusione|così|qui|vale|cioè|parola|termine|"
                     r"gergo|detto|plur|dim|accr|abbrev|corruzione|storpiatura|vezzeggiativo|peggiorativo|"
                     r"intercalare|il |la |lo |gli |le |i |chiamasi|chiamano|era |erano |è |sono |sta per|"
                     r"per |in senso|v\.|vedi|cfr|lett|ironic|scherz)", re.I)
W = re.compile(r"[^\W\d_]+")
# glosses cut to a stub by the first-clause rule ("nel gergo", "nel senso di", "... cioè")
STUB = re.compile(r"^(?:in linguaggio figurato )?nel (?:gergo|senso)(?: figurato| di)?$|^nel gioco$|^equivale$|"
                  r"(?:cioè|qui vale|come chi dicesse)$", re.I)


def entries(note):
    note = re.sub(r"^\s*Note\.\s*[–-]?\s*", "", note)
    for item in re.split(r"\s*[–—]\s*|(?<=\))\s+(?=[A-ZÀ-Ý'’])", note):
        m = re.match(r"^\s*([^()]+?)\s*\(([^()]+(?:\([^()]*\)[^()]*)*)\)\s*\.?\s*$", item)
        if not m:
            continue
        sc, it = m.group(1).strip(" .,;:'’").replace("’", "'"), m.group(2).strip()
        sc = sc.lstrip("'") if not re.match(r"^'[a-zA-Z]", sc) else sc
        if EXPLAIN.match(it) or "«" in it or '"' in it:
            continue
        it = re.split(r";|:", it)[0].strip(" .,")
        if STUB.search(it):
            continue
        it = re.sub(r",\s*(?:in|nel) senso figurato$", "", it)
        m = re.match(r"^(.+?)\s*:\s*(?:da\s+)?(.+)$", sc)
        if m:  # "Struppiati: da struppiari" glossed by the infinitive, "Assalu o: làssulu", "Sicilia: fari Sicilia"
            sc = m.group(1)[:-2].strip() if m.group(1).endswith(" o") else m.group(2)
            sc = sc[:1].upper() + sc[1:]
        if not it or len(W.findall(it)) > 8 or re.search(r"\d", it) or sc.lower() == it.lower():
            continue
        if len(W.findall(sc)) > 8:
            continue
        yield sc, it


def main():
    if "--download" in sys.argv:
        download()
    rows = []
    with gzip.open(RAW, "rt", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            if not p["title"].startswith("Centona/"):
                continue
            grp = "centona-" + re.sub(r"\W+", "-", p["title"].split("/", 1)[1].lower()).strip("-")
            for m in re.finditer(r"^\s*Note\s*\..*$", p["text"], re.M):
                for sc, it in entries(m.group(0)):
                    rows.append(("scn", sc, "it", it, "", 0, grp))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")


if __name__ == "__main__":
    main()
