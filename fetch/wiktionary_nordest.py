"""Usage examples and quotations of the Venetan, Ladin and Cimbrian entries of the English Wiktionary
(with their English translation) and of the Venetian entries of the Italian Wiktionary (with the
Italian), from the JSONL extractions of kaikki.org (wiktextract); CC BY-SA 4.0, the Wiktionary
contributors.

    python fetch/wiktionary_nordest.py <data> [--download]

Only examples that carry a translation are kept; the "(literally: ...)" notes are cut, and a
translation with an unbalanced parenthesis (a source reference) is dropped. A Ladin example is kept
only when its sense, or failing that its entry, is labelled with a single variety (Gherdëina ->
lld_gherd, Badiot and Maró -> lld, Fascian -> lld_fassan, Fodom and Anpezan -> lld_misc): the
examples of words shared by several valleys do not say which valley they are written in. Cimbrian
is mostly Sette Comuni, the rest Lusérn: all cim. clean=0, group = headword.
"""
import gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DUMPS = {  # file: (lang or None for Ladin, pivot, folder, URL)
    "en-Venetan.jsonl.gz": ("vec", "en", "veneto",
                            "https://kaikki.org/dictionary/Venetan/kaikki.org-dictionary-Venetan.jsonl"),
    "it-Veneto.jsonl.gz": ("vec", "it", "veneto",
                           "https://kaikki.org/itwiktionary/Veneto/kaikki.org-dictionary-Veneto.jsonl"),
    "en-Ladin.jsonl.gz": (None, "en", "ladino",
                          "https://kaikki.org/dictionary/Ladin/kaikki.org-dictionary-Ladin.jsonl"),
    "en-Cimbrian.jsonl.gz": ("cim", "en", "cimbro",
                             "https://kaikki.org/dictionary/Cimbrian/kaikki.org-dictionary-Cimbrian.jsonl"),
}
LADIN = {"Gherdëina": "lld_gherd", "Badiot": "lld", "Maró": "lld", "Fascian": "lld_fassan",
         "Fodom": "lld_misc", "Anpezan": "lld_misc"}


def ladin(entry, sense):
    for tags in (sense.get("tags", []) + sense.get("raw_tags", []),
                 entry.get("tags", []) + entry.get("raw_tags", [])):
        v = {LADIN[t] for t in tags if t in LADIN}
        if v:
            return v.pop() if len(v) == 1 else None
    return None


def main():
    d = data_dir()
    rows = {}
    for name, (lang, pivot, folder, url) in DUMPS.items():
        raw = d / folder / "wiktionary-esempi/raw" / name
        if "--download" in sys.argv and not raw.exists():
            raw.parent.mkdir(parents=True, exist_ok=True)
            data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()
            raw.write_bytes(gzip.compress(data))
            time.sleep(1)
        for line in gzip.open(raw, "rt", encoding="utf-8"):
            e = json.loads(line)
            for sense in e.get("senses", []):
                l = lang or ladin(e, sense)
                if not l:
                    continue
                for x in sense.get("examples", []):
                    tr = (x.get("english") if pivot == "en" else None) or x.get("translation")
                    if not tr:
                        continue
                    tr = re.sub(r"\s*\(literally:[^()]*\)", "", tr).strip()
                    if tr.count("(") != tr.count(")"):
                        continue
                    text = x.get("text", "").replace("//", "/")
                    if re.search(r"[^\x00-\u024f\u1e00-\u1eff\u2000-\u206f\ua700-\ua7ff]", text):
                        continue                         # transliterations in other scripts
                    tr = tr.replace("//", "/").strip('"“” ')
                    rows.setdefault(folder, []).append((l, text, pivot, tr, "", 0, e["word"]))
    for folder, r in rows.items():
        write(d / folder / "wiktionary-esempi", r)


if __name__ == "__main__":
    main()
