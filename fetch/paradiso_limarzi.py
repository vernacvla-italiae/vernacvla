"""Paradiso in Calabrian by F. Limarzi (1874, Internet Archive OCR) and Dante's text (it.wikisource), by tercet.

    python fetch/paradiso_limarzi.py <data> [--download]

The book prints each page of Dante (with notes) before the page of the Calabrian version, which renders it
tercet by tercet and numbers some of its tercets. In the OCR every stanza of verse is matched against
Dante's text near the last match, and the stanzas that do not match, up to the next stanza of Dante, are
the Calabrian page. A Calabrian stanza is paired with a tercet of Dante only when its place is certain:
(i) its page has as many stanzas as the range of Dante's stanzas before it and the tercet numbers read on
the page agree, or (ii) it lies between two numbered tercets whose gap in the Calabrian equals the gap in
Dante. Pages with no number read are left out (precision over recall). --download fetches the OCR and the
33 cantos of it.wikisource (one request a second) into raw/.
"""
import difflib, gzip, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

d = data_dir() / "calabrese/paradiso-limarzi"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "bub_gb_nbUlXLN1uTgC"
ROMAN = "I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX XXI XXII XXIII XXIV XXV XXVI " \
        "XXVII XXVIII XXIX XXX XXXI XXXII XXXIII".split()


def download():
    (d / "raw").mkdir(parents=True, exist_ok=True)
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA)).read()
    gzip.open(d / "raw" / (IA + "_djvu.txt.gz"), "wb").write(
        get("https://archive.org/download/%s/%s_djvu.txt" % (IA, IA)))
    for i, r in enumerate(ROMAN, 1):
        time.sleep(1.1)
        title = urllib.parse.quote("Divina_Commedia/Paradiso/Canto_" + r)
        gzip.open(d / "raw" / ("ita_%d.wiki.gz" % i), "wb").write(
            get("https://it.wikisource.org/w/index.php?title=%s&action=raw" % title))


def dante():
    """[(canto, stanza text)] in order; the stanzas of the <poem> are tercets, the last line of a canto is alone."""
    out = []
    for c in range(1, 34):
        src = gzip.open(d / "raw" / ("ita_%d.wiki.gz" % c), "rt", encoding="utf-8").read()
        poem = re.search(r"<poem>(.*?)</poem>", src, re.S).group(1)
        poem = re.sub(r"\{\{r\|\d+\}\}|\{\{§\|[^{}|]*\}\}|<ref.*?</ref>|<[^>]+>|''+", "", poem)
        poem = re.sub(r"\{\{[^{}|]*\|(?:[^{}|]*\|)*([^{}|]*)\}\}", r"\1", poem)
        for st in re.split(r"\n\s*\n", poem):
            lines = [l.strip() for l in st.splitlines() if sum(ch.isalpha() for ch in l) >= 3]
            if lines:
                out.append((c, " ".join(lines)))
    return out


def key(s):
    return re.sub(r"[^a-z]", "", s.lower())


VERSE = re.compile(r"^(?:\d{1,2}\s+)?[^\W\d_]|^['«]")  # a verse (the Calabrian tercets may carry their number)
NUM = re.compile(r"^(\d{1,2})\s+(?=\S)")


def stanzas():
    """Blocks of 3 or 4 short lines of verse in the OCR (prose, notes, headers and page numbers dropped)."""
    text = gzip.open(d / "raw" / (IA + "_djvu.txt.gz"), "rt", encoding="utf-8").read()
    for block in re.split(r"\n\s*\n", text):
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        if not 3 <= len(lines) <= 4 or any(len(l) > 60 or l.endswith("-") or not VERSE.match(l)
                                           or NUM.match(l) and i or "Google" in l for i, l in enumerate(lines)):
            continue
        yield " ".join(lines)


def runs(ita):
    """[(indices of a run of Dante's stanzas, the stanzas that follow it)] in the order of the book."""
    keys = [key(t) for _, t in ita]
    pos, out = 0, [([], [])]
    for st in stanzas():
        k = key(NUM.sub("", st))
        best, score = None, 0.0
        for i in range(max(pos - 3, 0), min(pos + 60, len(ita))):
            if abs(len(keys[i]) - len(k)) > 0.4 * len(keys[i]):
                continue
            sm = difflib.SequenceMatcher(None, keys[i], k, autojunk=False)
            if sm.quick_ratio() > score:
                r = sm.ratio()
                if r > score:
                    best, score = i, r
        if score >= 0.7:  # a stanza of Dante
            if out[-1][1]:
                out.append(([], []))
            if best not in out[-1][0]:
                out[-1][0].append(best)
            pos = best + 1
        elif out[-1][0]:
            out[-1][1].append(st)
    return out


def rows():
    ita = dante()
    first = {}
    for i, (c, _) in enumerate(ita):
        first.setdefault(c, i)
    pairs = {}  # position of a Calabrian stanza -> index of Dante's stanza
    cal, anchors = [], []
    for it, sts in runs(ita):
        lo, hi = min(it), max(it)
        # (i) a page whose stanzas are as many as the range of Dante's stanzas before it (the OCR may
        # have lost some of Dante's, never their place), if the tercet numbers read on it agree
        nums = [(k, int(NUM.match(st).group(1))) for k, st in enumerate(sts) if NUM.match(st)]
        if hi - lo + 1 == len(sts) and nums and all(lo + k - first[ita[lo + k][0]] + 1 == n for k, n in nums):
            for k in range(len(sts)):
                pairs[len(cal) + k] = lo + k
        # (ii) a tercet number printed on the Calabrian page, in a canto of the page of Dante before it
        for k, st in enumerate(sts):
            m = NUM.match(st)
            if m:
                for c in {ita[max(lo - 20, 0)][0], ita[lo][0], ita[hi][0], ita[min(hi + 20, len(ita) - 1)][0]}:
                    i = first[c] + int(m.group(1)) - 1
                    if lo - 20 <= i <= hi + 20 and i < len(ita) and ita[i][0] == c:
                        anchors.append((len(cal) + k, i))
        cal += sts
    # anchors in the order of the book only (a misread number breaks the order and is dropped)
    good = [a for j, a in enumerate(anchors)
            if all(b[1] < a[1] for b in anchors[max(j - 2, 0):j]) and all(b[1] > a[1] for b in anchors[j + 1:j + 3])]
    for (p1, i1), (p2, i2) in zip(good, good[1:]):
        pairs[p1], pairs[p2] = i1, i2
        if p2 - p1 == i2 - i1 and 0 < p2 - p1 <= 40:  # the stanzas between two anchors fill the gap exactly
            for k in range(1, p2 - p1):
                pairs[p1 + k] = i1 + k
    # a stanza paired twice in different ways is dropped
    seen = {}
    for p, i in pairs.items():
        seen.setdefault(i, []).append(p)
    for p, i in sorted(pairs.items()):
        if len(seen[i]) > 1:
            continue
        text = re.sub(r"(?<=\w) \d\b|\s+\d+$|\s*[*^\\]", "", NUM.sub("", cal[p]))  # footnote calls
        yield "cal", text, "it", ita[i][1], "", 0, "canto%02d.%d" % (ita[i][0], i - first[ita[i][0]] + 1)
    print("Calabrian stanzas", len(cal), "paired", len(pairs), "anchors", len(anchors), len(good), file=sys.stderr)


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    write(d, rows())
