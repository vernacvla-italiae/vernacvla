"""Examples with their Italian translation in the it.wikipedia articles on Sicilian and Sardinian (ARTICLES below,
with the code each one gets), CC BY-SA 4.0 -> comuni/wikipedia-dialetti-isole.

    python fetch/wikipedia_dialetti_isole.py <data> [--download]

Read as in wikipedia_dialetti_sud.py, whose functions this converter reuses: (i) an italic dialect form followed by
its translation in square or round brackets, (ii) tables with an "Italiano" column and columns named after the
dialect (Siciliano, Catanese, Sardo, Logudorese, Campidanese, Nuorese, ...), cell by cell, (iii) the versions of the
Lord's Prayer line by line. The articles on Gallurese, Sassarese, Algherese, Tabarchino and the Gallo-Italic of
Sicily are not read (no code yet), and their columns are not taken from the tables of the articles that are.
Brackets that hold a label (camp, log, avv, al femminile) are left out, and the retroflex ḍḍ of the scientific spelling
is written dd. Mostly single words and short phrases. clean=0, group = article title.
"""
import gzip, json, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import wikipedia_dialetti_sud as w
from _tsvout import data_dir, write

w.OUT = data_dir() / "comuni" / "wikipedia-dialetti-isole"
w.RAW = w.OUT / "raw" / "articles.json.gz"
w.ARTICLES = {"Lingua siciliana": "scn", "Dialetto palermitano": "scn", "Dialetto catanese": "scn",
              "Dialetto messinese": "scn", "Dialetto agrigentino": "scn", "Dialetto trapanese": "scn",
              "Dialetto siciliano occidentale": "scn", "Dialetto siciliano orientale": "scn",
              "Dialetto pantesco": "scn", "Dialetto eoliano": "scn",
              "Lingua sarda": "srd", "Lingua sarda logudorese": "srd", "Lingua sarda campidanese": "srd",
              "Grammatica sarda": "srd"}
w.DIALECT_COL = re.compile(r"(?i)^(?:dialetto |lingua |in )?(?:siciliano|sicilianu|palermitano|catanese|messinese|"
                           r"agrigentino|trapanese|pantesco|eoliano|sardo|sardu|logudorese|campidanese|nuorese|"
                           r"limba sarda comuna|lsc|dialetto)\b")

# grammatical labels and variety tags that the brackets hold in these articles ("fradi (camp)", "allèggiu (avv)")
LABEL = re.compile(r"(?i)^(?:camp|log|nuor|sett|merid|avv|agg|sost|s\.?[mf]|v|pl|sing|complemento|soggetto|oggetto|"
                   r"al (?:femminile|maschile|plurale|singolare)|arabo|spagnolo|catalano|latino|volg|uso minore|direzione|stato in luogo)\.?$")


def main():
    if "--download" in sys.argv:
        w.download()
    pages = json.loads(gzip.decompress(w.RAW.read_bytes()))
    rows = []
    for title, text in pages.items():
        lang = w.ARTICLES.get(title)
        if not lang:
            continue
        for f in (w.inline, w.tables, w.pater):
            for x, y in f(text):
                x = x.replace("ḍḍ", "dd").replace("ḍ", "d")      # the retroflex of the scientific spelling
                y = y.strip("'‘’")
                if x.lower() != y.lower() and not LABEL.match(y) and not x.startswith("Abu "):
                    rows.append((lang, x, "it", y, "", 0, title))
    write(w.OUT, rows)


if __name__ == "__main__":
    main()
