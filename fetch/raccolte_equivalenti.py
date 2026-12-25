"""Dialect proverbs with the Italian proverb that their collector prints as corresponding, from three collections
already converted into pairs.tsv by other converters of fetch/, where the Italian given is by construction an
Italian proverb of the same sense and not a translation:

  ligure/frisoni             Frisoni, the "mille proverbi liguri" at the end of the dictionary (Genova, 1910), the
                             Italian proverb printed under each Genoese one; only the proverb part of pairs.tsv
                             (the rows after the phrases, which restart from A after Z), public domain;
  friulano/ostermann-proverbi  Ostermann, Proverbi friulani (Udine, 1876), the Tuscan proverb marked "(P. T.)"
                             that closes a group of Friulian proverbs on the same theme, public domain;
  piemontese/gentile         Gentile, Frasario piemontese-italiano (Asti, 1911), "frasi e proverbi piemontesi
                             aventi riscontro in italiano"; licence uncertain (death date of the author unknown).

    python fetch/raccolte_equivalenti.py [<data>]

Writes idioms.tsv (lang, saying, literal_it, equivalent_it, meaning, source, kind) into
data/comuni/raccolte-equivalenti: equivalent_it is the collector's Italian; when it shares at least half of the
word stems of the dialect saying it is close to a literal rendering and is also copied in literal_it, and kind says
"literal" (else "equivalent"). source = collection and the group of its pairs.tsv (page or heading). Restelli,
I proverbi milanesi (1885), is left out: under a proverb he prints as often a paraphrase ("Il servo deve ubbidire
ciecamente ...") as an Italian proverb, and the two cannot be told apart without reading them.
"""
import collections, csv, pathlib, re, sys

DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "comuni" / "raccolte-equivalenti"
SOURCES = [("ligure/frisoni", "Frisoni 1910"), ("friulano/ostermann-proverbi", "Ostermann 1876"),
           ("piemontese/gentile", "Gentile 1911")]
GLOSS = re.compile(r"^(?:Lo |La |Si |Dicesi|Dicono|Diciamo|Rimprovero|Per |Quando |Detto|Così|Usasi|Usato|Vale|"
                   r"Significa|Cioè|Ossia|Modo|Esclamazione|Allusione|Allude|Vuol|Intendi|Parlando|Di chi|Dell|"
                   r"Dei |Degli |Delle |A chi |Contro |Quasi|Come se|Frase|Riferito|Ironicamente|Scherzosamente)")


def stems(s):
    return {w[:4].lower() for w in re.findall(r"[^\W\d_]{3,}", s)}


def overlap(a, b):
    sa, sb = stems(a), stems(b)
    return len(sa & sb) / max(1, min(len(sa), len(sb)))


def rows_of(folder):
    csv.field_size_limit(1 << 30)
    rows = list(csv.DictReader(open(DATA / folder / "pairs.tsv", encoding="utf-8"), delimiter="\t",
                               quoting=csv.QUOTE_NONE))
    if folder == "ligure/frisoni":                      # the proverbs follow the phrases and restart from A
        start = next(i for i in range(len(rows) - 1, 0, -1)
                     if rows[i - 1]["group"][:1].upper() == "Z" and rows[i]["group"][:1].upper() < "Z"
                     and rows[i]["group"][:1].upper() in "AÆE")
        rows = rows[start:]
    return rows


if __name__ == "__main__":
    out = []
    for folder, name in SOURCES:
        for r in rows_of(folder):
            it = r["ref"].strip()
            if GLOSS.match(it) or it.endswith("...") or len(it.split()) < 2:
                continue
            lit = overlap(r["text"], it) >= 0.5
            out.append((r["lang"], r["text"], it if lit else "", it, "", f"{name}, {r['group']}",
                        "literal" if lit else "equivalent"))
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "idioms.tsv", "w", encoding="utf-8") as f:
        f.write("lang\tsaying\tliteral_it\tequivalent_it\tmeaning\tsource\tkind\n")
        for r in out:
            f.write("\t".join(" ".join(x.split()) for x in r) + "\n")
    c = collections.Counter((r[5].split(",")[0], r[6]) for r in out)
    for k in sorted(c):
        print(*k, c[k], file=sys.stderr)
