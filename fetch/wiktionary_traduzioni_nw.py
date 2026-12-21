"""Translation tables of the Italian and English Wiktionaries into Piedmontese, Ligurian, Lombard and
Franco-Provençal, from the JSONL extractions of kaikki.org (wiktextract); CC BY-SA 4.0, the Wiktionary
contributors.

    python fetch/wiktionary_traduzioni_nw.py <data> [--download]

The other wiktionary_* converters read the entries of these languages (their headwords and examples);
this one reads the other direction, the "Traduzioni" / "Translations" tables of the Italian entries of
it.wiktionary and of the English entries of en.wiktionary, each row a word in our variety given for
the headword ("libero" -> pms "lìbero", lij "franco"). The pair is (translation, headword); the sense
label of the table is not kept. Translations with a note, a question mark or brackets, rows of
the "Translations to be checked" tables, headwords and translations longer than 4 words, and Italian
headwords that are not Italian entries are left out. The Ligurian rows go to ligure/, the Piedmontese
ones to piemontese/, the Lombard ones to lombardo/ and the Franco-Provençal ones to francoprovenzale/
(folder wiktionary-traduzioni in each). clean=0, group = headword.

--download streams the two dumps (43 MB and 534 MB gzipped) once and keeps in
piemontese/wiktionary-traduzioni/raw only the entries that have a row for one of the four languages.
"""
import gzip, json, re, sys, time, urllib.request
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DUMPS = {  # raw file: (pivot, URL)
    "it-Italiano-traduzioni.jsonl.gz": ("it", "https://kaikki.org/itwiktionary/Italiano/kaikki.org-dictionary-Italiano.jsonl.gz"),
    "en-English-translations.jsonl.gz": ("en", "https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl.gz"),
}
LANGS = {"pms": "piemontese", "lij": "ligure", "lmo": "lombardo", "frp": "francoprovenzale"}
BAD = re.compile(r"[?()\[\]{}<>=|/\d]|\.\.\.")


def download(raw, url):
    """Streams the dump and keeps the entries with a translation into LANGS (only the fields used)."""
    req = urllib.request.Request(url, headers=UA)
    n = 0
    with urllib.request.urlopen(req, timeout=600) as r, gzip.open(r, "rt", encoding="utf-8") as f, \
            gzip.open(raw.with_suffix(".part"), "wt", encoding="utf-8") as out:
        for line in f:
            if not any(f'"lang_code": "{c}"' in line for c in LANGS):
                continue
            e = json.loads(line)
            tr = [t for t in e.get("translations", []) if t.get("lang_code") in LANGS]
            if tr:
                n += 1
                out.write(json.dumps({"word": e.get("word"), "lang_code": e.get("lang_code"), "pos": e.get("pos"),
                                      "translations": tr}, ensure_ascii=False) + "\n")
    raw.with_suffix(".part").rename(raw)   # a broken download leaves only the .part, redone next time
    print(raw.name, n, "entries", file=sys.stderr)


def rows(raw, piv):
    for line in gzip.open(raw, "rt", encoding="utf-8"):
        e = json.loads(line)
        head = (e.get("word") or "").strip()
        if e.get("lang_code") not in ("it", "en") or not head or len(head.split()) > 4 or BAD.search(head):
            continue
        if e.get("pos") in ("name", "prefix", "suffix", "character", "symbol", "abbrev", "letter"):
            continue
        for t in e["translations"]:
            w = (t.get("word") or "").strip()
            tags = set(t.get("tags", [])) | set(t.get("raw_tags", []))
            sense = (t.get("sense") or "").lower()
            if not w or t.get("note") or BAD.search(w) or len(w.split()) > 4 or "checked" in sense or "verificare" in sense:
                continue
            if w.lower() == head.lower() or "archaic" in tags or "obsolete" in tags:
                continue
            yield LANGS[t["lang_code"]], (t["lang_code"], w, piv, head, "", 0, head)


def main():
    data = data_dir()
    rawdir = data / "piemontese" / "wiktionary-traduzioni" / "raw"
    out = {}
    for name, (piv, url) in DUMPS.items():
        raw = rawdir / name
        if "--download" in sys.argv and not raw.exists():
            rawdir.mkdir(parents=True, exist_ok=True)
            time.sleep(1)
            download(raw, url)
        for folder, r in rows(raw, piv):
            out.setdefault(folder, []).append(r)
    for folder, r in out.items():
        d = data / folder / "wiktionary-traduzioni"
        d.mkdir(parents=True, exist_ok=True)
        print(folder, file=sys.stderr)
        write(d, r)


if __name__ == "__main__":
    main()
