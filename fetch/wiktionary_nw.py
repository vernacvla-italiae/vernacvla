"""Usage examples and quotations of the Ligurian, Piedmontese and Lombard entries of the English
Wiktionary (with their English translation) and of the Lombard entries of the Italian Wiktionary
(with the Italian), from the JSONL extractions of kaikki.org (wiktextract); CC BY-SA 4.0, the
Wiktionary contributors.

    python fetch/wiktionary_nw.py <data> [--download]

Only examples that carry a translation are kept; a placeholder ("please add an English
translation") or a translation that is a source reference (an unbalanced parenthesis) is dropped.
A trailing " (KJV)" is stripped from the English. The Lombard quotations older than 1500 (Old
Milanese of Bonvesin and Barsegapè, whose English is loose) are left out, and the Bergamasque ones
are lmo_east; the other Lombard rows are lmo. clean=0, group = headword.
"""
import gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DUMPS = {  # file: (lang, pivot, folder, URL)
    "en-Ligurian.jsonl.gz": ("lij", "en", "ligure",
                             "https://kaikki.org/dictionary/Ligurian/kaikki.org-dictionary-Ligurian.jsonl"),
    "en-Piedmontese.jsonl.gz": ("pms", "en", "piemontese",
                                "https://kaikki.org/dictionary/Piedmontese/kaikki.org-dictionary-Piedmontese.jsonl"),
    "en-Lombard.jsonl.gz": ("lmo", "en", "lombardo",
                            "https://kaikki.org/dictionary/Lombard/kaikki.org-dictionary-Lombard.jsonl"),
    "it-Lombardo.jsonl.gz": ("lmo", "it", "lombardo",
                             "https://kaikki.org/itwiktionary/Lombardo/kaikki.org-dictionary-Lombardo.jsonl"),
}
DATA = data_dir()

rows = {"ligure": [], "piemontese": [], "lombardo": []}
for name, (lang, pivot, folder, url) in DUMPS.items():
    raw = DATA / folder / "wiktionary-esempi" / "raw" / name
    if "--download" in sys.argv:
        raw.parent.mkdir(parents=True, exist_ok=True)
        data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()
        raw.write_bytes(gzip.compress(data))
        time.sleep(1)
    for line in gzip.open(raw, "rt", encoding="utf-8"):
        e = json.loads(line)
        for sense in e.get("senses", []):
            for x in sense.get("examples", []):
                tr = x.get("english") if pivot == "en" else None
                tr = tr or x.get("translation")
                if not tr or tr.count("(") != tr.count(")") or "please add" in tr.lower():
                    continue
                text = x.get("text", "").split("\n")[-1]     # a quotation opens with its source
                tr = re.sub(r"\s*\(KJV\)$", "", tr)
                src, code = x.get("ref") or "", lang
                if lang == "lmo":
                    year = re.match(r"\D{0,3}(\d{3,4})\b|(\d+)(?:th|st|nd|rd)\b", src)
                    if year and (int(year[1]) < 1500 if year[1] else int(year[2]) < 16):
                        continue                              # Old Lombard
                    if "bergamasc" in src.lower():
                        code = "lmo_east"
                rows[folder].append((code, text, pivot, tr, "", 0, e["word"]))
for folder, r in rows.items():
    write(DATA / folder / "wiktionary-esempi", r)
