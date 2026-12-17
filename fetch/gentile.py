"""Phrases and proverbs of the Frasario piemontese-italiano of Lorenzo Gentile (Asti, Tipografia
Legatoria Popolare Astigiana, 1911), from the OCR of the University of Illinois scan on the Internet
Archive.

    python fetch/gentile.py <data> [--download]

Each entry is a paragraph "Piedmontese. - Italian. — explanation" ("Andé 'n bestia. - Andar in
bestia. — Incollerirsi forte."); the pair is the Piedmontese before the first spaced hyphen and the
Italian up to the long dash. Entries without the hyphen (a few, where the OCR lost it) are left out.
Gentile's Italian is the Italian phrase of the same sense, often word for word. The OCR misreads
some Piedmontese letters (ü as ii, l' as V, parèj as paid, o as 0: these are fixed; ë as e); entries with OCR
junk (brackets, slashes, unbalanced parentheses, stray digits, a colon or a lone consonant inside the phrase, "ii")
or an Italian cut short are left out, and so are the fragments of 1-2 words; Gentile's remarks after the Italian (a
second sentence, a clause after a semicolon or colon, a gloss in parentheses, a trailing "ecc.") are removed. Last,
an entry is kept only if every Piedmontese word occurs in the other Piedmontese sources of data/ (and every Italian
word in their Italian side), which drops most of the remaining misread words: run it after them. The misreadings found in a review are corrected
(PMS_FIXES, IT_FIXES: "dia" for "dla", "mori" for "mort", "De" for "Dè") and the entries misread beyond repair left
out (DROP). clean=0, group = initial letter of the entry.
"""
import collections, csv, gzip, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "frasariopiemonte00gent"
OUT = data_dir() / "piemontese" / "gentile"
RAW = OUT / "raw" / "gentile.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()))

PAGE = re.compile(r"^[—\-–\s]*\d+\s*[—\-–]*\s*$|^[A-Z]$|^\(\d\)")
COMMENT = re.compile(r"^(Cos[iì]|Dicesi|Si dice|Vedi|Lo stesso|Es\.)", re.I)


def paragraphs():
    lines = gzip.open(RAW, "rt", encoding="utf-8").read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("A andègiù"))
    end = next(i for i, l in enumerate(lines) if l.strip() == "FINE.")
    paras, cur, foot = [], [], False
    for l in lines[start:end]:
        l = " ".join(l.split())
        if l.startswith("(1)") or l.startswith("N. B."):
            foot = True                      # a footnote runs to the end of its page
        if PAGE.match(l) or l.startswith("FRASI E PROVERBI") or l in ("che potrebbero essere accolti",
                                                                       "nella Lingua Italiana (i)"):
            if re.match(r"^[—\-–\s]*\d+", l):
                foot = False
            if cur:
                paras.append(cur); cur = []
            continue
        if foot:
            continue
        if not l:
            if cur:
                paras.append(cur); cur = []
            continue
        cur.append(l)
    if cur:
        paras.append(cur)
    out = []
    for p in paras:
        text = ""
        for l in p:
            if re.search(r"\w-$", text):     # a word broken at the end of the line
                text = text[:-1] + l
            else:
                text = (text + " " + l).strip()
        if out and text[:1].islower():     # a paragraph broken by a page break
            out[-1] += " " + text
        else:
            out.append(text)
    return out


C = "bcdfghjlmnpqrstvz"


def fix_pms(t):
    """OCR of the Piedmontese: l' read as V, ü as ii, 0 for the conjunction o, parèj read as paid."""
    t = re.sub(r"(?<=[\s(])V(?=[aeiouàèéìòóùh]\w*)(?!(?:ia|el|ilaneuva)\b)", "l’", t)
    t = re.sub(rf"(?<=[{C}{C.upper()}])ii(?=[{C}])", "ü", t)
    t = re.sub(r"(?<!\.)\.\.(?!\.)", ".", t.replace("’’", "’"))
    return re.sub(r"\bpaid\b", "parèj", re.sub(r"(?<=\s)0(?=\s)", "o", t))


def fix_it(t, pms):
    """Gentile's remarks after the Italian phrase, and l' read as T in the middle of it."""
    t = re.sub(r"\s*\([^)]*(?:toscani|intendi|dice |s’intende|Inventato|\d)[^)]*\)", "", t)
    if "(" not in pms:
        t = re.sub(r"\s*\([^)]*\)", "", t)                    # a gloss: "(melatamente, lusinghevolmente)"
    if not re.search(r"\becc\.", pms):
        t = re.sub(r",?\s*\becc\.?$", ".", t)
    t = re.sub(r"^Ohe\b", "Che", t.replace("C’hi ", "Chi ").replace("C'hi ", "Chi "))
    t = re.sub(r"(?<=\s)[TPFb](?=(?:innocente|almanacco|orso|acine|ura|orecchio|aria|uva|acqua|argento|arrosto|un|asino"
               r"|inverno|operaio)\b)", "l’", t)
    t = re.sub(r"(?<=[a-zàèéìòù]{3}[.:])\s+[A-Z].*", "", t)      # a second sentence: an explanation
    if ";" not in pms:
        t = re.sub(r";.*", ".", t)
    if ":" not in pms:
        t = re.sub(r"\s*:.*", ".", t)
    return re.sub(r"(?<!\.)\.\.(?!\.)", ".", " ".join(t.split()).strip(" ,"))


# misreadings found in a review, checked on the scan where they were doubtful ("dla", "sla", "sì", "mort", "Dè",
# "ment", "prest"): Piedmontese side, then Italian side, and the entries misread beyond repair
PMS_FIXES = [(re.compile(a), b) for a, b in [
    (r"\bdia\b", "dla"), (r"\bsìa\b", "sla"), (r"^All si\b", "An sì"), (r"\b(an) si\b", r"\1 sì"), (r"\bditi pe\b", "dui pe"),
    (r"\bmori\b", "mort"), (r"^Mori\b", "Mort"), (r"^De\b", "Dè"), (r"\bmeni\b", "ment"), (r"\bPoss\b", "l’oss"),
    (r"\bpresi\b", "prest"), (r"\bparie\b", "parlè"), (r"^Parie\b", "Parlè"), (r"\bfeti\b", "feu"), (r"^Test parèj\b", "Lest parèj"),
    (r"\bau su\b", "al su"), (r"\bla baia al\b", "la bala al"), (r"\bbasi neuv\b", "bast neuv"), (r"^Faus dime\b", "Faus cume"),
    (r"^Grani cume\b", "Gram cume"), (r"^Cantò\b", "Cantè"), (r"^Mandò\b", "Mandè"), (r"\ba voi$", "a vol"),
    (r"^Parte\b", "Porte"), (r"\bcas vedd\b", "ca ’s vedd"), (r",,", ","), (r",-$", "."), (r":$", "")]]
IT_FIXES = [(re.compile(a), b) for a, b in [(r"\bdella['’]", "della"), (r" ‘cose\b", " cose"), (r"\s+(?:--|~)\s.*$", "."),
                                           (r"\btino\b", "uno"), (r"(?<!\.)\.\.$", ".")]]
DROP = {"D'sicur i'e mach la mort", "Fè nen da devi", "Avei l’oss", "Lu a mangia nen lu", "Un vini lire", "Una die due o",
        "Vada SII que per hi là", "Vai a tai", "Festa adòss", "Ma., d’ cui", "Tue i fium a van al mar", "Fè gnune reuse sensa spine",
        "Pi s'viv, e pi sna seni", "Piè na gaia a piè", "Fè na scampa guada", "Frust cume un sante"}

rows = []
for p in paragraphs():
    p = p.replace(" ■ ", " - ")
    m = re.match(r"(.+?)\s[-–]\s(.+)$", p)
    if not m:
        continue
    pms, rest = m.group(1).strip(), m.group(2).strip()
    if "—" not in rest and not re.search(r"[.!?)»]$", rest):
        continue                           # cut by a footnote or a page break
    it = re.split(r"\s—\s?|\s—$", rest)[0].strip()
    it = re.sub(r"\s*\be\.\s?g\..*$", "", it).strip(" ,;")
    it = re.split(r"\s[-–]\s", it)[0]
    tag = re.compile(r"\s+(?:[MP]|Prov)\.\s?(?:\w{1,4}\.\s?)*t\.$")   # "M. t.", "P. agr. t.": Tuscan
    it, pms = tag.sub("", it).strip(" ,;"), tag.sub("", pms)
    pms = re.sub(r"^\(\w\)\s*", "", pms)
    pms = re.sub(r"[’'`]\s?[Z7]\b|(?<=\s)7(?=\s)", "’l", pms).replace("^", "").strip(" ,;")
    it = it.replace("^", "")
    pms = fix_pms(pms)
    it = fix_it(it, pms)
    if "—" in pms or COMMENT.match(it) or not it[:1].isupper() or it.startswith("I toscani"):
        continue
    if re.search(r"[{}\[\]/\\|<>]", pms + it) or pms.count("(") != pms.count(")") or it.count("(") != it.count(")"):
        continue                           # OCR junk
    if re.findall(r"\d+", pms) != re.findall(r"\d+", it):
        continue                           # footnote calls, digits read for letters
    if not re.search(r"[.!?»)]$", it) and len(it) < 0.5 * len(pms):
        continue                           # cut short
    if not 1 <= len(pms.split()) <= 30 or not 1 <= len(it.split()) <= 35:
        continue
    if any(len(x.split()) <= 2 and len(re.sub(r"\W", "", x.split()[-1])) <= 2 for x in (pms, it)):
        continue                           # a fragment cut short: "Fè pa. - Far pa."
    if re.search(r"\w:\w|ii|\w\.\s[a-zàèéìòù]|(?<=\s)[A-Z](?=\s)|(?<!\S)[b-df-hj-np-tv-zìíî](?!\S)", pms + " " + it):
        continue                           # misread letters: "i:n", "Esii", "la. mala", "un P punta", "ani f eui"
    for bad, good in PMS_FIXES:
        pms = bad.sub(good, pms)
    for bad, good in IT_FIXES:
        it = bad.sub(good, it)
    if pms.rstrip(" .!?") in DROP:
        continue
    rows.append(("pms", pms, "it", it, "", 0, pms[:1].upper()))


def words(s):
    return re.findall(r"[^\W\d_]+", s.lower().replace("’", "'"))


# A word misread by the OCR is rarely a word: keep only the entries whose every Piedmontese word occurs in the
# other Piedmontese sources of data/ (and every Italian word in their Italian side).
csv.field_size_limit(1 << 30)
lex = {"pms": set(), "it": set()}
for f in (OUT.parent).glob("*/pairs.tsv"):
    if f.parent != OUT:
        for r in csv.DictReader(open(f, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
            if r["lang"].startswith("pms"):
                lex["pms"].update(words(r["text"]))
                if r["pivot"] == "it":
                    lex["it"].update(words(r["ref"]))
rows = [r for r in rows if set(words(r[1])) <= lex["pms"] and set(words(r[3])) <= lex["it"]]
write(OUT, rows)
