"""Usage examples and quotations of the Sicilian and Sardinian entries of the English Wiktionary (with
their English translation) and of the Sicilian entries of the Italian Wiktionary (with the Italian),
from the JSONL extractions of kaikki.org (wiktextract); CC BY-SA 4.0, the Wiktionary contributors.

    python fetch/wiktionary_esempi.py <data> [--download]

Only examples that carry a translation are kept; a translation that is a source reference rather
than a rendering (an unbalanced parenthesis) is dropped. Sardinian entries mix Logudorese,
Campidanese and LSC forms: all srd. clean=0, group = headword.
"""
import gzip, json, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DUMPS = {  # file: (lang, pivot, folder, URL)
    "en-Sicilian.jsonl.gz": ("scn", "en", "siciliano",
                             "https://kaikki.org/dictionary/Sicilian/kaikki.org-dictionary-Sicilian.jsonl"),
    "it-Siciliano.jsonl.gz": ("scn", "it", "siciliano",
                              "https://kaikki.org/itwiktionary/Siciliano/kaikki.org-dictionary-Siciliano.jsonl"),
    "en-Sardinian.jsonl.gz": ("srd", "en", "sardo",
                              "https://kaikki.org/dictionary/Sardinian/kaikki.org-dictionary-Sardinian.jsonl"),
}
DATA = data_dir()

rows = {"siciliano": [], "sardo": []}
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
                if not tr or tr.count("(") != tr.count(")"):
                    continue
                rows[folder].append((lang, x.get("text", ""), pivot, tr, "", 0, e["word"]))
for folder, r in rows.items():
    write(DATA / folder / "wiktionary-esempi", r)
