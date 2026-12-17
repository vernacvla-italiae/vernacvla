"""Headwords of the Sicilian and Sardinian entries of the English Wiktionary (with their English glosses)
and of the Sicilian entries of the Italian Wiktionary (with the Italian), from the kaikki.org (wiktextract)
JSONL files already downloaded for siciliano/wiktionary-esempi and sardo/wiktionary-esempi; CC BY-SA 4.0,
the Wiktionary contributors. The selection of senses and glosses is that of wiktionary_glosse_nap.py; glosses
that only say the headword is a name (surname, given name, town, river) are left out as well.

    python fetch/wiktionary_glosse_isole.py <data>
"""
import gzip, json, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from wiktionary_glosse_nap import FORM, SKIP_TAGS, gloss

NAME = re.compile(r"(?i)^(an? )?((male|female) given name|surname|cognome|nome proprio|placename|town|village|"
                  r"city|comune|frazione|island|river)\b")

FILES = {("siciliano", "scn"): {"en-Sicilian.jsonl.gz": "en", "it-Siciliano.jsonl.gz": "it"},
         ("sardo", "srd"): {"en-Sardinian.jsonl.gz": "en"}}


def rows(path, lang, piv):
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
                if not g or FORM.match(g) or NAME.match(g) or len(g.split()) > 6 or g.lower() in seen or g.lower() == word.lower():
                    continue
                seen.append(g.lower())
                if len(seen) <= 3:
                    yield lang, word, piv, g, "", 0, word


def main():
    for (folder, lang), files in FILES.items():
        raw = data_dir() / folder / "wiktionary-esempi/raw"
        out = []
        for name, piv in files.items():
            out += list(rows(raw / name, lang, piv))
        write(data_dir() / folder / "wiktionary-glosse", out)


if __name__ == "__main__":
    main()
