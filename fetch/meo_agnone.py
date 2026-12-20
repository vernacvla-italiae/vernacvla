"""Domenico Meo, Vocabolario del dialetto di Agnone (CD-ROM, 2003): the Agnonese-Italian dictionary (pages
<L>1) and the Italian-Agnonese index (pages <L>2) of the CD, read from the ISO image on the Internet Archive
(the Archive extracts single files of an ISO, so only the 42 HTML pages are fetched, not the 387 MB image).

    python fetch/meo_agnone.py <data> [--download]

In the Agnonese-Italian pages an entry is a paragraph "<b>headword</b> [IPA] part of speech, gloss, ...;
fras.: <i>dialect phrase</i> Italian; <i>...</i> Italian; prov.: <i>...</i> Italian; vd. <i>...</i>": the
dialect is in italics and its Italian follows in roman type up to the next semicolon. Three kinds of pairs
are kept: (i) the phrases, proverbs and examples, an italic text after "fras.:", "prov.:", a colon or the
semicolon that closes the previous pair, with its Italian (cross references after "vd.", "anche", "dim." and
the like are left out, and so are Italian sides that explain instead of translating: "espr.", "detto di",
more than 3 times the words); (ii) the headword with the first item of its gloss (cut at the first comma or
semicolon, at most 4 words, the botanical Latin dropped); (iii) the Italian-Agnonese index, "<b>Italian</b>
Agnonese", each Agnonese word with the Italian headword. The CD writes the schwa with "Ë" in a custom font
(LEXICON.TTF); it is written "ə" here. clean=0, group = kind and letter.
--download fetches the pages (one request a second) into raw/pages.json.gz.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ISO = "https://archive.org/download/dialetto-agnone/Dialetto%20Agnone.iso/"
PAGES = [f"Pagine/{c}-FILES/{c}{n}.{'HTML' if (c in 'TUVZ' and n == 1) else 'html'}"
         for c in "ABCDEFGHIJLMNOPQRSTUVZ" for n in (1, 2) if not (c == "H" and n == 1)
         and not (c == "J" and n == 2)]
SKIP = re.compile(r"(?:\bvd\.|\banche|\bdim\.|\baccr\.|\bpegg\.|\bvezz\.|\bpl\.|\bsing\.|\bf\.|\bm\.|\bvar\.|"
                  r"\bcfr\.|\bpart\.\s*pass\.|\bpp\.|\bger\.|\binf\.|\bo|\be|,)\s*$")
EXPL = re.compile(r"^(?:espr\.|detto|si dice|modo di dire|riferito|esclamazione|formula|tipico|usato|usata|"
                  r"come|cioè|nel senso|lett\.|letteralmente)", re.I)
POS = re.compile(r"^(?:\s*(?:s\.|m\.|f\.|v\.|agg\.|avv\.|tr\.|intr\.|rifl\.|pron\.|prep\.|cong\.|inter\.|escl\.|"
                 r"bot\.|zool\.|ornit\.|entom\.|e|pl\.|sing\.|inv\.|num\.|art\.|loc\.|sost\.|impers\.|"
                 r"pers\.|dimostr\.|poss\.|indef\.|interr\.)\s*)+,?\s*")


def download(raw):
    pages = {}
    for p in PAGES:
        url = ISO + urllib.parse.quote(p, safe="")
        try:
            pages[p] = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read().decode("cp1252", "replace")
        except Exception as e:
            print("failed", p, e, file=sys.stderr)
        time.sleep(1.1)
    raw.parent.mkdir(parents=True, exist_ok=True)
    raw.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def segments(par):
    """[(style, text)] of a paragraph, style "b", "i" or "" (bold wins over italic)."""
    out, b, i = [], False, False
    for tok in re.split(r"(<[^>]+>)", par):
        if tok.startswith("<"):
            t = tok.lower()
            if re.match(r"<b\b", t): b = True
            elif t.startswith("</b"): b = False
            elif re.match(r"<i\b", t): i = True
            elif t.startswith("</i"): i = False
            continue
        text = html.unescape(tok).replace("\r", " ").replace("\n", " ")
        if text.strip():
            out.append(("b" if b else "i" if i else "", text))
    merged = []
    for st, t in out:  # join runs of one style
        if merged and merged[-1][0] == st:
            merged[-1] = (st, merged[-1][1] + t)
        else:
            merged.append((st, t))
    return [(st, " ".join(t.split())) for st, t in merged if t.strip()]


def dial(s):
    return " ".join(s.replace("Ë", "ə").replace("ë", "ə").split()).strip(" ,;:.")


def entries(page):
    """The paragraphs, with the <b> that the CD opens before the <p> of the headword."""
    return [b + p for b, p in re.findall(r"(?is)(<b>\s*)?<p[^>]*>(.*?)(?=(?:<b>\s*)?<p[\s>]|</body|$)", page)]


def agn_it(page, letter):
    for par in entries(page):
        segs = segments(par)
        if not segs or segs[0][0] != "b":
            continue
        head = dial(segs[0][1])
        rest = segs[1:]
        roman = " ".join(t for st, t in rest if st != "i")
        # (ii) the headword and the first item of its gloss
        g = re.sub(r"^\s*\[[^\]]*\]\s*", "", " ".join(t for st, t in rest[:4] if st != "i"))
        g = POS.sub("", g)
        g = re.sub(r"^\s*1\)\s*", "", g)
        first = re.split(r"[,;:]|\s\d\)", g)[0].strip(" .")
        first = re.sub(r"^[A-Z][a-z]+ [a-z]+ ", "", first)  # the Latin name of a plant or an animal
        if (first and len(first.split()) <= 4 and first not in ("imp", "impers", "rifl", "intr", "tr", "rec") and re.fullmatch(r"[a-zàèéìòóù' ]+", first)
                and not EXPL.match(first) and len(head.split()) <= 3 and re.fullmatch(r"[a-zàáèéìíòóùúəjüö' ]+", head)):
            yield ("agn", head, first, letter)
        # (i) the phrases with their Italian
        for k, (st, t) in enumerate(rest):
            if st != "i" or k + 1 >= len(rest) or rest[k + 1][0] != "":
                continue
            before = rest[k - 1][1] if k > 0 and rest[k - 1][0] == "" else ""
            if SKIP.search(before) or not re.search(r"(?:fras\.|prov\.|:|;)\s*$", before):
                continue
            it = re.split(r";|\.\s*$|\s\d\)", rest[k + 1][1])[0].strip(" ,.")
            it = re.sub(r"\s*\([^)]*\)\s*$|\s*\([^)]*$", "", it)  # a closing note, also when cut
            d = dial(t)
            if (not it or EXPL.match(it) or len(d.split()) < 2 or len(it.split()) > 3 * len(d.split()) + 2
                    or re.match(r"^(?:vd|cfr|anche|dim|accr)\b", it)):
                continue
            yield ("fras", d, it, letter)


def it_agn(page, letter):
    for par in entries(page):
        segs = segments(par)
        if len(segs) < 2 or segs[0][0] != "b":
            continue
        it = " ".join(segs[0][1].split()).strip(" ,.:")
        rest = " ".join(t for st, t in segs[1:])
        for w in re.split(r"[,;]", re.split(r"\(|\bvd\.|\bfig\.", rest)[0]):
            w = dial(w)
            if w and len(w.split()) <= 3 and re.fullmatch(r"[a-zàáèéìíòóùúəjüö' ]+", w) and w != it:
                yield ("ind", w, it, letter)


if __name__ == "__main__":
    data = data_dir()
    out = data / "molisano" / "meo-agnone"
    raw = out / "raw" / "pages.json.gz"
    if "--download" in sys.argv:
        download(raw)
    pages = json.loads(gzip.decompress(raw.read_bytes()))
    pages = {k: v.encode("latin-1", "replace").decode("cp1252", "replace") if "\x92" in v else v
             for k, v in pages.items()}  # a first download decoded as Latin-1
    rows = []
    for p, page in sorted(pages.items()):
        name = p.rsplit("/", 1)[1]
        letter, part = name[0], name[1]
        for kind, d, it, l in (agn_it(page, letter) if part == "1" else it_agn(page, letter)):
            rows.append(("mol", d, "it", it, "", 0, f"{kind}-{l}"))
    write(out, rows)
