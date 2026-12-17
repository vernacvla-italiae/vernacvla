"""Words and phrases of the Piccolo vocabolario veronese e toscano of Gaetano Angeli (Verona, 1821), from the OCR of
four Google scans of the book on the Internet Archive.

    python fetch/angeli_veronese.py <data> [--download]

An entry is a line "VERONESE HEADWORD (note). Tuscan. Tuscan." (the headword in capitals, possibly followed by a
lowercase phrase: "PERTEGA da impizzar i lumi in Ciesa . Accenditojo"), and a sub-entry under it opens in lowercase
and leaves out the headword on the Veronese side ("ANDAR a gala . Galleggiare" / "a gara . Gareggiare", i.e. "andar a
gara"). In a sub-entry an Italian rendering in lowercase also leaves out the headword ("ACQUA ..." / "de zedro .
cedrata"), so only the capitalised renderings of a sub-entry are kept; notes in brackets (Italian explanations,
grammar, "( alb. )") are dropped, and lines opening with a bracket are left out. The OCR has errors, so a pair is kept
only when at least two of the four scans give it in the same letters, and when each Veronese word of three letters
or fewer is also read in the other Venetian sources of data/ (a word the OCR split, "bu ganza", is not). Single
Veronese words go to lexicon.tsv, the rest to pairs.tsv. The Tuscan of 1821 is old-fashioned ("Accenditojo"), so the pairs are marked as not clean.
"""
import collections, gzip, json, os, re, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "veneto", "angeli-veronese")
IDS = ["bub_gb_jlRVj4h0uEYC", "bub_gb_l_gtAAAAYAAJ", "piccolovocabola00angegoog", "bub_gb_pd9DAAAAcAAJ"]
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"


def raw(i):
    return os.path.join(D, "raw", f"{i}_djvu.txt.gz")


if "--download" in sys.argv:
    import time
    os.makedirs(os.path.join(D, "raw"), exist_ok=True)
    for i in IDS:
        if os.path.exists(raw(i)):
            continue
        req = urllib.request.Request(f"https://archive.org/download/{i}/{i}_djvu.txt", headers={"User-Agent": UA})
        data = urllib.request.urlopen(req, timeout=120).read()
        with gzip.open(raw(i), "wb") as f:
            f.write(data)
        time.sleep(1)

UPHEAD = re.compile(r"^((?:[A-ZÀ-Ý][A-ZÀ-Ý']*'?\s?)+?)(?=\s+[a-zà-ý(]|\s*[.(]|$)")
JUNK = re.compile(r"Digitized|^\W*\d*\W*$|^\W*[A-Za-z]{1,2}\W*$")
OK_VER = re.compile(r"^[a-zà-ý' ]+$")
OK_IT = re.compile(r"^[A-Za-zÀ-ÿ' ,]+$")


def clean_line(l):
    l = l.replace("’", "'").replace("‘", "'").replace("■", ".").replace("•", ".").replace("{", "(").replace("}", ")")
    l = re.sub(r"\s+", " ", l).strip()
    l = re.sub(r"\s+([.,;:)])", r"\1", l)
    return re.sub(r"\(\s+", "(", l)


def lines(text):
    out = []
    started = False
    for l in text.splitlines():
        l = clean_line(l)
        if not started:
            started = l.startswith("AbITO") or l.startswith("ABITO") or l.startswith("A BON")
            if not started:
                continue
        if l == "FINE.":
            break
        if not l or JUNK.search(l):
            continue
        if out and re.search(r"[a-zà-ý]-$", out[-1]):         # word cut at the end of a line
            out[-1] = out[-1][:-1] + l
            continue
        out.append(l)
    return out


def split_dots(s):
    """Parts of s separated by full stops outside brackets."""
    parts, cur, depth = [], "", 0
    for ch in s:
        depth += (ch == "(") - (ch == ")")
        if ch == "." and depth <= 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [p.strip() for p in parts]


def complete(item):
    p = [x for x in split_dots(item) if x]
    return len(p) >= 2 and re.search(r"[.,]$", item)


def items(ls):
    """Logical items: a line continues the previous one when that one has no rendering yet."""
    out = []
    for l in ls:
        new = UPHEAD.match(l) and len(re.sub(r"\W", "", UPHEAD.match(l).group(1))) >= 2
        if out and not new and not complete(out[-1]) and not l.startswith("("):
            out[-1] += " " + l
        else:
            out.append(l)
    return out


def unbracket(s):
    return re.sub(r"\s+", " ", re.sub(r"\([^)]*\)?", " ", s)).strip(" ,;:")


def pairs(text):
    base = None
    for it in items(lines(text)):
        m = UPHEAD.match(it)
        head = m and len(re.sub(r"\W", "", m.group(1))) >= 2
        parts = [p for p in split_dots(it)]
        parts = [unbracket(p) for p in parts]
        parts = [p for p in parts if p]
        if len(parts) < 2:
            if head:
                base = m.group(1).strip().lower()
            continue
        ver, ita = parts[0], parts[1:]
        if head:
            base = m.group(1).strip().lower()
            ver = ver[:len(m.group(1))].lower() + ver[len(m.group(1)):]
            ita = [x for x in ita if x[:1].isalpha()]
        elif it[:1].islower() and base:
            ver = base + " " + ver
            ita = [x for x in ita if x[:1].isupper()]
        else:
            continue
        ver = re.sub(r"\s+", " ", ver).strip(" ,'")
        if (not OK_VER.match(ver) or len(ver.split()) > 12
                or any(len(w) == 1 and w not in "aeio" for w in ver.split())):
            continue
        for x in ita[:3]:
            x = re.sub(r"^([B-DF-HJ-NP-Z]) ([a-z])", r"\1\2", x.strip(" ,"))    # "G alesino"
            if (not OK_IT.match(x) or len(x.split()) > 15 or len(x) < 2 or x.endswith("'")
                    or any(len(w) == 1 and w.lower() not in "aeio" for w in x.split())):
                continue
            yield ver, x[0].upper() + x[1:], base


def key(v, x):
    return re.sub(r"[^a-zà-ÿ]", "", v.lower()), re.sub(r"[^a-zà-ÿ]", "", x.lower())


def known_words():
    """Words of the Venetian and Italian sides of the other Venetian sources: a short Veronese word that is in neither is
    taken as a piece of a word the OCR split ("bu ganza")."""
    import glob
    c = set()
    for f in glob.glob(os.path.join(os.path.dirname(D), "*", "pairs.tsv")):
        if os.path.abspath(os.path.dirname(f)) == os.path.abspath(D):
            continue
        with open(f, encoding="utf-8", errors="replace") as h:
            for line in h:
                p = line.split("\t")
                if len(p) >= 4 and (p[0] == "vec" or p[2] == "it"):
                    c.update(w.lower() for w in re.findall(r"[^\W\d_]+", p[1] + " " + p[3]) if len(w) <= 3)
    return c


def main():
    known = known_words()
    votes, first = collections.Counter(), {}
    for i in IDS:
        with gzip.open(raw(i), "rt", encoding="utf-8", errors="replace") as f:
            text = f.read()
        seen = set()
        for v, x, h in pairs(text):
            k = key(v, x)
            if k in seen:
                continue
            seen.add(k)
            votes[k] += 1
            first.setdefault(k, (v, x, h))
    rows = {"pairs.tsv": [], "lexicon.tsv": []}
    for k, (v, x, h) in first.items():
        if votes[k] < 2 or any(len(w) <= 3 and w not in known for w in re.findall(r"[a-zà-ý]+", v)):
            continue
        name = "lexicon.tsv" if len(v.split()) == 1 else "pairs.tsv"
        rows[name].append(("vec", v, "it", x, "", 0, f"angeli-1821 {h}"))
    write(D, rows["lexicon.tsv"])                    # the writer always names its file pairs.tsv
    os.replace(os.path.join(D, "pairs.tsv"), os.path.join(D, "lexicon.tsv"))
    write(D, rows["pairs.tsv"])

if __name__ == "__main__":
    main()
