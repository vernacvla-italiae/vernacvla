"""The Corsican phrasebook of the English Wikivoyage, each English phrase with its Corsican ("I am lost." /
"Sò persu."); CC BY-SA 4.0, the contributors of Wikivoyage.

    python fetch/wikivoyage_corso.py <data> [--download]

The phrasebook lines have the form "; English : Corsican (pronunciation)"; the pronunciation slot, which is
empty ("(X)") on this page, the <nowiki> marks and the "_____" blanks are dropped, and lines with an empty
side (phrases never translated) or with French in place of the English (a few lines copied from the French
phrasebook) are left out; a Corsican side with alternatives "a / b" gives one pair each.
clean=0, group = section of the page. --download fetches the wikitext into raw/.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
PAGE = "Corsican phrasebook"
FRENCH = re.compile(r"(?i)\b(vous|je|moi|de|des|du|les|une|en|d'un|d'une)\b|[éèêàçù]")


def clean(s):
    s = re.sub(r"</?nowiki>|'''?|_{2,}", " ", s)
    s = re.sub(r"\(\s*X[X\s?]*\)", " ", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    return " ".join(s.split()).strip(" :;")


def main():
    d = data_dir() / "corso/wikivoyage"
    raw = d / "raw"
    if "--download" in sys.argv:
        raw.mkdir(parents=True, exist_ok=True)
        q = urllib.parse.urlencode(dict(action="parse", page=PAGE, prop="wikitext", format="json"))
        time.sleep(1)
        w = json.load(urllib.request.urlopen(urllib.request.Request(
            "https://en.wikivoyage.org/w/api.php?" + q, headers=UA)))["parse"]["wikitext"]["*"]
        with gzip.open(raw / "corsican_phrasebook.wiki.gz", "wt", encoding="utf-8") as f:
            f.write(w)
    rows, section = [], ""
    for line in gzip.open(raw / "corsican_phrasebook.wiki.gz", "rt", encoding="utf-8"):
        m = re.match(r"=+\s*(.*?)\s*=+\s*$", line)
        if m:
            section = m[1]
            continue
        m = re.match(r";\s*(.*?)\s+:\s*(.*)$", line.strip())
        if not m:
            continue
        en, co = clean(m[1]), clean(m[2])
        if not en or not co or FRENCH.search(en):     # a few lines were left with the French of fr.wikivoyage
            continue
        for alt in co.split(" / "):
            rows.append(("cos", alt.strip(), "en", en, "", 0, section))
    write(d, rows)


if __name__ == "__main__":
    main()
