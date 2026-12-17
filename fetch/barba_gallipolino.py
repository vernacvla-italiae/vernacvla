"""Emanuele Barba, Proverbi e motti del dialetto gallipolino raccolti ed illustrati (Gallipoli, Stefanelli,
1902, posthumous): each numbered proverb of Gallipoli (Lecce) with Barba's literal Italian translation,
"(trad.)", from the OCR of the Google scan (Harvard copy) on the Internet Archive.

    python fetch/barba_gallipolino.py <data> [--download]

A proverb is "N. <Gallipolino>" followed by labelled lines: "(trad.)" the translation, "(toscano)" a
Tuscan proverb of the same meaning, "(latino)", "(francese)", "(inglese)" parallels, "Nota" a remark.
Only the proverb and its "(trad.)" are paired; proverbs whose translation Barba does not give (because
the Tuscan one is the same, "(toscano) Id.") are left out, and so are the Tuscan equivalents, which are
other proverbs rather than translations. The OCR misreads some letters: clean=0, group = "barba-<chapter>.<n>".
"""
import gzip, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "proverbiemottid01barbgoog"
# the labels, as the OCR reads them: (trad.) (trad,) (traci.) (tvad.) (tard.) ... and the others
TRAD = r"\(\s?t[rv]?[ae]?[rd]?[aedc][dci]?\s?[.,\\]*\s?\)"
LABEL = re.compile(r"(" + TRAD + r"|[({]\s?[A-Za-z]{3,12}\s?[)}\\]|(?<![\w(])Nota\s?[—-]|N\.\s?B\.|Al contrario)")
IS_TRAD = re.compile(TRAD)
ITEM = re.compile(r"(?:^|\s)(\d{1,4})\s?[.,]\s+(?=[^\d\s])")
DEBRIS = re.compile(r"[|{}\[\]<>#*^~=@$%&/\\■»«•]|\d")


def items(text):
    """(chapter, number, text) of each numbered proverb with its labelled lines, from the first chapter
    to the alphabetical index; the numbering starts again at 1 in each chapter."""
    out, chap, last, cur = [], 0, 0, None
    started = False
    for l in text.split("\n"):
        l = " ".join(l.split())
        if l.startswith("INDICE ALFABETICO"):
            break
        if not l or re.fullmatch(r"[-—–.\s]*\d{1,3}[-—–.,\s]*|\W{1,4}|\w{1,2}\W?", l):   # page numbers, marks
            continue
        m = re.match(r"(\d{1,3})\s?[.,]\s+(?=\D)", l)
        if m:
            n = int(m.group(1))
            if n == 1 and (not started or last >= 3):
                chap, started = chap + 1, True
            if started and (n == 1 or 0 < n - last <= 3):
                if cur:
                    out.append(cur)
                cur, last = [chap, n, l[m.end():]], n
                continue
        if cur:
            cur[2] += " \n" + l
    if cur:
        out.append(cur)
    for c, n, t in out:
        t = re.sub(r"(\w)[¬-]\s*\n\s*(\w)", r"\1\2", t)       # words cut at the end of a line
        yield c, n, " ".join(t.split())


def clean(s):
    s = s.replace("’", "'").replace("‘", "'").replace(" ,", ",").replace(" ;", ";").replace(" .", ".")
    s = re.sub(r"(?<!\w)1(?=['u]\b|' )", "l", s)               # the OCR reads l as 1 (1' amore, 1u)
    s = re.sub(r"^11 ", "Il ", s)
    s = re.sub(r"(?<!\S)[YV] (?=[aeiouAEIOU])", "l'", s)       # and l' as Y or V (Y arte, V acqua)
    s = re.sub(r"(?<=\w)\*(?=\s\w)", "'", s)                   # and the apostrophe as * (nu* bidi)
    s = re.sub(r"\s*\((?:[^()]*\s){4,}[^()]*\)?\s*$", "", s)   # an explanation in brackets at the end
    toks = s.split()
    while toks and re.fullmatch(r"[^a-zà-ù]{1,4}|\W*[a-zA-Z]\W*|[-—–]\s*\w{0,3}", toks[-1]) and len(toks) > 2:
        toks.pop()                                                  # stray marks after the text
    s = " ".join(toks).replace("*", "")
    s = re.sub(r"\s+'", " '", s)
    s = s.strip(" -—–:;,")
    return " ".join(s.split())


def pairs(text):
    for c, n, item in items(text):
        parts = LABEL.split(item)
        prov = parts[0]
        for lab, txt in zip(parts[1::2], parts[2::2]):
            if IS_TRAD.fullmatch(lab):
                txt = re.split(r"\s[—–]\s|,?\s(?:cioè|cioé|Significa)\b", txt)[0]   # Barba's explanation
                d, it = clean(prov), clean(txt)
                if DEBRIS.search(d) or DEBRIS.search(it):
                    break
                if "ovvero" in d and "ovvero" not in it:    # Barba translates only one of the variants
                    break
                if 2 <= len(d.split()) <= 40 and 2 <= len(it.split()) <= 45:
                    yield f"{c}.{n}", d, it
                break


if __name__ == "__main__":
    data = data_dir()
    out = data / "salentino" / "barba-gallipolino"
    raw = out / "raw" / f"{IA}_djvu.txt.gz"
    if "--download" in sys.argv:
        raw.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://archive.org/download/{IA}/{IA}_djvu.txt"
        raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()))
        time.sleep(1)
    text = gzip.decompress(raw.read_bytes()).decode("utf-8")
    write(out, [("sal", d, "it", it, "", 0, f"barba-{n}") for n, d, it in pairs(text)])
