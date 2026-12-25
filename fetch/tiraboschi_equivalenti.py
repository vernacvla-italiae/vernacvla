"""Bergamasque proverbs of Antonio Tiraboschi, Raccolta di proverbi bergamaschi (Bergamo, 1875), with the Tuscan
proverb of the same sense that Tiraboschi quotes after them, marked "(Tosc.)", from the proofread transcription of
it.wikisource already kept by fetch/tiraboschi_proverbi.py in lombardo/tiraboschi-proverbi/raw.

    python fetch/tiraboschi_equivalenti.py [<data>]

An entry is "'''Bergamasque''' — ''literal Italian'' — comment"; when the comment quotes a Tuscan proverb, it is the
sentence or clause just before "(Tosc.)" ("'''Vestì sö ü pal che 'l par ü cardinàl''' — ''Vestite un palo, pare un
cardinale'' — Vesti una colonna, la pare una bella donna (Tosc.)"). When the Tuscan proverb takes the place of the
literal rendering ("''Chi ama, teme'' (Tosc.)") it is the italic text. The clause is cut at the last colon,
semicolon, dash or connective before it ("perchè", "e", "cioè", "dicono"), so the explanation that introduces it
is left out; a clause that starts in lowercase is a gloss of the comment ("non si nascondono (Tosc.)") and is left
out too. Only the pages transcribed on Wikisource are used. Writes idioms.tsv (lang, saying, literal_it,
equivalent_it, meaning, source) into data/lombardo/tiraboschi-equivalenti; source = page of the Wikisource index.
"""
import gzip, html, json, pathlib, re, sys

DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parents[2] / "data"
RAW = DATA / "lombardo" / "tiraboschi-proverbi" / "raw" / "pages.json.gz"
OUT = DATA / "lombardo" / "tiraboschi-equivalenti"


def plain(s):
    s = re.sub(r"(?s)<ref.*?</ref>|<[^>]+>", "", s)
    s = re.sub(r"\{\{(?:Sc|Pt|w|AutoreCitato|TestoAssente)\|(?:[^{}|]*\|)?([^{}|]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    return " ".join(html.unescape(s).replace("’", "'").split())


INTRO = re.compile(r".*(?:[:;]|\bperch[eè]|\bcio[eè]|\bdicono|\bdicesi|\bsi dice|\bdiciamo|\bcome|\bonde|\bo anche|"
                   r"\bil Toscano|\bi Toscani|\bed? anche|\bovvero|\boppure|\bquindi|\b[Pp]er lo meno|^e)\s+", re.S)


def tuscan(rest):
    """the Tuscan proverb before the first "(Tosc.)" of the comment, or ''"""
    m = re.search(r"\(Tosc\.?\)", rest)
    if not m:
        return ""
    before = rest[:m.start()].rstrip(" ,")
    before = re.split(r"(?<=[.!?])\s+(?=[A-Z«'\"])|\s[—–-]\s", before)[-1]
    before = INTRO.sub("", before.lstrip(" —–-")).strip(" ,.;:'\"«»")
    return before if before[:1].isupper() and 2 <= len(before.split()) <= 25 else ""   # a lowercase clause is a gloss


if __name__ == "__main__":
    pages = {int(k): v for k, v in json.loads(gzip.decompress(RAW.read_bytes())).items()}
    rows = []
    for n in sorted(pages):
        body = re.sub(r"(?s)<noinclude>.*?</noinclude>", "", pages[n])
        for par in re.split(r"\{\{Indentatura[^}]*\}\}|\n\s*\n|<div[^>]*>", body):
            m = re.match(r"\s*'''((?:(?!''').)+)'''\s*(?:\([^)]*\)\s*)?[—-]\s*''((?:(?!'').)+)''(.*)", par, re.S)
            if not m:
                continue
            dia, lit, rest = plain(m[1]).strip(" ,;:—-"), plain(m[2]).strip(" ,;:—-"), plain(m[3])
            if re.match(r"\s*\(Tosc", rest):
                eq, lit = lit, ""                       # the Tuscan proverb in place of the rendering
            else:
                eq = tuscan(rest)
            if not dia or not eq or eq.lower() == lit.lower():
                continue
            rows.append(("lmo_east", dia, lit, eq, "", f"Indice p. {n}"))
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "idioms.tsv", "w", encoding="utf-8") as f:
        f.write("lang\tsaying\tliteral_it\tequivalent_it\tmeaning\tsource\n")
        for r in rows:
            f.write("\t".join(" ".join(x.split()) for x in r) + "\n")
    print(len(rows), "rows", file=sys.stderr)
