"""French-Corsican phrases of the lexicons of the ADECEC (Associu per u Sviluppu di a Lingua Corsa, Cervioni), from
the PDFs the association publishes on adecec.net/adecec/lessichi.php, as mirrored on Hugging Face
(FrancophonIA/adecec_fr_co) -> corso/adecec-lessichi.

    python fetch/adecec_lessichi.py [<data>] [--download]

Three of the lexicons hold phrases, the others only terms (single words and compounds), which are not taken:
  - "Da a lingua francese à a lingua corsa": French idioms, each with the Corsican one on the next line ("Ce n'est pas
    la mer à boire" / "Ùn sò micca muntagne à spianà"). The Corsican alternatives a line gives after a full stop are
    separate pairs ("Batte e furagne. Batte à a larga"); of those it gives after ", -", which replace only the end
    of the phrase, the first is kept ("Biancu cum'è una candela, - cum'è un linzolu" -> "Biancu cum'è una candela").
  - "Temps" (weather): the examples of an entry, written "French - Corsican" after the terms ("Il va pleuvoir - stà
    per piove"), and the proverbs followed by their French translation in brackets.
  - "Droit" (law): the phrases of an entry, written "- French: Corsican" with the dash for the French headword
    ("gagner: vince ... - un procès: vince una causa" -> "gagner un procès" / "vince una causa"); phrases whose
    Corsican side also opens with a dash (the Corsican headword, which has variants) are left out.
Pairs with a single word on either side are left out. The text is digital (no OCR), so the pairs are clean as
text, but they are idiomatic equivalents rather than translations: clean=0; group is the lexicon and the line.
"""
import gzip, os, re, subprocess, sys, tempfile, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

FILES = {"idioms": "da-a-lingua-francese-à-a-lingua-corsa.pdf", "temps": "temps.pdf", "droit": "droit.pdf"}
BASE = "https://huggingface.co/datasets/FrancophonIA/adecec_fr_co/resolve/main/"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "corso" / "adecec-lessichi"


def raw(name):
    return D / "raw" / f"{name}.txt.gz"


if "--download" in sys.argv:                          # the PDFs are not kept, only their text (pdftotext -layout)
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for name, pdf in FILES.items():
        if raw(name).exists():                        # resumable
            continue
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "f.pdf")
            req = urllib.request.Request(BASE + urllib.parse.quote(pdf), headers=UA)
            with open(p, "wb") as f:
                f.write(urllib.request.urlopen(req, timeout=300).read())
            txt = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, check=True).stdout
        raw(name).write_bytes(gzip.compress(txt))
        time.sleep(1)

WORD = re.compile(r"[^\W\d_]+")
FR = set("le la les l de du des d un une est être etre avoir pas que qu qui en au aux son sa ses il elle on ne se "
         "s je j me m tu te t nous vous ils comme dans pour par sur avec ce c cela tout plus très tres faire mon ton "
         "y lui leur et ou n".split())
CO = set("u a i di è hè ùn chì cum'è à una esse avè micca mi ti si ci ne da per in cù pè nantu omu sò ellu ella "
         "di u ghjè cume tuttu più".split())


def lang(line):
    ws = [w.lower() for w in re.findall(r"[^\W\d_]+(?:'è)?", line)]
    f = sum(w in FR for w in ws) + sum(any(c in w for c in "éêçœ") for w in ws)
    c = sum(w in CO for w in ws) + sum(any(c in w for c in "ùìòàè") or "ghj" in w or "chj" in w for w in ws)
    return "fr" if f > c else "co" if c > f else "?"


def tidy(s):
    s = s.replace("’", "'").replace(" ", " ")
    return " ".join(s.split()).strip(" ;,")


def idioms(text):
    lines = [tidy(l) for l in text.splitlines()]
    blocks, cur = [], []
    for l in lines + [""]:
        if not l or re.fullmatch(r"-?\s*\d+\s*-?", l):
            if cur:
                blocks.append(cur)
            cur = []
        else:
            cur.append(l)
    n = 0
    for b in blocks:
        # a block is French line, Corsican line(s), sometimes two such pairs without a blank line between
        pairs, fr, co = [], None, []
        for l in b:
            if fr is not None and co and lang(l) == "fr" and l[:1].isupper():
                pairs.append((fr, " ".join(co)))
                fr, co = l, []
            elif fr is None:
                fr = l
            else:
                co.append(l)
        if fr is not None and co:
            pairs.append((fr, " ".join(co)))
        for fr, co in pairs:
            n += 1
            if lang(fr) == "co" or lang(co) == "fr":
                continue
            for alt in re.split(r"(?<=[^A-Z])\.\s+(?=[A-ZÀ-ÝÙ])", co):
                alt = re.split(r",\s*-\s*", alt)[0].strip(" .")
                yield fr.strip(" ."), alt, f"idioms {n}"


def temps(text):
    lines = []
    for l in (tidy(l) for l in text.splitlines()):     # an entry wrapped over lines is joined
        if not l:
            continue
        new = re.match(r"(?:[A-ZÀ-Ý][^:]{0,40} : |- |\(|EXPR|PROV|[A-ZÀ-Ý][^-]{2,60} - )", l)
        if lines and not new and not lines[-1].startswith(("- ", "(")):
            lines[-1] += " " + l
        else:
            lines.append(l)
    for i, l in enumerate(lines):
        # proverbs: "- Corsican proverb" lines followed by "(French translation)"
        if i + 1 < len(lines) and re.fullmatch(r"\([^()]{8,}\)", lines[i + 1]) and not l.startswith("("):
            yield lines[i + 1].strip("()"), l.lstrip("- "), f"temps {i + 1}"
        # examples: "Term : terms. French example - Corsican example. French - Corsican"
        body = l.split(" : ", 1)[1] if " : " in l else l
        for seg in re.split(r"\.\s+(?=[A-ZÀ-Ý(])", body):
            m = re.fullmatch(r"\(?([A-ZÀ-Ý][^-():]{3,80}?)\)?\s*-\s+([^-()]{3,120})", seg.strip(" ."))
            if m:
                co = re.split(r",\s+|;|\s\(", m[2])[0]          # the first of the Corsican variants
                if lang(m[1]) != "co" and lang(co) != "fr":
                    yield m[1], co, f"temps {i + 1}"


def droit(text):
    # entries open with ". headword: ..." and run over the next lines
    text = re.sub(r"\n(?!\s*\.\s)", " ", text)
    for i, entry in enumerate(text.split("\n")):
        m = re.match(r"\s*\.\s+([^:.]{2,40}?)\s*:\s*(.*)", entry)
        if not m:
            continue
        head, body = tidy(m[1]), tidy(m[2])
        if " " in head or "(" in head:
            continue
        for sub in re.finditer(r"(?:^|[.;]\s|\s)-\s+([^-:.;]{3,60}?)\s*:\s*([^:;]{3,120}?)(?=\s+-\s|\.\s|;|$)", body):
            fr, co = sub[1].strip(), sub[2].strip(" .,")
            if co.startswith("-") or "Pruv" in co or re.search(r"\d", fr + co):
                continue
            co = re.split(r"\s+o\s+|,\s+", co)[0]            # the first of the Corsican variants
            fr = f"{head} {fr}" if not fr.startswith(("'", "’")) else head + fr
            yield fr[0].upper() + fr[1:], co[0].upper() + co[1:], f"droit {head}"


def good(fr, co):
    if re.match(r"V\.\s", co) or re.search(r"[|_\[\]{}<>=…]|\.\.\.", fr + co):     # cross references
        return False
    return len(WORD.findall(fr)) >= 2 and len(WORD.findall(co)) >= 2


if __name__ == "__main__":
    rows = []
    for name, fn in (("idioms", idioms), ("temps", temps), ("droit", droit)):
        text = gzip.decompress(raw(name).read_bytes()).decode("utf-8", "replace")
        for fr, co, group in fn(text):
            fr, co = (re.sub(r"^(?:EXPR|PROV)\.\s*", "", tidy(x)) for x in (fr, co))
            if good(fr, co):
                rows.append(("cos", co[0].upper() + co[1:], "fr", fr[0].upper() + fr[1:], "", 0, group))
    write(D, rows)
