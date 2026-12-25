"""Dialect proverbs and sayings of it.wikiquote with the Italian saying that the page names as their equivalent, from
the wikitext already kept by the converters of comuni/wikiquote-proverbi and comuni/wikiquote-detti-* (pages
"Proverbi <demonym>", "Modi di dire <demonym>" and the like; CC BY-SA 4.0).

    python fetch/wikiquote_equivalenti.py [<data>]

An entry of these pages is "*'''saying'''", then ":''literal Italian''", then "::explanation". The equivalent is
taken from the explanation when it names one: a quoted saying after "Equivalente all'italiano", "Analogo
all'italiano", "Corrisponde al proverbio italiano", "Simile a", "Come il proverbio", "cfr." and the like
("Equivalente all'italiano: «Chi dorme non piglia pesci»"), or the sentence of the explanation that the page marks
as an Italian proverb ("Presto e bene, raro avviene. ([[Proverbi italiani|proverbio italiano]])"). A quoted text
counts as Italian only when at most one word in four (one in a short saying) is unknown to the Italian side of
data/, which leaves out the Latin ("ubi maior minor cessat") and the dialect sayings quoted as parallels. The variety of each page is the
one its converter gave it (column lang of pairs.tsv, group = page). Writes idioms.tsv (lang, saying, literal_it,
equivalent_it, meaning, source) into data/comuni/wikiquote-equivalenti.
"""
import collections, csv, gzip, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from duringsfeld_equivalenti import italian_lexicon, words, DATA  # noqa: E402

OUT = DATA / "comuni" / "wikiquote-equivalenti"
SRC = [DATA / "comuni" / "wikiquote-proverbi"] + sorted((DATA / "comuni").glob("wikiquote-detti-*"))


def clean(s):
    s = re.sub(r"(?s)<ref[^>/]*/>|<ref[^>]*>.*?</ref>", "", s)
    s = re.sub(r"<[^>]+>", "", s)
    for _ in range(3):
        s = re.sub(r"\{\{(?:sic|small|[Ss]piegazione)\|([^{}]*)\}\}", r"\1", s)
        s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[https?://\S+ ([^\]]*)\]|\[https?://\S+\]", r"\1", s)
    s = s.replace("‘", "'").replace("’", "'").replace(" | ", " / ")
    return re.sub(r"\s+", " ", s).strip(" :")


def entries(text):
    """[saying, literal, explanation] of each entry; the explanation keeps its wikitext (cleaned later)"""
    out, cur = [], None
    for line in text.splitlines():
        if line.startswith("*") and "'''" in line:
            m = re.search(r"'''(.+?)'''(?!')", line)
            cur = [clean(m.group(1).replace("''", "")), "", ""] if m else None
            if cur and cur[0]:
                out.append(cur)
        elif cur and re.match(r"^:[^:]", line) and not cur[1]:
            cur[1] = clean(line[1:].replace("''", ""))
        elif cur and line.startswith("::") and not line.startswith(":::"):
            cur[2] = (cur[2] + " " + line[2:]).strip()
        elif not line.startswith(":"):
            cur = None if line.strip() else cur
    return out


TRIGGER = re.compile(r"(?:equivalent[ei]|analog[oa]|corrispond(?:e|ente)|simile|come il (?:proverbio|detto)|"
                     r"stesso significato|corrispettivo|cfr\.|vedi anche|in italiano si dice|in italiano:)", re.I)
QUOTE = re.compile(r"«([^»]{4,160})»|\"([^\"]{4,160})\"|“([^”]{4,160})”|''([^']{4,160})''")
PROV_IT = re.compile(r"\(\[\[Proverbi italiani\|[Pp]roverbio italiano\]\]\)")


def equivalent(expl, lex):
    """the Italian saying that the explanation names as equivalent, or ''"""
    m = PROV_IT.search(expl)
    if m:
        before = clean(expl[:m.start()])
        sent = re.split(r"(?<=[.!?:])\s+", before.strip())
        cand = sent[-1] if sent else ""
        if cand and is_italian(cand, lex):
            return cand.strip(" .")
    for t in TRIGGER.finditer(expl):
        window = expl[t.end():t.end() + 220]
        q = QUOTE.search(window)
        if q and q.start() <= 70:
            cand = clean(next(g for g in q.groups() if g))
            if is_italian(cand, lex):
                return cand.strip(" .")
        c = re.match(r"[^:.\n]{0,45}:\s*([^.;!?\n(]{4,140})", window)
        if c:
            cand = clean(c[1])
            if is_italian(cand, lex):
                return cand.strip(" .")
    return ""


def is_italian(s, lex):
    w = words(s)
    if len(w) < 2 or len(w) > 30:
        return False
    return sum(x not in lex for x in w) <= (max(1, len(w) // 4) if len(w) >= 3 else 0)


def page_langs(d):
    out = {}
    csv.field_size_limit(1 << 30)
    for r in csv.DictReader(open(d / "pairs.tsv", encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
        out.setdefault(r["group"], collections.Counter())[r["lang"]] += 1
    return {g: c.most_common(1)[0][0] for g, c in out.items()}


if __name__ == "__main__":
    lex = italian_lexicon()
    rows, seen = [], set()
    for d in SRC:
        langs = page_langs(d)
        for f in sorted((d / "raw").iterdir()):
            name = f.name.removesuffix(".gz").removesuffix(".txt")
            group = name.removeprefix("Proverbi ") if d.name == "wikiquote-proverbi" else name
            lang = langs.get(group)
            if not lang:
                continue
            text = gzip.decompress(f.read_bytes()).decode("utf-8") if f.suffix == ".gz" else f.read_text("utf-8")
            for saying, literal, expl in entries(text):
                eq = equivalent(expl, lex)
                if not eq or (lang, saying) in seen or eq.lower() == literal.lower().strip(" ."):
                    continue
                seen.add((lang, saying))
                rows.append((lang, saying, literal, eq, clean(expl), name))
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "idioms.tsv", "w", encoding="utf-8") as f:
        f.write("lang\tsaying\tliteral_it\tequivalent_it\tmeaning\tsource\n")
        for r in rows:
            f.write("\t".join(" ".join(x.split()) for x in r) + "\n")
    c = collections.Counter(r[0] for r in rows)
    print(dict(sorted(c.items())), len(rows), "rows", file=sys.stderr)
