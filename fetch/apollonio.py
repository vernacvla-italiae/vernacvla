"""Examples of the Grammatica del dialetto ampezzano of Bruno Apollonio (Trento, Tridentum, 1930),
each Ampezzan sentence with the Italian printed beside it, from the OCR with word coordinates
(djvu.xml) of the PHAIDRA (University of Padova) scan on the Internet Archive.

    python fetch/apollonio.py <data> [--download]

The examples stand in two columns, Ampezzan on the left and Italian on the right ("Chera tosa r'é
bela." / "Quella ragazza è bella."), with the lines after the first indented. A line of the OCR
that crosses the middle of the page with no wide gap is prose and is dropped; the others are cut
at the widest gap into the two columns. An example starts at a line that begins with a capital,
and runs over the following lines of its column; the examples of the two columns that start at
the same height are paired. Word lists and paradigms (lowercase) are not kept, nor pairs whose right side has an
accent inside a word, many words ending in a consonant, Ampezzan words or the Ampezzan plural of the left side (the
tables of singular and plural, affirmative and negative), nor headings (grammar terms) and pairs whose lengths differ
by more than 1.6 times (one side cut short or with a sentence more). The notes "(non: ...)", "(pron.: ...)" are
removed and the OCR misreadings found in a review are corrected (OCR, OCR_RE and OCR_W below). Some remain, so the pairs are not
clean; group is the page.
"""
import gzip, html, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

ID = "Grammatica-del-dialetto-ampezzano-Osservazioni-sulla-parlata-ampezzana-con-relati-PHAIDRA_o_78197"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "ladino" / "apollonio-ampezzano"
RAW = D / "raw" / "apollonio_djvu.xml.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.xml"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA)).read()))

WORD = re.compile(r'<WORD coords="(\d+),(\d+),(\d+),(\d+)[^"]*"[^>]*>([^<]*)</WORD>')


def lines(page):
    """[(column, y, text)] of a page, prose lines left out."""
    W = int(re.search(r'width="(\d+)"', page).group(1))
    mid, out = W * 0.465, []
    for line in re.findall(r"(?s)<LINE>(.*?)</LINE>", page):
        ws = sorted((int(x0), int(x1), int(y), html.unescape(w)) for x0, y, x1, _, w in WORD.findall(line))
        ws = [w for w in ws if w[3].strip()]
        if not ws:
            continue
        left = [w for w in ws if w[0] < mid]
        right = [w for w in ws if w[0] >= mid]
        if left and right:
            gap = right[0][0] - left[-1][1]
            if gap < W * 0.03:                          # prose across the page
                continue
        for col, part in ((0, left), (1, right)):
            if part:
                out.append((col, part[0][2], " ".join(w[3] for w in part)))
    return out


ITA_C = set("non per il con com in un del al nel dal col sul gran bel buon quel ad ed od tal qual san".split())


def italian(s):
    """Few words ending in a consonant, as Italian has (Ampezzan has many)."""
    ws = [w.lower() for w in re.findall(r"[^\W\d_]+", s)]
    cons = [w for w in ws if w[-1] not in "aeiouàèéìòóù" and w not in ITA_C and len(w) > 1]
    return ws and len(cons) <= len(ws) * 0.2


def tidy(s):
    s = s.replace("’", "'").replace("‘", "'")
    s = re.sub(r"(\w)[-¬=]\s+(\w)", r"\1\2", s)
    return re.sub(r"\s+([,.;:?!])", r"\1", " ".join(s.split())).strip()


NOTE = re.compile(r"\s*\((?:non|pron\.?):[^)]*\)")      # "(non: r' é ra)", "(pron.: Ctòsto)"
AMP = re.compile(r"(?i)(?<!\w)(?:t' ?as|r' ?[éa]|ch' ?i|no te|no sta|lore|ra|res|'l)(?!\w)")  # Ampezzan words
GRAMMAR = re.compile(r"(?i)\b(?:indicativo|congiuntivo|condizionale|imperativo|infinito|participio|gerundio|presente|"
                     r"futuro|imperfetto|passato|remoto|numero|genere|nomi|verbi|coniugazione|plurale|singolare|"
                     r"alterazione|cambiamento|maschile|femminile|aggettivi|pronomi|irregolari|impersonali)\b")
# evident OCR misreadings, as (wrong, right) substrings
OCR = [("slato", "stato"), ("siala", "stata"), ("amilo", "avuto"), ("nel inno", "nel vino"),
       ("islaie lutto", "istate tutto"), ("Xon ", "Non "), ("J,asciani", "Lasciamo"), ("ritornale", "ritornate"),
       ("che tri'", "che m'"), ("ini tocca", "mi tocca"), ("di le.", "di te."), ("buon presso", "buon prezzo"),
       ("portali", "portati"), ("abbiavi", "abbiamo"), ("EU ' era", "Ell'era"), ("cosa li metti", "cosa ti metti"),
       ("li sei caricato", "ti sei caricato"), ("che li portava", "che ti portava"), ("Che (' importa", "Che t'importa"),
       ("stalla. *", "stalla."), ("ciani* panin", "ciampanin"), ("ra s* a", "ra s' a"), ("ciarnpe", "ciampe"),
       ("campì.", "campi."), ("fémena P é", "fémena l' é"),
       # single words checked on the scan
       ("erède a obera", "crède a chera"), ("Ha vostra", "Ra vostra"), ("famigìies", "famiglies"),
       ("tonte ladre", "tante laóre"), ("ce ladro che", "ce laóro che"), ("negìin", "negùn"),
       ("nori èbe fa so - cróges", "non èbe ra so cróges"), ("eh'eì", "ch' el"), ("eì el se", "el el se"),
       ("aìgo", "algo"), ("arméntes.es", "arméntes"), ("i.afare", "i afare"), ("felicissim.a", "felicissima"),
       ("porlan", "portan"), ("saperne dì", "saperne di"), ("Ella $' è", "Ella s'è"),
       ("corri è cattiva", "com'è cattiva"), ("Chi sì scusa", "Chi si scusa"),
       ("lelizisima", "felizisima"), ("segùro*", "segùro."), ("parìà", "parlà"),
       ("Spelta a lui", "Spetta a lui"), ("educali", "educati"), ("cIr era", "c'era"), ("cheta baita", "chera baita"),
       ("parehé", "parché"), ("yien", "vien"), ("magnà. e", "magnà e"), ("m,'", "m'")]
# systematic misreadings: "ch" read as "eh" (eh' el, ehesòutres, eh era), "'l" as "'I" or "'ì", "'" as "*", stray dots
OCR_RE = [(r"\beh era\b", "chera"), (r"\beh(?=['’]|e(?:ra|sòutres|sto|sta|l)\b)", "ch"), (r"(?<=')I\b|(?<= )I(?=' )", "l"),
          (r"(?<=')ì(?= é)", "l"), (r"\?\.(?!\.)", "."), (r"!\.(?!\.)", "!"), (r"(?<=')l\.(?= )", "l"),
          (r"\b([rnmtsl])\* ", r"\1' "), (r" \*\)", "")]          # "r* a" for "r' a", footnote marks


# second review, all rows read, the doubtful ones checked on the scan. Italian: "t" read as "l" (fascialo, muoverli,
# orlo, mollo), stray accents and marks (dì mille, sì patisca, Vi, -parlare); Ampezzan: "Ch" read as "Ol"/"Ob", final
# "à" as "ò" (parlò, rovinò), "pì" without its accent, "alòlo" as "aiòlo", single words
OCR_W = [(r"\bfascialo\b", "fasciato"), (r"\bmuoverli\b", "muoverti"), (r"\bparlarli\b", "parlarti"),
         (r"\bprendili\b", "prenditi"), (r"\bfermalo\b", "fermato"), (r"\borlo\b", "orto"), (r"\bmollo\b", "molto"),
         (r"\bTuli'", "Tutt'"), (r"\bcerio\b", "certo"), (r"\bispavenlatev[iì]\b", "ispaventatevi"), (r"\bSla'", "Sta'"),
         (r"\bQuest\.'", "Quest'"), (r"\bpovef\b", "pover"), (r"\bottani'", "ottant'"), (r"\bSua sia\b", "Sua zia"),
         (r"\bama' ", "ama "), (r"^V avremmo", "L'avremmo"), (r"\bquello Vi ", "quello "), (r" -parlare", " parlare"),
         (r",,", ","), (r"\bdì (?=mille|pane)", "di "), (r"\bsì patisca", "si patisca"), (r"\blì (?=ho|han)", "li "),
         (r"(?<=\? )lo devo", "Io devo"), (r"\bNon le ne\b", "Non te ne"), (r"\bStaitene\b", "Stattene"),
         (r"\bQuali, avete", "Quali avete"), (r"sicuramente,$", "sicuramente."), (r"\b(Quell|n) ' ", r"\1' "),
         (r"^O(?:liera|bera)\b", "Chera"), (r"\bistvuìde\b", "istruìde"), (r"\bconienteza\b", "contenteza"),
         (r"\bzentomiie\b", "zentomile"), (r"^V é\b", "L' é"), (r"^Te!' ", "Te l' "), (r"^I Io\b", "I lo"),
         (r"\bfinirò»", "finirón"), (r"\bp\) ", "pì "), (r"\bgenerai\b", "general"), (r"\boirtro\b", "outro"),
         (r"^Darcs\b", "Dares"), (r"òutrotam to\b", "òutrotanto"), (r"\bbu ria\b", "bu da"), (r"^Si' ari\b", "St' an"),
         (r"\bte parlò\b", "te parlà"), (r"\bèa tornò\b", "èa tornà"), (r"\bcan che torn[òa]\b", "can che tornà"),
         (r"\brovinò\b", "rovinà"), (r"\brimediò\b", "rimedià"), (r"\bló 'ei\b", "Ió 'ei"), (r"\br èa ome\b", "l' èa ome"),
         (r"\bladra sun\b", "laóra sun"), (r"\bste ladre\b", "ste laóre"), (r"^A sto modo ea\b", "A sto modo ca"),
         (r"'l é sia tanto\b", "'l é sta tanto"), (r"^I carde a ch'", "I cardéa ch'"), (r"\baiòlo\b", "alòlo"),
         (r"\bde ine da'", "de me da'"), (r"\bvose (?=ciampanin|paés)", "vosc "), (r"\btornèi\b", "fornèl"),
         (r"\bsona\?", "sonà?"), (r"^L' ava sóli\b", "L' avasón"), (r"\bcon lo re;", "con lore;"),
         (r"\bconsumè\?", "consumà?"), (r"\barmental$", "armenta!"), (r"\bàio stà\b", "àlo stà"),
         (r"^Quest anno\b", "Quest' anno"), (r"\bpi\b", "pì"), (r"digrazià,$", "digrazià."), (r"\bsofrìl$", "sofrì!")]


def ocr(s):
    for w, r in OCR:
        s = s.replace(w, r)
    for w, r in OCR_RE + OCR_W:
        s = re.sub(w, r, s)
    return s


def plural_table(a, b):
    """The right side is the plural of the left one, both Ampezzan ("Un libro strazà" / "Libre strazade.")."""
    A = [w.lower() for w in re.findall(r"[^\W\d_]+", a)]
    B = [w.lower() for w in re.findall(r"[^\W\d_]+", b)]
    n = sum(1 for w in B if w.endswith("e")
            and any(len(v) >= 3 and w != v and (w[:len(v) - 1] == v[:-1] or w.startswith(v)) for v in A))
    return n and n >= len(B) / 2


xml = gzip.open(RAW, "rt", encoding="utf-8").read()
rows = []
for pn, page in enumerate(re.findall(r"(?s)<OBJECT.*?</OBJECT>", xml)):
    ex = {0: [], 1: []}
    for col, y, text in sorted(lines(page), key=lambda l: (l[0], l[1])):
        if text[:1].isupper() or text[:1] in "'’" and text[1:2].isupper():
            ex[col].append([y, [text], y])
        elif ex[col] and y - ex[col][-1][2] < 130:     # the next line of the same example
            ex[col][-1][1].append(text)
            ex[col][-1][2] = y
    for y, t, _ in ex[0]:
        m = [u for u in ex[1] if abs(u[0] - y) < 45]
        if len(m) != 1:
            continue
        a, b = ocr(NOTE.sub("", tidy(" ".join(t)))), ocr(tidy(" ".join(m[0][1])))
        b = re.sub(r"(?<=[.!?]) \w+:$", "", b)          # a word of the next line ("... del paese. direbbe:")
        if len(a.split()) < 2 or len(b.split()) < 2 or re.search(r"\d|[§{}\[\]|■]|—", a + b):
            continue
        if re.search(r"[àèéìíòóùú](?=\w)", b) or not italian(b) or (a.split()[0] == b.split()[0] and len(a.split()) <= 3):
            continue                    # two Ampezzan columns (singular, plural), or two headings
        if AMP.search(b) or GRAMMAR.search(a + " " + b) or plural_table(a, b):
            continue                    # the same, caught by Ampezzan words on the right or by grammar terms
        if not 0.65 <= len(b) / len(a) <= 1.6:
            continue                    # one side cut short, or with a sentence more
        rows.append(("lld_misc", a, "it", b, "", 0, f"p{pn}"))
write(D, rows)
