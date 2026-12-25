"""Protest and folk songs of Piedmont, Liguria, Lombardy and the Occitan and Francoprovençal valleys on
ilDeposito.org, each with the Italian translation the site publishes for it -> comuni/ildeposito-nw.

    python fetch/ildeposito_nw.py <data> [--download]

Page format, cleaning and alignment are those of ildeposito_sud.py, whose functions are reused: the translations
of a song are separate pages under /traduzioni/ whose JSON-LD carries the translated lyrics, their language and the
original song ("translationOfWork", with its language). --download reads the sitemap and fetches every translation
page (one request a second; robots.txt allows them), keeping the language pair of each in raw/seen.json.gz so that
an interrupted run resumes; for the translations into Italian of a song whose language is one of LANGS it fetches
the original and stores both lyrics, gzipped, in raw/songs.json.gz. Songs are paired line by line when the stanzas
have the same number of lines, otherwise stanza by stanza; when the stanza counts differ but the lines are as many,
line by line, and otherwise the song is left out. The code is that of the language the site gives (piemontese or
pms = pms, ligure and genovese = lij, lombardo and milanese = lmo, bergamasco and bresciano = lmo_east, occitano or
oc = oci_alp, francoprovenzale = frp); an Occitan song is kept only if its title or lyrics name a valley of
Piedmont or one of its groups, since the site also has songs of France.
clean=0, group = song slug.
"""
import gzip, json, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from ildeposito_sud import SITE, get, lyrics, stanzas

D = data_dir() / "comuni" / "ildeposito-nw"
RAW = D / "raw" / "songs.json.gz"
SEEN = D / "raw" / "seen.json.gz"
LANGS = {"piemontese": "pms", "pms": "pms", "lij": "lij", "lmo": "lmo", "oc": "oci_alp", "frp": "frp",
         "ligure": "lij", "genovese": "lij", "lombardo": "lmo", "milanese": "lmo",
         "bergamasco": "lmo_east", "bresciano": "lmo_east", "occitano": "oci_alp", "francoprovenzale": "frp",
         "valdostano": "frp", "arpitano": "frp"}
ALPINE = re.compile(r"(?i)varaita|maira|stura|vermenagna|pellice|chisone|germanasca|susa|cuneo|piemont|pimont|"
                    r"dalfin|seriol|gai saber")


def download():
    (D / "raw").mkdir(parents=True, exist_ok=True)
    seen = json.load(gzip.open(SEEN, "rt", encoding="utf-8")) if SEEN.exists() else {}
    songs = json.load(gzip.open(RAW, "rt", encoding="utf-8")) if RAW.exists() else []
    have = {s["translation_url"] for s in songs}
    sm = get(SITE + "/sitemap-0.xml")
    urls = re.findall(r"<loc>(" + re.escape(SITE) + r"/traduzioni/[^<]+)</loc>", sm)
    try:
        for u in urls:
            if u in seen and (u in have or seen[u][0] != "it" or seen[u][1] not in LANGS):
                continue
            x, tr = lyrics(get(u))
            orig = (x or {}).get("translationOfWork") or {}
            seen[u] = [(x or {}).get("inLanguage"), orig.get("inLanguage")]
            if seen[u][0] != "it" or seen[u][1] not in LANGS:
                continue
            _, src = lyrics(get(orig["url"]))
            if src:
                songs.append({"slug": orig["url"].rsplit("/", 1)[1], "lang": orig["inLanguage"],
                              "title": orig.get("name"), "url": orig["url"], "translation_url": u,
                              "text": src, "it": tr})
            print(len(songs), u, file=sys.stderr)
    finally:
        json.dump(seen, gzip.open(SEEN, "wt", encoding="utf-8"), ensure_ascii=False)
        json.dump(songs, gzip.open(RAW, "wt", encoding="utf-8"), ensure_ascii=False, indent=0)


def rows():
    for s in json.load(gzip.open(RAW, "rt", encoding="utf-8")):
        code = LANGS[s["lang"]]
        if code == "oci_alp" and not ALPINE.search((s["title"] or "") + " " + s["text"]):
            continue
        a, b = stanzas(s["text"]), stanzas(s["it"])
        if len(a) != len(b):
            if sum(map(len, a)) != sum(map(len, b)):
                print("skipped (stanzas %d/%d): %s" % (len(a), len(b), s["slug"]), file=sys.stderr)
                continue
            a, b = [sum(a, [])], [sum(b, [])]       # stanzas cut differently, as many lines: line by line
        seen = set()
        for x, y in zip(a, b):
            units = zip(x, y) if len(x) == len(y) else [(" / ".join(x), " / ".join(y))]
            for t, r in units:
                if (t, r) in seen:  # repeated refrains
                    continue
                seen.add((t, r))
                yield code, t, "it", r, "", 0, s["slug"]


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    write(D, rows())
