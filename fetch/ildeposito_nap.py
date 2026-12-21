"""Songs of Campania, Abruzzo, Molise and Basilicata on ilDeposito.org, each with the Italian translation the site
publishes for it -> comuni/ildeposito-nap-abr-mol-luc.

    python fetch/ildeposito_nap.py <data> [--download]

Same site and same pairing as fetch/ildeposito_sud.py (whose helpers are reused): --download reads the sitemap,
fetches every translation page (one request a second; robots.txt allows them), keeps those into Italian of a
song whose language the site gives as one of LANGS, fetches the original songs and stores both lyrics, gzipped,
in raw/songs.json.gz; the language names met are printed, to catch new ones. clean=0, group = song slug.
"""
import gzip, json, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from ildeposito_sud import SITE, get, lyrics, stanzas

D = data_dir() / "comuni" / "ildeposito-nap-abr-mol-luc"
RAW = D / "raw" / "songs.json.gz"
LANGS = {"napoletano": "nap", "campano": "nap", "irpino": "nap", "cilentano": "nap", "abruzzese": "abr",
         "molisano": "mol", "lucano": "luc", "materano": "luc", "potentino": "luc",
         "nap": "nap", "abr": "abr", "mol": "mol", "luc": "luc"}  # the site gives some as ISO codes
PLACE = {}
SKIP = set()


def download():
    (D / "raw").mkdir(parents=True, exist_ok=True)
    sm = get(SITE + "/sitemap-0.xml")
    urls = re.findall(r"<loc>(" + re.escape(SITE) + r"/traduzioni/[^<]+)</loc>", sm)
    songs, met = [], {}
    for u in urls:
        x, tr = lyrics(get(u))
        if not x or x.get("inLanguage") != "it":
            continue
        orig = x.get("translationOfWork") or {}
        lang = orig.get("inLanguage")
        met[lang] = met.get(lang, 0) + 1
        if lang not in LANGS:
            continue
        _, src = lyrics(get(orig["url"]))
        if src:
            songs.append({"slug": orig["url"].rsplit("/", 1)[1], "lang": lang,
                          "title": orig.get("name"), "url": orig["url"], "translation_url": u,
                          "text": src, "it": tr})
        print(len(songs), u, file=sys.stderr)
    print("languages met:", met, file=sys.stderr)
    with gzip.open(RAW, "wt", encoding="utf-8") as f:
        json.dump(songs, f, ensure_ascii=False, indent=0)


def rows():
    for s in json.load(gzip.open(RAW, "rt", encoding="utf-8")):
        if s["slug"] in SKIP:
            continue
        code = PLACE.get(s["slug"], LANGS[s["lang"]])
        a, b = stanzas(s["text"]), stanzas(s["it"])
        if len(a) != len(b):
            print("skipped (stanzas %d/%d): %s" % (len(a), len(b), s["slug"]), file=sys.stderr)
            continue
        seen = set()
        for x, y in zip(a, b):
            units = zip(x, y) if len(x) == len(y) else [(" / ".join(x), " / ".join(y))]
            for t, r in units:
                t, r = (re.sub(r"^\d+\.\s+", "", z) for z in (t, r))  # stanza numbers
                if (t, r) not in seen:
                    seen.add((t, r))
                    yield code, t, "it", r, "", 0, s["slug"]


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    write(D, rows())
