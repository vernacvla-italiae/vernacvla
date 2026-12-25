"""The Corsican phrasebook of the French Wikivoyage ("Guide linguistique corse"), each French phrase with its
Corsican ("Je suis perdu." / "So persu."); CC BY-SA 4.0, the contributors of Wikivoyage.

    python fetch/wikivoyage_corso_fr.py <data> [--download]

As wikivoyage_corso.py (the English phrasebook, which was copied from this one): the lines have the form
"; French : Corsican (pronunciation)"; the empty pronunciation slot "(X)", the <nowiki> marks and the "_____"
blanks are dropped, lines with an empty side are left out, and a Corsican side with alternatives "a / b" gives one
pair each; the line is split on the last " : ". Lines left untranslated (English or French on the
Corsican side, a stray "X") and one garbled line ("vinu rosse blancu") are left out, and the leading "…" of
the shopping items is dropped.
lang cos, pivot fr, clean=0, group = section of the page. --download fetches the wikitext into raw/.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
PAGE = "Guide linguistique corse"


def clean(s):
    s = re.sub(r"</?nowiki>|'''?|_{2,}", " ", s)
    s = re.sub(r"\(\s*X[X\s?]*\)", " ", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\{\{[^}]*\}\}", " ", s)
    return " ".join(s.split()).strip(" :;")


def main():
    d = data_dir() / "corso/wikivoyage-fr"
    raw = d / "raw"
    if "--download" in sys.argv:
        raw.mkdir(parents=True, exist_ok=True)
        q = urllib.parse.urlencode(dict(action="parse", page=PAGE, prop="wikitext", format="json"))
        time.sleep(1)
        w = json.load(urllib.request.urlopen(urllib.request.Request(
            "https://fr.wikivoyage.org/w/api.php?" + q, headers=UA)))["parse"]["wikitext"]["*"]
        with gzip.open(raw / "guide_linguistique_corse.wiki.gz", "wt", encoding="utf-8") as f:
            f.write(w)
    rows, section = [], ""
    for line in gzip.open(raw / "guide_linguistique_corse.wiki.gz", "rt", encoding="utf-8"):
        m = re.match(r"=+\s*(.*?)\s*=+\s*$", line)
        if m:
            section = m[1]
            continue
        m = re.match(r";\s*(.*)\s+:\s+(.*)$", line.strip())
        if not m:
            continue
        fr, co = clean(m[1]), clean(m[2])
        if not fr or not co or re.fullmatch(r"[\d.,\s]+", fr):
            continue
        if re.search(r"(?i)\b(please|and)\b", fr) or re.search(r"(?i)s'il vous|\bet\b", co) \
                or re.search(r"\bX\b", co) or co == "vinu rosse blancu":   # untranslated or garbled lines
            continue
        fr = re.sub(r"\s+([.,])", r"\1", fr.lstrip("…")).strip()
        co = re.sub(r"\s+([.,])", r"\1", co.lstrip("…")).strip()
        for alt in co.split(" / "):
            rows.append(("cos", alt.strip(), "fr", fr, "", 0, section))
    print(write(d, rows))


if __name__ == "__main__":
    main()
