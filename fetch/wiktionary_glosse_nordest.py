"""Headwords of the Venetan, Friulian, Ladin and Cimbrian entries of the English Wiktionary (with their English
glosses) and of the Venetian entries of the Italian Wiktionary (with the Italian), from the JSONL extractions of
kaikki.org (wiktextract); CC BY-SA 4.0, the Wiktionary contributors. The usage examples of the Venetan, Ladin and
Cimbrian entries are in wiktionary_nordest.py (the Friulian entries have only 3, the Lord's Prayer, not taken).

    python fetch/wiktionary_glosse_nordest.py <data> [--download]

Glosses as in wiktionary_glosse_nw.py: each sense gives the headword and the first item of its gloss (up to ";"),
without the explanation in parentheses ("cjase", "house"), at most 3 senses a headword; senses that point to
another form (plural of, alternative form of), senses without a gloss and glosses longer than 6 words (definitions
rather than translations) are left out. A Ladin headword is kept only when its sense, or failing that its entry,
is labelled with a single variety (Gherdëina -> lld_gherd, Badiot and Maró -> lld, Fascian -> lld_fassan, Fodom
and Anpezan -> lld_misc), as in wiktionary_nordest.py; Cimbrian is mostly Sette Comuni, the rest Lusérn: all cim.
clean=0, group = headword. The Venetan, Ladin and Cimbrian files are read from <folder>/wiktionary-esempi/raw (downloaded on
2026-12-15 for wiktionary_nordest.py) when <folder>/wiktionary-glosse/raw has none; --download fetches all the
files into wiktionary-glosse/raw (the Friulian one, which wiktionary_nordest.py does not read, is always kept there).
"""
import gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
K = "https://kaikki.org/dictionary/{0}/kaikki.org-dictionary-{0}.jsonl"
DUMPS = {  # file: (lang or None for Ladin, pivot, folder, URL)
    "en-Venetan.jsonl.gz": ("vec", "en", "veneto", K.format("Venetan")),
    "it-Veneto.jsonl.gz": ("vec", "it", "veneto",
                           "https://kaikki.org/itwiktionary/Veneto/kaikki.org-dictionary-Veneto.jsonl"),
    "en-Friulian.jsonl.gz": ("fur", "en", "friulano", K.format("Friulian")),
    "en-Ladin.jsonl.gz": (None, "en", "ladino", K.format("Ladin")),
    "en-Cimbrian.jsonl.gz": ("cim", "en", "cimbro", K.format("Cimbrian")),
}
LADIN = {"Gherdëina": "lld_gherd", "Badiot": "lld", "Maró": "lld", "Fascian": "lld_fassan",
         "Fodom": "lld_misc", "Anpezan": "lld_misc"}
SKIP_TAGS = {"form-of", "alt-of", "no-gloss", "abbreviation", "misspelling"}
FORM = re.compile(r"(?i)^(plural|feminine|masculine|alternative|inflection|apocopic|obsolete form|archaic form|"
                  r"(first|second|third)[- ]person|present|past|imperative|gerund|singular|form of|"
                  r"plurale|femminile|maschile|forma|variante|vedi|participio|prima persona|seconda persona|"
                  r"terza persona|abbreviazione|sinonimo)\b")


def ladin(entry, sense):
    for tags in (sense.get("tags", []) + sense.get("raw_tags", []),
                 entry.get("tags", []) + entry.get("raw_tags", [])):
        v = {LADIN[t] for t in tags if t in LADIN}
        if v:
            return v.pop() if len(v) == 1 else None
    return None


def gloss(g):
    g = re.sub(r"\([^()]*\)|\[[^\]]*\]", " ", g)
    g = g.split(";")[0].strip(" .,:")
    return " ".join(g.split())


def glosses(path, lang, piv):
    for line in gzip.open(path, "rt", encoding="utf-8"):
        e = json.loads(line)
        word, seen = e.get("word", ""), []
        if e.get("pos") in ("suffix", "prefix", "article", "name") or not word or " " in word and e.get("pos") != "proverb":
            continue
        for s in e.get("senses", []):
            tags = set(s.get("tags", [])) | set(s.get("raw_tags", []))
            if SKIP_TAGS & tags or s.get("form_of") or s.get("alt_of"):
                continue
            lg = lang or ladin(e, s)
            if not lg:
                continue
            for g in s.get("glosses", [])[:1]:
                g = gloss(g)
                if not g or FORM.match(g) or len(g.split()) > 6 or g.lower() in seen or g.lower() == word.lower():
                    continue
                seen.append(g.lower())
                if len(seen) <= 3:
                    yield lg, word, piv, g, "", 0, word


def main():
    data, out = data_dir(), {}
    for name, (lang, piv, folder, url) in DUMPS.items():
        raw = data / folder / "wiktionary-glosse" / "raw" / name
        if "--download" in sys.argv or (lang == "fur" and not raw.exists()):
            raw.parent.mkdir(parents=True, exist_ok=True)
            time.sleep(1)
            raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()))
        if not raw.exists():
            raw = data / folder / "wiktionary-esempi" / "raw" / name
        out.setdefault((folder, "wiktionary-glosse"), []).extend(glosses(raw, lang, piv))
    for (folder, sub), r in out.items():
        (data / folder / sub).mkdir(parents=True, exist_ok=True)
        print(folder, sub, file=sys.stderr)
        write(data / folder / sub, r)


if __name__ == "__main__":
    main()
