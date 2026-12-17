"""El Goffredo del Tasso cantà alla barcariola (Venezia, Lovisa, 1693): Tasso's poem translated into Venetian
octave by octave by Tomaso Mondini, from vec.wikisource, aligned by stanza number with Tasso's Italian from
it.wikisource ("Gerusalemme liberata", Firenze 1823 edition); the argument printed before each canto is a
pair too. Only the cantos already transcribed are taken (I-III on 2026-12-15); rerun --download
to add the others. Wikisource page numbers ("[p. 2 modifica]") and the closing "Il fine del ... Canto." are
skipped and Cyrillic look-alike letters mapped back to Latin. Same method as gerusalemme_zeneize.py, whose helpers are reused. Run with --download first."""
import gzip, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from gerusalemme_zeneize import IT, lines, offsets, parse, roman

DATA = pathlib.Path(__file__).resolve().parents[2] / "data"
VEC = ("primo secondo terzo quarto quinto sesto settimo ottavo nono decimo").split() + [
    "decimo " + x for x in "primo secondo terzo quarto quinto sesto settimo ottavo nono".split()] + ["vigesimo"]

# Cyrillic letters the vec.wikisource transcription has in place of Latin ones (canto II)
CYR = str.maketrans("пгЬаеорсхуіПГВАЕОРСХ", "nrbaeopcxyinrBAEOPCX")


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    for n, (a, b) in enumerate(zip(VEC, IT), 1):
        for wiki, page in (("vec", f"El Goffredo del Tasso cantà alla barcariola/Canto {a}"),
                           ("it", f"Gerusalemme liberata/Canto {b}")):
            fn = raw / f"{wiki}{n:02d}.html.gz"
            if fn.exists():
                continue
            try:
                fn.write_bytes(gzip.compress(parse(wiki, page).encode("utf-8")))
            except KeyError:  # canto not transcribed yet (3 of 20 on 2026-12-15)
                print("missing", page, file=sys.stderr)
                break


def stanzas(fn):
    """{stanza: text}; 0 is the argument (the 8 lines before stanza 1). Stanza numbers are Arabic, or Roman
    with or without a period (the first stanza of each Venetian canto is "I")."""
    out, head, cur = {}, [], None
    for l in lines(gzip.decompress(fn.read_bytes()).decode("utf-8").replace("\xad", "")):
        l = l.translate(CYR)
        if re.fullmatch(r"(\[p\. [^]]+ modifica\]\s*)+|Il fine del \w+ Canto\.", l):
            continue  # page numbers and the closing line of the canto
        m = re.fullmatch(r"(\d+)\.?|([IVXLC]+)\.?", l)
        if m:
            cur = int(m[1]) if m[1] else roman(m[2])
            out[cur] = []
        elif re.fullmatch(r"(?i:argo?mento|canto\s+[\w ]+)\.?|\W*|[A-ZÀÈÌÒÙ' .,]{3,}", l):
            continue  # headings of the canto
        elif cur is None:
            head.append(l)
        else:
            out[cur].append(l)
    if 1 not in out and len(head) >= 16:
        out[0], out[1] = head[-16:-8], head[-8:]
    elif len(head) >= 8:
        out[0] = head[-8:]
    return {k: " ".join(v) for k, v in out.items() if 7 <= len(v) <= 9}


def main():
    d = DATA / "veneto/gerusalemme-mondini"
    raw = d / "raw"
    if "--download" in sys.argv:
        download(raw)
        return
    rows = []
    for n in range(1, 21):
        if not (raw / f"vec{n:02d}.html.gz").exists() or not (raw / f"it{n:02d}.html.gz").exists():
            continue
        a, b = stanzas(raw / f"vec{n:02d}.html.gz"), stanzas(raw / f"it{n:02d}.html.gz")
        off = offsets(a, b)
        pairs = [(k, k + off[k]) for k in sorted(a) if k in off and k + off[k] in b and (k == 0) == (k + off[k] == 0)]
        print("canto", n, "vec", len(a), "it", len(b), "paired", len(pairs), "shifted", sum(x != y for x, y in pairs),
              file=sys.stderr)
        rows += [("vec", a[x], "it", b[y], "", 0, f"canto{n:02d}-{y}") for x, y in pairs]
    write(d, rows)


if __name__ == "__main__":
    main()
