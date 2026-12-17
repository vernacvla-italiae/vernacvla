"""Glossary of Antonio Nitti di Vito, Liriche dialettali baresi (2nd ed., Bari, Laterza, 1928): the Barese
words of the poems, each with its Italian gloss ("acchiabbe - trovai", "acquagghie - rugiada"), from the OCR
of the scan on the Internet Archive. The poems themselves have no translation and are not taken.

    python fetch/nitti_liriche_glossario.py <data> [--download]

An entry is one line "word - gloss" (the OCR reads the dash also as "•", "■", "r" or "'" glued to the gloss);
lines without a separator are page headers or the wrapped end of a gloss and are left out, and so is
the explanation in brackets after a gloss. Barese has no word ending in a consonant and no "c" before a
consonant other than "h", so on the Barese side the OCR's "c" for "e" is put back in those places
("tembiestc" -> "tembieste", "tcrnanne" -> "ternanne"); the other OCR errors stay, so clean=0.
"""
import gzip, os, re, sys, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "pugliese", "nitti-liriche-glossario")
ID = "DiVitoLiricheDialettaliBaresi"
RAW = os.path.join(D, "raw", ID + "_djvu.txt.gz")
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.txt", headers={"User-Agent": UA})
    with gzip.open(RAW, "wb") as f:
        f.write(urllib.request.urlopen(req, timeout=120).read())
    time.sleep(1)

LINE = re.compile(r"^([^\W\d_][\w’'àèéìòóùÀÈÉÌÒÙ]*(?: [^\W\d_][\w’'àèéìòóù]*){0,3})\s+[-–•■r'≈]\s*(\S.*)$")


def fix_barese(w):
    w = re.sub(r"c\b", "e", w)                        # no word ends in a consonant
    return re.sub(r"(?<=\w)c(?=[bdfglmnprstvz])", "e", w)   # nor has c before a consonant


def rows(lines):
    start = next(i for i, l in enumerate(lines) if l.strip() == "GLOSSARIO")
    end = next(i for i in range(start, len(lines)) if lines[i].strip() == "INDICE")
    for l in lines[start:end]:
        l = l.strip()
        m = LINE.match(l)
        if not m or "GLOSSARIO" in l or "LIRICHE" in l:
            continue
        word, gloss = m.groups()
        if word.lower() in ("e", "ed") or not word[0].isalpha():
            continue
        gloss = re.sub(r"\(.*$", "", gloss).strip(" ,;.¬-")
        if not gloss or re.search(r"\d|[»«■•\\]", gloss) or not re.search(r"[a-zà-ù]{2}", gloss):
            continue
        yield ("apu", fix_barese(word), "it", gloss, "", 0, "glossario")


if __name__ == "__main__":
    lines = gzip.open(RAW, "rt", encoding="utf-8").read().splitlines()
    write(D, rows(lines))
