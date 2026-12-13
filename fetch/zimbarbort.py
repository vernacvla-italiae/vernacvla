"""Example sentences of Zimbarbort, the Cimbrian (Lusérn) - Italian dictionary of the Kulturinstitut Lusérn
(mediateca.istitutocimbro.it, PDF; license not stated, owner Kulturinstitut Lusérn).

    python fetch/zimbarbort.py <data> [--download]

The PDF is read column by column with pdftotext. In the Cimbrian - Italian part the examples follow
the sign ◇, one after the other separated by ";", each a Cimbrian sentence followed by its Italian
translation with nothing in between: the boundary is the split that puts the most Italian words on the
right, scored by word frequencies of Italian (the Italian side of the other corpora and the glosses of the
dictionary) against those of Cimbrian (the headwords and the Cimbrian side of the other Cimbrian sources).
"""
import collections, csv, glob, math, os, re, subprocess, sys, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else "data"
D = os.path.join(DATA, "cimbro", "zimbarbort")
PDF = os.path.join(D, "raw", "zimbarbort.pdf")
URL = ("https://mediateca.istitutocimbro.it/commons/layout/partUploaderView.jsp?CM=FILEVIEW&FILE_TO_UPLOAD="
       "WF_3725_zimbarbort.pdf%2B%2B%2Bapplications%5Cwebwork%5Csite_bibliocim%5Clocal%5Cdocument%5C003725.zimbarbort.pdf"
       "&TREATASATTACH=no")

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(PDF), exist_ok=True)
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (research corpus builder)"})
    open(PDF, "wb").write(urllib.request.urlopen(req, timeout=120).read())


def columns():
    """The text of the Cimbrian - Italian part, left column then right column of each page, up to the
    page that opens the Italian - Cimbrian part (its examples are wrapped differently and are the same)."""
    pages = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", PDF], capture_output=True, text=True).stdout)[1])
    out = []
    for p in range(1, pages + 1):
        if "ITALIANO – CIMBRO" in subprocess.run(["pdftotext", "-f", str(p), "-l", str(p), PDF, "-"],
                                                capture_output=True, text=True).stdout:
            break
        for x, w in ((0, 266), (266, 253)):
            out.append(subprocess.run(["pdftotext", "-f", str(p), "-l", str(p), "-x", str(x), "-y", "0", "-W", str(w),
                                       "-H", "718", PDF, "-"], capture_output=True, text=True).stdout)
    return "\n".join(out)


WORD = re.compile(r"[\wàèéìòóùåäöüÀÈÉÌÒÙ']+")
POS = r"(?:sm|sf|sn|v|agg|avv|art|prep|pron|cong|inter|num|loc)\."


def blocks(text):
    """The examples after ◇, up to the next sense number, cross reference or entry."""
    text = re.sub(r"(\w)-\n([a-zàèéìòùåäöü])", r"\1\2", text)  # words cut at the end of a line
    lines = [l.strip() for l in text.split("\n")]
    flat = " ".join(l for l in lines if l and not re.fullmatch(r"\w", l))
    heads = set(m.group(1).lower() for m in re.finditer(r"(?:^|\. )([a-zåäöü'][\wåäöüàèéìòù']*)\d? (?:\[[^\]]*\] )?" + POS, flat))
    for m in re.finditer(r"◇(.*?)(?=◇|◆| \d+ \(| \d+ [a-zà]| [IV]+ |↦| [a-zåäöü'][\wåäöüàèéìòù']*\d? (?:\[[^\]]*\] )?" + POS + r"|$)", flat):
        b = m.group(1).replace("dai 'Racconti di Luserna'", " ")  # source of the example, not part of it
        b = re.sub(r"(\w)- ([a-zàèéìòù])", r"\1\2", b)  # words cut at the end of a line
        b = re.sub(r"[.!?] [a-zåäöü'][\wåäöüàèéìòù']*\s*$", lambda m: m.group(0)[0], b)  # a cross reference after the last example
        yield from (" ".join(s.split()).strip(" .") for s in b.split(";") if s.strip(" ."))
    blocks.heads = heads
    # the Italian glosses: words tagged with a part of speech that are not headwords
    blocks.glosses = [m.group(1).lower() for m in re.finditer(r"([a-zàèéìòù']+) " + POS, flat)
                      if m.group(1).lower() not in heads]


def italian_counts():
    c = collections.Counter()
    for f in glob.glob(os.path.join(DATA, "*", "*", "pairs.tsv")):
        for r in csv.DictReader(open(f, encoding="utf-8"), delimiter="\t"):
            if r.get("pivot") == "it":
                c.update(w.lower() for w in WORD.findall(r.get("ref", "")))
    return c


def chars(counts):
    """Log-probability of a word under the character trigrams of the words in counts (add-one)."""
    tri, bi = collections.Counter(), collections.Counter()
    for w, n in counts.items():
        w = "^^" + w + "$"
        for i in range(len(w) - 2):
            tri[w[i:i + 3]] += n
            bi[w[i:i + 2]] += n
    v = len(set(c for w in counts for c in w)) + 2

    def lp(word):
        w = "^^" + word + "$"
        return sum(math.log((tri[w[i:i + 3]] + 1) / (bi[w[i:i + 2]] + v)) for i in range(len(w) - 2))
    return lp


def split(seg, score):
    """(Cimbrian, Italian, margin): the split with the largest sum of scores on the Italian side minus the
    Cimbrian side."""
    w = seg.split()
    s = [score(x) for x in w]
    best = None
    for i in range(1, len(w)):
        v = sum(s[i:]) - sum(s[:i])
        if best is None or v > best[2]:
            best = (" ".join(w[:i]), " ".join(w[i:]), v)
    return best


def main():
    segs = list(blocks(columns()))
    it = italian_counts()
    for g in blocks.glosses:
        it[g] += 50  # a gloss is surely Italian, however rare in the corpora
    cim = collections.Counter(blocks.heads)
    for f in glob.glob(os.path.join(DATA, "cimbro", "*", "pairs.tsv")):  # Cimbrian sides of the other sources
        if "zimbarbort" not in f:
            for r in csv.DictReader(open(f, encoding="utf-8"), delimiter="\t"):
                cim.update(w.lower() for w in WORD.findall(r.get("text", "")))
    nit, ncim = sum(it.values()), sum(cim.values())
    cit, ccim = chars(it), chars(cim)

    def score(x):
        ws = [t.lower() for t in WORD.findall(x)] or [x.lower()]
        # word frequencies where the word is known, character trigrams where it is not (unknown in both = 0)
        return sum(math.log((it[t] + nit / ncim) / nit) - math.log((cim[t] + 1) / ncim) if it[t] + cim[t] > 2
                   else cit(t) - ccim(t) for t in ws)
    pairs = [split(seg, score) for seg in segs if len(seg.split()) > 1]
    os.makedirs(D, exist_ok=True)
    seen, n = set(), 0
    with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
        f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
        for a, b, v in pairs:
            if (a, b) in seen or len(WORD.findall(a)) < 1 or len(WORD.findall(b)) < 1 or v < 0:
                continue
            seen.add((a, b))
            f.write("\t".join(["cim", a, "it", b, "", "1", ""]) + "\n")
            n += 1
    print(len(segs), "examples,", n, "pairs ->", os.path.join(D, "pairs.tsv"))


if __name__ == "__main__":
    main()
