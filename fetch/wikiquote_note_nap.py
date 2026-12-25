"""Neapolitan quotations on the author, work and topic pages of it.wikiquote, with the Italian that the page gives
in a footnote or on the line below (CC BY-SA 4.0, the contributors of it.wikiquote).

    python fetch/wikiquote_note_nap.py <data> [--download]

The poems and lines of Di Giacomo, Russo, Galdieri, Viviani, Serrao, Murolo and of songs quoted on it.wikiquote
carry footnotes that gloss a word or a phrase ("'a rusata<ref>Rugiada.</ref>", "quaquine a ccentenare<ref>Gabbiani
a centinaia.</ref>"), and some quotations have a whole Italian version on the line below. Three kinds of pair are
taken from a list line ("*...") that reads as Neapolitan (at least 3 Neapolitan function words of 2 different
kinds, and no Sicilian, Roman or Venetian marker):
  (i) a note "X: gloss" (or "''X'': gloss") whose X, up to 4 words, is in the line before the note;
  (ii) a note of one word (or a list of synonyms, of which the first is kept), paired with the last word before it
       (without an elided prefix: "quant'accunte" gives "accunte");
  (iii) a note of 2 to 8 words, paired with the text before it back to the previous punctuation, verse bar or note
       (or comma, if that matches the length better), if the note has as many words as the text or one more and the
       text has at most 6;
and a line "*dialect" followed by a line ":Italian" or "**Italian" that reads as Italian, verse by verse when both
have the same number of verses. Notes that cite a source (Da, Citato, cfr, p., a digit, a URL) are skipped; the
pages "Proverbi ...", "Modi di dire ...", "Indovinelli ...", "Scioglilingua ...", "Filastrocche ...", "Preghiere ..."
and "Voci e gridi ..." are left out (they are in wikiquote_proverbi.py and wikiquote_detti_sud.py), and so are the
pages listed in NOT_NAP, whose dialect passages are Sicilian, Roman, Venetian or Old Umbrian. Mostly single words
and short phrases; clean=0, group = page.
--download finds the pages with the search API (queries in QUERIES, one request a second) and keeps in raw/ the
wikitext of the pages that have at least one Neapolitan line.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://it.wikiquote.org/w/api.php"
QUERIES = ["cchiù", "chillo", "chesto", "chesta", "chisto", "nisciuno", "accussì", "pecchè", "pecché", "aggio", "guagliò",
           "'nu", "'nzieme", "overo", "tene", "mmiezo", "core", "'mmano", "nun", "ammore", "Napule", "ncopp", "comme",
           "quanno", "sempe", "stu", "sti", "dint'", "addò", "songo"]
SKIP = re.compile(r"^(Proverbi|Modi di dire|Indovinelli|Scioglilingua|Filastrocche|Preghiere|Voci e gridi)\b")
NOT_NAP = {"Cavalleria rusticana", "La terra trema", "Giorgio Baffo", "Ignazio Buttitta", "Jacopone da Todi",
           "Canti popolari", "Il marchese del Grillo", "Suburra - La serie", "Matteo Salvatore", "Giuseppe Gioachino Belli",
           "Trilussa"}
# kinds of Neapolitan function word: a line needs words of 2 kinds
KINDS = [set("'o 'e ll' 'a".split()), set("nun cchiù chiù".split()),
         set("chillo chilli chella chelle chesto chesta chisto chisti cheste chiste".split()),
         set("pecchè pecché accussì nisciuno overo addò 'nzieme mmiezo".split()),
         set("songo aggio aggiu tengo tene teneva simmo site stongo".split()), set("dint' 'int' ncopp' 'ncopp' cu ca".split())]
FOREIGN = set("chiddu chidda chiddi iddu idda unni nni picchì chistu chista sugnu er ner der quer mejo xe ghe el".split())
IT = set("il lo la i gli le di del della che non è sono per un una uno con ho hai ha questo questa quello quella più come "
         "quando sempre dove anche mi ti ci si se perché".split())
REF = re.compile(r"<ref(?:\s+name\s*=\s*[^>/]*)?>(.*?)</ref>|<ref\s+name\s*=\s*[^>]*/>", re.S)
SOURCE = re.compile(r"(\bDa\b|Citato|cfr|https?:|\bpp?\.|ISBN|\d|[Tt]raduzione|[Nn]el testo|[Vv]ocabolario|[Dd]izionario|"
                    r"[Ll]ibretto|\bcit\.|\bVedi\b)")


def api(**p):
    p.update(format="json", formatversion=2)
    r = urllib.request.urlopen(urllib.request.Request(API, data=urllib.parse.urlencode(p).encode(), headers=UA), timeout=120)
    time.sleep(1)
    return json.loads(r.read())


def toks(s):
    return re.findall(r"[\w']+", s.lower().replace("’", "'"))


def unwiki(s):
    s = REF.sub(" ", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"<nowiki\s*/>|</?nowiki>|<br\s*/?>", " ", s)
    s = re.sub(r"\{\{[^{}]*\}\}", " ", s)
    return " ".join(s.replace("'''", "").replace("''", "").replace("’", "'").split())


def neapolitan(s):
    t = toks(s)
    return sum(any(w in k for w in t) for k in KINDS) >= 2 and sum(w in k for w in t for k in KINDS) >= 3 \
        and not any(w in FOREIGN for w in t)


def italian(s):
    t = toks(s)
    return sum(w in IT for w in t) >= 2 and not neapolitan(s)


def tidy(s):
    return s.strip(" ,;:.!?|'\"«»“”-–—*()").strip()


def notes(line):
    """(dialect, Italian) from the footnotes of a list line."""
    last = 0
    for m in REF.finditer(line):
        raw, before, last = m.group(1), unwiki(line[last:m.start()]), m.end()
        if not raw or SOURCE.search(raw):
            continue
        g = unwiki(raw).strip()
        g = re.split(r"[;(]|\s[-–—]\s", g)[0].strip(" .")
        e = re.match(r"^'?([^:]{1,40}?)'?\s*:\s*(.+)$", g)
        if e and len(toks(e.group(1))) <= 4:
            d, i = tidy(e.group(1)), e.group(2)
            if d.lower() not in unwiki(line[:m.start()]).lower():
                continue
        else:
            first = g.split(",")[0].strip()
            if len(toks(first)) == 1:
                w = tidy(before).split()
                d, i = (tidy(re.sub(r"^\w{1,5}'(?=\w{3})", "", tidy(w[-1]))) if w else ""), first   # quant'accunte
            else:
                seg = tidy(re.split(r"[|.!?;:«»\"“”—–()\[\]]", before)[-1])
                d = min((seg, tidy(seg.split(",")[-1])), key=lambda x: (abs(len(toks(x)) - len(toks(g))), len(x)))
                i = g
                if not 0 <= len(toks(i)) - len(toks(d)) <= 1 or len(toks(d)) > 6 or len(toks(i)) > 8:
                    continue
        i = i.strip(" .")
        if not i or i[0] in "«\"“'" or i.lower() in unwiki(line).lower() \
                or len(set(toks(i)) & set(toks(d))) >= max(2, len(toks(i)) - 1):   # a quotation or the dialect itself
            continue
        if re.search(r"\s[A-Z]", d):   # a proper name ("'O Roma", the newspaper)
            continue
        if d and i and d.lower() != i.lower() and len(toks(i)) <= 8 and not SOURCE.search(i):
            yield d, i[:1].upper() + i[1:]


def versions(a, b):
    """A Neapolitan quotation and the Italian version on the next line, verse by verse if they match."""
    d = re.sub(r"\([^)]*\)\s*$", "", unwiki(a).lstrip("*: ")).strip()
    i = re.sub(r"\([^)]*\)\s*$", "", unwiki(b).lstrip("*: ")).strip()
    i = re.sub(r"^(Traduzione|Trad\.)\s*:?\s*", "", i)
    if len(d) > 300 or re.search(r"\b(the|you|and|of)\b", i) or re.search(r"^\w+\s*:", d):   # dialogue, English
        return
    dv, iv = [tidy(x) for x in d.split("|") if tidy(x)], [tidy(x) for x in i.split("|") if tidy(x)]
    if len(dv) == len(iv):
        yield from zip(dv, iv)
    elif len(dv) <= 2:
        yield " / ".join(dv), " / ".join(iv)


def rows(pages):
    for title, txt in sorted(pages.items()):
        if SKIP.match(title) or title in NOT_NAP:
            continue
        lines = txt.split("\n")
        for k, line in enumerate(lines):
            if not line.startswith("*") or not neapolitan(unwiki(line)):
                continue
            for d, i in notes(line):
                yield ("nap", d, "it", i, "", 0, title)
            nxt = lines[k + 1] if k + 1 < len(lines) else ""
            if not line.startswith("**") and re.match(r"^(\*\*|:|\*:)", nxt) and italian(unwiki(nxt)):
                for d, i in versions(line, nxt):
                    yield ("nap", d, "it", i, "", 0, title)


def download(raw):
    titles = set()
    for q in QUERIES:
        off = 0
        while off is not None and off < 1000:
            d = api(action="query", list="search", srsearch=f'insource:"{q}" insource:"ref"', srlimit=500, sroffset=off,
                    srnamespace=0)
            if "query" not in d:   # the search backend may be busy: the query is skipped
                print("skipped", q, file=sys.stderr)
                break
            titles.update(x["title"] for x in d["query"]["search"])
            off = d.get("continue", {}).get("sroffset")
    titles, keep = sorted(titles), {}
    for j in range(0, len(titles), 50):
        d = api(action="query", prop="revisions", rvprop="content", rvslots="main", titles="|".join(titles[j:j + 50]))
        for pg in d["query"]["pages"]:
            if "revisions" in pg:
                t = pg["revisions"][0]["slots"]["main"]["content"]
                if any(l.startswith("*") and neapolitan(unwiki(l)) for l in t.split("\n")):
                    keep[pg["title"]] = t
    raw.mkdir(parents=True, exist_ok=True)
    with gzip.open(raw / "pages.json.gz", "wt", encoding="utf-8") as f:
        json.dump(keep, f, ensure_ascii=False)
    print(len(titles), "pages found,", len(keep), "kept", file=sys.stderr)


if __name__ == "__main__":
    out = data_dir() / "napoletano" / "wikiquote-note"
    if "--download" in sys.argv:
        download(out / "raw")
    with gzip.open(out / "raw" / "pages.json.gz", "rt", encoding="utf-8") as f:
        pages = json.load(f)
    write(out, rows(pages))
