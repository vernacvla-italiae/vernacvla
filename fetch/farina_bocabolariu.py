"""Luigi Farina, Bocabolariu sardu nugoresu-italianu / italiano-sardo nuorese, from the PDF with text that the
Regione Sardegna published on SardegnaCultura (copy of the Wayback Machine) -> sardo/farina-bocabolariu.

    python fetch/farina_bocabolariu.py <data> [--download]

The PDF has the two parts of the dictionary, Nuorese-Italian and then Italian-Nuorese, two book pages to a PDF page
and two columns to a book page. The text is read with pdftohtml -xml, which keeps the type: headwords in bold,
Sardinian words and phrases in italic, Italian in roman (in both parts). The words are put in reading order
(column, then line), words cut at the end of a line are joined, and the runs of one type are joined. Two kinds of
pairs are taken from each entry:
  - the headword with its first gloss: the first roman run of a Nuorese entry, the first italic run of an Italian
    entry, when it follows the headword at once ("abbéru" / "davvero", "gancio" / "ganzu"); glosses "id." (same
    word), cross references (v., vedi) and grammatical labels are skipped, and paradigms written with hyphens
    ("abbandonada-are-au" / "abbandonata-are-ato") are reduced to their first form on both sides;
  - the phrases glossed inside an entry, a roman Italian phrase followed by ", " and an italic Sardinian one or
    the other way round ("mettere lo sgambetto a uno, parere s'anca a unu", "Fare a gara, fachere a bínchides de
    pare", "abbéll'abbéllu, pian pianino"), cut at the brackets and at ; and :.
Abbreviations of place (n., l., c. o., olian., org. ...) are removed from the start of a Sardinian run. The
dictionary is of Nuoro, with Logudorese and Campidanese forms marked as such; all are srd. clean=0, group =
farina-<part>-<headword>.
The phrases that are whole expressions with their translation go to sardo/farina-frasi, for training; the rest
stays in sardo/farina-bocabolariu, for the dictionaries only. A phrase goes to farina-frasi when it has at least 3
Sardinian and 2 Italian words, the Italian is closed by the punctuation of the entry (not by a bracket, a colon,
an ellipsis or an abbreviation such as "opp.", "femm.", "it."), ends in a vowel and not in an article, preposition
or conjunction, carries no comment of the author ("detto", "cioè", "significa", "nome", "id.", "v.") and, when the
Italian comes first, follows a ";" (otherwise it is often the tail of a definition: "Per persona molto istruita,
paret unu ribu bocau").
--download fetches the PDF and keeps the typed words in raw/, gzipped.
"""
import gzip, json, os, re, subprocess, sys, tempfile, urllib.request, pathlib, html, unicodedata
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

NAME = "7_87_20060720130619.pdf"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "sardo" / "farina-bocabolariu"
RAW = D / "raw" / "farina.jsonl.gz"

if "--download" in sys.argv:
    os.makedirs(RAW.parent, exist_ok=True)
    cdx = urllib.request.Request("https://web.archive.org/cdx/search/cdx?url=sardegnacultura.it/documenti/"
                                 f"{NAME}&filter=statuscode:200&limit=1&fl=timestamp", headers=UA)
    ts = urllib.request.urlopen(cdx, timeout=120).read().decode().split()[0]
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "f.pdf")
        req = urllib.request.Request(f"https://web.archive.org/web/{ts}id_/http://www.sardegnacultura.it/"
                                     f"documenti/{NAME}", headers=UA)
        open(pdf, "wb").write(urllib.request.urlopen(req, timeout=900).read())
        x = subprocess.run(["pdftohtml", "-xml", "-i", "-stdout", pdf], capture_output=True, text=True).stdout
    hidden = set(re.findall(r'fontspec id="(\d+)"[^>]*color="#ffffff"', x))
    with gzip.open(RAW, "wt", encoding="utf-8") as out:
        for pm in re.finditer(r'<page number="(\d+)"(.*?)</page>', x, re.S):
            page, body = int(pm.group(1)), pm.group(2)
            for m in re.finditer(r'<text top="(\d+)" left="(\d+)" width="\d+" height="\d+" font="(\d+)">(.*?)</text>',
                                 body):
                top, left, font, t = int(m.group(1)), int(m.group(2)), m.group(3), m.group(4)
                if font in hidden or top < 50:
                    continue
                style = "b" if "<b>" in t else "i" if "<i>" in t else "r"
                t = html.unescape(re.sub(r"<[^>]+>", "", t))
                if t.strip():
                    out.write(json.dumps([page, top, left, style, t], ensure_ascii=False) + "\n")

words = [json.loads(l) for l in gzip.open(RAW, "rt", encoding="utf-8")]


def col(left):
    return 0 if left < 300 else 1 if left < 640 else 2 if left < 920 else 3


# reading order: page, column, line, left
words.sort(key=lambda w: (w[0], col(w[2]), w[1], w[2]))
lines = []
for p, top, left, style, t in words:
    if lines and lines[-1][0] == (p, col(left)) and abs(lines[-1][1] - top) <= 3:
        lines[-1][2].append((left, style, t))
    else:
        lines.append([(p, col(left)), top, [(left, style, t)]])
for ln in lines:  # italic and roman words of one line differ by a point in height: order them by position
    ln[2] = [(style, t) for left, style, t in sorted(ln[2])]

# runs of one type, words cut at the line end joined
runs = []   # [style, text, page]
for (p, c), top, toks in lines:
    for k, (style, t) in enumerate(toks):
        if runs and k == 0:
            prev = runs[-1]
            if prev[1].endswith("-") and re.match(r"[a-zà-ü]", t) and prev[0] == style and \
                    re.search(r"[a-zà-ü]-$", prev[1]):
                prev[1] = prev[1][:-1] + t
                continue
            t = " " + t
        if runs and runs[-1][0] == style:
            runs[-1][1] += t
        else:
            runs.append([style, t, p])

# entries
entries, cur = [], None
for style, t, p in runs:
    if style == "b":
        h = t.strip().strip(",").strip()
        if re.fullmatch(r"[A-Za-zÀ-ü]{1,2}", h) or not h:  # letter headings
            cur = None
            continue
        cur = [h, [], p]
        entries.append(cur)
    elif cur:
        cur[1].append((style, t))

# the Italian-Nuorese part starts where the headwords start again from "a"
part2 = None
for k, (h, body, p) in enumerate(entries):
    first = lambda w: unicodedata.normalize("NFD", w)[:1].lower()
    if p > 100 and first(h) == "a" and first(entries[k - 1][0]) in "vz":
        part2 = p
        break
print("part 2 starts at PDF page", part2, file=sys.stderr)

LABEL = re.compile(r"^(?:\s*(?:n|l|c\.\s?o|c|s\.\s?c|olian|org|loll|it|sett|merid|log|camp|lat|sp|cat|dim|pl|"
                   r"sm|sf|v|pps|pure|anche|opp|o|m|f|avv|imp|imprec|gergo)\.?\s+)+")
BAD = re.compile(r"\b(?:v\.|vedi|id\.|cfr|cogn|sopran|voce|voci|lat\.|sp\.|cat\.|dim\.|pps|ecc)\b|\d|[«»“”]")


def first_form(t):
    t = t.strip(" ,;.:")
    m = re.match(r"^([^\W\d_][\w’'àèéìíòóùú]*)(?:-[\wàèéìíòóùú]+)+$", t)
    return m.group(1) if m else t


def tidy(t):
    t = t.replace("’", "'").replace("…", "").strip()
    t = re.sub(r"\s+", " ", t)
    return t.strip(" ,;:.()").strip()


# phrases kept for training (see the docstring)
SENTENCE_END = re.compile(r"[aeiouàèéìíòóù][!?]?$")
COMMENT = re.compile(r"(?i)\b(?:significa|contr|detto|detta|detti|dette|predett[oaie]|cioè|ossia|ossìa|può|nome|id|"
                     r"opp|it|ecc|letteralm|pure|anche|v)\b")
LOOSE_END = re.compile(r"\b(?:o|a|e|di|da|in|con|per|il|lo|la|le|gli|i|un|una|od|ad|che|del|della|al|alla)$")
rows, frasi = [], []
for h, body, p in entries:
    second = part2 is not None and p >= part2
    part = 2 if second else 1
    grp = f"farina-{part}-{h}"
    # headword pair
    if body:
        style, t = body[0]
        want = "i" if second else "r"
        if style == want:
            g = re.split(r"[;(:]|\.\s|, (?=[A-Za-z])", t.strip(), maxsplit=1)[0]
            g = tidy(LABEL.sub("", g) if second else g)
            hw = first_form(tidy(h))
            g = first_form(g)
            if g and not BAD.search(g) and not BAD.search(hw) and g != "id" and len(g.split()) <= 4:
                rows.append(("srd", g if second else hw, "it", hw if second else g, "", 0, grp))
    # phrase pairs: roman "..., " + italic, or italic + roman ", ..."
    for k in range(len(body) - 1):
        (s1, t1), (s2, t2) = body[k], body[k + 1]
        if {s1, s2} != {"r", "i"}:
            continue
        if s1 == "r" and t1.rstrip().endswith(","):
            ita = re.split(r"[;(:)]|\.\s", t1.rstrip()[:-1])[-1]
            srd = re.split(r"[;(:)]", t2)[0]
            before, after = t1.rstrip()[:-1][:-len(ita)], t2[len(srd):]
            closed = before.rstrip().endswith(";") and not re.search(r"\b\w{1,4}\.", ita) and \
                not re.match(r"\s*(?:se|o|od|oppure|cioè|ossia|ossìa|come|pure|anche|v)\b", ita) and \
                bool(re.match(r"\s*(?:[;.,)!?](?!\S)|$)", after))
        elif s1 == "i" and re.match(r"\s*,\s", t2):
            srd = re.split(r"[;(:)]", t1)[-1]
            ita = re.split(r"[;(:)]|\.\s", t2.lstrip()[1:])[0]
            after = t2.lstrip()[1:][len(ita):]
            closed = bool(re.match(r"\s*(?:[.;,)!?](?!\S)|$)", after)) and not re.search(r"\b\w\.\s*$", srd) and \
                not (re.match(r"\s*che\b", ita) and not re.search(r"[!?]\s*$", srd) and
                     not re.match(r"\s*(?:chi|ancu|itte|ite)\b", srd, re.I))  # a relative clause: a comment
        else:
            continue
        closed = closed and "…" not in ita
        srd, ita = tidy(LABEL.sub("", srd.strip())), re.sub(r" ,", ",", tidy(ita))
        if not srd or not ita or BAD.search(srd) or BAD.search(ita):
            continue
        if re.search(r"(?:^|\s)-", srd + " " + ita) or "." in srd.rstrip("!?") or len(ita.split()) > 12:
            continue
        if re.match(r"(?i)(come|cioè|detto|pure|anche|meglio|più)\b", ita) or \
                re.search(r"(?:^|\s)[^\W\daeio](?:\s|$)", srd + " " + ita):  # comments, cut abbreviations
            continue
        if closed and len(srd.split()) >= 3 and len(ita.split()) >= 2 and SENTENCE_END.search(ita) and \
                not COMMENT.search(ita) and not LOOSE_END.search(ita):
            frasi.append(("srd", srd, "it", ita, "", 0, grp))
        else:
            rows.append(("srd", srd, "it", ita, "", 0, grp))

write(D, rows)
(D.parent / "farina-frasi").mkdir(exist_ok=True)
write(D.parent / "farina-frasi", frasi)
