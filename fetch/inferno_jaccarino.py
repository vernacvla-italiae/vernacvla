"""Inferno in Neapolitan by D. Jaccarino (1870, nap.wikisource) and Dante's text (it.wikisource), by tercet; public domain, transcriptions CC BY-SA 4.0."""
import html, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import gale_church

d = data_dir() / "napoletano/inferno-jaccarino"
SKIP = re.compile(r'<style.*?</style>|<span class="numeropagina[^"]*"[^>]*>.*?</span></span></span>'
                  r'|<span class="numeroriga"[^>]*>.*?</span>', re.S)


def verses(name):
    page = (d / "raw" / name).read_text(encoding="utf-8")
    # nap pages open with the last verses of the previous canto and end with the first ones of the next
    page = page[max(page.find("ARGOMIENTO"), 0):]
    end = re.search(r"CANTO [A-Z]{4,}", page)
    page = page[:end.start()] if end else page
    lines = []
    for poem in re.findall(r'<div class="poem">(.*?)</div>', SKIP.sub("", page), re.S):
        for l in re.split(r"<br\s*/?>", poem):
            l = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", l))).strip()
            if sum(c.isalpha() for c in l) >= 3:
                lines.append(l)
    return lines


def template(m):
    name, *args = m.group(1).split("|")
    if name.strip() in ("§", "AutoreCitato", "Ac") and args:
        return args[-1]
    return args[1] if name.strip() == "§§/Tc" and len(args) > 1 else ""


def wiki_verses(name):
    """Dante's lines from the wikitext of it.wikisource (one <poem> per canto)."""
    src = (d / "raw" / name).read_text(encoding="utf-8")
    poem = re.search(r"<poem>(.*?)</poem>", src, re.S).group(1)
    # templates, innermost first: {{§|anchor|text}} and {{AutoreCitato|name|text}} keep the text, {{r|3}} goes
    while "{{" in poem:
        new = re.sub(r"\{\{([^{}]*)\}\}", template, poem)
        if new == poem:
            break
        poem = new
    poem = re.sub(r"<ref.*?</ref>|<[^>]+>|''+", "", poem)
    poem = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", poem)
    return [l.strip() for l in poem.splitlines() if sum(c.isalpha() for c in l) >= 3]


def tercets(lines):
    return [" ".join(lines[i:i + 3]) for i in range(0, len(lines), 3)]


def rows():
    for c in range(1, 35):
        nap, ita = verses("nap_%d.html" % c), wiki_verses("ita_%d.wiki" % c)
        print("canto", c, len(nap), len(ita), file=sys.stderr)
        if len(nap) == len(ita):
            beads = zip(tercets(nap), tercets(ita))
        else:  # verses lost or added in transcription: align the lines by length, then regroup by Dante's tercets
            groups, j = {}, 0
            for a, b, _ in gale_church(nap, ita):
                groups.setdefault(min(j, len(ita) - 1) // 3, ([], []))[0].extend(a)
                groups[min(j, len(ita) - 1) // 3][1].extend(b)
                j += len(b)
            beads = ((" ".join(a), " ".join(b)) for a, b in groups.values() if a and b)
        for t, r in beads:
            yield "nap", t, "it", r, "", 0, "canto%02d" % c


write(d, rows())
