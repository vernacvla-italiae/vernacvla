"""Calabrian sentences of the AsiCa project (Atlante sintattico della Calabria, LMU München), each with its
Italian, from the two works of Verena Schwägerl that the project publishes in PDF on its site: the Magister
thesis "Funktionalität von Tempora und Modi im kalabresischen Verb" (München 2007) and "Die Realisierung der
Bedingungssätze in Dialekten Kalabriens" (2007).

    python fetch/asica_calabria.py <data> [--download]

The informants (Calabrians of 12 villages and their children who emigrated to Germany) are named by a code:
place, generation, sex, residence ("Car1mD", Cariati, 1st generation, male, Deutschland). Three kinds of
examples are taken:
  (i) excerpts of the free interviews, a code and the sentence number "(215)" on the left, the dialect in the
      middle and Schwägerl's Italian translation on the right, over one or more lines;
  (ii) answers to the questionnaire of 54 Italian sentences that the informants translated into dialect
      ("Car2mD: domani vaju a da posta ..."), under a header naming the question ("F50: Domani vado alla
      posta per spedire la lettera"); the Italian is the question as the project's questionnaire gives it;
  (iii) the tables of the conditional clauses (F12, F19, F32), where each answer is split into protasis (P)
      and apodosis (A) columns, joined here with a comma.
The transcription is the project's semi-phonetic one (ʃ, ʈ, ɖɖ, ə, th for aspirated t), with the informants'
hesitations ("eh", "/", "?") as recorded: answers with self-corrections ("/") or a "?" are left out.
clean=0, group = work:place:question or work:place:corpus.
"""
import gzip, html, os, re, subprocess, sys, tempfile, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "calabrese", "asica-calabria")
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
SITE = "https://www.asica.gwi.uni-muenchen.de/"
WORKS = {"tempora": "downloads/VerenaSchwägerl_tempora_und_modi.pdf",
         "periodi": "downloads/VerenaSchwägerlperiodiipoteticiASICA.pdf"}
PLACES = {"Car": "Cariati", "Luz": "Luzzi", "Bel": "Belvedere di Spinello", "Spi": "San Pietro a Maida",
          "Acc": "Acconia", "Ama": "Amaroni", "Mil": "Mileto", "Ros": "Rosarno", "Biv": "Bivongi",
          "Pol": "Polistena", "Opp": "Oppido Mamertina", "Bag": "Bagnara"}
CODE = r"(?:%s)[12][mwMW][DI]" % "|".join(PLACES)
# tables of the conditional clauses whose header does not name the question
PERIODI_TABLES = {1: 12, 2: 12, 3: 32, 4: 19, 5: 12, 6: 32, 9: 19}
LABEL = re.compile(r"(?:\b(?:P|A)\s?:|Protasi|Apodosi|[Pp]resente|[Ii]nfinito|[Ii]mperfetto|[Cc]ongiuntivo|"
                   r"[Cc]ondizionale|[Pp]erfett|[Mm]ischform|[Pp]assato|[Rr]emoto|[Pp]rossimo|[Ii]ndicativo|"
                   r"[Ff]uturo|Cong\.|Cond\.|[Gg]erundio|[Pp]erifrasi|&)")
GERMAN = re.compile(r"\b(?:der|die|das|und|ist|sich|werden|nicht|dass|den|dem|eine?|auch|wie|von|zu|im|mit)\b")


def get(url):
    time.sleep(10)   # robots.txt: Crawl-delay 10
    req = urllib.request.Request(urllib.parse.quote(url, safe=":/?&="), headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=120).read()


def download():
    os.makedirs(os.path.join(D, "raw"), exist_ok=True)
    page = get(SITE + "index.php?questionario=1").decode("utf-8", "replace")
    text = html.unescape(re.sub(r"<[^>]+>", "\n", page))
    with gzip.open(os.path.join(D, "raw", "questionario.txt.gz"), "wt", encoding="utf-8") as f:
        for m in re.finditer(r"F(\d+)::\s*(.*?)\s*->", text, re.S):
            f.write(f"{m.group(1)}\t{' '.join(m.group(2).split())}\n")
    for name, path in WORKS.items():
        with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp:
            tmp.write(get(SITE + path))
            tmp.flush()
            txt = subprocess.run(["pdftotext", "-layout", tmp.name, "-"], capture_output=True,
                                 text=True, check=True).stdout
        with gzip.open(os.path.join(D, "raw", name + ".txt.gz"), "wt", encoding="utf-8") as f:
            f.write(txt)


def segments(line):
    """(start column, text) of the pieces of a layout line separated by 3 or more spaces."""
    return [(m.start(), m.group()) for m in re.finditer(r"\S+(?:\s{1,2}\S+)*", line)]


def is_prose(line):
    s = line.strip()
    return (len(s.split()) >= 8 and len(segments(line)) <= 2 and len(line) - len(line.lstrip()) < 6
            and (GERMAN.search(s) or s.endswith(".")))


def clean_dialect(s):
    s = re.sub(r"\s*\[h\]\s*", "", s)                       # transcriber's marks
    s = re.sub(r"\[(?:…|\.\.\.)\]", " ", s)                  # cuts
    s = re.sub(r"\[(\w+)\]", r"\1", s)                        # letters restored by the transcriber
    s = re.sub(r"(?<=\s)\.(?=\s)", " ", s)                     # pauses
    s = re.sub(r"(?<=[a-zə'])\d{1,3}$", "", s.strip())      # footnote calls
    return re.sub(r"\s+", " ", s).strip(" .")


def bad(s):
    return not s or "/" in s or "?" in s or "(" in s or len(re.findall(r"\w+", s)) < 2 \
        or LABEL.search(s) or re.search(r"[A-Z][a-z]{2}[12][mw]|\w:|\bE:", s)


def corpus(work, lines):
    """(i): blocks whose prefix column holds the code and the sentence number."""
    i = 0
    while i < len(lines):
        m = re.match(r"(%s)\b\s*(\(\d[^)]*\))?" % CODE, lines[i])
        if not m:
            i += 1
            continue
        code, block, has_num, j = m.group(1), [], bool(m.group(2)), i
        while j < len(lines):
            line = lines[j] if j == i else lines[j]
            if j > i and (re.match(CODE, line) or is_prose(line) or re.match(r"\s*Abbildung", line)):
                break
            if j > i and not line.strip():
                nxt = next((l for l in lines[j + 1:j + 3] if l.strip()), "")
                if not re.match(r"\s*\(\d", nxt):
                    break
                j += 1
                continue
            pm = re.match(r"\s*(?:%s\b)?\s*(\(\d[^)]*\))?" % CODE, line)
            if pm.group(1):
                has_num = True
            body = " " * pm.end() + line[pm.end():]
            block.append(segments(body))
            j += 1
        i = max(j, i + 1)
        if not has_num or not block or len(block[0]) < 2:
            continue
        ital_col = block[0][-1][0]
        dia, ita = [], []
        for segs in block:
            for col, text in segs:
                (ita if col >= ital_col - 6 else dia).append(text)
        d, t = clean_dialect(" ".join(dia)), re.split(r"\s?/\s?", " ".join(ita).strip())[0].strip()
        if bad(d) or not t or LABEL.search(t):
            continue
        yield "cal", d, "it", t, "", 0, f"{work}:{PLACES[code[:3]]}:corpus"


def questionnaire(work, lines, quest):
    """(ii): "Code: answer" items under a header with one or two "Fnn:" questions."""
    header, foot, items = None, False, []   # header: [(col, F)]; items: [code, col, F, [texts], last line]
    for n, line in enumerate(lines):
        s = line.strip()
        if re.fullmatch(r"\d{1,3}", s) and len(line) - len(line.lstrip()) < 6:
            foot = True     # a footnote begins
            continue
        if re.fullmatch(r"\d{1,3}", s):
            foot = False    # page number
            continue
        if foot and not re.search(r"(%s):" % CODE, line):
            continue
        foot = False
        fs = [(m.start(), int(m.group(1))) for m in re.finditer(r"\bF\s?(\d{1,2}):", line)]
        if fs and not re.search(r"(%s):" % CODE, line):
            header = fs
            continue
        if header is None:
            continue
        if is_prose(line) or re.match(r"\s*(?:Abbildung|Tabelle)", line):
            header = None
            continue
        for col, text in segments(line):
            m = re.match(r"(%s)\s*:\s*(.*)" % CODE, text)
            if m:
                f = min(header, key=lambda h: abs(h[0] - col))[1]
                items.append([m.group(1), col, f, [m.group(2)], n])
            elif not LABEL.search(text) and col > 15:
                near = [it for it in items if it[4] == n - 1 and abs(it[1] - col) < 30]
                if near:
                    near[-1][3].append(text)
                    near[-1][4] = n
    for code, col, f, texts, _ in items:
        d = clean_dialect(" ".join(texts))
        if f in quest and not bad(d):
            yield "cal", d, "it", quest[f], "", 0, f"{work}:{PLACES[code[:3]]}:F{f}"


def periodi(work, lines, quest):
    """(iii): protasis and apodosis columns of the tables of the conditional clauses."""
    f, table, n = None, False, 0
    while n < len(lines):
        line = lines[n]
        m = re.match(r"\s*Tabelle (\d+)", line)
        if m:
            f, table = PERIODI_TABLES.get(int(m.group(1))), True
            n += 1
            continue
        if is_prose(line):
            table = False
        fm = re.match(r"\s*(?:%s\s+)?F\s?(\d{1,2})(?:\d{2})?\b" % CODE, line)
        if fm and table:
            f = int(fm.group(1))
        cm = re.match(r"\s*(?:\d+\.\s*)?(%s)\b" % CODE, line) or re.match(r"\s*(%s)\s*$" % CODE, line)
        if not (table and f and cm):
            n += 1
            continue
        # the label line with the column of the apodosis: this line, the one before or the one after
        a_col = None
        for l in (line, lines[n - 1], lines[n + 1] if n + 1 < len(lines) else ""):
            am = re.search(r"\b(?:A\s?:|Apodosi:)", l)
            if am:
                a_col = am.start()
                break
        if a_col is None:
            n += 1
            continue
        p, a, j = [], [], n
        while j < len(lines) and j < n + 4:
            l = lines[j]
            if j > n and (re.match(r"\s*(?:\d+\.\s*)?(?:%s)\b" % CODE, l) or not l.strip() or re.match(r"\s*\d+\.\s", l)
                          or re.match(r"[A-Z]", l) or re.match(r"\s*F\s?\d", l)):
                break
            body = re.sub(r"^\s*(?:\d+\.\s*)?(?:%s)\b(?:\s*F\s?\d+:?)?" % CODE,
                          lambda mm: " " * len(mm.group()), l)
            for col, text in segments(body):
                if LABEL.search(text) or re.fullmatch(r"\d+\.?", text):
                    continue
                (a if col >= a_col - 4 else p).append(text)
            j += 1
        n = j
        pp, aa = clean_dialect(" ".join(p)), clean_dialect(" ".join(a))
        if bad(pp) or bad(aa) or f not in quest:
            continue
        yield "cal", f"{pp}, {aa}", "it", quest[f], "", 0, f"{work}:{PLACES[cm.group(1)[:3]]}:F{f}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    quest = dict(l.rstrip("\n").split("\t") for l in gzip.open(os.path.join(D, "raw", "questionario.txt.gz"), "rt"))
    quest = {int(k): v for k, v in quest.items()}
    rows = []
    for work in WORKS:
        lines = gzip.open(os.path.join(D, "raw", work + ".txt.gz"), "rt", encoding="utf-8").read().split("\n")
        rows.extend(corpus(work, lines))
        if work == "tempora":   # the "Code:" lines of the other work are a discussion, not answers
            rows.extend(questionnaire(work, lines, quest))
        else:
            rows.extend(periodi(work, lines, quest))
    write(D, rows)
