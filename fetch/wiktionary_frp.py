"""Headwords of the Franco-Provençal entries of the English Wiktionary with their English glosses, and the few
usage examples that have an English translation, from the JSONL extraction of kaikki.org (wiktextract);
CC BY-SA 4.0, the Wiktionary contributors.

    python fetch/wiktionary_frp.py <data> [--download]

The glosses are read as in wiktionary_glosse_nw.py (first item of the gloss, at most 3 senses a headword, no
form-of senses, no glosses longer than 6 words). The Franco-Provençal of the English Wiktionary is mostly the
supradialectal ORB spelling and the dialects of Savoy, Bresse and Dauphiné, not those of the Aosta Valley and
Piedmont. clean=0, group = headword.
"""
import gzip, json, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from wiktionary_glosse_nw import UA, rows as gloss_rows

URL = "https://kaikki.org/dictionary/Franco-Proven%C3%A7al/kaikki.org-dictionary-FrancoProven%C3%A7al.jsonl"


def examples(path):
    for line in gzip.open(path, "rt", encoding="utf-8"):
        e = json.loads(line)
        for s in e.get("senses", []):
            for x in s.get("examples", []):
                en = x.get("english") or x.get("translation")
                if x.get("text") and en:
                    yield "frp", x["text"], "en", en, "", 0, e.get("word", "")


def main():
    d = data_dir() / "francoprovenzale" / "wiktionary-glosse"
    raw = d / "raw" / "en-Franco-Provencal.jsonl.gz"
    if "--download" in sys.argv:
        raw.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(URL, headers=UA)
        raw.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=300).read()))
    write(d, list(gloss_rows(raw, "frp", "en")) + list(examples(raw)))


if __name__ == "__main__":
    main()
