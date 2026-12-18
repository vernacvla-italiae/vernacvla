"""The Vocabulariu sardu campidanesu-italianu of Giovanni Casciu, from the PDF with native text that the Sardegna
Digital Library (Regione Sardegna) published and the Wayback Machine keeps -> sardo/casciu-vocabulariu.

    python fetch/casciu_vocabulariu.py <data> [--download]

An entry is "Headword, part of speech Italian glosses - example, translation; - example, translation." with the
headword shortened to its initial inside the examples ("Ancòra, avv. ancòra, anche, tuttora - no est torrau a.
babbu tuu?, non è ancora rientrato tuo padre?"). The pages are read with pdftotext -layout and split into their
two columns at the start of the right column; an entry starts at a line set at the column margin with a capital
and a part of speech, its wrapped lines are indented. Each example after " - " gives one pair: the initial is
expanded to the headword (with its accent: "ghettai s'a." -> "ghettai s'àncora"), and the example is split at
the first comma after it; the Campidanese side must contain the headword, the Italian side must not end in a
comma-less run of Campidanese (no -u, -us, -is, -ai endings on its first word); in parallel lists ("s. prisuci,
fa, sgranare piselli, fave") the chunks that read as Campidanese move to the Campidanese side. The headword with its first
gloss gives one pair more when the gloss is one word. Labels in parentheses ("(imprec.)", "(fig.)"), synonyms
in brackets and etymologies are dropped. clean=0, group = headword. --download fetches the PDF into raw/.
"""
import re, subprocess, sys, unicodedata, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = ("https://web.archive.org/web/20171027210402id_/http://www.sardegnadigitallibrary.it/mmt/fullsize/"
       "2010072312094300002.pdf")
POS = (r"(?:s\.\s?[mf]\.(?:\s?pl\.)?|s\.\s?m\.\s?e\s?f\.|v\.\s?(?:tr|intr|rifl|pron)\.(?:\s?e\s?(?:tr|intr|rifl)\.)?|"
       r"agg\.|avv\.|p\.\s?p\.|prep\.|cong\.|inter\.|interiez\.|pron\.|art\.|loc\.|ved\.|escl\.|num\.|"
       r"p\.\s?pres\.|sost\.|indecl\.)")
ENTRY = re.compile(r"^([A-ZÀ-ÚÇ][\wàáèéìíòóùúç’'-]*)((?:,\s?[\wàáèéìíòóùúç’'-]+)*),?\s+(" + POS + r".*)$")
# the thumb index printed on the edge of the page ("Sor", "Im") comes out at the end or start of a line
THUMB_END = re.compile(r"\s{2,}[A-Z][a-z]{0,3}$|(?<=[a-zàèéìòù,.;])\s+[A-Z][a-z]{0,2}$")
THUMB_START = re.compile(r"^(\s*)[A-Z][a-z]{0,2}\s+(?=[A-Z][\wàèéìòù]+,)")
SARD_CHUNK = re.compile(r"^(?:de|unu|una|su|sa|is|sos|cun|po|in su|in sa|a su|a sa)\b|^[\wàáèéìíòóùúç’']*"
                        r"(?:u|us|is|ai|iri|eri)$|^[\wàáèéìíòóùúç’']{1,3}$")
SARD_START = re.compile(r"^\W*[\wàáèéìíòóùúç’']*(?:u|us|is|ai|iri|eri|ant|int|unt)\b")


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    data = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read()
    (raw / "casciu.pdf").write_bytes(data)


def columns(pdf):
    """The lines of the left column, then of the right one, page after page."""
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True,
                          check=True).stdout
    out = []
    for page in text.split("\f"):
        lines = [l.rstrip() for l in page.split("\n") if l.strip()]
        if len(lines) < 10:
            continue
        width = max(len(l) for l in lines)
        best, bestn = None, 0
        for p in range(width // 3, width - 10):
            n = sum(1 for l in lines if len(l) > p and l[p] != " " and l[p - 2:p] == "  ")
            if n > bestn:
                best, bestn = p, n
        if not best or bestn < 10:
            continue
        # the most frequent start may be the indent of the wrapped lines: move left to the gap
        for cand in range(best - 6, best + 1):
            if all(len(l) < cand or l[cand - 1] == " " for l in lines):
                best = cand
                break
        for part in (slice(0, best), slice(best, None)):
            col = [l[part] for l in lines]
            col = [l for l in col if l.strip()]
            if not col:
                continue
            col = [THUMB_END.sub("", THUMB_START.sub("", l)) for l in col]
            heads = [len(l) - len(l.lstrip()) for l in col if ENTRY.match(l.strip())]
            if not heads:
                continue
            margin = max(set(heads), key=heads.count)     # the indent of the entries
            for l in col:
                ind = len(l) - len(l.lstrip()) - margin
                out.append((ind, l.strip()))
    return out


def entries(cols):
    ents, cur = [], None
    for ind, line in cols:
        if "Vocabolario Casciu" in line or re.fullmatch(r"\d+", line):
            continue
        m = ENTRY.match(line) if ind <= 0 else None
        if m:
            cur = [m.group(1), m.group(3)]
            ents.append(cur)
        elif cur:
            if cur[1].endswith("-") and line[:1].islower():
                cur[1] = cur[1][:-1] + line
            else:
                cur[1] += " " + line
    return [(h, " ".join(b.split())) for h, b in ents]


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def tidy(s):
    s = re.sub(r"\([^)]*\)|\[[^\]]*\]|<[^>]*>", " ", s)
    return " ".join(s.split()).strip(" ,;:")


def pairs(head, body):
    out = []
    parts = re.split(r"\s+-\s+|\s+-(?=[a-zà-ùA-Z])", body)
    gloss = re.sub(r"^" + POS + r"\s*", "", parts[0])
    gloss = re.sub(r"^\d+\.\s*", "", tidy(gloss))
    first = re.split(r"[,;]|\s\d+\.", gloss)[0].strip()
    first = "" if re.match(r"^\S+\.\s", first) else first.rstrip(".")   # "coll. ...", "accr. ...": a label
    if first in ("dim", "accr", "pegg", "coll", "fig", "pl", "ecc", "spreg", "scherz"):
        first = ""
    if first and " " not in first and fold(first) != fold(head) and not parts[0].startswith("ved"):
        out.append((head, first))
    ini = head[0].lower() + unicodedata.normalize("NFD", head[0].lower())[0]   # "Àncora" -> "a."
    word = head.lower()
    abbr = re.compile(r"(?<![\wàèéìòù])([" + ini + ini.upper() + r"])\.(?=[\s,;?!]|$)")
    for ex in parts[1:]:
        ex = re.sub(r"^\d+\.\s*", "", ex.strip())
        ex = re.sub(r"\s\d+\.\s.*$", "", ex)          # a new numbered sense starts
        m = abbr.search(ex)
        if not m:
            continue
        cut = ex.find(", ", m.end() - 1)
        if cut < 0:
            continue
        sa, it = ex[:cut], ex[cut + 2:]
        # parallel lists "s. prisuci, fa, sgranare piselli, fave": Campidanese chunks move to the left side
        while ", " in it and SARD_CHUNK.match(it.split(", ")[0]):
            head_chunk, it = it.split(", ", 1)
            sa += ", " + head_chunk
        it = re.split(r"\.\s+(?=[A-ZÀ-Ú])", it)[0]
        sa = abbr.sub(lambda x: word.capitalize() if x.group(1).isupper() else word, sa)
        sa, it = tidy(sa), tidy(re.split(r";\s*", it)[0])
        if not sa or not it or SARD_START.match(it) or abbr.search(it):
            continue
        out.append((sa, it))
    return out


if __name__ == "__main__":
    data = data_dir()
    out = data / "sardo" / "casciu-vocabulariu"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    rows = []
    for head, body in entries(columns(raw / "casciu.pdf")):
        for a, b in pairs(head, body):
            rows.append(("srd", a, "it", b, "", 0, head))
    write(out, rows)
