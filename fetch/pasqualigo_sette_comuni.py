"""Cimbrian proverbs of the Sette Comuni with their Italian translation, from the appendix of Cristoforo
Pasqualigo, Raccolta di proverbi veneti (3rd edition, Treviso, Zoppelli, 1882): "Proverbi dei Sette Comuni
vicentini raccolti e tradotti dall'avvocato Giulio Vescovi" and those sent by the parish priests of Rotzo and
Roana, from the OCR of the Google scan on the Internet Archive.

    python fetch/pasqualigo_sette_comuni.py <data> [--download]

In the appendix every proverb is printed in Cimbrian and then in Italian ("Bear hat baip, hat 'z kraùze." / "Chi ha
moglie, ha la croce."). Lines are classed as Italian when most of their words occur at least 5 times in the Italian of
the other sources of data/ (after undoing one misreading per word where that gives a known word, e.g. "Tolte" -> "volte", "Cbi" -> "Chi"), as Cimbrian otherwise; a run of
Cimbrian lines followed by a run of Italian lines is a pair, the remarks in parentheses removed. The OCR of this
copy is poor in places, so a pair is kept only when the Italian side is almost all known words and the Cimbrian
side has no stray symbols. Sette Comuni Cimbrian, filed as cim like the other Cimbrian sources. clean=0, group =
the collector (Vescovi, Rotzo, Roana).
"""
import csv, gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

ID = "raccoltadiprove00pasqgoog"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "cimbro" / "pasqualigo-sette-comuni"
RAW = D / "raw" / (ID + ".txt.gz")

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
    files = json.loads(get(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    time.sleep(1)
    RAW.write_bytes(gzip.compress(get(f"https://archive.org/download/{ID}/{name}")))

WORD = re.compile(r"[^\W\d_]+")
csv.field_size_limit(1 << 30)
from collections import Counter
cnt = Counter()
for f in data_dir().glob("*/*/pairs.tsv"):
    if f.parent == D:
        continue
    with open(f, encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r.get("pivot") == "it":
                cnt.update(w.lower() for w in WORD.findall(r.get("ref") or ""))
ita = {w for w, n in cnt.items() if n >= 5}           # OCR noise of other sources stays below this


SUBS = (("T", "v"), ("▼", "v"), ("t", "v"), ("b", "h"), ("1", "l"), ("1", "i"), ("l", "i"), ("i", "l"),
        ("c", "e"), ("e", "c"), ("n", "u"), ("u", "n"), ("rn", "m"), ("ii", "u"), ("f", "s"), ("U", "ll"))


def fix_word(w):
    if not w or w.lower() in ita or not re.search(r"\w", w):
        return w
    if w == "11":
        return "Il"
    for a, b in SUBS:                      # one substitution at any position, then two
        for i in range(len(w)):
            if w.startswith(a, i):
                c = w[:i] + b + w[i + len(a):]
                if c.lower() in ita:
                    return c[0].upper() + c[1:] if w[0].isupper() and not c[0].isupper() else c
    return w


def fix_it(s):
    """Undo the commonest misreadings of this OCR in the Italian lines (v read as T, h as b, l as 1 ...) where
    one substitution gives a known Italian word."""
    return "".join(fix_word(w) for w in re.split(r"(\W+)", s))


def known(s):
    w = [x.lower() for x in WORD.findall(s)]
    return sum(x in ita for x in w) / len(w) if w else 0


text = gzip.decompress(RAW.read_bytes()).decode("utf-8")
a = text.index("GIULIO 0/ VESCOVI")
text = text[a:text.index("\nINDICE", a)]
text = text.split("Questi due \nultimi proverbi mi furono mandati")[0]

group, lines = "Vescovi", []
for l in text.splitlines():
    s = " ".join(l.split())
    if not s:
        continue
    if re.search(r"Rotaso|Rotzo", s):
        group = "Rotzo"
    if re.search(r"Roana", s) and "Parroco" in s:
        group = "Roana"
    if re.search(r"PRO|PBO|PSO|COMUNI|raccolti|Zegghinati|Sartori|Digitized|PA8QU|PASQU", s) or len(WORD.findall(s)) < 2:
        continue
    lines.append((group, s))

runs = []                                  # [lang, group, [lines]]
for g, s in lines:
    k = known(fix_it(s))
    lang = "it" if k >= 0.6 else "cim"
    if runs and runs[-1][0] == lang and not re.search(r"[.!?]\s*$", runs[-1][2][-1]):
        runs[-1][2].append(s)
    elif runs and runs[-1][0] == lang and lang == "it" and re.match(r"[a-zàèéìòù(]", s):
        runs[-1][2].append(s)
    else:
        runs.append([lang, g, [s]])


def join(ls):
    t = ""
    for l in ls:
        t = t[:-1] + l if t.endswith("-") else (t + " " + l).strip()
    return t


rows = []
for (la, g, ca), (lb, _, ib) in zip(runs, runs[1:]):
    if la != "cim" or lb != "it":
        continue
    cim = join(ca).strip(" .*")
    it = re.sub(r"\s*[({][^)}]*[)}]", "", fix_it(join(ib))).strip(" .*:")
    it = re.sub(r"\b([lLdDsSnN])\*\s*", r"\1'", it)         # l* uomo -> l'uomo
    it = re.sub(r"(?<!\w)[rV] (?=[aeiouàèéìòù])", "l'", it)    # r orticello -> l'orticello
    it = re.sub(r"\b(?:II|11)\b", "Il", it).replace("^", "").replace(" ;", ";").replace(" ?", "?")
    if re.search(r"\b(?:lo|la|il|le|i|di|da|che|e|a|per|te|ti|un|una|del|della|con|in|non)$", it, re.I):
        continue                           # the rest of the translation is on a line read as Cimbrian
    if known(it) < 0.95 or re.search(r"[^\w\s'’,.;:!?«»\-]", cim) or len(WORD.findall(cim)) < 2:
        continue
    rows.append(("cim", cim, "it", it, "", 0, g))

write(D, rows)
