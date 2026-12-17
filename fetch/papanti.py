"""Novella I,9 of the Decameron (the king of Cyprus and the lady of Gascony) in the dialect versions of
G. Papanti, I parlari italiani in Certaldo (Livorno, 1875, public domain), paired with a modern Italian
version of the novella written for this set (data/comuni/papanti/italiano.txt, one segment per line,
parallel to Boccaccio's text in boccaccio.txt as Papanti printed it).

    python fetch/papanti.py <data> [--download]

The versions come from the OCR of the scan on the Internet Archive (iparlariitalian00unkngoog, hOCR, with
the size of every line): a version starts at a line in body type headed by the town in capitals and a dash
("BARI — Te digghe, ..."), the notes and the translator's name are in smaller type and are left out, and the
sections ("PROVINCIA DI TERRA DI BARI", "CORSICA") give the province; a town heading the OCR missed, left
inside the text of the previous version ("... corona. lÀDEBNO — Doca"), starts a version of its own. Where
wikisource.org has the version (67 transcriptions, mostly northern, "Novella IX della Giornata I del
Decamerone ..."; 58 match an OCR version), its transcription replaces the OCR text. Each town goes to a
code by its province, with the exceptions in TOWN; versions outside our varieties (Tuscan, Francoprovençal,
Albanian, Walser, Romansh, the old Salviati texts...) are left out.

Each version is split into clauses (at . ; : ! ?) and the clauses are aligned in order with the 8 segments of
Boccaccio's text, a group of clauses with one to three segments, on length and shared letter trigrams; each
group gives a pair with the modern Italian of its segments, unless their length ratio is outside 0.4-2.5.
The whole novella is also written as one pair per version in docs.tsv. The pairs go to training only, with
clean=0 also for the Wikisource versions (docs.tsv keeps the flag): build.py draws validation and test from
the clean pairs, and these would change the test sets of many varieties. --download fetches the hOCR (kept
gzipped) and the Wikisource pages into raw/, one request a second.
"""
import difflib, gzip, html, json, math, os, re, sys, time, unicodedata, urllib.parse, urllib.request
from collections import Counter, defaultdict

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "comuni", "papanti")
RAW = os.path.join(D, "raw")
IA = "iparlariitalian00unkngoog"
WS = "https://wikisource.org/w/"
PREFIX = "Novella IX della Giornata I del Decamerone"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}


def get(url, tries=5):
    for attempt in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise
            time.sleep(30 * (attempt + 1))
    sys.exit(f"{url}: too many errors, run again later")


def download():
    os.makedirs(os.path.join(RAW, "wiki"), exist_ok=True)
    hocr = os.path.join(RAW, IA + "_hocr.html.gz")
    if not os.path.exists(hocr):
        data = get(f"https://archive.org/download/{IA}/{IA}_hocr.html")
        with gzip.open(hocr, "wb") as f:
            f.write(data)
    titles, cont = [], {}
    while True:
        q = urllib.parse.urlencode(dict(action="query", list="allpages", apprefix=PREFIX, apnamespace=0,
                                        apfilterredir="nonredirects", aplimit=500, format="json", **cont))
        r = json.loads(get(WS + "api.php?" + q))
        titles += [p["title"] for p in r["query"]["allpages"]]
        time.sleep(1)
        if "continue" not in r:
            break
        cont = r["continue"]
    for t in titles:
        f = os.path.join(RAW, "wiki", re.sub(r"[^\w.-]+", "_", t) + ".wiki")
        if not os.path.exists(f):
            open(f, "wb").write(get(WS + "index.php?" + urllib.parse.urlencode(dict(action="raw", title=t))))
            time.sleep(1)


# ---------------------------------------------------------------- OCR: lines, versions, cleaning

U = "A-ZÀ-ÚÈÉÌÒÙ"
NAME = rf"\W{{0,3}}([{U}][{U}a-zà-ú0-9'’.,!\-^* ]{{1,50}}[{U}a-zà-ú0-9.'’!])"
DASH = r"(?:[—–~]{1,2}|•—|-{1,2}(?=\s)|\s-(?=[A-Za-z])|\s?-$)"
HEAD = re.compile(rf"^{NAME}\s*[\^*•'’\d]{{0,2}}\s*((?:[({{\[][^)}}\]]{{0,90}}[)}}\]]\s*)*)\S{{0,4}}?\s*{DASH}\s*(.*)$")
OPEN = re.compile(rf"^{NAME}\s*([({{\[][^)}}\]]*)$")       # a subtitle that goes on in the next line
PROV = re.compile(r"P[RKE]O[VY][IL]?[NX]?[CU]I[AE]|PEOVINCIA|PKOVmCIA")


def lines():
    """(page, x_size, text) of every line of the hOCR."""
    s = gzip.open(os.path.join(RAW, IA + "_hocr.html.gz"), "rt", encoding="utf-8").read()
    for pm in re.finditer(r"<div class=.ocr_page.[^>]*ppageno (\d+)[^>]*>(.*?)(?=<div class=.ocr_page|\Z)", s, re.S):
        for lm in re.finditer(r"<span class=.ocr_line.[^>]*title=\"bbox \d+ (\d+) \d+ \d+; x_size ([\d.]+)[^\"]*\"[^>]*>"
                              r"(.*?)</span>\s*(?=<span class=.ocr_line|</p>)", pm[2], re.S):
            words = re.findall(r"<span class=.ocrx_word.[^>]*>(.*?)</span>", lm[3], re.S)
            yield int(pm[1]), int(lm[1]), float(lm[2]), html.unescape(" ".join(w.strip() for w in words)).strip()


def good_name(n):
    up, lo = sum(c.isupper() for c in n), sum(c.islower() for c in n)
    return (re.search(r"[A-ZÀ-Úa-z]{3,}", n) and up >= 3 and lo <= 0.3 * (up + lo)
            and not re.match(r"NOTE|ELENCO|FINE|INDICE|SAGGI|PARTE|GIUNTE", n))


def versions():
    """The versions in the OCR: page, section, name, subtitle, lines of the text in body type."""
    pages = defaultdict(list)
    for pg, y, size, t in lines():
        pages[pg].append((y, size, t))
    out, section, pending = [], "", False
    for pg in sorted(pages):
        ls = pages[pg]
        sizes = Counter(round(s) for _, s, t in ls if len(t) > 30)
        if not sizes:
            continue
        common = [k for k, n in sizes.items() if n >= 3]
        body = max(common) if common else sizes.most_common(1)[0][0]   # the notes are smaller
        for i, (y, size, t) in enumerate(ls):
            if not t or re.match(r"Digitized|Google$", t) or (i <= 1 and y < 700 and (re.search(r"\d", t) or "SAGGI" in t)):
                continue                                               # scanner's mark, running head
            if "—" not in t and (PROV.match(t) or (size > 1.12 * body and sum(c.isupper() for c in t) >= 4
                                                   and sum(c.islower() for c in t) <= 2)):
                section = t
                continue
            small = size < 0.85 * body
            m = None if small else HEAD.match(t)
            if m and good_name(m[1]):
                out.append(dict(page=pg, section=section, name=m[1].strip(), sub=m[2].strip(), body=[m[3]]))
                pending = False
                continue
            m = None if small else OPEN.match(t)
            if m and good_name(m[1]):
                out.append(dict(page=pg, section=section, name=m[1].strip(), sub=m[2].strip(), body=[]))
                pending = True
                continue
            if not out or small:
                continue
            if pending:
                k = re.search(DASH, t)
                if not k:
                    out[-1]["sub"] += " " + t
                    continue
                out[-1]["sub"] += " " + t[:k.start()]
                t, pending = t[k.end():].strip(), False
            out[-1]["body"].append(t)
    return out


ALT = re.compile(r"[({\[][^)}\]]{0,80}?(?:o[vwt][vwet]+[eo]r|avvero|oppure|o anche|per |cioè|vale|plur)[^)}\]]*[)}\]]", re.I)


# a town heading the OCR did not see as one, inside the text of the previous version: "... corona. lÀDEBNO — Doca"
INHEAD = re.compile(r"(?<=[.;:!?] )(?:[a-zA-Z]\s?)?\W{0,3}([A-ZÀ-Ü][A-ZÀ-Ü' ]{2,40}?)\s?—\s")


def split_heads(vs):
    """Split each version at the town headings inside its text: the second part is a version of its own."""
    out = []
    for v in vs:
        parts = INHEAD.split(v["text"])
        if len(parts) == 1 or not all(re.search(r"[A-ZÀ-Ü]{3}", n) for n in parts[1::2]):
            out.append(v)
            continue
        out.append(dict(v, text=parts[0].strip()))
        for name, text in zip(parts[1::2], parts[2::2]):
            out.append(dict(v, name=name.strip(), sub="", text=text.strip()))
    return out


def clean_ocr(body):
    s = ""
    for l in body:
        l = re.sub(r"^[«»<>^*\"'t]{1,2}\s+(?=\S)", "", l.strip()) if not re.match(r"^[«»<>^*\"']\w", l) else l[1:]
        if s.endswith("-") and l[:1].islower():
            s = s[:-1] + l
        else:
            s += " " + l
    s = ALT.sub("", s)                                  # the translator's alternatives: (ovvero, ...)
    s = re.sub(r"[({\[][^)}\]\s]{1,3}[)}\]]", "", s)    # note calls: (a), (6)
    s = re.sub(r"\b1(?=['’*])|(?<=['’])1\b", "l", s)    # l' read as 1'
    s = re.sub(r"[«»<>^*•■|~\d]+", " ", s)
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    return " ".join(s.split()).strip(" -—")


# ---------------------------------------------------------------- Wikisource

def wikisource():
    """title: text of each transcription on wikisource.org."""
    out = {}
    d = os.path.join(RAW, "wiki")
    for f in sorted(os.listdir(d)):
        s = open(os.path.join(d, f), encoding="utf-8").read()
        if "{{header" not in s or s.count("[[" + PREFIX) > 5:
            continue                                  # an index page
        s = re.sub(r"\{\{header.*?\n\}\}", "", s, flags=re.S)
        s = re.sub(r"^=+[^=\n]*=+\s*$", "", s, flags=re.M)              # section titles
        s = re.sub(r"<ref[^>]*>.*?</ref>|<ref[^>]*/>|\[\[(?:File|Category|Categoria)[^\]]*\]\]|\[http[^\]]*\]", "", s, flags=re.S)
        s = re.sub(r"\[\[[^|\]]*\|([^\]]*)\]\]|\[\[([^\]]*)\]\]", lambda m: m[1] or m[2], s)
        s = re.sub(r"\{\{[^{}]*\}\}|<[^>]+>|'{2,}|__\w+__", " ", s)
        s = re.sub(r"\s+([,.;:!?])", r"\1", " ".join(s.split()))
        if len(s.split()) > 100:
            out[f[:-5]] = s
    return out


# ---------------------------------------------------------------- towns -> codes

SECTION = [  # (pattern on the section heading, code); the first that matches
    (r"ABRUZZO", "abr"), (r"MOLISE", "mol"), (r"NAPOLI|LAVORO|PRINCIPATO|PWNCIPATO|BENEVENTO", "nap"),
    (r"BASILICATA", "luc"), (r"CALABRIA", "cal"), (r"CAPITANATA|BARI", "apu"), (r"OTRANTO", "sal"),
    (r"SICIL|PALERMO|PALK|MESSINA|CATANIA|CALTANI|GIRGENTI|R\(\^ENT|TRAPANI|SIRACUSA", "scn"),
    (r"CAGLIARI|SASSARI", "srd"), (r"CORSICA|SA&GI MODERNI|^SAGGI MODERNI$", "cos"),
    (r"ROMA|EOMA|UMBRIA|ANCONA|MACERATA|ASCOLI", "cit"),
    (r"BOLOGNA|FERRARA|FORL|EAVENNA|RAVENNA|MODENA|REGGIO D|PARMA|PIACENZA|SAN MARINO", "eml"),
    (r"BERGAMO|BRESCIA", "lmo_east"), (r"MILANO|COMO|PAVIA|SONDRIO|CREMONA|MANTOVA|SVIZZE", "lmo"),
    (r"TORINO|CUNEO|ALESSANDRIA|NOVARA", "pms"), (r"GENOVA|PORTO MAURIZIO|MONACO", "lij"),
    (r"VENEZIA|PADOVA|ROVIGO|EOViaO|TREVISO|TKEVISO|VERONA|VICENZA|BELLUNO|ISTRIA|DALMAZIA|LITO[RK]ALE", "vec"),
    (r"UDINE|GORIZIA", "fur"),
]
TOWN = [  # (pattern on the town as the OCR reads it, code or None); checked before SECTION
    # outside our varieties: Albanian, Greek of Bova, Croatian, Slovene, Francoprovençal, Walser, Catalan
    (r"FRASCINETO|SANTA CATERINA|SPEZZANO|BARILE|CONTESSA|PALAZZO ADR|PIANA DE|^GRECI|URURI|AC ?QUA ?VI ?VA", None),
    (r"^BOVA|BODDA|CELLE DI|AOSTA|URAVE|OBE880|ALGHERO|MALTA|BOSCO|ECCH|STBRNATIA\.|GALIMERA\.", None),
    # Gallo-Italic of Sicily and Basilicata, Sassarese and Gallurese, Istriot, transitional versions
    (r"SAN FRATELLO|NOVARA DI SIC|NICOSI|AIDONE|PIAZZA ARM|^TITO|SASSARI|TEMPIO|RO ?VIGNO|DIGNANO|PEBOI|MUGGIA", None),
    (r"TARALLO|VARALLO|CONTADINESCO|MENTONE", None),
    (r"ALT ?AM", "alt"), (r"TARANTO|MARTINA", "apu"), (r"C ?ALIME|STERNAT|MARTANO|ZOLLINO|CORIGLIANO", "grk"),
    (r"HELEZET", "oci_alp"), (r"SELVA DI P|AHL", "cim"),
    (r"NOTI LIG|NOVI LIG|GAVI|OBME|ORMEA|TENDA", "lij"), (r"VOGHERA|BOBBIO", "eml"), (r"CREMA", "lmo_east"),
    (r"NOVARA|CASTELLETTO|DOMODOSSOLA|CEFPOMO|CEPPOMO|MAGGIORA", "lmo"),
    (r"MA[RB]+[AÀ]DI|PALAZZ?UOLO|FI[RB]ENZUOLA|XODIGL|MODIGL|BOCCA SAN C|ROCCA SAN C|SANT' AGATA", "eml"),
    (r"PONTREMOLI", "eml"), (r"CADORE|AURONZO|P[AÀ]DOLA|V[OÓ]DO|ZOLDO|IGOBDO|AGORDO|^l?[O0I1]{1,2}[BR]DO$|LIVINAL", "lld_misc"),
    (r"CLE8|CLES|CORREDO|FONDO|TU[EÈ]NO", "lld_misc"), (r"MO[EÈ]NA|FASSA", "lld_fassan"),
    (r"POLESINE|SACILE|^CILE$", "vec"),               # Badia Polesine is not Badia; Sacile writes Venetian
    (r"UDALBIGO|ULDARICO|ULRICO", "lld_gherd"), (r"MAR[EÉ]O|HAB[EÉ]O|LA VALLE|BADIA 1|^BADIA$|CO[BR]YARA|CORVARA", "lld"),
    (r"PORDENONE|TRIESTE", "vec"),
]


def code(section, name, sub):
    if re.search(r"ANTICHI|TRADUZIONE|TEDESCO|ARABO|RUMANO|NEO-LATINI|SAVOJ|NIZZA", section):
        return None                                   # old texts, other languages
    if re.search(r"FIRENZE|AREZZO|SIENA|PISA|LIVORNO|LUCCA|LUCC|GROSSETO|MASSA|PESARO|TIROLO", section):
        default = None                                # Tuscan; Pesaro and Urbino; Trentino
    else:
        default = next((c for p, c in SECTION if re.search(p, section)), None)
    for p, c in TOWN:
        if re.search(p, name) or re.search(p, sub.upper()):
            return c
    return default


# ---------------------------------------------------------------- alignment

CLAUSE = re.compile(r"(?<=[.!?;:])\s+")
SENT = re.compile(r"(?<=[.!?])[»\"']?\s+(?=[«\"]?[A-ZÀ-Ú])")
BEADS = [(k, l) for k in range(1, 9) for l in (1, 2, 3)]
SIM = 20


def grams(s):
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if c.isalpha() or c == " ")
    s = re.sub(r"(.)\1", r"\1", s)
    return {s[i:i + 3] for i in range(len(s) - 2) if " " not in s[i:i + 3]}


def dice(a, b):
    A, B = grams(a), grams(b)
    return 2 * len(A & B) / (len(A) + len(B)) if A and B else 0.0


def align(clauses, segs):
    """Monotone grouping: each group of 1-8 clauses goes with 1-3 consecutive segments; the cost is the
    Gale-Church length cost minus SIM times the trigram similarity, a group of several segments paying more."""
    la, lb = [len(x) for x in clauses], [len(x) for x in segs]
    c = sum(la) / sum(lb)
    n, m, inf = len(clauses), len(segs), float("inf")
    D = [[inf] * (m + 1) for _ in range(n + 1)]
    B = [[None] * (m + 1) for _ in range(n + 1)]
    D[0][0] = 0.0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            for k, l in BEADS:
                if i >= k and j >= l and D[i - k][j - l] < inf:
                    x, y = sum(la[i - k:i]), c * sum(lb[j - l:j])
                    z = abs(x - y) / math.sqrt(max((x + y) / 2, 1) * 6.8)
                    v = D[i - k][j - l] + z * z / 2 + 2.0 * (l - 1) + 0.3 * (k - 1)
                    v -= SIM * dice(" ".join(clauses[i - k:i]), " ".join(segs[j - l:j]))
                    if v < D[i][j]:
                        D[i][j], B[i][j] = v, (k, l)
    if D[n][m] == inf:
        return None
    out, i, j = [], n, m
    while i or j:
        k, l = B[i][j]
        out.append((i - k, i, j - l, j))
        i, j = i - k, j - l
    return out[::-1]


def slug(s):
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def main():
    if "--download" in sys.argv:
        download()
    boc = [l.strip() for l in open(os.path.join(D, "boccaccio.txt"), encoding="utf-8") if l.strip()]
    ita = [l.strip() for l in open(os.path.join(D, "italiano.txt"), encoding="utf-8") if l.strip()]
    assert len(boc) == len(ita) == 8
    vs = versions()
    for v in vs:
        v["text"] = clean_ocr(v["body"])
    vs = split_heads(vs)
    for v in vs:
        v["clean"], v["code"] = 0, code(v["section"], v["name"], v["sub"])
    # a Wikisource transcription replaces the OCR version it matches best (letter trigrams)
    ws, matched = wikisource(), {}
    G = [grams(v["text"]) for v in vs]
    for title, text in ws.items():
        g = grams(text)
        score, i = max((2 * len(g & h) / (len(g) + len(h)) if h else 0, i) for i, h in enumerate(G))
        if score >= 0.55 and (i not in matched or matched[i][0] < score):
            matched[i] = (score, title)
    for i, (score, title) in matched.items():
        vs[i]["ocr"], vs[i]["text"], vs[i]["clean"], vs[i]["ws"] = vs[i]["text"], ws[title], 1, title
    print(len(vs), "versions in the OCR,", len(ws), "on Wikisource,", len(matched), "matched", file=sys.stderr)

    rows, docs, kept, skipped = [], [], Counter(), Counter()
    seen = Counter()
    for v in vs:
        n = len(v["text"].split())
        reason = None if v["code"] else "no code"
        if not reason and not 120 <= n <= 650:
            reason = "length"                         # two versions run together, or notes in body type
        if reason:
            skipped[reason] += 1
            continue
        g = f"{v['page']:03d}-{slug(v['name'] + ' ' + v['sub'])[:40]}"
        seen[g] += 1
        clauses = [x for x in CLAUSE.split(v["text"]) if x.strip()]
        beads = align(clauses, boc) if len(clauses) >= 2 else None
        if not beads:
            skipped["alignment"] += 1
            continue
        kept[v["code"], v["clean"]] += 1
        docs.append((v["code"], v["text"], "it", " ".join(ita), "", v["clean"], g))
        for a, b, i, j in beads:
            x, y = " ".join(clauses[a:b]), " ".join(ita[i:j])
            if 0.4 <= len(x) / len(y) <= 2.5:            # a group much longer or shorter is misaligned
                rows.append((v["code"], x, "it", y, "", 0, g))
    for name, rr in (("pairs.tsv", rows), ("docs.tsv", docs)):
        with open(os.path.join(D, name), "w", encoding="utf-8") as f:
            f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
            for r in rr:
                f.write("\t".join(str(x).replace("\t", " ") for x in r) + "\n")
    for (c, cl), n in sorted(kept.items()):
        print(c, "clean" if cl else "ocr", n, file=sys.stderr)
    print("skipped:", dict(skipped), file=sys.stderr)
    print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"), ";", len(docs), "versions -> docs.tsv")
    if "--list" in sys.argv:                          # the towns and their codes, for checking
        for v in vs:
            print(v["page"], v["code"], v["clean"], "|", v["section"], "|", v["name"], v["sub"], "|", len(v["text"].split()))


if __name__ == "__main__":
    main()
