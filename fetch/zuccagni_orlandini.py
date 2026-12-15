"""The dialogue between a master and his servant in the dialect versions of A. Zuccagni-Orlandini,
Raccolta di dialetti italiani con illustrazioni etnologiche (Firenze, Tofani, 1864), each aligned turn by
turn with the Italian dialogue printed beside it.

    python fetch/zuccagni_orlandini.py <data> [--download]

Zuccagni-Orlandini wrote one Italian dialogue (36 turns: the master asks the servant back from town about
his errands, then orders the dinner) and had it translated in each town; the book prints it in 31
sections, the Italian in the first column and one to three translations in the next columns (two columns
a page, so a section with two or three translations cycles over four columns of a spread, and a fourth
column left free holds notes). The converter reads the word coordinates of the OCR of the Toronto scan on
the Internet Archive (djvu.xml), splits each page at the gutter, drops page numbers, headings and the
footnotes (lines in a smaller type), joins hyphenated words, cuts each column stream into turns at the
indented lines and aligns the turns of each version with those of the Italian of its section (by a dynamic
programme on lengths and shared letter trigrams, keeping only the one-to-one links).
Romansh, Trentino, Niçard, Maltese and Sassarese are left out (no code of ours, or none certain).
--download fetches the djvu.xml into raw/ (gzipped).
"""
import gzip, math, re, sys, time, pathlib, urllib.request
import xml.etree.ElementTree as ET
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "raccoltadidialet00zuccuoft"
# first page (0-based leaf of the OCR) of each section: its versions in the order printed, (name, code)
SECTIONS = {
    19: [("torinese", "pms")],
    31: [("aosta", "frp"), ("casale", "pms"), ("novarese", "pms")],
    51: [("milanese", "lmo"), ("mantovano", "eml"), ("sondrio", "lmo")],
    69: [("ticinese", "lmo"), ("lugano", "lmo")],
    93: [("romancio", None)],
    107: [("trento", None)],
    122: [("venezia", "vec")],
    131: [("telve", "vec"), ("belluno", "vec"), ("verona", "vec")],
    151: [("piacenza", "eml"), ("parma", "eml"), ("borgotaro", "eml")],
    171: [("modena", "eml"), ("reggio", "eml"), ("fiumalbo", "eml")],
    189: [("bologna", "eml")],
    204: [("nizza", None)],
    218: [("monaco", "lij")],
    226: [("genova", "lij")],
    235: [("sarzana", "lij")],
    244: [("lucca", "cit")],
    257: [("cortona", "cit")],
    275: [("firenze", "cit"), ("pisa", "cit"), ("siena", "cit")],
    302: [("roma", "cit")],
    313: [("pesaro", "eml")],
    322: [("san marino", "eml")],
    346: [("napoli", "nap")],
    357: [("abruzzo", "abr")],
    376: [("calabria", "cal")],
    386: [("foggia", "apu")],
    403: [("palermo", "scn")],
    414: [("malta", None)],
    428: [("usini", "srd")],
    435: [("sassari", None)],
    449: [("corte", "cos")],
    456: [("ajaccio", "cos")],
    464: [("bastia", "cos")],
    472: [("capoliveri", "cit")],
}
HEAD = re.compile(r"DIALOG|DIAL[EK]|TRA[DI]|TRA\.? U|^E[DI1L]\.? .{0,4}S[UTE]|S[ER]R[VY]|SUO|PADR|ONE\W*$|^[A-Z\W ]+$")


def load(path):
    """Per page, the lines as lists of words (x0, x1, y0, y1, text)."""
    pages = []
    for obj in ET.parse(gzip.open(path)).getroot().iter("OBJECT"):
        lines = []
        for ln in obj.iter("LINE"):
            ws = []
            for w in ln.iter("WORD"):
                x0, y1, x1, y0 = map(int, w.get("coords").split(","))
                if (w.text or "").strip():
                    ws.append((x0, x1, y0, y1, w.text.strip()))
            if ws:
                lines.append(ws)
        pages.append(lines)
    return pages


def columns(lines):
    """[left, right], each a list of (x0, y0, height, text) lines, footnotes and page numbers dropped."""
    body = [w for l in lines for w in l if len(w[4]) > 2]
    if not body:
        return [[], []]
    s = (min(w[0] for w in body) + max(w[1] for w in body)) / 2
    cols = [[], []]
    for l in lines:
        for c in (0, 1):
            ws = [w for w in l if ((w[0] + w[1]) / 2 >= s) == bool(c)]
            if ws:
                tall = [w[3] - w[2] for w in ws if re.search(r"[A-ZÀ-Ýbdfhklt]", w[4])]
                cols[c].append((min(w[0] for w in ws), min(w[2] for w in ws), max(tall) if tall else 0,
                                " ".join(w[4] for w in ws)))
    out = []
    for col in cols:
        hs = sorted(h for _, _, h, t in col if len(t) > 15 and h)
        low = hs[len(hs) // 4] if hs else 0  # lines with ascenders but no descenders
        keep = [(x, y, h, t) for i, (x, y, h, t) in enumerate(col)
                if not (i < 2 and len(t) <= 6 and re.search(r"\d", t) and not re.search(r"[a-z]{3}", t))]
        # footnotes: the lines at the foot of the column in a smaller type (a line without tall letters
        # cannot be measured and goes with the lines below it)
        cut = len(keep)
        for i in range(len(keep) - 1, -1, -1):
            h = keep[i][2]
            if h and h >= 0.78 * low:
                break
            if h:
                cut = i
        out.append(keep[:cut])
    return out


def turns(cols):
    """The turns of one stream of column fragments: a turn starts at an indented line."""
    out, cur = [], None
    for k, col in enumerate(cols):
        if not col:
            continue
        xs = sorted(x for x, _, _, t in col if len(t) > 12)
        margin = xs[len(xs) // 10] if xs else min(x for x, *_ in col)
        for x, y, h, t in col:
            ind = x - margin
            if cur is None and HEAD.search(t) and not re.match(r"\S+\.\s+\w", t):
                continue  # headings before the first turn
            if 22 <= ind <= 260 and re.match(r"\W{0,2}[A-ZÀ-Ý]", t) and (cur is None or len(t) > 3):
                cur = [t]
                out.append(cur)
            elif cur is not None:
                cur.append(t)
            elif re.match(r"\W{0,2}[A-ZÀ-Ý]\S{1,14}[\.,]", t):
                cur = [t]
                out.append(cur)
    res = []
    for t in out:
        s = ""
        for line in t:
            s = s[:-1] + line if s.endswith("-") else (s + " " + line if s else line)
        res.append(clean(s))
    return [r for r in res if r]


def clean(s):
    s = re.sub(r"^Sette ?pan(?:elle)?\.?'?\s*", "", s)  # Settepanelle, the servant of the Roman version
    s = re.sub(r"^\W*[A-ZÀ-Ýa-z][\wÀ-ÿ'^\.]{0,14}?(?:\.\s*|\s+(?=[A-ZÀ-Ý]))(?:[A-ZÀ-Ý][A-Za-zà-ÿ]{1,5}\.\s*)?", "", s, count=1)
    s = re.sub(r"^(?:[^\w\s]+\w?|[A-Z]{1,3}\.)\s+(?=\w)", "", s)  # what is left of a misread speaker label
    s = re.sub(r"\([^()]{0,40}\)", "", s)  # the editor's glosses and footnote calls
    s = re.sub(r"[*^■»«•\\|{}]", "", s)
    s = re.sub(r"\s+([,;:.!?])", r"\1", s)
    return " ".join(s.split())


def grams(s):
    s = " " + re.sub(r"[^a-zà-ÿ ]", "", s.lower()) + " "
    return {s[i:i + 3] for i in range(len(s) - 2)}


def sim(a, b):
    ga, gb = grams(a), grams(b)
    return 2 * len(ga & gb) / (len(ga) + len(gb) or 1)


def align(a, b):
    """1-1 links of two lists of turns: a DP over 1-1, 1-2, 2-1 and skips, scored on the length ratio and on the
    letter trigrams the two sides share (the versions are Romance and keep many Italian words); only the 1-1
    links are kept, which drops the turns split or merged by the OCR and the notes printed among the turns."""
    INF = float("inf")
    n, m = len(a), len(b)
    D = [[INF] * (m + 1) for _ in range(n + 1)]
    B = [[None] * (m + 1) for _ in range(n + 1)]
    D[0][0] = 0
    for i in range(n + 1):
        for j in range(m + 1):
            if D[i][j] == INF:
                continue
            for di, dj in ((1, 1), (1, 2), (2, 1), (1, 0), (0, 1)):
                if i + di > n or j + dj > m:
                    continue
                if di and dj:
                    x, y = " ".join(a[i:i + di]), " ".join(b[j:j + dj])
                    c = 2 * abs(math.log((len(x) + 10) / (len(y) + 10))) + 3 * (1 - sim(x, y)) + (0 if di == dj == 1 else 2)
                else:
                    c = 3.5
                if D[i][j] + c < D[i + di][j + dj]:
                    D[i + di][j + dj] = D[i][j] + c
                    B[i + di][j + dj] = (di, dj)
    i, j, links = n, m, []
    while i or j:
        di, dj = B[i][j]
        i, j = i - di, j - dj
        if di == dj == 1:
            links.append((a[i], b[j]))
    return links[::-1]


def sections(pages):
    """{first page: [stream turns...]} with stream 0 the Italian."""
    out = {}
    starts = sorted(SECTIONS)
    for k, st in enumerate(starts):
        n = len(SECTIONS[st])
        cycle = 2 if n == 1 else 4
        streams = [[] for _ in range(cycle)]
        end = starts[k + 1] if k + 1 < len(starts) else len(pages)
        c = 0
        for p in range(st, end):
            cols = columns(pages[p])
            for col in cols:
                streams[c % cycle].append(col)
                c += 1
            done = any(re.search(r"far[òoó0] tutto", t) for _, _, _, t in streams[0][-1] if True)
            if done and c % cycle == 0:
                break
        out[st] = [turns(s) for s in streams[:n + 1]]
    return out


def main():
    d = data_dir()
    out = d / "comuni/zuccagni-orlandini"
    raw = out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    fn = raw / f"{IA}_djvu.xml.gz"
    if "--download" in sys.argv and not fn.exists():
        req = urllib.request.Request(f"https://archive.org/download/{IA}/{IA}_djvu.xml", headers=UA)
        fn.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=600).read()))
    rows = []
    for st, streams in sections(load(fn)).items():
        it = streams[0]
        for (name, code), ts in zip(SECTIONS[st], streams[1:]):
            links = align(ts, it)
            if len(links) < 0.45 * len(it):
                links = []  # an OCR too broken to trust the alignment (Verona)
            # a link is kept only if the Italian turn is among the 3 turns of the section closest to the version
            links = [(a, b) for a, b in links if sorted(it, key=lambda x: -sim(a, x)).index(b) < 3]
            # a version almost equal to the Italian (the town master of Cortona speaks Italian) teaches nothing
            links = [(a, b) for a, b in links if sim(a, b) < 0.8]
            print(f"{st:3d} {name:12s} {code}: it {len(it)} turns, {name} {len(ts)}, links {len(links)}", file=sys.stderr)
            if code:
                rows += [(code, a, "it", b, "", 0, name) for a, b in links]
    write(out, rows)


if __name__ == "__main__":
    main()
