"""G. Cremonese, Vocabolario del dialetto agnonese (Agnone, Sammartino-Ricci, 1893): the dialect of Agnone
(Isernia, Molise), code mol. Public domain (published 1893). From the OCR of the scan of the
University of Illinois on the Internet Archive (vocabolariodeldi00crem), read from the word coordinates
of the djvu.xml so that the two columns of each page are taken one after the other.

    python fetch/cremonese_agnone.py <data> [--download]

An entry is "Headword, Italian gloss, Synonym; etymology: Dialect example, Italian rendering; ...". Each
headword gives one pair with the first gloss when the gloss is a known Italian word ("Ciaine", "Cenere").
The examples ("La jeledta de jnotte ha ammusciate tutte ri sciéure, La gelata di stanotte ha fatto
avvizzire tutti i fiori") are the chunks of the entry, between ":" or ";", that start with a capital, go
on in the dialect and turn to Italian after a comma (or "?", "!") followed by a capital letter. A chunk is
kept only when the Italian side is made of known Italian words (those of the Italian side of the other
sources under data/) and the dialect side much less so; the Italian is cut at "proverbio", "frase",
"modo" or at an etymology ("da ..."). The OCR misreads some letters (Agnonese ù, ë, the digraph kh):
clean=0, group = headword.
"""
import gzip, html, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _periodvocab import italian_lexicon

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "vocabolariodeldi00crem"
WORD = re.compile(r"[^\W\d_]+")
HEAD = re.compile(r"^([A-ZÀ-Ý][\wàèéìíòóùú’'ë]+(?:\s*-\s*[\wàèéìíòóùú’'ë]+)?)\s*(?:,|\s—)\s*(.*)$")
NOT_GLOSS = re.compile(r"(?i)^(ved|v\b|dicesi|detto|lo stesso|sorta|specie|pl\b|fem|masc|in senso|particella|voce|"
                       r"modo|frase|vale|si dice|chiamasi|chiamansi|nome|quasi|da\b|figurat)")
CUT = re.compile(r",?\s+(?:proverbio|prov\.|frase|modo|maniera|dicesi|e si dice|per dire|quasi|da\s+[a-z]{2,}\b"
                 r"|in\s+Gr\.|in\s+Lat\.|lat\.|nap\.|Sp\.|Ved\.).*$")

ITONLY = {"il", "della", "del", "dei", "delle", "degli", "nel", "nella", "gli", "sono", "questo", "questa"}
DANGLING = {"il", "lo", "la", "i", "gli", "le", "di", "a", "da", "in", "con", "su", "per", "del", "della", "un",
            "una", "che", "e", "al", "alla", "non"}


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{IA}/{IA}_djvu.xml", headers=UA)
    (raw / f"{IA}_djvu.xml.gz").write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=600).read()))


def column_lines(fn):
    """The lines of each page, left column first: a word goes to the side of the gutter (the x in the
    middle third of the page crossed by the fewest words) where its centre is."""
    x = gzip.open(fn, "rt", encoding="utf-8").read()
    for m in re.finditer(r'(?s)<OBJECT[^>]*width="(\d+)"[^>]*>(.*?)</OBJECT>', x):
        W, lines = int(m.group(1)), []
        for lm in re.finditer(r"(?s)<LINE[^>]*>(.*?)</LINE>", m.group(2)):
            ws = [(int(a), int(c), int(d), html.unescape(t)) for a, b, c, d, t in
                  re.findall(r'<WORD coords="(\d+),(\d+),(\d+),(\d+)[^"]*"[^>]*>([^<]*)</WORD>', lm.group(1))]
            if ws:
                lines.append(ws)
        cov = [0] * (W + 1)
        for ws in lines:
            for l, r, t, _ in ws:
                for i in range(max(0, l), min(W, r) + 1):
                    cov[i] += 1
        g = min(range(int(0.35 * W), int(0.65 * W)), key=lambda i: (cov[i], abs(i - W // 2)))
        sides = ([], [])
        for ws in lines:
            for k, part in enumerate(([w for w in ws if (w[0] + w[1]) / 2 < g], [w for w in ws if (w[0] + w[1]) / 2 >= g])):
                if part:
                    sides[k].append((min(w[2] for w in part), " ".join(w[3] for w in part)))
        for side in sides:
            yield from (t for _, t in sorted(side))


def entries(lines):
    cur = None
    for l in lines:
        l = l.strip()
        if len(l) < 3 or re.fullmatch(r"\W*\d+\W*|[\W\w]{1,2}", l):
            continue
        if cur is not None and re.search(r"[-¬]$", cur):
            cur = cur[:-1] + l
            continue
        if HEAD.match(l) and (cur is None or re.search(r"[.!?]\W{0,2}$", cur)):
            if cur:
                yield cur
            cur = l
        elif cur is not None:
            cur += " " + l
    if cur:
        yield cur


def known(words, lex):
    ws = [w.lower() for w in words if len(w) >= 3]
    return sum(lex[w] >= 3 for w in ws) / len(ws) if ws else 0


def pairs(entry, lex):
    m = HEAD.match(entry)
    head, body = m.group(1).split(" -")[0].strip(), m.group(2)
    art = re.match(r"\((A(?: l[ae'’])?)\)\s*", body)  # "Scutruòta (A la), Nel farsi buio"
    if art:
        head, body = f"{art.group(1)} {head.lower()}", body[art.end():].lstrip(" ,")
    g = re.split(r"[,;:.]", body, maxsplit=1)[0].strip()
    g = re.sub(r"\s+(?:dim|accr|pegg|fem|masc|pl)$", "", g)
    gw = WORD.findall(g)
    if g and g[0].isupper() and not NOT_GLOSS.match(g) and 1 <= len(gw) <= 4 and known(gw, lex) == 1:
        yield head, g
    for chunk in re.split(r"\s*[;:]\s+|\s+—\s*|(?<=[a-zà-ù]{3}\.)\s+(?=[A-ZÀ-Ý])", body):
        s = re.match(r"^([A-ZÀ-Ý][^,?!]*(?:,\s+[a-zà-ù’'][^,?!]*)*[?!]?)(?:,|(?<=[?!]))\s+([A-ZÀ-Ý].*)$", chunk)
        if not s:
            continue
        dial, it = s.group(1).strip(" ,"), re.sub(r"\s+[A-Z]$|[.?!]\s+[A-Z]\w+$|,\s*adagio$", "", CUT.sub("", s.group(2))).strip(" ,.;")
        dw, iw = WORD.findall(dial), WORD.findall(it)
        if (len(dw) < 3 or len(iw) < 3 or len(iw) > 3 * len(dw) + 3 or len(iw) < len(dw) / 2
                or re.search(r"[\d|°]|\b(?:pl|prov|mod|fig|frase|Ved)\b\.?", dial + " " + it)
                or re.search(r"(?i)\b(?:modo|avverb|metafor|vale|senso|figur|prover)", dial) or it.startswith("Dicesi")):
            continue
        if ITONLY & {w.lower() for w in dw} or iw[-1].lower() in DANGLING:
            continue  # Italian words in the dialect side (two entries run together), or an Italian side cut short
        ki, kd = known(iw, lex), known(dw, lex)
        if ki >= 0.8 and kd <= ki - 0.3:
            yield dial, it


def main():
    data = data_dir()
    d = data / "molisano/cremonese-agnone"
    raw = d / "raw"
    if "--download" in sys.argv:
        download(raw)
    lex = italian_lexicon(data, exclude=[d])
    rows = []
    for e in entries(column_lines(raw / f"{IA}_djvu.xml.gz")):
        head = HEAD.match(e).group(1).split(" -")[0]
        rows += [("mol", a, "it", b, "", 0, head) for a, b in pairs(e, lex)]
    write(d, rows)


if __name__ == "__main__":
    main()
