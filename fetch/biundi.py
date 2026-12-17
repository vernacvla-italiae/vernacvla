"""Giuseppe Biundi, Vocabolario manuale completo siciliano-italiano (Palermo, 1851): Sicilian headwords with their
Italian equivalent ("Nàccara, sf. caprifico"; "Vozzu, sm. enfiato, bernoccolo") and the idioms of the entries that
Biundi explains with "vale" ("A pàru e sparu, col verbo jucari, vale scommettere giuocando a pari o caffo"), from
the OCR of the Internet Archive scan (University of Toronto).

    python fetch/biundi.py [<data>] [--download]

An entry starts at a line that begins with a headword of at most four words, a comma and the abbreviations of a part
of speech (sm., sf., agg., va., v. n., posto avv., T. d'agr. ...); the lines after it are joined to it. Cross
references ("Nacalòra, v. naca") and derived forms are left out. The Italian of a headword is the first sense, up to
the first semicolon; when it is a definition much longer than the headword ("piccolo globetto di vetro,
margheritina"), only the Italian word that closes it is kept. An idiom is a part of the entry, between semicolons,
of the form "<Sicilian>, vale <Italian>" whose Sicilian contains the headword or its abbreviation ("a." for "A
partita"), which is written out. The OCR misreads the first letter of many headwords ("Kàccaru" for "Nàccaru"): a
headword is kept only if its first letter is the letter of the section (the most common first letter of the
headwords around it). The Italian is that of 1851 and the OCR errors stay: clean=0; group = biundi-<headword>.
"""
import collections, gzip, re, sys, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://archive.org/download/vocabolariomanua00biun/vocabolariomanua00biun_djvu.txt"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "siciliano" / "biundi"
RAW = OUT / "raw" / "biundi_djvu.txt.gz"

START = re.compile(r"^[*'’•]?([A-ZÀ-Ù][^\s,;.()]+(?: [^\s,;()]+){0,3}) ?, ?(.*)$")
ABBR = re.compile(r"^(?:[a-zA-Z]{1,5}[.,^']+[a-z]?\.?|posto|e|di|T\.?|d'\w{1,4}\.)$")


def split_pos(rest):
    """(part of speech, gloss) of the text after the headword, or None if it does not start with abbreviations;
    a cross reference ("v. naca", "vedi Migghiu") gives ("ref", ...)."""
    toks = rest.split()
    if toks and toks[0].lower() in ("v.", "vedi") and (len(toks) < 2 or not re.fullmatch(r"[anr][.,]?", toks[1])):
        return "ref", rest
    k = 0
    while k < len(toks) and k < 6 and ABBR.match(toks[k]):
        k += 1
    if k == 0:
        return None
    return " ".join(toks[:k]), " ".join(toks[k:])


SKIP = re.compile(r"^(?:v\.|V\.|vedi|lo stesso|dim\.|accr\.|pegg\.|vezz\.|plur\.|t\. ?d|term\.|voce|sorta di$)")


def download():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    time.sleep(1)
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read()))


def entries(lines):
    cur = None
    for raw in lines:
        t = re.sub(r"\s+", " ", raw).strip()
        if not t or re.fullmatch(r"[\W\dIVXLC]{0,6}|[A-Z]{1,4}", t):
            continue  # page numbers, running heads of three letters, noise
        m = START.match(t)
        sp = split_pos(m[2]) if m else None
        if sp:
            if cur and cur[1] != "ref":
                yield cur
            cur = [m[1], sp[0], sp[1]]
        elif cur:
            cur[2] = re.sub(r"(\w)- ?$", r"\1", cur[2]) + ("" if re.search(r"\w-$", cur[2]) else " ") + t
            cur[2] = re.sub(r"(\w)- (\w)", r"\1\2", cur[2])
    if cur and cur[1] != "ref":
        yield cur


def clean_it(g):
    g = re.sub(r"^(?:vale|per|fig\.|met\.)\s+", "", g.strip(" ,.:"))
    g = re.sub(r"\s*\bec\.?$", "", g).strip(" ,.:")
    return g


def rows():
    lines = gzip.decompress(RAW.read_bytes()).decode("utf-8").splitlines()
    recent = collections.deque(maxlen=60)
    for head, pos, body in entries(lines):
        head = head.strip("*'’• ")
        first = head[:1].upper()
        recent.append(first)
        section = collections.Counter(recent).most_common(1)[0][0]
        if first != section or not re.fullmatch(r"[A-Za-zÀ-ÿ'’ ]+", head) or re.search(r"[A-Z]", head[1:]):
            continue
        parts = [p.strip() for p in body.split(";") if p.strip()]
        if not parts:
            continue
        gloss = clean_it(parts[0])
        if gloss and not SKIP.match(gloss) and re.fullmatch(r"[a-zà-ÿ'’ ,]+", gloss):
            if len(gloss) > 3 * len(head):
                last = clean_it(gloss.split(",")[-1])
                gloss = last if 1 <= len(last.split()) <= 3 and len(last) >= 3 and last != gloss else ""
            if gloss:
                yield "scn", head, "it", gloss, "", 0, f"biundi-{head}"
        abbr = head[0].lower() + "."
        for p in parts:
            m = re.match(r"^(.{6,80}?),? vale (.{3,120})$", p)
            if not m:
                continue
            sic, it = m[1].strip(), clean_it(m[2])
            sic = re.sub(r"^.*\b(?:col verbo|unito al verbo|detto)\b.*$", "", sic)
            words = sic.lower().split()
            stem = head.lower()[:max(3, len(head) - 2)]
            if abbr in words or abbr.upper() in sic.split():
                sic = re.sub(r"(?<!\w)" + re.escape(abbr) + r"(?=\s|$|,)", head.lower(), sic, flags=re.I)
            elif not any(w.startswith(stem) for w in words):
                continue
            if len(sic.split()) >= 2 and it and re.fullmatch(r"[^\d]+", sic + it):
                yield "scn", sic[0].upper() + sic[1:], "it", it, "", 0, f"biundi-{head}"


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    write(OUT, rows())
