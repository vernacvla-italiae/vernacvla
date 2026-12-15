"""Usage examples and quotations of the Neapolitan entries of the English Wiktionary (with their English
translation) and of the Italian Wiktionary (with the Italian), from the JSONL extractions of kaikki.org
(wiktextract); CC BY-SA 4.0, the Wiktionary contributors.

    python fetch/wiktionary_nap.py <data> [--download]

Only examples that carry a translation are kept. In the Italian Wiktionary the "translation" field of a
quotation often holds its source ("- Basile, Quarta iornata", "De Filippo, La tempesta"): such rows are
dropped, and so are the rows whose text is a bibliographic line ("1635, Pentamerone IV.5, ...") or whose
translation is a placeholder, and two quotations that are in Italian (Dante under "tiempo", the film
Brancaleone under "ô veramente"). clean=0, group = headword.
"""
import gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DUMPS = {  # file: (pivot, URL)
    "en-Neapolitan.jsonl.gz": ("en", "https://kaikki.org/dictionary/Neapolitan/kaikki.org-dictionary-Neapolitan.jsonl"),
    "it-Napoletano.jsonl.gz": ("it", "https://kaikki.org/itwiktionary/Napoletano/kaikki.org-dictionary-Napoletano.jsonl"),
}
SOURCE = re.compile(r"^\s*[-–—]|\b(Basile|De Filippo|Cortese|Di Giacomo|Russo|Viviani|iornata|[Gg]iornata)\b")
ITALIAN = re.compile(r"lo villanello|Brancaleone")

if __name__ == "__main__":
    data = data_dir()
    out = data / "napoletano" / "wiktionary-esempi"
    rows = []
    for name, (pivot, url) in DUMPS.items():
        raw = out / "raw" / name
        if "--download" in sys.argv:
            raw.parent.mkdir(parents=True, exist_ok=True)
            raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()))
            time.sleep(1)
        for line in gzip.open(raw, "rt", encoding="utf-8"):
            e = json.loads(line)
            for sense in e.get("senses", []):
                for x in sense.get("examples", []):
                    tr = (x.get("english") if pivot == "en" else None) or x.get("translation")
                    text = x.get("text", "")
                    if re.match(r"\d|\d\d?th c\.", text) or "please add" in (tr or "") or ITALIAN.search(text):
                        continue
                    if not tr or tr.count("(") != tr.count(")") or (pivot == "it" and SOURCE.search(tr)):
                        continue
                    rows.append(("nap", text, pivot, tr, "", 0, e["word"]))
    write(out, rows)
