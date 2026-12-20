"""Sa lingua de Casteddu: chistionai e scriri (Sestu, Domus de Janas, for the Fondazione Sardinia), a bilingual
work on the Sardinian of Cagliari in two volumes: vol. 1 (2023) by Daniela Mereu (introduction to Sardinian and to
the Cagliaritan sounds) and Paolo Zedda (anthology of the poets and folk songs of Cagliari, with the pages of F.
Alziator, La città del sole, 1963, translated into Sardinian by Fabio Usala Friargiu), vol. 2 (2022) by Fabio Usala
Friargiu (a grammar of Cagliaritan with examples). Every page in Cagliaritan Campidanese is followed by the same page
in Italian, except the Alziator pages of vol. 1, which print the two versions in two columns of one page. From the
PDFs with native text.

    python fetch/lingua_casteddu.py <data> [--download]

--download fetches the PDFs and keeps in raw/ only the text blocks of each page with their position (pdftotext
-bbox-layout), gzipped. A Sardinian page is paired with the Italian page after it (the running head tells the
language); a page whose facing pages have no text is read as two columns. When the two pages have as many blocks with
as many lines each, the blocks are verse stanzas and are paired as they stand, lines joined by " / " (at most 6 lines a
pair); otherwise the blocks are paragraphs, aligned by paragraph and sentence (Gale-Church on lengths). The
bibliographies and indexes at the end are left out. Running heads, page numbers, footnotes, photo captions, audio
calls and pairs with phonetic transcription (IPA) are dropped, and so are prose pairs that share few letter trigrams
and pairs whose two sides share most words (Sardinian quoted on the Italian page). clean=0, group = casteddu<vol>-<page>.
"""
import gzip, html, json, os, re, subprocess, sys, tempfile, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write
from _align import align_text

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "sardo", "lingua-casteddu")
URL = "https://www.fondazionesardinia.eu/wp-content/uploads/2023/11/SaLinguadeCasteddu_Vol_%d.pdf"
LAST = {1: 218, 2: 406}  # then bibliography (in one language only) and index
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
BLOCK = re.compile(r'<block xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</block>', re.S)

def raw(vol):
    return os.path.join(D, "raw", "vol%d.jsonl.gz" % vol)


def download(vol):
    os.makedirs(os.path.join(D, "raw"), exist_ok=True)
    if os.path.exists(raw(vol)):
        return
    time.sleep(1)
    with tempfile.TemporaryDirectory() as tmp:
        pdf, out = os.path.join(tmp, "v.pdf"), os.path.join(tmp, "v.html")
        req = urllib.request.Request(URL % vol, headers={"User-Agent": UA})
        open(pdf, "wb").write(urllib.request.urlopen(req, timeout=300).read())
        subprocess.run(["pdftotext", "-bbox-layout", pdf, out], check=True)
        pages = re.findall(r"<page [^>]*>(.*?)</page>", open(out, encoding="utf-8").read(), re.S)
        with gzip.open(raw(vol), "wt", encoding="utf-8") as f:
            for n, pg in enumerate(pages, 1):
                for b in BLOCK.findall(pg):
                    lines = [" ".join(html.unescape(w) for w in re.findall(r"<word[^>]*>(.*?)</word>", l))
                             for l in re.findall(r"<line.*?</line>", b[4], re.S)]
                    f.write(json.dumps({"p": n, "box": [round(float(x)) for x in b[:4]], "lines": lines},
                                       ensure_ascii=False) + "\n")


HEAD_SC = ("Su Casteddaju", "Sa lingua de Casteddu", "Su sardu: un")
HEAD_IT = ("Il Cagliaritano", "Il sardo di Cagliari", "Il sardo: un", "La lingua di Cagliari")
IPA = re.compile(r"[ˈˌːɾʦʣʧʤɖʒʃɣβðɔɛŋɲʎ]")
JUNK = re.compile(r"^\(?FOTO|Ascurta sa boxi|Ascolta la voce|\.{6}|^\d+\s+(Da|De)\s|^Di cristianocani|tradúsiu in|^\d+$|^https?://|CC BY")


def pages(vol):
    out = {}
    for l in gzip.open(raw(vol), "rt", encoding="utf-8"):
        r = json.loads(l)
        out.setdefault(r["p"], []).append(r)
    return out


def lang(blocks):
    for b in blocks:
        if b["box"][1] < 60:
            t = " ".join(b["lines"])
            if t.startswith(HEAD_SC):
                return "sc"
            if t.startswith(HEAD_IT):
                return "it"
    return None


def body(blocks):
    """Blocks of the text area, without running heads, page numbers, footnotes and captions."""
    out = []
    for b in blocks:
        t = " ".join(b["lines"]).strip()
        if b["box"][1] < 60 or b["box"][1] > 590 or not t or JUNK.search(t):
            continue
        out.append(b)
    return out


def join(lines):
    """Lines of a paragraph into one string, mending the hyphenation of the layout."""
    s = ""
    for l in lines:
        l = l.strip()
        if s.endswith("-") and l[:1].islower() and not s.endswith(" -"):
            s = s[:-1] + l
        else:
            s = (s + " " + l).strip()
    return s


def tri(s):
    s = re.sub(r"[^a-zàèéìíòóùú]+", " ", s.lower())
    return {s[i:i + 3] for i in range(len(s) - 2) if " " not in s[i:i + 3]}


def similar(a, b, th=0.12):
    ta, tb = tri(a), tri(b)
    return bool(ta and tb) and len(ta & tb) / min(len(ta), len(tb)) >= th


def same_words(a, b):
    """Sardinian quoted on the Italian page (or Italian on the Sardinian one): most words shared."""
    wa, wb = set(re.findall(r"\w+", a.lower())), set(re.findall(r"\w+", b.lower()))
    return len(wa & wb) > 0.5 * min(len(wa), len(wb))


def stanzas(lines, size=6):
    for i in range(0, len(lines), size):
        yield " / ".join(x.strip() for x in lines[i:i + size])


def pair_blocks(sa, ia):
    """Verse when the blocks match one to one in line counts, else paragraphs aligned on lengths."""
    order = lambda bs: sorted(bs, key=lambda b: (round(b["box"][0] / 50), b["box"][1]))  # column by column
    sa, ia = order(sa), order(ia)
    if sa and len(sa) == len(ia) and all(len(a["lines"]) == len(b["lines"]) for a, b in zip(sa, ia)) and \
            sum(len(x) for b in sa for x in b["lines"]) / sum(len(b["lines"]) for b in sa) < 45:
        for a, b in zip(sa, ia):
            if len(a["lines"]) == 1:
                yield a["lines"][0], b["lines"][0], 0.05
            else:
                for x, y in zip(stanzas(a["lines"]), stanzas(b["lines"])):
                    yield x, y, 0.05
        return
    pa = [join(b["lines"]) for b in sorted(sa, key=lambda b: (b["box"][0] > 300, b["box"][1]))]
    pb = [join(b["lines"]) for b in sorted(ia, key=lambda b: (b["box"][0] > 300, b["box"][1]))]
    for x, y in align_text(pa, pb):
        yield x, y, 0.2


def rows():
    for vol in LAST:
        yield from rows_vol(vol)


def rows_vol(vol):
    P = pages(vol)
    done = set()
    for n in sorted(P):
        if n in done or n > LAST[vol]:
            continue
        bn = body(P[n])
        nxt = body(P.get(n + 1, []))
        if lang(P[n]) == "sc" and lang(P.get(n + 1, [])) == "it" and bn and nxt:
            sa, ia, done = bn, nxt, done | {n + 1}
        elif bn and not body(P.get(n - 1, [])) and not nxt:  # two columns on one page
            sa = [b for b in bn if b["box"][2] < 320]
            ia = [b for b in bn if b["box"][0] >= 300]
            if not sa or not ia:
                continue
        else:
            continue
        for a, b, th in pair_blocks(sa, ia):
            if IPA.search(a) or IPA.search(b) or not similar(a, b, th) or same_words(a, b):
                continue
            yield "srd", a, "it", b, "", 0, f"casteddu{vol}-{n}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        for v in LAST:
            download(v)
    else:
        write(D, rows())
