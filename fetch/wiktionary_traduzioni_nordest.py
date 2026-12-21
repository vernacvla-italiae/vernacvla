"""Translation tables of the Italian and English Wiktionaries into Venetian, Friulian, Ladin and Cimbrian, from the
JSONL extractions of kaikki.org (wiktextract); CC BY-SA 4.0, the Wiktionary contributors.

    python fetch/wiktionary_traduzioni_nordest.py <data> [--download]

As wiktionary_traduzioni_nw.py, whose download and filters this converter uses: each row of the "Traduzioni" /
"Translations" table of an Italian entry of it.wiktionary or an English entry of en.wiktionary that gives a word in
one of these languages is a pair (translation, headword); the sense label is not kept. A Ladin row is kept only when
its tags name a single valley (Gherdëina -> lld_gherd, Badiot and Maró -> lld, Fascian -> lld_fassan, Fodom and
Anpezan -> lld_misc), as in wiktionary_nordest.py; the rows of the other Ladin translations do not say which valley
they are written in. Venetian rows go to veneto/, Friulian ones to friulano/, Ladin ones to ladino/, Cimbrian ones
to cimbro/ (folder wiktionary-traduzioni in each). clean=0, group = headword.

--download streams the two dumps (43 MB and 534 MB gzipped) once and keeps in veneto/wiktionary-traduzioni/raw only
the entries that have a row for one of these languages.
"""
import gzip, json, re, sys, time, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
import wiktionary_traduzioni_nw as nw

nw.LANGS = {"vec": "veneto", "fur": "friulano", "lld": "ladino", "cim": "cimbro"}
VALLEY = [(r"gherd|gard|gröd", "lld_gherd"), (r"badiot|badia|mar[oó]|mareo|marebb", "lld"),
          (r"fasc|fass", "lld_fassan"), (r"fodom|livinal|anpez|ampez", "lld_misc")]


def valley(t):
    tags = " ".join(t.get("tags", []) + t.get("raw_tags", [])).lower()
    found = {code for pat, code in VALLEY if re.search(pat, tags)}
    return found.pop() if len(found) == 1 else None


def main():
    data = data_dir()
    rawdir = data / "veneto" / "wiktionary-traduzioni" / "raw"
    out = {}
    for name, (piv, url) in nw.DUMPS.items():
        raw = rawdir / name
        if "--download" in sys.argv and not raw.exists():
            rawdir.mkdir(parents=True, exist_ok=True)
            time.sleep(1)
            nw.download(raw, url)
        tr = {}   # (lang_code, word, head) -> translation row, to read the Ladin tags
        for line in gzip.open(raw, "rt", encoding="utf-8"):
            e = json.loads(line)
            for t in e["translations"]:
                tr[(t["lang_code"], (t.get("word") or "").strip(), (e.get("word") or "").strip())] = t
        for folder, r in nw.rows(raw, piv):
            if r[0] == "lld":
                code = valley(tr.get(("lld", r[1], r[3]), {}))
                if not code:
                    continue
                r = (code,) + r[1:]
            out.setdefault(folder, []).append(r)
    for folder, r in out.items():
        d = data / folder / "wiktionary-traduzioni"
        d.mkdir(parents=True, exist_ok=True)
        print(folder, file=sys.stderr)
        write(d, r)


if __name__ == "__main__":
    main()
