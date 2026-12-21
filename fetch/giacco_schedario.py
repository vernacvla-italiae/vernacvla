"""Entries of Giuseppe Giacco, Schedario napoletano (2003, last revised 16/10/2006), a Neapolitan-Italian
dictionary of the Neapolitan still in use, published by the author as a PDF on vesuvioweb.com
-> napoletano/giacco-schedario.

    python fetch/giacco_schedario.py <data> [--download]

The PDF has a text layer (no OCR) in three columns, letters A to P (the last revision stops at "precetturìa").
An entry is "headword: grammar label gloss; more glosses; locutions; reading; etymology", its first line at the
left edge of the column and the following ones indented by about 3 points; --download fetches the PDF, reads
the lines with their positions (pdftotext -bbox-layout), joins each entry and stores the entries, gzipped, in
raw/entries.txt.gz (the PDF is not kept). Two kinds of pairs are taken:
(i) headword and its first gloss: the grammar labels (tr., m., agg. e part. di ..., ...) are dropped, the first
sense is taken ("1) abboccare; 2) ..."), the gloss is cut at the first ";" or full stop, and the variant endings
of the headword ("abbuttato-a") are dropped; cross-references ("abbià v. avvià.") give nothing;
(ii) locutions and proverbs of the entry with their explanation, "a. 'o stommaco: accarezzare il palato", where
the abbreviated headword ("a.") is written out; locutions without an Italian explanation (most proverbs), the
readings ("l. ..."), etymologies and the inflected forms are left out. Many headwords are Italian words in
Neapolitan spelling, so many glosses are near copies ("abbunamento", "abbonamento"): they are kept, and those
equal to the headword are dropped by the writer. clean=0, group = initial letter.
"""
import collections, gzip, html, os, re, subprocess, sys, tempfile, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://www.vesuvioweb.com/it/wp-content/uploads/Giuseppe-Giacco-Vocabolario-napoletano-vesuvioweb.pdf"
D = data_dir() / "napoletano" / "giacco-schedario"
RAW = D / "raw" / "entries.txt.gz"
FIRST_PAGE = 6  # "SCHEDARIO NAPOLETANO / A"

LABEL = (r"(?:agg|avv|tr|intr|rifl|pron|prep|cong|inter|escl|card|ord|det|indet|indef|poss|interr|"
         r"part|pl|s|m|f|n|dim|accr|vezz|spr|fig|ant|it|raff|sup|impt|pres|p|rem|ger|inf|ir|onom|prop|freq)\.")
SKIPSEG = re.compile(r"^(?:l\.|lat\.|dal |dall'|dallo |dalla |da |tardo |gr\.|fr\.|sp\.|ted\.|ingl\.|prov\.|ar\.|"
                     r"sinon\.|cfr\.|v\.|dim\.|accr\.|alt\.|vezz\.|pl\.|f\.|ind\.|congiunt\.|impt\.|cond\.|"
                     r"ger\.|part\.|Alcuni|altri|es\.|corr\.|sec\.)")


def download():
    (D / "raw").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "g.pdf")
        with open(pdf, "wb") as f:
            f.write(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=120).read())
        html = subprocess.run(["pdftotext", "-bbox-layout", "-f", str(FIRST_PAGE), pdf, "-"],
                              capture_output=True, text=True, check=True).stdout
    entries = []
    for page in re.findall(r"<page .*?</page>", html, re.S):
        width = float(re.search(r'width="([\d.]+)"', page).group(1))
        cols = {}
        for m in re.finditer(r'<line xMin="([\d.]+)" yMin="([\d.]+)"[^>]*>(.*?)</line>', page, re.S):
            x, y = float(m.group(1)), float(m.group(2))
            text = " ".join(re.findall(r">([^<]*)</word>", m.group(3)))
            col = min(int(x // (width / 3.2)), 2)
            cols.setdefault(col, []).append((x, y, text))
        for col in sorted(cols):
            pieces = cols[col]
            # the left edge of the entries: the smallest x shared by 3 lines or more (a stray piece can
            # stand further left, and the indented continuation lines are about 3 points right of it)
            xs = collections.Counter(round(x * 2) / 2 for x, _, _ in pieces)
            left = min([v for v, c in xs.items() if c >= 3] or xs)
            lines = {}
            for x, y, text in pieces:  # justified lines come in pieces with the same y
                key = next((k for k in lines if abs(k - y) < 2), y)
                lines.setdefault(key, []).append((x, text))
            for y in sorted(lines):
                parts = sorted(lines[y])
                text = " ".join(t for _, t in parts)
                if re.fullmatch(r"Giuseppe Giacco, Schedario napoletano|\d+|[A-Z]", text.strip()):
                    continue
                if parts[0][0] < left + 1.5 or not entries:
                    entries.append(text)
                else:
                    entries[-1] += " " + text
    with gzip.open(RAW, "wt", encoding="utf-8") as f:
        f.write("\n".join(" ".join(e.split()) for e in entries) + "\n")


def tidy(s):
    s = html.unescape(s).replace("’", "'").replace(" .", ".").replace(" ,", ",").replace("( ", "(").replace(" )", ")")
    return " ".join(s.split()).strip(" ,.;")


def gloss(s):
    """The Italian side: no remarks in brackets ("(spr.)", "(da borza)"), no feminine endings ("vedovo-a")."""
    s = re.sub(r"\s*\([^()]*\)", "", s)
    s = re.sub(r"(\w)-[aei]\b", r"\1", s)
    return tidy(s)


def rows():
    for e in gzip.open(RAW, "rt", encoding="utf-8").read().splitlines():
        m = re.match(r"([^:]{1,40}?):\s+(.*)", e)
        if not m or " v. " in m.group(1) or re.search(r"\bv\.\s", e[:len(m.group(1)) + 4]):
            continue
        head, body = m.group(1).strip(), tidy(m.group(2))
        head = re.sub(r"-\w{1,4}$", "", head)  # variant endings: abbuttato-a
        head = re.sub(r"\s*\(.*?\)", "", head).strip()
        if not re.fullmatch(r"[\w'àèéìòóùíú ]+", head):
            continue
        letter = head.lstrip("'")[:1].lower()
        segs = [s.strip() for s in re.split(r";\s*", body)]
        # (i) the first gloss
        g = segs[0]
        while True:
            g2 = re.sub(r"^(?:" + LABEL + r"\s*(?:e\s+)?)+", "", g).strip()
            g2 = re.sub(r"^(?:part\.|agg\. e part\.)\s*di\s+\S+\s*", "", g2).strip()
            if g2 == g:
                break
            g = g2
        g = re.sub(r"^1\)\s*", "", g)
        g = re.split(r"\s+2\)|\.\s", g)[0].strip(" .,")
        if g and not SKIPSEG.match(g) and ":" not in g and not re.search(r"\d", g):
            yield "nap", head, "it", gloss(g), "", 0, letter
        # (ii) locutions with their explanation
        abbr = re.escape(head.lstrip("'")[:1]) + r"\."
        for s in segs[1:] + [segs[0]]:
            s = re.sub(r"^\d\)\s*", "", s)
            if SKIPSEG.match(s) or ": " not in s:
                continue
            loc, expl = s.split(": ", 1)
            loc = re.sub(r"^(?:pr\.|fig\.|ir\.|escl\.|inter\.)\s*", "", loc).strip()
            if re.match(LABEL, loc) or "=" in loc or len(loc) < 3:
                continue
            loc = re.sub(r"(?<![\w.])" + abbr + r"(?=[\s,!?']|$)", head, loc)
            expl = re.split(r"\.\s|\s\(", expl)[0].strip(" .,")
            if re.search(r"(?:^|\s)-|-(?:\s|$)|\b[^\Waeiouàèéìòóù\d]{2}\b", loc):
                continue  # a cut word ("faccia a-") or the headword cut to its doubled initial ("mala nn")
            if re.search(r"(?<![\w])\w{1,2}\.(?=\s|$)", loc + " " + expl) or SKIPSEG.match(expl) or not expl:
                continue  # an abbreviation left in either side ("c. arraggiato: c. idrofobo")
            yield "nap", tidy(loc), "it", gloss(expl), "", 0, letter


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    write(D, rows())
