"""Corsican voceri and laments with their French translation, from J.-B. Marcaggi, Les chants de la
mort et de la vendetta de la Corse (Paris, Perrin, 1898, public domain), OCR of the UCLA scan on the
Internet Archive -> corso/marcaggi-chants.

    python fetch/marcaggi.py <data> [--download]

Each page prints some Corsican stanzas, one block of short lines each, and then their French
translation in prose, one paragraph per stanza. The OCR text is cut into blocks at blank lines
(running heads and page numbers dropped), each block judged Corsican or French by its function
words; a run of n Corsican stanzas followed by a run of n French paragraphs is paired in order,
other runs (a paragraph split by a page break, a stanza the OCR cut into lines just before the run,
which may shift the count) are left out. The OCR misreads few
letters, but the translation is free in places: clean=0, group = number of the run.
"""
import gzip, os, re, sys, time, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "corso", "marcaggi-chants")
ID = "leschantsdelamormarc"
RAW = os.path.join(D, "raw", ID + "_djvu.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    time.sleep(1)
    url = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    with open(RAW, "wb") as f:
        f.write(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read()))

FR = set("le les et je mon ma vous pas ne qui est du des au mes ton il elle sur pour dans que nous tu "
         "ta ses sa son leur avec comme sont une un en".split())
CO = set("lu li di chi nun me' u cun so mi ti vo' bogliu una quandu quillu tuttu ùn è i e' ghié chì "
         "cume to mio la e un per ch' ch'eo eo ci si cu a".split())
IT = set("il del della non sono io che lo nel".split())


def lang(text):
    """fr, co, it (some songs are in Italian) or ?, from function words and word endings."""
    ws = re.findall(r"[^\W\d_]+'?", text.lower())
    f = sum(w in FR or w.endswith(("es", "ent", "ez")) or bool(re.search("[éèêç]", w)) for w in ws)
    c = sum(w in CO or w.endswith("u") for w in ws)
    i = sum(w in IT or (len(w) > 2 and w.endswith("o")) for w in ws)
    best = max(f, c, i)
    if best < 3:
        return "?"
    return "fr" if f == best else "co" if c == best and c > i else "it"


def blocks(text):
    cur = []
    for l in text.splitlines() + [""]:
        l = " ".join(l.split())
        if re.fullmatch(r"[\d\W]*|LES CHANTS DE LA MORT.*|[A-ZÀ-Ý' ]{4,}", l):
            if not l and cur:                         # running heads and page numbers: no break
                yield cur
                cur = []
            continue
        cur.append(l)


def join(lines):
    s = ""
    for l in lines:
        s = s[:-1] + l if re.search(r"[^\W\d_]-$", s) else (s + " " + l if s else l)
    s = s.replace("’", "'")
    s = re.sub(r"\s+([,;:.!?])", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def regroup(bs):
    """Stanzas the OCR cut into one-line blocks: consecutive one-line blocks of verse are joined
    back into stanzas of 6 lines (or of 4), when their number is a multiple of it."""
    out, k = [], 0
    while k < len(bs):
        j = k
        while j < len(bs) and len(bs[j]) == 1 and len(bs[j][0]) < 45 and bs[j][0][:1].isupper():
            j += 1
        n = j - k
        size = 6 if n and n % 6 == 0 else 4 if n and n % 4 == 0 else 0
        if size:
            out += [[b[0] for b in bs[x:x + size]] for x in range(k, j, size)]
            k = j
        else:
            out.append(bs[k])
            k += 1
    return out


text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
seq = []
for b in regroup([b for b in blocks(text) if not re.fullmatch(
        r"[\dGIVXL ]*(?:LES CHANTS DE LA MORT.*|[^a-zà-ÿ]+)", join(b))]):
    t = join(b)
    # footnotes, dialect labels and stray letters are dropped without breaking a run
    if re.match(r"^(?:[\dîi]{1,2}\s?\.|[({]|\W*$)", t) or len(t) < 4:
        continue
    if re.fullmatch(r"[\dGIVXL ]*(?:LES CHANTS DE LA MORT.*|[^a-zà-ÿ]+)", t):
        continue                                      # running heads, page numbers, titles
    kind = lang(t)
    if kind == "co" and not (3 <= len(b) <= 12 and max(len(l) for l in b) < 45):
        kind = "?"                                    # a stanza is a few short lines
    seq.append((kind, t))

rows, seen, run = [], set(), 0
k = 0
while k < len(seq):
    if seq[k][0] != "co":
        k += 1
        continue
    after_unread = k > 0 and seq[k - 1][0] == "?"     # a stanza the OCR cut into lines just before
    co = []
    while k < len(seq) and seq[k][0] == "co":
        co.append(seq[k][1]); k += 1
    fr = []
    while k < len(seq) and seq[k][0] == "fr":
        fr.append(seq[k][1]); k += 1
    run += 1
    if len(co) != len(fr) or after_unread or k < len(seq) and seq[k][0] == "?" and len(co) == 1:
        continue
    for c, f in zip(co, fr):
        c = re.sub(r"^[^\w']+", "", c)
        if re.search(r"[\d\\^*%$#@<>{}\[\]|~=+/_■•]", c + f) or not 1 / 2.5 <= len(c) / len(f) <= 2.5:
            continue
        if (c, f) not in seen:
            seen.add((c, f))
            rows.append(["cos", c, "fr", f, "", "0", f"run{run}"])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs from", run, "runs ->", os.path.join(D, "pairs.tsv"))
