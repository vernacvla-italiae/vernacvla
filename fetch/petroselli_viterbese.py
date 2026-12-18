"""Phrases of the dictionary of Francesco Petroselli, Il lessico dialettale viterbese nelle testimonianze di Emilio
Maggini (Viterbo, Banca di Viterbo, 2009; dialect of Pianoscarano, Viterbo), from the open-access PDF in GUPEA
(University of Gothenburg).

    python fetch/petroselli_viterbese.py [<data>] [--download]

An entry gives the headword in bold, the part of speech and the Italian senses, and the examples of use in italics,
each followed, when the author translates it, by a comma and the Italian in roman type ("carburà, v. intr., 1.
carburare. 2. (fig.) star bene in salute: ògge carbura pòco, non è molto in forma | sto discórzo mica li carbura,
non gli va a genio."); "~" stands for the headword. The pairs kept are (i) an example (2 words or more) with the
roman text after its comma, up to the next "|", italic or numbered sense, with "~" written out (an example of 4
words or more with a translation of less than half its words is left out: the author often glosses only a part,
"lo va ccomprà a la bbottéga, in negozio"), and (ii) the
headword with its first Italian sense when that is 1 to 3 words ("cardà" / "scardassare"). Labels in brackets
("(fig.)", "(iron.)"), part-of-speech labels and cross references ("➝") are left out, as are examples without a
translation and translations that run on into a description ("detto di ...", "si dice ..."). The text layer of the
PDF is clean, so the pairs are mostly right; clean=0 all the same; group = headword.
--download fetches the PDF (5 MB) and keeps only the text of the dictionary pages (99-638) with its bold and italic
marks, as given by pdftohtml -xml -i (poppler), gzipped in raw/.
"""
import gzip, html, re, subprocess, sys, tempfile, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

URL = "https://gupea.ub.gu.se/bitstream/2077/21808/1/gupea_2077_21808_1.pdf"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "comuni" / "petroselli-viterbese"
RAW = D / "raw" / "vocabolario.xml.gz"
WORD = re.compile(r"[^\W\d_]+")
LABEL = re.compile(r"^\s*(?:\((?:[^()]{1,25})\)\s*|[a-e]\)\s*|(?:s\.[mf]\.|v\.\s*(?:tr|intr|rifl|pron)\.?|agg\.|avv\.|"
                   r"inter\.|loc\.\s*\w+\.|prep\.|cong\.|pron\.|escl\.|imprec\.|prov\.|euf\.|iron\.|fig\.|"
                   r"scherz\.)[,:]?\s*)+")
DESCR_START = re.compile(r"(?:di|da) (?:persona|chi|uomo|donna|cosa|una?)\b|(?:del|della|dei|delle|degli|dello)\s")
ABBR = {"scherz", "perf", "sopr", "euf", "fig", "arc", "rec", "raro", "iron", "dispr", "infant", "vezz", "dim", "accr",
        "pegg", "pl", "sing", "inter", "prov", "imprec", "cfr", "var", "pass", "pres", "fut", "ind", "cong", "ger",
        "spreg", "volg", "gerg", "ant", "pop", "spec", "est", "forme", "p", "agg", "avv", "s", "v", "intr", "tr",
        "rifl", "pron", "odon", "coron", "etn", "loc"}
DESCR = re.compile(r"\b(?:detto|dett[ae]|si dice|usato|usata|espressione|formula|riferito|rivolto|frase|"
                   r"modo di dire)\b", re.I)

def download():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = pathlib.Path(tmp) / "p.pdf"
        pdf.write_bytes(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=600).read())
        xml = subprocess.run(["pdftohtml", "-xml", "-i", "-f", "99", "-l", "638", "-stdout", str(pdf)],
                             capture_output=True, check=True).stdout
    RAW.write_bytes(gzip.compress(xml))


def runs(xml, hmin=13, hmax=22):
    """(style, text) in reading order: column by column, line by line, left to right; style b, i or r. Running
    heads, page numbers and the letter titles are dropped; a word cut at the end of a line is joined."""
    segs = []                                                           # (style, text); None marks a new line
    for page in re.findall(r"(?s)<page [^>]*width=\"(\d+)\"[^>]*>(.*?)</page>", xml):
        width, body = int(page[0]), page[1]
        items = []
        for top, left, w, h, inner in re.findall(r'<text top="(\d+)" left="(\d+)" width="(\d+)" height="(\d+)" '
                                                 r'font="\d+">(.*?)</text>', body):
            top, left, w, h = int(top), int(left), int(w), int(h)
            plain = html.unescape(re.sub(r"<[^>]+>", "", inner))
            if h < hmin or h > hmax or not plain.strip():                 # page numbers, running heads, letters
                continue
            if re.fullmatch(r"\s*(?:Vocabolario|IL LESSICO DIALETTALE VITERBESE|Francesco Petroselli|"
                            r"Vocabolario del dialetto di Blera|\d+)\s*", plain):
                continue
            parts = [("b" if m[0] else "i" if m[1] else "r", html.unescape(m[0] or m[1] or m[2]))
                     for m in re.findall(r"<b>(.*?)</b>|<i>(.*?)</i>|([^<]+)", inner)]
            items.append((left >= width / 2 - 10, top + h, left, left + w, parts))      # by the bottom of the line
        items.sort()
        lines = []                                                      # one line: bottoms within 4 points
        for it in items:
            if lines and it[0] == lines[-1][0][0] and abs(it[1] - lines[-1][0][1]) <= 4:
                lines[-1].append(it)
            else:
                lines.append([it])
        for line in lines:
            segs.append(None)
            right = None
            for _, _, left, r, parts in sorted(line, key=lambda x: x[2]):
                if right is not None and left - right > 1 and segs[-1] and not segs[-1][1].endswith(" ") \
                        and not parts[0][1].startswith(" "):
                    segs[-1] = (segs[-1][0], segs[-1][1] + " ")
                segs.extend(parts)
                right = r
    merged = []
    newline = False
    for seg in segs:
        if seg is None:
            newline = True
            continue
        st, t = seg
        if newline and merged:
            if merged[-1][1].rstrip().endswith("-") and re.match(r"[a-zà-ù]", t):
                merged[-1] = (merged[-1][0], merged[-1][1].rstrip()[:-1])  # hyphenation at the end of a line
            elif not merged[-1][1].endswith(" "):
                merged[-1] = (merged[-1][0], merged[-1][1] + " ")
        newline = False
        if merged and merged[-1][0] == st:
            merged[-1] = (st, merged[-1][1] + t)
        else:
            merged.append((st, t))
    return [(st, re.sub(r"[ \t]+", " ", t)) for st, t in merged]


def entries(rs):
    """Entries: a bold run (the headword) followed by a run starting with "," or ":" opens a new entry."""
    cur = None
    for k, (s, t) in enumerate(rs):
        nxt = rs[k + 1][1] if k + 1 < len(rs) else ""
        if s == "b" and re.match(r"\s*[,:]", nxt):
            if cur:
                yield cur
            cur = [t, []]
        elif cur:
            cur[1].append((s, t))
    if cur:
        yield cur


def tilde(rs):
    """A roman "~" belongs to the example around it: it is made italic, and italics with only blanks between them
    are joined."""
    out = []
    for st, t in rs:
        for p in (re.split(r"(~)", t) if st == "r" else [t]):
            if not p:
                continue
            s2 = "i" if p == "~" else st
            if len(out) >= 2 and s2 == "i" and out[-1][0] == "r" and not out[-1][1].strip() and out[-2][0] == "i":
                blank = out.pop()[1]
                out[-1] = ("i", out[-1][1] + blank + p)
            elif out and out[-1][0] == s2:
                out[-1] = (s2, out[-1][1] + p)
            else:
                out.append((s2, p))
    return out


def head_form(h):
    h = re.sub(r"^(?:[A-Z]\s+|\W+)", "", h)                            # the letter title before the first entry
    return re.split(r"[,(]", h)[0].strip().rstrip("0123456789¹²³")


def pairs(xml, hmin=13, hmax=22):
    """(dialect, Italian, headword, kind) of the dictionary; hmin and hmax bound the height of the body text in the
    pdftohtml output (it depends on the page size of the PDF)."""
    for head, body in entries(runs(xml, hmin, hmax)):
        hw = head_form(head)
        if not hw or not WORD.search(hw):
            continue
        body = tilde(body)
        # (ii) headword and first sense
        first = re.sub(r"\([^()]*\)\s*", "", "".join(t for s, t in body[:1] if s == "r"))
        m = re.match(r"^\s*,\s*((?:[^,]*?\.,?\s*){1,3})((?:1\.\s*)?)([^.,;:|()]+?)\s*[.;:,|]", first) if first else None
        if m and "➝" not in first[:20]:
            gloss = m[3].strip()
            if 1 <= len(WORD.findall(gloss)) <= 3 and not re.search(r"\d", gloss) and gloss.lower() not in ABBR \
                    and not re.match(r"(?:di|da|detto|detta)\s", gloss):
                yield hw, gloss, hw, "word"
        # (i) examples
        for k, (s, t) in enumerate(body):
            if s != "i" or k + 1 >= len(body) or body[k + 1][0] != "r":
                continue
            r = body[k + 1][1]
            m = re.match(r"^\s*,\s*(.+)$", r)
            if not m:
                continue
            tr = re.split(r"\s*(?:\|\|?|\s\d+\.\s|;)\s*", m[1])[0]
            if k + 2 < len(body) and r.rstrip().endswith(("(", "di", "da")):
                continue
            tr = LABEL.sub("", tr).strip(" .,:")
            ex = t.replace("~", hw).strip(" .,:")
            ex = re.sub(r"^\((?:[^()]{1,20})\)\s*", "", ex)
            if not tr or tr.lower() in ABBR or DESCR_START.match(tr) or tr.endswith(("’", "'")) \
                    or "➝" in tr or DESCR.search(tr) or re.search(r"[A-Z]\.\s|\bcfr\b|\bvar\.", tr):
                continue
            ne, nt = len(WORD.findall(ex)), len(WORD.findall(tr))
            if ne < 2 or not (1 <= nt <= 20) or (ne >= 4 and nt < ne / 2):    # a gloss of a part of the example
                continue
            if tr.endswith(("(", "di", "il", "la", "e", "a")) and len(tr.split()) > 1 and tr.split()[-1] in \
                    ("di", "il", "la", "e", "a", "("):
                continue
            yield ex, tr, hw, "phrase"


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    xml = gzip.decompress(RAW.read_bytes()).decode("utf-8")
    write(D, (("cit", d, "it", it, "", 0, h) for d, it, h, _ in pairs(xml)))
