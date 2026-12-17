"""Headwords of the Sicilian Wiktionary (scn.wiktionary.org) with the Italian and English words of their
translation table, from the pages-articles dump of Wikimedia; CC BY-SA 4.0, the Wiktionary contributors.

    python fetch/scn_wiktionary.py <data> [--download]

A page is Sicilian up to the first header of another language ({{-co-}}, {{-it-}}, {{-sdn-}}, ...), which
the Sicilian Wiktionary uses for the entries of other languages; the {{-scn-}} header is optional. In the
Sicilian part, each line ":* {{it}}: [[...]]" (or {{en}}) gives the translations: the sense numbers ("1.",
"2.") and the gender and number templates are dropped, the items are split at commas and semicolons, and
at most 3 are kept a headword and language; empty links ("[[]]") are skipped. Pages outside the main
namespace, redirects and headwords with digits are left out. Single words and short phrases (about 600
"Sprissioni siciliani"): clean=0, group = headword. --download fetches the dump into raw/.
"""
import bz2, html, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DUMP = "scnwiktionary-latest-pages-articles.xml.bz2"
URL = "https://dumps.wikimedia.org/scnwiktionary/latest/" + DUMP
# section headers of the Sicilian Wiktionary that are not languages
SECTIONS = set("pron etym etim rel trans hyph standard6 noun verb adj ref scn phrase adverb adv var prep pronoun "
               "compar num name syn interj symb art conj ant prov suff pref drv quot example der conf acronym".split())
HEADER = re.compile(r"^\{\{-([A-Za-z0-9]+)-\}\}", re.M)
TRANS = re.compile(r"^:\*\s*\{\{(it|en)\}\}\s*:?(.*)$", re.M)
PAGE = re.compile(r"<title>([^<]*)</title>\s*<ns>0</ns>.*?<text[^>]*>(.*?)</text>", re.S)


def items(s):
    s = re.sub(r"\{\{[^{}]*\}\}|\([^()]*\)|<[^>]*>|'''?", " ", s)
    s = re.sub(r"\[\[[^\]|]*\|([^\]]*)\]\]", r"\1", s)
    s = s.replace("[[", "").replace("]]", "")
    s = re.sub(r"(?:^|(?<=[\s,;]))\d+\s*[.)]\s*", " ", s)
    for x in re.split(r"[,;/]", s):
        x = " ".join(x.split()).strip(" .:-")
        if x and not re.search(r"[\d=|{}\[\]?()]", x):
            yield x


def rows(path):
    text = bz2.open(path, "rt", encoding="utf-8").read()
    for title, body in PAGE.findall(text):
        title, body = html.unescape(title).strip(), html.unescape(body)
        if body.lstrip().lower().startswith("#redirect") or re.search(r"\d", title):
            continue
        cut = next((m.start() for m in HEADER.finditer(body) if m.group(1).lower() not in SECTIONS), len(body))
        kept = {"it": [], "en": []}
        for lang, rest in TRANS.findall(body[:cut]):
            for x in items(rest):
                if x.lower() not in (y.lower() for y in kept[lang]) and x.lower() != title.lower() and len(kept[lang]) < 3:
                    kept[lang].append(x)
        for lang in ("it", "en"):
            for x in kept[lang]:
                yield "scn", title, lang, x, "", 0, title


def main():
    d = data_dir() / "siciliano/scn-wiktionary"
    raw = d / "raw"
    if "--download" in sys.argv:
        raw.mkdir(parents=True, exist_ok=True)
        time.sleep(1)
        (raw / DUMP).write_bytes(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read())
    write(d, rows(raw / DUMP))


if __name__ == "__main__":
    main()
