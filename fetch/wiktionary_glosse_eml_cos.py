"""Headwords of the Emilian, Romagnol and Corsican entries of the English Wiktionary with their English glosses,
from the JSONL extractions of kaikki.org (wiktextract); CC BY-SA 4.0, the Wiktionary contributors. The usage
examples of the same entries are in wiktionary_eml_cos.py. The Italian Wiktionary has no section for these
languages in kaikki.org.

    python fetch/wiktionary_glosse_eml_cos.py <data> [--download]

Read as in wiktionary_glosse_nap.py: each sense gives the headword and the first item of its gloss (up to
";"), without the explanation in parentheses ("zinzèla", "mosquito"), and at most 3 senses a headword are
kept. Senses that point to another form (plural of, feminine of, alternative form of) and glosses longer than
6 words (definitions rather than translations) are left out, and so are proper names. Emilian and Romagnol
are both eml. clean=0, group = headword. The JSONL files are read from raw/ or, if absent, from the raw/ of
the wiktionary-esempi folders; --download fetches them into raw/.
"""
import gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DUMPS = {"Emilian": ("eml", "emiliano"), "Romagnol": ("eml", "emiliano"), "Corsican": ("cos", "corso")}
URL = "https://kaikki.org/dictionary/{0}/kaikki.org-dictionary-{0}.jsonl"
SKIP_TAGS = {"form-of", "alt-of", "no-gloss", "abbreviation", "misspelling"}
FORM = re.compile(r"(?i)^(plural|feminine|masculine|alternative|inflection|apocopic|obsolete form|archaic form|"
                  r"(first|second|third)[- ]person|present|past|imperative|gerund|singular|form of|"
                  r"contraction|clipping|diminutive of|augmentative of|pejorative of|initialism|synonym of)\b")


def gloss(g):
    g = re.sub(r"\([^()]*\)|\[[^\]]*\]", " ", g)
    g = g.split(";")[0].strip(" .,:")
    return " ".join(g.split())


def rows(path, lang):
    for line in gzip.open(path, "rt", encoding="utf-8"):
        e = json.loads(line)
        word, seen = e.get("word", ""), []
        if e.get("pos") in ("suffix", "prefix", "article", "name", "character", "symbol") or not word \
                or " " in word and e.get("pos") != "proverb":
            continue
        for s in e.get("senses", []):
            if SKIP_TAGS & set(s.get("tags", [])) or s.get("form_of") or s.get("alt_of"):
                continue
            for g in s.get("glosses", [])[:1]:
                g = gloss(g)
                if not g or FORM.match(g) or len(g.split()) > 6 or g.lower() in seen or g.lower() == word.lower():
                    continue
                seen.append(g.lower())
                if len(seen) <= 3:
                    yield lang, word, "en", g, "", 0, word


def main():
    d = data_dir()
    out = {}
    for name, (lang, folder) in DUMPS.items():
        raw = d / folder / "wiktionary-glosse/raw"
        fn = f"en-{name}.jsonl.gz"
        if "--download" in sys.argv and not (raw / fn).exists():
            raw.mkdir(parents=True, exist_ok=True)
            time.sleep(1)
            data = urllib.request.urlopen(urllib.request.Request(URL.format(name), headers=UA), timeout=300).read()
            (raw / fn).write_bytes(gzip.compress(data))
        if not (raw / fn).exists():
            raw = d / folder / "wiktionary-esempi/raw"
        out.setdefault(folder, []).extend(rows(raw / fn, lang))
    for folder, rs in out.items():
        (d / folder / "wiktionary-glosse").mkdir(parents=True, exist_ok=True)
        write(d / folder / "wiktionary-glosse", rs)


if __name__ == "__main__":
    main()
