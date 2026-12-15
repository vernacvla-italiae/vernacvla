"""Tatoeba sentences in Neapolitan with their Italian and English translations, from the Tatoeba API
(api.tatoeba.org/unstable/sentences, lang=nap, showtrans=all); CC BY 2.0 FR, the Tatoeba contributors.

    python fetch/tatoeba_nap.py <data> [--download]

The per-language exports link only 15 nap sentences to Italian and 12 to English, while most of the 64
sentences were translated through Spanish or Portuguese by the same contributor: the API also returns these
indirect translations (one hop away), which are used when the sentence has no direct one in that language.
clean=0, group = tatoeba-<sentence id>. --download stores the API answers in raw/api.json.gz (8 s apart, the
crawl delay of tatoeba.org).
"""
import gzip, json, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://api.tatoeba.org/unstable/sentences?lang=nap&showtrans=all&sort=created&limit=100"
PIVOTS = {"ita": "it", "eng": "en"}


def download(raw):
    data, url = [], URL
    while url:
        time.sleep(8)
        d = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read())
        data += d["data"]
        url = d["paging"].get("next") if d["paging"].get("has_next") else None
    raw.mkdir(parents=True, exist_ok=True)
    (raw / "api.json.gz").write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False).encode("utf-8")))


if __name__ == "__main__":
    data = data_dir()
    out = data / "napoletano" / "tatoeba"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    rows = []
    for s in json.loads(gzip.decompress((raw / "api.json.gz").read_bytes())):
        if s.get("is_unapproved"):
            continue
        for lang, code in PIVOTS.items():
            tr = [t for t in s.get("translations", []) if t["lang"] == lang and not t.get("is_unapproved")]
            direct = [t for t in tr if t.get("is_direct")]
            for t in direct or tr:
                rows.append(("nap", s["text"], code, t["text"], "", 0, f"tatoeba-{s['id']}"))
    write(out, rows)
