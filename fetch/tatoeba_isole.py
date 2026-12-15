"""Tatoeba sentences in Sicilian (scn) and Sardinian (srd) with their Italian and English translations, from the
Tatoeba API (api.tatoeba.org/unstable/sentences, showtrans=all); CC BY 2.0 FR, the Tatoeba contributors.

    python fetch/tatoeba_isole.py <data> [--download]

OPUS ships only the 11 en-scn pairs of an old release (comuni/opus/Tatoeba/en-scn). As in tatoeba_nap.py,
indirect translations (one hop away) are used when a sentence has no direct one in that language.
clean=0, group = tatoeba-<sentence id>. --download stores the API answers in raw/<lang>.json.gz (8 s apart,
the crawl delay of tatoeba.org).
"""
import gzip, json, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://api.tatoeba.org/unstable/sentences?lang={}&showtrans=all&sort=created&limit=100"
LANGS = ("scn", "srd")
PIVOTS = {"ita": "it", "eng": "en"}


def download(raw, lang):
    data, url = [], URL.format(lang)
    while url:
        time.sleep(8)
        d = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read())
        data += d["data"]
        url = d["paging"].get("next") if d["paging"].get("has_next") else None
    raw.mkdir(parents=True, exist_ok=True)
    (raw / f"{lang}.json.gz").write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False).encode("utf-8")))


if __name__ == "__main__":
    out = data_dir() / "comuni" / "tatoeba-isole"
    raw = out / "raw"
    rows = []
    for lang in LANGS:
        if "--download" in sys.argv:
            download(raw, lang)
        for s in json.loads(gzip.decompress((raw / f"{lang}.json.gz").read_bytes())):
            if s.get("is_unapproved"):
                continue
            for tl, code in PIVOTS.items():
                tr = [t for t in s.get("translations", []) if t["lang"] == tl and not t.get("is_unapproved")]
                direct = [t for t in tr if t.get("is_direct")]
                for t in direct or tr:
                    rows.append((lang, s["text"], code, t["text"], "", 0, f"tatoeba-{s['id']}"))
    write(out, rows)
