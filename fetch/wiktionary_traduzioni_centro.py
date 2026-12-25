"""Translation tables of the Italian and English Wiktionaries into Emilian, Romagnol and Corsican, from the JSONL
extractions of kaikki.org (wiktextract); CC BY-SA 4.0, the Wiktionary contributors.

    python fetch/wiktionary_traduzioni_centro.py <data> [--download]

As wiktionary_traduzioni_nw.py, whose filters this converter uses: each row of the "Traduzioni" / "Translations"
table of an Italian entry of it.wiktionary or an English entry of en.wiktionary that gives a word in one of these
languages is a pair (translation, headword); the sense label is not kept. Emilian (egl) and Romagnol (rgn) rows
go to emiliano/ as eml, Corsican (co) rows to corso/ as cos (folder wiktionary-traduzioni in each). clean=0,
group = headword.

--download streams the two dumps (43 MB and 534 MB gzipped) once and keeps in emiliano/wiktionary-traduzioni/raw
only the entries that have a row for one of these languages.
"""
import gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
import wiktionary_traduzioni_nw as nw

CODES = {"egl": ("eml", "emiliano"), "rgn": ("eml", "emiliano"), "eml": ("eml", "emiliano"),
         "co": ("cos", "corso")}


def download(raw, url):
    """Streams the dump and keeps the entries with a translation into CODES (only the fields used)."""
    req = urllib.request.Request(url, headers=nw.UA)
    n = 0
    with urllib.request.urlopen(req, timeout=600) as r, gzip.open(r, "rt", encoding="utf-8") as f, \
            gzip.open(raw.with_suffix(".part"), "wt", encoding="utf-8") as out:
        for line in f:
            if not any(f'"lang_code": "{c}"' in line for c in CODES):
                continue
            e = json.loads(line)
            tr = [t for t in e.get("translations", []) if t.get("lang_code") in CODES]
            if tr:
                n += 1
                out.write(json.dumps({"word": e.get("word"), "lang_code": e.get("lang_code"), "pos": e.get("pos"),
                                      "translations": tr}, ensure_ascii=False) + "\n")
    raw.with_suffix(".part").rename(raw)   # a broken download leaves only the .part, redone next time
    print(raw.name, n, "entries", file=sys.stderr)


def main():
    data = data_dir()
    rawdir = data / "emiliano" / "wiktionary-traduzioni" / "raw"
    nw.LANGS = {c: folder for c, (_, folder) in CODES.items()}
    out = {}
    for name, (piv, url) in nw.DUMPS.items():
        raw = rawdir / name
        if "--download" in sys.argv and not raw.exists():
            rawdir.mkdir(parents=True, exist_ok=True)
            time.sleep(1)
            download(raw, url)
        for folder, r in nw.rows(raw, piv):
            out.setdefault(folder, []).append((CODES[r[0]][0],) + r[1:])
    for folder, r in out.items():
        d = data / folder / "wiktionary-traduzioni"
        d.mkdir(parents=True, exist_ok=True)
        print(folder, file=sys.stderr)
        write(d, r)


if __name__ == "__main__":
    main()
