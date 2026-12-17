"""Headwords of the Ligurian, Piedmontese and Lombard entries of the English Wiktionary (with their
English glosses) and of the Lombard entries of the Italian Wiktionary (with the Italian), from the
JSONL extractions of kaikki.org (wiktextract); CC BY-SA 4.0, the Wiktionary contributors. The usage
examples of the same entries are in wiktionary_nw.py.

    python fetch/wiktionary_glosse_nw.py <data> [--download]

Each sense gives the headword and the first item of its gloss (up to ";"), without the explanation
in parentheses ("cà", "house"), and at most 3 senses a headword are kept, as in
wiktionary_glosse_nap.py. Senses that point to another form (plural of, alternative form of,
"plurale di"), senses without a gloss and glosses longer than 6 words (definitions rather than
translations) are left out; so are the Lombard senses tagged "Classical" (the old Milanese of
Bonvesin), while those tagged "Eastern-Lombard" go to lmo_east. clean=0, group = headword. The JSONL
files are read from <folder>/wiktionary-glosse/raw or, if absent, from <folder>/wiktionary-esempi/raw
(where wiktionary_nw.py keeps them); --download fetches them into wiktionary-glosse/raw.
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
SKIP_TAGS = {"form-of", "alt-of", "no-gloss", "abbreviation", "misspelling", "Classical"}
FORM = re.compile(r"(?i)^(plural|feminine|masculine|alternative|inflection|apocopic|obsolete form|archaic form|"
                  r"(first|second|third)[- ]person|present|past|imperative|gerund|singular|form of|"
                  r"plurale|femminile|maschile|forma|variante|vedi|participio|prima persona|seconda persona|"
                  r"terza persona|abbreviazione|sinonimo)\b")


def gloss(g):
    g = re.sub(r"\([^()]*\)|\[[^\]]*\]", " ", g)
    g = g.split(";")[0].strip(" .,:")
    return " ".join(g.split())


def rows(path, lang, piv):
    for line in gzip.open(path, "rt", encoding="utf-8"):
        e = json.loads(line)
        word, seen = e.get("word", ""), []
        if e.get("pos") in ("suffix", "prefix", "article", "name") or not word or " " in word and e.get("pos") != "proverb":
            continue
        for s in e.get("senses", []):
            tags = set(s.get("tags", [])) | set(s.get("raw_tags", []))
            if SKIP_TAGS & tags or s.get("form_of") or s.get("alt_of"):
                continue
            for g in s.get("glosses", [])[:1]:
                g = gloss(g)
                if not g or FORM.match(g) or len(g.split()) > 6 or g.lower() in seen or g.lower() == word.lower():
                    continue
                seen.append(g.lower())
                if len(seen) <= 3:
                    yield ("lmo_east" if lang == "lmo" and "Eastern-Lombard" in tags else lang), word, piv, g, "", 0, word


def main():
    data, out = data_dir(), {}
    for name, (lang, piv, folder, url) in DUMPS.items():
        raw = data / folder / "wiktionary-glosse" / "raw" / name
        if "--download" in sys.argv:
            raw.parent.mkdir(parents=True, exist_ok=True)
            time.sleep(1)
            raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()))
        if not raw.exists():
            raw = data / folder / "wiktionary-esempi" / "raw" / name
        out.setdefault(folder, []).extend(rows(raw, lang, piv))
    for folder, r in out.items():
        (data / folder / "wiktionary-glosse").mkdir(parents=True, exist_ok=True)
        print(folder, file=sys.stderr)
        write(data / folder / "wiktionary-glosse", r)


if __name__ == "__main__":
    main()
