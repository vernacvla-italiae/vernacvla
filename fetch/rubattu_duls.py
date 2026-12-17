"""Phrases, idioms and proverbs of the Dizionario Universale della Lingua di Sardegna (DULS) of Antonino
Rubattu (Italiano-Sardo-Italiano antico e moderno, 2nd ed., Sassari, Edes, 2006, 2 volumes), each Sardinian
phrase with Rubattu's Italian rendering, from the two PDFs (text layer, no OCR) that the Regione Sardegna
published on SardegnaCultura, now only on the Wayback Machine.

    python fetch/rubattu_duls.py <data> [--download]

An entry is an Italian headword followed by its equivalents in Logudorese (L), Nuorese (N), Campidanese (C),
Sassarese (S) and Gallurese (G); after "//" come the phrases, separated by ";", each written
"Sardinian (tag) “Italian”", where the tag gives the variety ("prov.-N" for a Nuorese proverb, "LN" for a form
shared by two varieties) and the Italian abbreviates the headword to its initial ("Sei in a. per la bevanda"
under "ansia"). The pages have two columns, read from the word boxes of pdftotext -bbox-layout (the lines are
kept in raw/, gzipped). A phrase is kept when its tag names L, N or C (Sassarese, Gallurese and the Gallurese of
Castelsardo and La Maddalena have no code yet and are left out), its Sardinian side has at least two words and is
not a list of variants, and the abbreviated headword in the Italian can be expanded: it is left out when a plural
determiner precedes it ("gli a. tuoi"), since the plural form is unknown. Etymological notes ("(sp. muchacha)",
"; fr. couche") are removed. clean=0; group = headword.
"""
import difflib, gzip, html, os, re, subprocess, sys, time, unicodedata, urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
OUT = Path(args[0] if args else Path(__file__).resolve().parents[2] / "data") / "sardo" / "rubattu-duls"
RAW = OUT / "raw"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
VOLS = {"duls-1": "https://web.archive.org/web/20121116095151id_/http://www.sardegnacultura.it/documenti/7_81_20080107092727.pdf",
        "duls-2": "https://web.archive.org/web/20121116095945id_/http://www.sardegnacultura.it/documenti/7_81_20080107093437.pdf"}


def download():
    """Each PDF -> its lines (page, column, y, x, text) in raw/<vol>.lines.gz; the PDF itself is not kept."""
    RAW.mkdir(parents=True, exist_ok=True)
    for vol, url in VOLS.items():
        dest = RAW / f"{vol}.lines.gz"
        if dest.exists():
            continue
        pdf, xml = RAW / f"{vol}.pdf", RAW / f"{vol}.html"
        with open(pdf, "wb") as f:
            f.write(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600).read())
        time.sleep(4.5)
        subprocess.run(["pdftotext", "-bbox-layout", str(pdf), str(xml)], check=True)
        rows, width, page, cur = [], 0.0, 0, []
        with open(xml, encoding="utf-8") as f:
            for line in f:
                m = re.search(r'<page width="([\d.]+)"', line)
                if m:
                    page, width = page + 1, float(m.group(1))
                    continue
                m = re.search(r'<line xMin="([\d.]+)" yMin="([\d.]+)"', line)
                if m:
                    x, y = float(m.group(1)), float(m.group(2))
                    cur = [page, 0 if x < width / 2 - 15 else 1, y, x, []]
                    rows.append(cur)
                    continue
                m = re.search(r"<word [^>]*>(.*)</word>", line)
                if m and cur:
                    cur[4].append(html.unescape(m.group(1)))
        with gzip.open(dest, "wt", encoding="utf-8") as f:
            for p, c, y, x, w in rows:
                f.write(f"{p}\t{c}\t{y:.1f}\t{x:.1f}\t{' '.join(w)}\n")
        pdf.unlink()
        xml.unlink()


# glyphs of the PDF fonts that stand for accented vowels (altres™ = altresì, ci‰ = ciò, νmine = Òmine)
GLYPH = str.maketrans({"™": "ì", "‰": "ò", "½": "ò", "ν": "Ò", "μ": "Ò"})
POS = (r"(?:sm|sf|smf|sfm|smpl|sfpl|agg|vt|vi|vr|vtr|vti|vit|avv|prep|cong|escl|inter|int|pron|art|num|loc|pp|"
       r"ger|part|s|v|inf|onom|pref|suff)\.")
HEAD = re.compile(r"^((?:[a-zàèéìòóùáíú’'\-]+)(?: [a-zàèéìòóùáíú’'\-]+){0,3})(?:/\d)?,?(?: -\w+,?)*"
                  r"(?: \([^)]*\))? (?=" + POS + ")")
ITEM = re.compile(r"\s*(.+?)\s*\(((?:prov\.\s*-\s*)?[A-Za-z ,.\-/]{1,12})\)\s*“([^”]+)”\s*$")
TAG = re.compile(r"\((?:prov\.\s*-\s*)?(?:Cs|Lm|[LNCSG])+\)")
SMALL = {"a", "e", "o", "i", "di", "da", "in", "il", "lo", "la", "le", "un", "su", "al", "del", "per", "con"}
PLURAL = {"gli", "i", "le", "dei", "degli", "delle", "ai", "agli", "alle", "nei", "negli", "nelle", "sui", "sugli",
          "sulle", "coi", "tanti", "tante", "molti", "molte", "pochi", "poche", "questi", "queste", "quei", "quegli",
          "quelle", "certi", "certe", "alcuni", "alcune", "due", "tre", "quattro", "tutti", "tutte", "vari", "varie",
          "dai", "dagli", "dalle", "tuoi", "miei", "suoi", "nostri", "vostri", "loro", "altri", "altre"}
ETYM = r"(?:lat|sp|cat|fr|crs|it|tosc|probm|prob|cfr|gr|ar|ted|ingl|piem|gen|ligure|arag|sic|nap)\."
WORD = re.compile(r"[^\W\d_]+", re.U)


def entries(path):
    rows = [l.rstrip("\n").split("\t") for l in gzip.open(path, "rt", encoding="utf-8")]
    rows = [(int(p), int(c), float(y), float(x), t) for p, c, y, x, t in rows]
    rows.sort(key=lambda r: (r[0], r[1], r[2], r[3]))
    lines = []
    for p, c, y, x, t in rows:                    # words of a justified line come as separate boxes
        if lines and lines[-1][0] == (p, c) and abs(lines[-1][1] - y) < 3:
            lines[-1][2] += " " + t
        else:
            lines.append([(p, c), y, t])
    head, buf = None, []
    for (p, _), _, t in lines:
        t = t.translate(GLYPH)
        m = HEAD.match(t) if p > 20 else None
        if m:
            if head:
                yield head, " ".join(buf)
            head, buf = m.group(1), [t]
        elif head:
            buf.append(t)
    if head:
        yield head, " ".join(buf)


def headword(h):
    """Letter-spaced headwords of the PDF ("l imita re") are joined back."""
    parts = h.split()
    if len(parts) > 1 and any(len(w) <= 3 and w not in SMALL for w in parts):
        h = "".join(parts)
    # the stress accents of the headwords ("abitùdine", "favorévole") are dropped, except on the last letter
    return "".join(unicodedata.normalize("NFD", c)[0] if i < len(h) - 1 and c in "àèéìòóùú" else c
                   for i, c in enumerate(h))


def expand(it, head):
    """Replace the abbreviated headword ("a.", "A.") with the headword; None if it cannot be done safely."""
    ini = head[0]
    pat = re.compile(r"(?<!\w)(" + re.escape(ini) + "|" + re.escape(ini.upper()) + r")\.(?=[\s,;:!?)”]|$)")
    out, last = [], 0
    for m in pat.finditer(it):
        prev = WORD.findall(it[:m.start()].lower())
        nxt = WORD.findall(it[m.end():])
        if prev and prev[-1] in PLURAL or nxt and re.search(r"(?:at|it|ut)[ie]$", nxt[0]):
            return None                          # plural ("gli a. tuoi", "f. bollite"): form unknown
        word = head if m.group(1).islower() else head[0].upper() + head[1:]
        out.append(it[last:m.start()] + word)
        last = m.end()
    out.append(it[last:])
    it = "".join(out)
    if re.search(r"(?<!\w)[a-zà-ú]\.(?=\s|$)", it):   # another abbreviation (e.g. of a related headword)
        return None
    return it


def clean_sc(s):
    s = re.sub(r"\s*\((?:[^()]*\b" + ETYM + r"[^()]*|ant\.|fig\.|rar\.|scherz\.|spreg\.)\)", "", s)
    s = re.sub(r"\s+(?:m|f|mf|pl|m\. pl|f\. pl|sing|inv)\.(?=,|$)", "", s)
    s = re.sub(r"\s+(?:sm|sf|smf|agg|avv|vt|vi|vr|itt|bot|zool|orn|med|ent|mar|agr|anat|rel|fig|ant|scherz)\.(?=[\s,]|$)", "", s)
    return s.strip(" ,")


def clean_it(s):
    s = re.sub(r"\s*\([^()]*\b" + ETYM + r"[^()]*\)", "", s)
    s = re.split(r";\s*" + ETYM, s)[0]
    s = re.sub(r"^anche:\s*", "", s)
    return s.strip(" ;,")


def items(txt):
    """The "Sardinian (tag) “Italian”" items of the phrase part of an entry."""
    txt = re.sub(r"(\w)- (\w)", r"\1\2", txt)
    if "//" not in txt:
        return
    for part in re.split(r";\s*(?=[^”]*(?:“|$))", txt.split("//", 1)[1]):
        m = ITEM.match(part)
        if not m:
            continue
        sc, tag, it = m.groups()
        # "termenare (L), attremenai (C) “stabilire i confini”": one item per tagged form
        subs, last = [], 0
        for t in TAG.finditer(sc):
            subs.append((sc[last:t.start()], t.group(0)[1:-1]))
            last = t.end()
        subs.append((sc[last:], tag))
        for s, t in subs:
            yield s.strip(" ,"), t, it


def varieties(tag):
    t = re.sub(r"prov\.\s*-\s*", "", tag)
    if re.sub(r"Cs|Lm|[LNCSG]|[\s,\-/]", "", t):
        return None
    return set(re.findall(r"Cs|Lm|[LNCSG]", t))


def main():
    if "--download" in sys.argv:
        download()
    rows = []
    for vol in VOLS:
        for head, txt in entries(RAW / f"{vol}.lines.gz"):
            head = headword(head)
            for sc, tag, it in items(txt):
                v = varieties(tag)
                if not v or not v & {"L", "N", "C"}:
                    continue
                sc, it = clean_sc(sc), clean_it(it)
                if len(WORD.findall(sc)) < 2 or not WORD.findall(it):
                    continue
                parts = [x.strip() for x in sc.split(",")]
                if len(parts) > 1 and all(len(WORD.findall(x)) <= 3 for x in parts) and \
                        difflib.SequenceMatcher(None, parts[0].lower(), parts[1].lower()).ratio() > 0.5:
                    continue                     # a list of variants ("farrà(i)na, ferràina"), not a phrase
                if len(parts) > 2 and sum(len(WORD.findall(x)) == 1 for x in parts) * 2 >= len(parts):
                    continue                     # a list of synonyms ("dusinale, ordinarju, ..., metzanu")
                if sorted(re.findall(r"\d+", sc)) != sorted(re.findall(r"\d+", it)):
                    continue                     # a page number caught in a quoted verse
                if re.search(r"(?<![\w’'])[a-zà-ú]\.(?=\s|$|,)", sc) or re.search(r"[^\w\s’'‘.,;:!?«»“”()\-/^]", sc + it):
                    continue                     # abbreviation on the Sardinian side, or a glyph not mapped
                it = expand(it, head)
                if it:
                    rows.append(("srd", sc, "it", it, "", 0, head))
    write(OUT, rows)
    print(len(rows), "rows before dedup ->", OUT / "pairs.tsv")


if __name__ == "__main__":
    main()
