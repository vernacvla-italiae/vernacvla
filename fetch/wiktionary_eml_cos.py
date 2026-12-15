"""Usage examples and quotations of the Emilian, Romagnol and Corsican entries of the English Wiktionary,
with their English translation, from the JSONL extractions of kaikki.org (wiktextract); CC BY-SA 4.0, the
Wiktionary contributors.

    python fetch/wiktionary_eml_cos.py <data> [--download]

Only examples that carry a translation are kept; the "(literally: ...)" notes are cut from the English,
and a translation with an unbalanced parenthesis (a source reference) is dropped. Emilian and Romagnol
are both eml. clean=0, group = headword.
"""
import gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DUMPS = {"Emilian": ("eml", "emiliano"), "Romagnol": ("eml", "emiliano"), "Corsican": ("cos", "corso")}
URL = "https://kaikki.org/dictionary/{0}/kaikki.org-dictionary-{0}.jsonl"


def main():
    d = data_dir()
    rows = {}
    for name, (lang, folder) in DUMPS.items():
        raw = d / folder / "wiktionary-esempi/raw" / f"en-{name}.jsonl.gz"
        if "--download" in sys.argv and not raw.exists():
            raw.parent.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(URL.format(name), headers=UA)
            raw.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=300).read()))
            time.sleep(1)
        for line in gzip.open(raw, "rt", encoding="utf-8"):
            e = json.loads(line)
            for sense in e.get("senses", []):
                for x in sense.get("examples", []):
                    tr = x.get("english") or x.get("translation") or ""
                    tr = re.sub(r"\s*\((?:literally|lit\.)[^()]*\)", "", tr).strip()
                    if not tr or tr.count("(") != tr.count(")"):
                        continue
                    rows.setdefault(folder, []).append((lang, x.get("text", ""), "en", tr, "", 0, e["word"]))
    for folder, r in rows.items():
        write(d / folder / "wiktionary-esempi", r)


if __name__ == "__main__":
    main()
