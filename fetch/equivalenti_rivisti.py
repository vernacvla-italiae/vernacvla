"""The dialect sayings with an Italian equivalent of the five converters (duringsfeld_equivalenti, pitre_proverbi_equivalenti,
raccolte_equivalenti, tiraboschi_equivalenti, wikiquote_equivalenti), reviewed by hand and merged, and the Sicilian
phrases of Castagnola's Fraseologia sicolo-toscana (castagnola_fraseologia, reviewed against the scan on 01/01/2027), for
the sayings of the site (scripts/idioms.py of vernacvla-italiae.github.io).

    python fetch/equivalenti_rivisti.py [<data>]

Gentile 1911 is left out (licence uncertain). Spacing and quotes are normalised; then reviews.tsv, kept in the output
folder, applies the hand review row by row, keyed by work, variety and the saying and equivalent as the converter
wrote them: `fix` gives the saying and the equivalent with the OCR misreads corrected (only certain ones) and the
second Tuscan variant cut off, `drop` removes a row whose equivalent is not an Italian proverb, whose text is garbled
or whose equivalent does not fit. Rows of one variety whose sayings are the same up to spelling (letters only, double
consonants single, similarity 0.88 or more) are merged into one, kept from the most reliable work (Wikiquote,
Tiraboschi, Pitrè, Ostermann, Frisoni, Düringsfeld, Castagnola), with all the sources listed. Writes idioms.tsv (lang, saying,
literal_it, equivalent_it, meaning, sources) into data/comuni/equivalenti-rivisti; sources = "work|volume|page" or
"work|page" joined by ";", or the Wikiquote page.
"""
import csv, difflib, pathlib, re, sys, unicodedata

DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "comuni" / "equivalenti-rivisti"
FILES = {"duringsfeld": DATA / "comuni/duringsfeld-equivalenti/idioms.tsv",
         "pitre": DATA / "siciliano/pitre-proverbi-equivalenti/idioms.tsv",
         "raccolte": DATA / "comuni/raccolte-equivalenti/idioms.tsv",
         "tiraboschi": DATA / "lombardo/tiraboschi-equivalenti/idioms.tsv",
         "wikiquote": DATA / "comuni/wikiquote-equivalenti/idioms.tsv",
         "castagnola": DATA / "siciliano/castagnola-fraseologia/idioms.tsv"}
RANK = ["wikiquote", "tiraboschi", "pitre", "ostermann", "frisoni", "duringsfeld", "castagnola"]


def norm(s):
    s = unicodedata.normalize("NFC", s or "")
    s = s.replace("’", "'").replace("‘", "'").replace("`", "'").replace("´", "'")
    s = s.replace("“", '"').replace("”", '"').replace("„", '"')
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\s+([,;:.!?])", r"\1", s)
    s = re.sub(r"([,;:!?])(?=[^\s\d'\"»)])", r"\1 ", s)
    s = re.sub(r"(\w)- ([a-zàèéìòù])", r"\1\2", s)
    return s.strip()


def where(work, loc):
    """the source of a row: "pitre|1|15" (volume, page), "duringsfeld|1|274" (volume, entry), "ostermann|196",
    "tiraboschi|15" (page), "frisoni", or the Wikiquote page"""
    if work == "wikiquote":
        return loc
    n = re.findall(r"\d+", loc)
    if work in ("pitre", "duringsfeld"):
        return f"{work}|{n[0]}|{n[1]}"
    if work in ("ostermann", "tiraboschi"):
        return f"{work}|{n[-1]}"
    return work


def load():
    rows = []
    for key, f in FILES.items():
        with open(f, encoding="utf-8") as h:
            for c in csv.DictReader(h, delimiter="\t", quoting=csv.QUOTE_NONE):
                work = c["source"].split()[0].lower() if key == "raccolte" else key
                if work == "gentile":
                    continue
                rows.append({"work": work, "lang": c["lang"], "saying": norm(c["saying"]),
                             "literal": norm(c.get("literal_it", "")), "equiv": norm(c["equivalent_it"]),
                             "meaning": norm(c.get("meaning", "")), "src": where(work, c["source"])})
    return rows


def key(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(ch for ch in s if ch.isalpha())
    return re.sub(r"(.)\1+", r"\1", s)


def main():
    rows = load()
    review = {}
    with open(OUT / "reviews.tsv", encoding="utf-8") as h:
        for c in csv.DictReader(h, delimiter="\t", quoting=csv.QUOTE_NONE):
            review[(c["work"], c["lang"], c["saying_orig"], c["equivalent_orig"])] = c
    kept, dropped, fixed = [], 0, 0
    for r in rows:
        c = review.get((r["work"], r["lang"], r["saying"], r["equiv"]))
        if c and c["action"] == "drop":
            dropped += 1
            continue
        if c and c["action"] == "fix":
            fixed += 1
            if r["literal"] == r["equiv"]:
                r["literal"] = c["equivalent"]
            r["saying"], r["equiv"] = c["saying"], c["equivalent"]
        if r["saying"] and r["equiv"]:
            kept.append(r)
    kept.sort(key=lambda r: RANK.index(r["work"]))
    out, merged = [], 0
    for lang in sorted({r["lang"] for r in kept}):
        mine = []
        for r in (r for r in kept if r["lang"] == lang):
            k = key(r["saying"])
            for m in mine:
                sm = difflib.SequenceMatcher(None, k, m["key"], autojunk=False)
                if abs(len(k) - len(m["key"])) <= 0.2 * max(len(k), 1) and sm.quick_ratio() >= 0.88 and sm.ratio() >= 0.88:
                    if r["src"] not in m["srcs"]:
                        m["srcs"].append(r["src"])
                    merged += 1
                    break
            else:
                mine.append(dict(r, key=k, srcs=[r["src"]]))
        out += mine
    with open(OUT / "idioms.tsv", "w", encoding="utf-8") as h:
        h.write("lang\tsaying\tliteral_it\tequivalent_it\tmeaning\tsources\n")
        for r in out:
            h.write("\t".join([r["lang"], r["saying"], r["literal"], r["equiv"], r["meaning"], ";".join(r["srcs"])]) + "\n")
    print(len(rows), "rows,", fixed, "fixed,", dropped, "dropped,", merged, "merged as duplicates,", len(out), "written")
    for lang in sorted({r["lang"] for r in out}):
        print(" ", lang, sum(1 for r in out if r["lang"] == lang))


if __name__ == "__main__":
    main()
