"""Proverbs and riddles of the Vocabolario del dialetto altamurano of G. Petronella and B. Fiorenzo
(dialettoaltamura.altervista.org, 2010s; not online any more), from the Wayback Machine copy already in
data/altamurano/wayback-vocabolario (the dictionary examples of the same copy are extracted by
scripts/altamurano_wayback.py into esempi.tsv; the proverb pages, written without the "=" those examples
use, are not).

    python fetch/dialettoaltamura.py <data>

Each paragraph of the proverb pages is "Altamurano Italian. Explanation", with nothing in between: the
Italian starts at the first capitalised word without a schwa whose sentence (up to the first full stop)
has no schwa either, provided the three words before it are not all without schwa (an Italian clause
left at the end of the dialect side, as in "... ficchə la chepə dove non metti l'ago, metti la testa.").
A paragraph with no schwa at all, or where no boundary is found, is left out. The riddles are numbered
and written the same way (a few with "="); their solutions are left out. Research use only.
"""
import html, os, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

SCHWA = re.compile("[əәƏ]")
PAGES = (("joomla_proverbi.html", "proverbi"), ("proverbi.html.html", "proverbi"),
         ("joomla_indovinelli.html", "indovinelli"))


def paragraphs(path):
    t = re.sub(r"(?s)<(script|style).*?</\1>", "", open(path, encoding="utf-8", errors="replace").read())
    for p in re.findall(r"(?s)<p[^>]*>(.*?)</p>", t):
        p = html.unescape(re.sub(r"<[^>]+>", " ", p)).replace("\xa0", " ")
        p = re.sub(r"\b([B-DF-HJ-NP-TV-Z]) (?=[a-z])", r"\1", " ".join(p.split()))  # "S to dentro" -> "Sto dentro"
        p = re.sub(r"\bI l\b", "Il", p)
        if p:
            yield p


def split(p, eq=False):
    """(Altamurano, Italian) or None; eq: the riddles, where a few are written "Altamurano = Italian"."""
    if eq and p.count(" = ") == 1:
        d, i = p.split(" = ")
        return d, re.match(r"(.*?[.!?]?)(?:\s+[A-Z(].*)?$", i).group(1)
    w = p.split()
    for j in range(1, len(w)):
        if not w[j][:1].isupper() or SCHWA.search(w[j]):
            continue
        if j >= 3 and not any(SCHWA.search(x) for x in w[j - 3:j]):
            continue
        rest = " ".join(w[j:])
        m = re.match(r"(.*?(?:\w\w[.!?]|[!?]))(?:\s+[A-ZÈÉ(]|\s*$)", rest)  # not "S. Paolo"
        it = m.group(1) if m else rest
        if SCHWA.search(it):
            continue
        d = " ".join(w[:j])
        return (d, it) if SCHWA.search(d) else None
    return None


def rows(src):
    for name, group in PAGES:
        for p in paragraphs(os.path.join(src, name)):
            if p.startswith("Soluzione"):
                break
            if group == "indovinelli":
                if not re.match(r"\d\d ", p):
                    continue
                p = p[3:]
            r = split(p, group == "indovinelli")
            if r:
                d, i = (x.strip(" .") for x in r)
                if 2 <= len(d.split()) <= 60:
                    yield "alt", d, "it", i, "", 0, group


if __name__ == "__main__":
    data = data_dir()
    out = data / "altamurano" / "dialettoaltamura"
    out.mkdir(parents=True, exist_ok=True)
    n = write(out, rows(data / "altamurano" / "wayback-vocabolario"))
    print(sum(n.values()), "pairs ->", out / "pairs.tsv")
