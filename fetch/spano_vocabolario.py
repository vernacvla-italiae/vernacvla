"""Phrases of the Vocabolario sardo-italiano of Giovanni Spano (Cagliari, 1851, public domain), each
Sardinian phrase with Spano's Italian rendering ("Dare su culu ad unu, voltare le spalle"), from the
OCR (EPUB of the Internet Archive) of the Ilisso edition (Nuoro, 2004, "Vocabolariu sardu-italianu",
edited by Giulio Paulis), which is set in modern type and reads far better than the OCR of 1851.

    python fetch/spano_vocabolario.py <data> [--download]

The OCR has no italics, so an entry is found by its headword followed by the part of speech
("fine, f. Log., -ni Mer. ..."), and inside the entry a phrase is a sentence that starts with a
capital after a full stop and reads "<Sardinian>, <Italian>." once the dialect and grammar labels
(Log., Mer., Sett., Metaf., V. n., ...) are taken off. Precision comes from one test: the Sardinian
part has two words at least and contains the stem of the headword, which drops the capitalised
Italian synonyms ("Intenziòne, scopo, motivo"). Cross references ("> ..."), further senses
after a dash and variants ("o morisca, ...") are cut. Mostly Logudorese, some Campidanese (Mer.)
and Northern (Sett.) forms: lang srd, clean=0, group = EPUB page.
"""
import random, re, sys, html, zipfile, unicodedata, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://archive.org/download/vocabolariu-sardu-italianu/Vocabolariu_Sardu_Italianu_Spano.epub"
D = data_dir() / "sardo" / "spano-vocabolario"
RAW = D / "raw" / "spano.epub"
FIRST, LAST = 24, 239          # EPUB pages of the dictionary (before: Paulis's introduction)

POS = r"(?:m\.|f\.|£\.|agg\.|v\.|avv\.|prep\.|cong\.|interj?\.|pron\.|art\.|n\.|s\.|pl\.|part\.)"
HEAD = re.compile(r"(?:(?<=[.;)\]] )|^)([a-zàèéìòùA-ZÀÈÉÌÒÙ][a-zàèéìòù’']+|[A-ZÀÈÉÌÒÙ’']{3,})"
                  r"(?:, [^,.]{1,25})?, " + POS)
ABBR = re.compile(r"^(?:(?:Log|Mer|Sett|Gall|Sass|Dial|Com|Metal|Metaf|Met|Lat|Voc|Spagn|Ital|Per es|"
                  r"Prov|Pr|Item|V|Fig|Ant|Agg|Avv|Mod|Fras|Gr|Ebr|Fen|Cat|MSS|A|n|a|p|es|Dim|Accr|"
                  r"Pegg|Sup)\.\s*|\([^)]*\)\s*)+")
LABEL = re.compile(r"\b(?:Log|Mer|Sett|Gall|Sass|Lat|Voc|Spagn|Contr|pers|imp)\b")


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def pages():
    z = zipfile.ZipFile(RAW)
    for n in range(FIRST, LAST + 1):
        h = z.read(f"EPUB/page_{n}.html").decode("utf-8")
        body = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", p)) for p in re.findall(r"(?s)<p>(.*?)</p>", h))
        yield n, re.sub(r"\s+", " ", body)


def pairs(body):
    heads = [(m.start(), m.group(1)) for m in HEAD.finditer(body)]
    for i, (st, hw) in enumerate(heads):
        entry = body[st:heads[i + 1][0] if i + 1 < len(heads) else len(body)]
        h = fold(hw)
        stem = h[:max(3, min(len(h) - 3, 5))] if len(h) > 4 else h
        for chunk in re.split(r"(?<=\.) (?=[A-ZÀÈÉÌÒÙ])", entry)[1:]:
            chunk = ABBR.sub("", chunk).strip()
            if not chunk or not chunk[0].isupper() or LABEL.search(chunk.split(",")[0]):
                continue
            m = re.match(r"^([^,;:()]+?), ([^;()]+?)\.?$", chunk)
            if not m:
                continue
            x, y = m.group(1).strip(), m.group(2).strip()
            y = re.split(r" — | > |\s[>+]\s?", y)[0].strip(" ,.")
            y = re.sub(r"^(?:(?:avv|agg|prep|cong|com|pl|m|f|n|v|a|p)\.\s*)+", "", y)
            if "." in x or y.startswith(">") or len(y) < 3 or re.fullmatch(r"prov\.?|com\.? ?pl", y):
                continue
            if len(x.split()) < 2 or stem not in fold(x) or not y or re.match(r"o\b", y):
                continue
            if LABEL.search(y) or re.search(r"\d|#|£", x + y):
                continue
            yield x, y


if __name__ == "__main__":
    if "--download" in sys.argv:
        RAW.parent.mkdir(parents=True, exist_ok=True)
        RAW.write_bytes(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read())
    rows = [("srd", x, "it", y, "", 0, f"p{n:03d}") for n, body in pages() for x, y in pairs(body)]
    write(D, rows)
    if "--sample" in sys.argv:
        random.seed(0)
        for r in random.sample(rows, 40):
            print(r[1], "|", r[3])
