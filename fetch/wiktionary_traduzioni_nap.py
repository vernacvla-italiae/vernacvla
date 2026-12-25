"""Translation tables of the Italian and English Wiktionaries into Neapolitan, from the JSONL extractions
of kaikki.org (wiktextract); CC BY-SA 4.0, the Wiktionary contributors.

    python fetch/wiktionary_traduzioni_nap.py <data> [--download]

The same reading as wiktionary_traduzioni_nw.py, for the rows in Neapolitan (nap) of the "Traduzioni" /
"Translations" tables of the Italian entries of it.wiktionary and of the English entries of en.wiktionary:
each row is a pair (Neapolitan word, Italian or English headword). Translations with a note, a question
mark or brackets, rows of the tables of translations to be checked, archaic or obsolete forms, headwords
and translations longer than 4 words, and Italian or English headwords that are not entries of that
language are left out. clean=0, group = headword. --download streams the two dumps (43 MB and 534 MB
gzipped) and keeps in napoletano/wiktionary-traduzioni/raw only the entries with a Neapolitan row.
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
LANG = "nap"
BAD = re.compile(r"[?()\[\]{}<>=|/\d]|\.\.\.")
SKIP_POS = ("name", "prefix", "suffix", "character", "symbol", "abbrev", "letter")


def download(raw, url):
    """Streams the dump and keeps the entries with a Neapolitan translation (only the fields used)."""
    req = urllib.request.Request(url, headers=UA)
    n = 0
    with urllib.request.urlopen(req, timeout=600) as r, gzip.open(r, "rt", encoding="utf-8") as f, \
            gzip.open(raw.with_suffix(".part"), "wt", encoding="utf-8") as out:
        for line in f:
            if f'"lang_code": "{LANG}"' not in line:
                continue
            e = json.loads(line)
            tr = [t for t in e.get("translations", []) if t.get("lang_code") == LANG]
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
        if e.get("lang_code") != piv or not head or len(head.split()) > 4 or BAD.search(head):
            continue
        if e.get("pos") in SKIP_POS:
            continue
        for t in e["translations"]:
            w = (t.get("word") or "").strip()
            tags = set(t.get("tags", [])) | set(t.get("raw_tags", []))
            sense = (t.get("sense") or "").lower()
            if not w or t.get("note") or BAD.search(w) or len(w.split()) > 4 or "checked" in sense or "verificare" in sense:
                continue
            if w.lower() == head.lower() or "archaic" in tags or "obsolete" in tags:
                continue
            yield (LANG, w, piv, head, "", 0, head)


def main():
    d = data_dir() / "napoletano" / "wiktionary-traduzioni"
    rawdir = d / "raw"
    out = []
    for name, (piv, url) in DUMPS.items():
        raw = rawdir / name
        if "--download" in sys.argv and not raw.exists():
            rawdir.mkdir(parents=True, exist_ok=True)
            time.sleep(1)
            download(raw, url)
        out += rows(raw, piv)
    write(d, out)


if __name__ == "__main__":
    main()
