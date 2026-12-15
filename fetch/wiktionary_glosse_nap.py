"""Headwords of the Neapolitan entries of the English Wiktionary (with their English glosses) and of the
Italian Wiktionary (with the Italian), from the JSONL extractions of kaikki.org (wiktextract); CC BY-SA
4.0, the Wiktionary contributors. The usage examples of the same entries are in wiktionary_nap.py.

    python fetch/wiktionary_glosse_nap.py <data> [--download]

Each sense gives the headword and the first item of its gloss (up to ";"), without the explanation in
parentheses ("mare", "sea"), and at most 3 senses a headword are kept. Senses that point to another
form (plural of, feminine of, alternative form of, "plurale di") and glosses longer than 6 words
(definitions rather than translations) are left out. clean=0, group = headword. The two JSONL files are
read from raw/ or, if absent, from napoletano/wiktionary-esempi/raw; --download fetches them into raw/.
"""
import gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
FILES = {"en-Neapolitan.jsonl.gz": ("en", "https://kaikki.org/dictionary/Neapolitan/kaikki.org-dictionary-Neapolitan.jsonl"),
         "it-Napoletano.jsonl.gz": ("it", "https://kaikki.org/itwiktionary/Napoletano/kaikki.org-dictionary-Napoletano.jsonl")}
SKIP_TAGS = {"form-of", "alt-of", "no-gloss", "abbreviation", "misspelling"}
FORM = re.compile(r"(?i)^(plural|feminine|masculine|alternative|inflection|apocopic|obsolete form|archaic form|"
                  r"(first|second|third)[- ]person|present|past|imperative|gerund|singular|form of|"
                  r"plurale|femminile|maschile|forma|variante|vedi|participio|prima persona|seconda persona|"
                  r"terza persona|abbreviazione|sinonimo)\b")


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    for name, (_, url) in FILES.items():
        time.sleep(1)
        data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()
        (raw / name).write_bytes(gzip.compress(data))


def gloss(g):
    g = re.sub(r"\([^()]*\)|\[[^\]]*\]", " ", g)
    g = g.split(";")[0].strip(" .,:")
    return " ".join(g.split())


def rows(path, piv):
    for line in gzip.open(path, "rt", encoding="utf-8"):
        e = json.loads(line)
        word, seen = e.get("word", ""), []
        if e.get("pos") in ("suffix", "prefix", "article") or not word or " " in word and e.get("pos") != "proverb":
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
                    yield "nap", word, piv, g, "", 0, word


def main():
    d = data_dir() / "napoletano/wiktionary-glosse"
    raw = d / "raw"
    if "--download" in sys.argv:
        download(raw)
    if not all((raw / n).exists() for n in FILES):
        raw = data_dir() / "napoletano/wiktionary-esempi/raw"
    out = []
    for name, (piv, _) in FILES.items():
        out += list(rows(raw / name, piv))
    write(d, out)


if __name__ == "__main__":
    main()
