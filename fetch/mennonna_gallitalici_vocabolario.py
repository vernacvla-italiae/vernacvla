"""A. R. Mennonna, I dialetti gallitalici della Lucania, vol. 2, Vocabolario (Galatina, Congedo, 1987): the
headwords of the dictionary of the Gallo-Italic dialects of Potenza, Picerno, Pignola, Tito and Trecchina
(about 7000 entries) with the first Italian equivalent ("àttu sm. gatto", "augghià v. scorgere, vedere"), from
the OCR text of the scan on the Internet Archive. The Muro Lucano dictionary of the same author (1977) is
fetch/mennonna_vocabolario.py.

    python fetch/mennonna_gallitalici_vocabolario.py <data> [--download]

In the OCR an entry starts on a new line with a lowercase headword, optionally its pronunciation in
parentheses, then a part of speech (sm. sf. agg. v. pp. avv. rifl. ind. ...) and the Italian; continuation
lines follow until the next entry. The Italian is cut at the first parenthesis, full stop or semicolon (the
etymology and the notes follow) and at the first comma. Participles are written with their three endings
("attummulàdu/ru"): the first form is kept. Glosses that are grammatical notes or hold OCR debris are dropped.
Single words and short locutions: clean=0, group = "menng2-<n>" (order in the book).
"""
import gzip, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "a.-r.-mennonna-i-dialetti-gallitalici-della-lucania-vol.-2-1987"
TXT = "A.R. Mennonna, I dialetti gallitalici della Lucania, Vol. 2, 1987_djvu.txt"
POS = (r"(?:s\s?[mf][.,]|agg[.,]|v[.,]|pp[.,]|avv[.,]|tr[.,]|intr[.,]|rifl[.,]|ind[.,]|prep[.,]|cong[.,]"
       r"|inter(?:iez)?[.,]|pron[.,]|num[.,]|loc[.,]\s?avv[.,]|f[.,]\s?avv[.,])")
START = re.compile(r"^([a-zàèéìòóù’'][\wàèéìòóù’'/,!-]{0,30}(?: [a-zàèéìòóù’'][\wàèéìòóù’'/-]{0,20}){0,2}?)\s+"
                   r"(?:\([^)]{1,40}\)\)?\s+)?" + POS + r"\s+(.*)$")
NOTE = re.compile(r"^(e |o |c\.s|ind\b|indef\b|al f\b|pl\b|dimn|dim\b|di \W|come |accr|pegg|vezz|f\b|m\b|v\b|V\b)"
                  r"|[|{}\[\]<>#*^=_\d@°]")


def entries(text):
    head, body = None, []
    for line in text.split("\n"):
        m = START.match(line.strip())
        if m:
            if head:
                yield head, " ".join(body)
            head, body = m.group(1), [m.group(2)]
        elif head and line.strip():
            body.append(line.strip())
    if head:
        yield head, " ".join(body)


def pairs(text):
    for head, body in entries(text):
        body = re.sub(r"(\w)- (\w)", r"\1\2", body)
        it = re.split(r"[(.;:]", body)[0].split(",")[0].strip()
        d = head.split("/")[0].rstrip(",").strip(" -")
        if NOTE.search(it) or len(it) < 3 or len(it.split()) > 6 or len(d) < 2:
            continue
        if re.search(r"[A-Z]", d) or re.search(r"[A-Z]\w*\W+\w*[A-Z]|\b[A-Z]$|[A-Z]{2}", it):  # OCR debris
            continue
        yield d, it[0].lower() + it[1:]


if __name__ == "__main__":
    data = data_dir()
    out = data / "lucano" / "mennonna-gallitalici-vocabolario"
    raw = out / "raw" / "mennonna_gallitalici2_djvu.txt.gz"
    if "--download" in sys.argv:
        raw.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://archive.org/download/{IA}/" + urllib.parse.quote(TXT)
        raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()))
        time.sleep(1)
    text = gzip.decompress(raw.read_bytes()).decode("utf-8")
    write(out, [("luc", d, "it", it, "", 0, f"menng2-{i}") for i, (d, it) in enumerate(pairs(text))])
