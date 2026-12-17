"""Headwords of the Tarantino entries of the English Wiktionary with their English glosses, from the JSONL
extraction of kaikki.org (wiktextract); CC BY-SA 4.0, the Wiktionary contributors. The entries have no usage
examples, so only the glosses are taken, with the rules of wiktionary_glosse_nap.py (first item of the gloss,
no explanation in parentheses, no form-of senses, at most 6 words, at most 3 senses a headword).

    python fetch/wiktionary_glosse_tarantino.py <data> [--download]
"""
import gzip, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from wiktionary_glosse_nap import UA, rows

URL = "https://kaikki.org/dictionary/Tarantino/kaikki.org-dictionary-Tarantino.jsonl"
NAME = "en-Tarantino.jsonl.gz"


def main():
    d = data_dir() / "pugliese/wiktionary-glosse-tarantino"
    raw = d / "raw"
    if "--download" in sys.argv:
        raw.mkdir(parents=True, exist_ok=True)
        time.sleep(1)
        data = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read()
        (raw / NAME).write_bytes(gzip.compress(data))
    write(d, (("apu",) + r[1:] for r in rows(raw / NAME, "en")))


if __name__ == "__main__":
    main()
