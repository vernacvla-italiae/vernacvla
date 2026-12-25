"""Salentine answers to the questionnaire of the Carta dei Dialetti Italiani (CDI) in the speech archive of the
Laboratorio di Fonetica Sperimentale "Arturo Genre" (LFSAG, University of Turin), paired with the Italian items
of the questionnaire:

- gallipoli.html: the CDI survey of Gallipoli (LE) by P. Salamac (1966), segmented and transcribed by
  A. Romano (2021), one table row per answer ("003a | la furmìcula"), with an Italian gloss when the answer
  is not the item asked;
- supersano.html: the CDI survey of Supersano (LE) by A. Marra (1966), transcribed by A. Romano, one
  paragraph per item ("4 - furmica, e furmiche, ttre ffurmiche");
- materiale/quest_cdi.pdf: the Salento version of the questionnaire (Bari, 1965-67), "004 la formica, le
  formiche; tre formiche", whose text layer gives the Italian of each number.

    python fetch/lfsag_cdi_salento.py <data> [--download]

An item is cut into its forms at ";" and "," (forms with "..." are left out); items with alternatives
("la pancia / il ventre") are left out, since the speakers answer only one of them or in another order. Gallipoli: a row with its
own gloss is paired with the gloss; the rows of an item lettered a, b, c... are paired with its forms when
there are as many letters as forms, and a single unlettered row with an item of one form; rows "bis", "ter"
without a gloss are not in the questionnaire and are left out. Supersano: the answer is cut at ";" and ","
and paired form by form when it has as many parts as the item. For the verbs ("pagare: io pago, tu
paghi..."), the first two persons of the first paradigm given ("jeu pacu, teve pachi, ...") are paired with
"io pago" and "tu paghi". Answers with the speaker's hesitations or comments ("?", "...", "sì", "puru",
"anche", "no", "comu") are left out; parentheses (optional sounds, interjections) are dropped, hyphens of
a syllabified word are removed, and the dotted letters of the transcription are written as in the common
Salentine spelling (ḍḍ = ddh, ṭṭṛ = ttr); a pair whose article says singular on one side and plural on the other is left out. Item 3 of Gallipoli is item 4 (formica) of the questionnaire.
clean=0; group = gallipoli|supersano <number>.
"""
import difflib, gzip, html, itertools, os, re, subprocess, sys, tempfile, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://www.lfsag.unito.it/"
FILES = {"gallipoli": "ark/gallipoli.html", "supersano": "ark/supersano.html", "quest_cdi": "materiale/quest_cdi.pdf"}
OUT = data_dir() / "salentino" / "lfsag-cdi"
RAW = OUT / "raw"
BAD = re.compile(r"\?.|\.\.\.|…|\bsì\b|,\s*no\b|\bpuru\b|\boppuru\b|\banche\b|\bperò\b|\bcomu\b|\bticimu\b|\bdire\b|"
                 r"\bALTRO\b|\*|['\"‘’“”]\w+['\"‘’“”]|\bse pote\b|\beh\b|\bmah\b|#|\+")


def get(path):
    time.sleep(1.2)
    return urllib.request.urlopen(urllib.request.Request(BASE + path, headers=UA), timeout=120).read()


def raw(name):
    return RAW / (name + (".txt.gz" if name == "quest_cdi" else ".html.gz"))


def questionnaire(txt):
    """{number: Italian item} from the text layer of the questionnaire; a line without a number continues the
    item above it, and ranges ("043-049") are left out."""
    items, cur = {}, None
    for line in txt.splitlines():
        m = re.match(r"\s*(\d{3})(-?)\s+(\S.*)$", line)
        if m and not m[2]:
            cur = int(m[1])
            items[cur] = m[3].strip()
        elif m or re.match(r"\s*\d{3}\s*$", line):
            cur = None
        elif cur is not None and line.strip() and not line.strip().startswith(("Questionario", "Aa.Vv", "italiana")):
            items[cur] += " " + line.strip()
    return items


def clean_it(s):
    s = re.sub(r"\[[^\]]*\]|\([^()]*\)", " ", s)
    return re.sub(r"\s+", " ", s).strip(" ,;:/")


def forms(item):
    item = clean_it(item)
    out = []
    for f in re.split(r"\s*[;,:]\s*", item):
        f = f.strip()
        if f and "..." not in f and "…" not in f:
            out.append(f)
    return out


def paradigm(item):
    m = re.search(r"\bio (\w+), tu (\w+)", item)
    return (f"io {m[1]}", f"tu {m[2]}") if m else None


def clean_dia(s):
    s = s.replace("s¢", "sç").replace("¢", "ç")
    s = re.sub(r"\([^()]*\)", "", s)
    s = re.sub(r"(?<=\w)-(?=\w)", "", s)
    for a, b in (("ṭṭṛ", "ttr"), ("ṭṛ", "tr"), ("ḍḍ", "ddh"), ("ḍ", "dh"), ("ṭ", "t"), ("ṛ", "r"), ("ẓ", "z"), ("ż", "z")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip(" ,;.")


def usable(s, ita="?"):
    """No comments of the speaker; a final "?" only in the answer to a question."""
    return bool(s) and not BAD.search(s) and (not s.endswith("?") or ita.endswith("?"))


SG_D, PL_D = re.compile(r"(lu|la|u|a|l'|l’|nu|nna) "), re.compile(r"(li|le|i|e|ttre|tre) ")
SG_I, PL_I = re.compile(r"(il|lo|la|l'|l’|un|una) "), re.compile(r"(i|gli|le|tre|due) ")


def pair(dia, ita, group):
    dia, ita = clean_dia(dia), clean_it(ita)
    if (SG_D.match(dia) and PL_I.match(ita)) or (PL_D.match(dia) and SG_I.match(ita)):
        return   # the answer is not in the number asked ("a cuta", "le code")
    if usable(dia, ita) and ita and not BAD.search(ita) and len(dia.split()) <= len(ita.split()) + 3:
        yield "sal", dia, "it", ita, "", 0, group


def in_order(dias, fs):
    """False when another order of the forms matches the answers better (the speaker answered "inginocchiato"
    before "le ginocchia"): letters are compared after dropping articles."""
    if len(fs) < 2 or len(fs) > 6:
        return True
    strip = lambda s: re.sub(r"^(?:(?:il|lo|la|i|gli|le|l’|l'|un|una|tre|lu|li|u|a|e|nna|nu|ttre)\s*)+", "", s.lower())
    d, f = [strip(clean_dia(x)) for x in dias], [strip(x) for x in fs]
    score = lambda perm: sum(difflib.SequenceMatcher(None, d[i], f[j]).ratio() for i, j in enumerate(perm))
    best = max(itertools.permutations(range(len(f))), key=score)
    return score(tuple(range(len(f)))) >= score(best) - 1e-9


def cells(page):
    for r in re.findall(r"(?s)<tr.*?</tr>", page):
        c = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()
             for x in re.findall(r"(?s)<td[^>]*>(.*?)</td>", r)]
        m = re.match(r"(\d{3})([a-z]*)$", c[0]) if len(c) >= 3 else None
        if m:
            yield int(m[1]), m[2], c[1], c[2]


def verb_rows(rows, item, group):
    """The first two persons of the first paradigm ("jeu pacu, teve pachi, ...") with "io pago", "tu paghi"."""
    p = paradigm(item)
    if not p:
        return
    for text in rows:
        parts = [x.strip() for x in clean_dia(text).split(",")]
        if len(parts) >= 2 and parts[0].startswith("jeu ") and re.match(r"(teve|tie|té|tu) ", parts[1]):
            yield from pair(parts[0], p[0], group)
            yield from pair(parts[1], p[1], group)
            return


def gallipoli(page, items):
    groups = {}
    for n, suf, text, gloss in cells(page):
        groups.setdefault(4 if n == 3 else n, []).append((suf, text, gloss))
    for n, rows in groups.items():
        g = f"gallipoli {n:03d}"
        for suf, text, gloss in rows:
            if gloss != "*":
                yield from pair(text, gloss, g)
        if n not in items:
            continue
        item, fs = items[n], ([] if "/" in items[n] else forms(items[n]))
        star = [(s, t) for s, t, gl in rows if gl == "*" and s not in ("bis", "ter", "quer")]
        letters = [s for s, _ in star]
        if star and all(len(s) == 1 for s in letters) and letters == [chr(97 + i) for i in range(len(letters))] \
                and len(letters) == len(fs) and in_order([t for _, t in star], fs):
            for (s, t), f in zip(star, fs):
                yield from pair(t, f, g)
        elif len(star) == 1 and star[0][0] == "" and len(fs) == 1:
            yield from pair(star[0][1], fs[0], g)
        yield from verb_rows([t for _, t in star], item, g)


def supersano(page, items):
    for num, text in re.findall(r"(?s)<p>(\d+)[a-z]? - ([^<]*)<audio", page):
        n = int(num)
        if n not in items:
            continue
        g = f"supersano {n:03d}"
        item, fs = items[n], ([] if "/" in items[n] else forms(items[n]))
        text = html.unescape(text).strip()
        if not usable(text):
            continue
        parts = [x.strip() for x in re.split(r"\s*[;,]\s*", clean_dia(text)) if x.strip()]
        if len(parts) == len(fs) and in_order(parts, fs):
            for d, f in zip(parts, fs):
                yield from pair(d, f, g)
        yield from verb_rows([x for x in text.split(";")], item, g)


def main():
    if "--download" in sys.argv:
        os.makedirs(RAW, exist_ok=True)
        for name, path in FILES.items():
            data = get(path)
            if name == "quest_cdi":
                with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
                    f.write(data)
                    f.flush()
                    data = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, check=True).stdout
            with gzip.open(raw(name), "wb") as f:
                f.write(data)
    read = lambda n: gzip.open(raw(n), "rt", encoding="utf-8", errors="replace").read()
    items = questionnaire(read("quest_cdi"))
    rows = list(gallipoli(read("gallipoli"), items)) + list(supersano(read("supersano"), items))
    print(write(OUT, rows))


if __name__ == "__main__":
    main()
